"""Answering a product question, and taking an answer back (M-014, D-027).

Rania answers once: «this spelling is that product» or «it is a product we did not have».
The answer goes into the catalogue, and then **every open product question is asked again
of the catalogue** (``Catalogue.match``, the same function that asked it at upload). Rows
the answer settles get their product; the rest stay questions. Later uploads match the
spelling on their own (D-018). There is no second copy of the matching rules to drift.

Taking an answer back removes it from the catalogue and asks the catalogue again about
the rows it had settled, and about rows later uploads matched through it. They become
questions again, with a new finding; the old finding keeps the reversed answer as history.

Both hold the ingest lock: an answer and an upload never change the catalogue at once.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import Engine, text

from app.domain.arabic import normalise_for_matching
from app.domain.matching import LOST_CHARACTER, Catalogue
from app.errors import ErrorCode, MirsadError
from app.pipeline.ingest import LOCK_KEY
from app.repositories import catalogue as catalogue_repo
from app.repositories import questions as repo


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
    answer settles; the others are listed per file, to be answered with M-016."""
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
              "rows": o.rows, "whole_file": o.whole_file, "answerable": False} for o in others]
    return {
        "counts": {"product_questions": len(products), "product_rows": sum(q["rows"] for q in products),
                   "other_questions": len(other)},
        "products": products,
        "other": other,
    }
