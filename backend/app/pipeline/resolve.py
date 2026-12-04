"""Answering a question, and taking an answer back (M-014, D-027; M-016, D-028).

Rania answers once: «this spelling is that product» or «it is a product we did not have».
The answer goes into the catalogue, and then **every open product question is asked again
of the catalogue** (``Catalogue.match``, the same function that asked it at upload). Rows
the answer settles get their product; the rest stay questions. Later uploads match the
spelling on their own (D-018). There is no second copy of the matching rules to drift.

Taking an answer back removes it from the catalogue and asks the catalogue again about
the rows it had settled, and about rows later uploads matched through it. They become
questions again, with a new finding; the old finding keeps the reversed answer as history.

A branch's VAT (D-021) and a file's changed date format (D-016) are answered here too.
Those answers change what a stored file means, so every file they touch is **read again
from the bytes kept on arrival** (``_replay``), with the same ``report_file`` that read it
the first time. Its amounts and which figures each row counts in are rewritten; its raw
rows, findings and products are not. Taking such an answer back reads the files again
without it, and they are held again.

All hold the ingest lock: an answer and an upload never change the catalogue, or a
branch's decisions, at once.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine, text

from app.domain.arabic import normalise_for_matching
from app.domain.matching import LOST_CHARACTER, Catalogue
from app.errors import ErrorCode, MirsadError
from app.pipeline.ingest import LOCK_KEY
from app.pipeline.report import Decisions, report_file
from app.pipeline.validate import Scope
from app.repositories import catalogue as catalogue_repo
from app.repositories import questions as repo
from app.repositories import uploads as uploads_repo


def question_key(spelling: str, code: str | None, finding_code: str) -> str:
    """What one answer settles. A name/code conflict is about this name with this code; a
    spelling with lost characters only about itself (D-011); any other spelling about every
    spelling with the same comparison key (NN-5)."""
    if finding_code == ErrorCode.PRODUCT_NAME_CONFLICT.value:
        return f"conflict:{spelling}␟{code or ''}"
    if LOST_CHARACTER in spelling:
        return f"exact:{spelling}"
    return f"key:{normalise_for_matching(spelling)}"


def question_group(spelling: str, code: str | None, finding_code: str) -> str:
    """One question in the queue: what one answer settles, **with the code the rows arrived
    with**. The answer accepts that code, so every row of the group settles, and the number
    shown beside the question is the number that moves (Imam's review of #16: a question
    across codes showed 487 rows and its answer moved 33)."""
    key = question_key(spelling, code, finding_code)
    return key if key.startswith("conflict:") else f"{key}␟{code or ''}"


def answer_product(engine: Engine, *, spelling: str, code: str | None, product_id: int | None,
                   by: str) -> tuple[int, int]:
    """Record the answer and apply it to the question's rows. ``product_id`` None: a product
    we did not have. Returns the answer and the number of rows it settled."""
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
        open_rows = repo.open_product_rows(conn)
        named = next((r for r in open_rows if r.product_spelling == spelling and r.product_code == code), None)
        if named is None:
            raise MirsadError(ErrorCode.QUESTION_NOT_OPEN, {"spelling": spelling})
        group = question_group(spelling, code, named.code)
        asked = [r for r in open_rows
                 if question_group(r.product_spelling or "", r.product_code, r.code) == group]
        catalogue = catalogue_repo.load_catalogue(conn)
        # She answers having seen the code the name arrived with, so the answer accepts that
        # pairing too. Otherwise «a new product» for a name whose code belongs to another
        # product would at once become a name/code conflict and ask her again.
        pairing = code
        if product_id is None:
            product_id, created = catalogue.confirm_new(spelling, pairing), True
        elif product_id not in catalogue.products:
            raise MirsadError(ErrorCode.PRODUCT_NOT_FOUND, {"product": product_id})
        else:
            catalogue.confirm(spelling, product_id, pairing)
            created = False
        catalogue_repo.save_catalogue(conn, catalogue)  # a new product exists before it is referred to
        resolution = repo.record_answer(conn, spelling=spelling, code=pairing, product_id=product_id,
                                        created_product=created, by=by)
        settled = _ask_again(conn, catalogue, asked, resolution)
        return resolution, settled


def reverse(engine: Engine, resolution_id: int, by: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
        found = repo.answer(conn, resolution_id)
        if found is None:
            raise MirsadError(ErrorCode.RESOLUTION_NOT_FOUND, {"id": resolution_id})
        answered = found
        if answered.reversed_at is not None:
            raise MirsadError(ErrorCode.RESOLUTION_ALREADY_REVERSED, {"id": resolution_id})
        if answered.kind != "product":
            _reverse_file_answer(conn, answered, by)
            return

        catalogue = catalogue_repo.load_catalogue(conn)
        _forget(catalogue, answered.spelling, answered.product_code, answered.product_id)
        repo.record_reversal(conn, resolution_id, by)

        # The rows this answer decided: those it settled, and those uploads read after it
        # matched through it (same question, same product).
        settled = repo.findings_settled_by(conn, resolution_id)
        # Every answer now carries the code its rows arrived with, so the code no longer says
        # whether the question was a conflict; the findings it settled do.
        kind = ErrorCode.PRODUCT_NAME_CONFLICT.value if repo.asked_as_conflict(conn, resolution_id) else ""
        key = question_key(answered.spelling, answered.product_code, kind)
        decided = []
        for row in repo.rows_with_product(conn, answered.product_id):
            read_after = row.processed_at is not None and row.processed_at >= answered.decided_at
            same_question = (row.product_spelling is not None
                             and question_key(row.product_spelling, row.product_code, kind) == key)
            if row.raw_row_id in settled or (read_after and same_question):
                decided.append((row, catalogue.match(row.product_spelling or "", row.product_code)))
        # Whatever the catalogue now knows exists in the tables before any row refers to it
        # (Imam's review of #16: a reversal crashed writing a product id not saved yet).
        catalogue_repo.save_catalogue(conn, catalogue)
        for row, match in decided:
            repo.set_product(conn, row.raw_row_id, match.product)
            # A row this answer settled reopens its own finding (its answer is reversed now);
            # a row matched later through the answer never had one, so it gets one.
            if match.code is not None and row.raw_row_id not in settled:
                repo.add_finding(conn, row.upload_id, row.raw_row_id, match.code, match.context)
        repo.refresh_severity(conn, {row.raw_row_id for row, _ in decided})


def answer_vat(engine: Engine, *, branch: str, rate: Decimal, by: str) -> tuple[int, list[int]]:
    """«Add VAT at ``rate`` to this branch's pre-VAT amounts», once for the branch (D-021).
    Every held file of the branch is read again with VAT added; later files follow on
    their own. Returns the answer and the files it read again."""
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
        found = repo.branch_by_code(conn, branch)
        if found is None:
            raise MirsadError(ErrorCode.BRANCH_NOT_FOUND, {"branch": branch})
        asked = repo.open_file_findings(conn, ErrorCode.FILE_AMOUNTS_EX_VAT, branch_id=found.id)
        if not asked:
            raise MirsadError(ErrorCode.VAT_QUESTION_NOT_OPEN, {"branch": branch})
        resolution = repo.record_file_answer(conn, "vat", by, branch_id=found.id, vat_rate=rate)
        repo.set_vat(conn, found.id, rate)
        repo.settle(conn, [f.id for f in asked], resolution)
        uploads = sorted({f.upload_id for f in asked})
        for upload_id in uploads:
            _replay(conn, upload_id)
        return resolution, uploads


def answer_date_format(engine: Engine, *, upload_id: int, by: str) -> int:
    """«This file's new way of writing dates is right» (D-016). The dates stay as they were
    read; the file stops waiting, and its rows count."""
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
        upload = repo.upload_for_replay(conn, upload_id)
        if upload is None:
            raise MirsadError(ErrorCode.UPLOAD_NOT_FOUND, {"id": upload_id})
        asked = repo.open_file_findings(conn, ErrorCode.FILE_DATE_FORMAT_CHANGED, upload_id=upload_id)
        if not asked:
            raise MirsadError(ErrorCode.DATE_FORMAT_QUESTION_NOT_OPEN, {"file": upload.file_name})
        resolution = repo.record_file_answer(conn, "date_format", by, upload_id=upload_id,
                                             date_order=upload.date_order)
        repo.settle(conn, [f.id for f in asked], resolution)
        _replay(conn, upload_id)
        return resolution


def _reverse_file_answer(conn: Any, answered: Any, by: str) -> None:
    """Its findings reopen on their own (the answer is reversed); the files it touched,
    including later files that followed it, are read again without it."""
    touched = repo.uploads_decided_by(conn, answered.id)
    repo.record_reversal(conn, answered.id, by)
    if answered.kind == "vat":
        repo.set_vat(conn, answered.branch_id, None)
    for upload_id in touched:
        _replay(conn, upload_id)


def _replay(conn: Any, upload_id: int) -> None:
    """Read a stored file again under the decisions in force now, and rewrite what they
    change: each row's amount and which figures it counts in. Raw rows, findings and
    products stay; a statement the new reading makes about the file is added."""
    upload = repo.upload_for_replay(conn, upload_id)
    if upload is None or upload.status != "read":
        return
    # The catalogue is consulted, never changed: every spelling in the file was seen on
    # its first reading, and the products the rows have now are kept as they are.
    catalogue = catalogue_repo.load_catalogue(conn)
    decisions = Decisions(vat_added=uploads_repo.vat_decisions(conn))
    report = report_file(bytes(upload.content), upload.file_name, None, None, catalogue, decisions,
                         branch=upload.branch_code)
    if report.file_code is not None:
        return  # not read row by row the first time either

    for finding in report.file_findings:
        if finding.code is ErrorCode.FILE_AMOUNTS_EX_VAT:
            if not repo.open_file_findings(conn, finding.code, upload_id=upload_id):
                repo.add_finding(conn, upload_id, None, finding.code, finding.context)
        elif finding.code is ErrorCode.FILE_VAT_ADDED:
            if not repo.file_finding_in_force(conn, upload_id, finding.code):
                repo.add_finding(conn, upload_id, None, finding.code, finding.context,
                                 repo.vat_answer_in_force(conn, upload.branch_id))

    held = repo.file_held(conn, upload_id)
    rows = repo.rows_of(conn, upload_id)
    rejected = repo.rejected_by_a_finding(conn, upload_id)
    for result in report.rows:
        row = rows[result.line]
        counts = not held and result.kept and row.id not in rejected
        has_product = row.product_id is not None
        repo.set_figures(
            conn, row.id, amount=result.amount,
            in_total=counts and Scope.TOTAL in result.scope,
            in_product=counts and has_product and Scope.PRODUCT in result.scope,
            in_quantity=counts and has_product and Scope.QUANTITY in result.scope,
        )
    repo.refresh_severity(conn, {row.id for row in rows.values()})


def _forget(catalogue: Catalogue, spelling: str, code: str | None, product: int) -> None:
    """Undo what ``confirm`` added. A product the answer created stays (rows may point at
    it, and products are never deleted); it is simply no longer reached by this spelling.

    The spelling becomes a question again, with the product it was answered as for its
    candidate, so this file and later ones ask about it, rather than quietly making it a
    new product."""
    if catalogue.spellings.get(spelling) == product:
        del catalogue.spellings[spelling]
    if LOST_CHARACTER not in spelling:
        key = normalise_for_matching(spelling)
        if catalogue.keys.get(key) == product:
            del catalogue.keys[key]
        catalogue.pending.setdefault(key, set()).add(product)
    if code and catalogue.code_owner.get(code) != product:
        catalogue.products[product].codes.discard(code)  # the pairing the answer accepted


def _ask_again(conn: Any, catalogue: Catalogue, asked: list[Any], resolution: int) -> int:
    """Ask the catalogue again about the question's rows, once per row. Returns how many
    the answer settled."""
    by_row: dict[int, list[Any]] = defaultdict(list)
    for r in asked:
        by_row[r.raw_row_id].append(r)
    matches = {raw_row_id: catalogue.match(findings[0].product_spelling, findings[0].product_code)
               for raw_row_id, findings in by_row.items()}
    catalogue_repo.save_catalogue(conn, catalogue)  # every product exists before a row refers to it
    touched: set[int] = set()
    for raw_row_id, findings in by_row.items():
        match = matches[raw_row_id]
        if match.product is None:
            continue  # still a question
        repo.set_product(conn, raw_row_id, match.product)
        repo.settle(conn, [f.finding_id for f in findings], resolution)
        touched.add(raw_row_id)
    repo.refresh_severity(conn, touched)
    return len(touched)


def queue(engine: Engine) -> dict[str, Any]:
    """Everything waiting on a person, named and counted (RANIA-MEETING: "on the screen,
    named and counted, never only in a log"). Product questions are grouped by what one
    answer settles; the others are listed per file. A branch's VAT and a file's changed date
format can be answered (M-016); the rest are listed, not yet answerable (D-028)."""
    with engine.connect() as conn:
        product_rows = repo.open_product_rows(conn)
        others = repo.open_other_questions(conn)
    grouped: dict[str, dict[str, Any]] = {}
    for r in product_rows:
        key = question_group(r.product_spelling or "", r.product_code, r.code)
        q = grouped.setdefault(key, {
            # spelling and product_code are what the answer sends back to name this question.
            "code": r.code, "spelling": r.product_spelling, "product_code": r.product_code,
            "spellings": set(), "branches": set(), "rows": set(), "amount_in_totals": 0,
            # product_id, the same name the answer takes (Imam's review of #16).
            "candidates": [{"product_id": c["product"], "name": c["name"]}
                           for c in r.context.get("candidates", [])],
            "answerable": True,
        })
        q["spellings"].add(r.product_spelling)
        q["branches"].add(r.branch)
        if r.raw_row_id not in q["rows"]:
            q["rows"].add(r.raw_row_id)
            if r.in_total and r.amount is not None:
                q["amount_in_totals"] += r.amount  # counted in the branch total, missing from product figures
    products = sorted(
        ({**q, "spellings": sorted(q["spellings"]), "branches": sorted(q["branches"]), "rows": len(q["rows"]),
          "amount_in_totals": str(q["amount_in_totals"])} for q in grouped.values()),
        key=lambda q: (-q["rows"], q["spelling"] or ""),
    )
    other = [{"code": o.code, "upload_id": o.upload_id, "file_name": o.file_name, "branch": o.branch,
              "rows": o.rows, "whole_file": o.whole_file, "context": o.context,
              "answerable": o.whole_file and o.code in repo.ANSWERABLE_FILE_CODES} for o in others]
    return {
        "counts": {"product_questions": len(products), "product_rows": sum(q["rows"] for q in products),
                   "other_questions": len(other)},
        "products": products,
        "other": other,
    }
