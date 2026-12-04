"""Read a stored upload and keep everything it said (M-008, D-026).

The API stores the file the moment it arrives; this job reads it afterwards. One upload is
one transaction: its raw rows, row results, findings and what the catalogue learned are
written together, or not at all. If the job breaks, the upload is marked ``failed`` and
the file stays, ready to be read again.

Uploads are read **one at a time** (a PostgreSQL advisory lock). The product catalogue is
shared across branches: two files read at once could each create the same new product.

What carries from earlier uploads, read from the database, never from memory:

- the same bytes for the same branch → ``FILE_EXACT_DUPLICATE``, kept and counted once (D-008);
- how the branch's last file wrote dates → ``FILE_DATE_FORMAT_CHANGED`` on a change (D-016);
- the product catalogue → known spellings match, pending questions stay pending (D-018);
- the branch's VAT decision → added, or held until a person decides (D-021).
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import Engine, text

from app.domain.dates import Order
from app.errors import SEVERITY, ErrorCode, Severity, worst
from app.pipeline.filenames import parse_file_name
from app.pipeline.headers import Field, map_headers
from app.pipeline.readers import read_bytes
from app.pipeline.report import Decisions, FileReport, report_file
from app.pipeline.validate import Scope, _value
from app.repositories import catalogue as catalogue_repo
from app.repositories import questions
from app.repositories import uploads as repo

log = logging.getLogger(__name__)

LOCK_KEY = 8008  # pg_advisory_xact_lock: one upload read at a time (M-008)


def process_upload(engine: Engine, upload_id: int) -> bool:
    """Read one stored upload. True if it was read now; False if it was not waiting."""
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
            claimed = repo.claim(conn, upload_id)
            if claimed is None:
                return False
            _read(conn, claimed)
            return True
    except Exception:
        # The transaction rolled back: nothing half-written. The file is still there.
        log.exception("upload %s could not be processed", upload_id)
        with engine.begin() as conn:
            repo.mark_failed(conn, upload_id)
        raise


def _read(conn: Any, upload: repo.Claimed) -> None:
    earlier = repo.earlier_copy(conn, upload.branch_id, upload.sha256, before=upload.id)
    seen = {upload.sha256: earlier[1]} if earlier else {}
    parsed = parse_file_name(upload.file_name)
    previous = repo.previous_date_order(conn, upload.branch_id, before=upload.id)
    date_orders = {upload.branch_code: Order(previous)} if previous else {}
    catalogue = catalogue_repo.load_catalogue(conn)
    decisions = Decisions(vat_added=repo.vat_decisions(conn))

    report = report_file(upload.content, upload.file_name, seen, date_orders, catalogue, decisions,
                         branch=upload.branch_code)
    period = parsed.period if parsed else (None, None)

    if report.file_code is not None:
        # Not read row by row: a copy of a file already read, or a file we cannot read.
        # Either way it is kept, with the reason (NN-7).
        repo.store_findings(conn, [_finding(upload.id, None, report.file_code, report.file_context)])
        repo.finish(
            conn, upload.id, detected_format=report.detected_format,
            duplicate_of_upload_id=earlier[0] if report.file_code is ErrorCode.FILE_EXACT_DUPLICATE and earlier else None,
            period_start=period[0], period_end=period[1],
        )
        return

    table = read_bytes(upload.content, upload.file_name)  # the cells, exactly as read
    mapping = map_headers(table)
    catalogue_repo.save_catalogue(conn, catalogue)  # new products before the rows that use them

    ids = repo.store_raw_rows(conn, upload.id, [(row.line, list(row.cells)) for row in table.rows])
    rows = {row.line: row for row in table.rows}
    results, findings = [], []
    for result in report.rows:
        raw_id = ids[result.line]
        row = rows[result.line]
        # The values exactly as validation read them, so an answer about a spelling finds
        # the rows it was asked about (M-014).
        written = {f: _value(row, mapping, f) for f in (Field.TXN_ID, Field.PRODUCT_NAME, Field.PRODUCT_CODE)}
        results.append(_result(upload, raw_id, result, report, written))
        findings += [_finding(upload.id, raw_id, f.code, f.context) for f in result.findings]
    findings += _repeated_sales(conn, upload, results)
    repo.store_results(conn, results)
    # VAT added because of a person's answer points at that answer, so taking the answer
    # back finds this file too (M-016).
    vat_answer = questions.vat_answer_in_force(conn, upload.branch_id)
    findings += [_finding(upload.id, None, f.code, f.context,
                          vat_answer if f.code is ErrorCode.FILE_VAT_ADDED else None)
                 for f in report.file_findings]
    repo.store_findings(conn, findings)

    source = table.source
    repo.finish(
        conn, upload.id, detected_format=source.detected_format, encoding=source.encoding,
        had_bom=source.had_bom, delimiter=source.delimiter, container=source.container,
        header=table.header, header_line=table.header_line, period_start=period[0], period_end=period[1],
        date_order=report.date_order.value if report.date_order else None,
    )


def _repeated_sales(conn: Any, upload: repo.Claimed, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The same sale in another file of the branch, every cell the same, with a transaction
    id: counted once (M-010, D-029). The lower upload id is the original, whichever file
    is read first (the rule D-008 follows for whole files). Kept here, with the line it
    repeats (NN-7). Returns findings for this upload's rows; a row of an earlier-read
    file that turns out to be the copy is marked at once, before this file's rows count."""
    by_raw = {r["raw_row_id"]: r for r in results}
    out: list[dict[str, Any]] = []
    for pair in repo.repeated_sales(conn, upload.branch_id, upload.id):
        mine = by_raw[pair.raw_row_id]
        if mine["txn_id"] is None or mine["severity"] == Severity.REJECTED.value:
            continue  # without an id, two identical lines may be two sales; rejected counts nowhere
        if pair.other_upload < upload.id:
            mine.update(severity=Severity.REJECTED.value, in_total=False, in_product=False, in_quantity=False)
            out.append(_finding(upload.id, pair.raw_row_id, ErrorCode.TXN_DUPLICATE_IN_BRANCH, {
                "txn_id": mine["txn_id"], "same_as_file": pair.other_file, "same_as_line": pair.other_line}))
        else:
            # The other file was read first but arrived later: its row is the copy.
            questions.add_finding(conn, pair.other_upload, pair.other_row, ErrorCode.TXN_DUPLICATE_IN_BRANCH, {
                "txn_id": pair.other_txn, "same_as_file": upload.file_name, "same_as_line": pair.line})
            repo.count_nowhere(conn, pair.other_row)
            questions.refresh_severity(conn, {pair.other_row})
    return out


def _result(upload: repo.Claimed, raw_id: int, result: Any, report: FileReport,
            written: dict[Field, str | None]) -> dict[str, Any]:
    """One row result as it stands now. A held file (VAT not decided, date format changed)
    holds every kept row: it counts in no figure until a person answers once (D-016, D-021)."""
    held_by_file = report.held_file and result.kept
    severity = worst([s for s in (result.severity, Severity.HELD if held_by_file else None) if s is not None])
    counts = not held_by_file
    return {
        "raw_row_id": raw_id, "upload_id": upload.id, "branch_id": upload.branch_id,
        "severity": severity.value if severity else None,
        "in_total": counts and Scope.TOTAL in result.scope,
        "in_product": counts and Scope.PRODUCT in result.scope,
        "in_quantity": counts and Scope.QUANTITY in result.scope,
        "sale_date": result.date, "amount": result.amount, "quantity": result.quantity,
        "is_return": result.is_return, "product_id": result.product, "txn_id": written[Field.TXN_ID],
        "product_spelling": written[Field.PRODUCT_NAME], "product_code": written[Field.PRODUCT_CODE],
    }


def _finding(upload_id: int, raw_id: int | None, code: ErrorCode, context: dict[str, Any],
             resolution_id: int | None = None) -> dict[str, Any]:
    return {"upload_id": upload_id, "raw_row_id": raw_id, "code": code.value,
            "severity": SEVERITY[code].value, "context": context, "resolution_id": resolution_id}
