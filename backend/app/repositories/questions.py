"""Open questions, answers and their effect on rows (M-014, D-027).

A finding is **open** while it has no resolution, or while its resolution is reversed.
Nothing here is ever deleted: a settled finding keeps the answer that settled it, and a
reversed answer stays on record with who reversed it and when.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import Connection, and_, func, insert, or_, select, update
from sqlalchemy.orm import aliased

from app.errors import SEVERITY, ErrorCode, Severity, worst
from app.models import Branch, Finding, Product, RawRow, Resolution, RowResult, Upload, User

PRODUCT_CODES = (ErrorCode.PRODUCT_MATCH_UNCONFIRMED.value, ErrorCode.PRODUCT_NAME_CONFLICT.value)
# Held file questions a person can answer now (M-016, D-028). The rest wait, listed.
ANSWERABLE_FILE_CODES = (ErrorCode.FILE_AMOUNTS_EX_VAT.value, ErrorCode.FILE_DATE_FORMAT_CHANGED.value)


def _open():
    """SQL condition: a finding nobody has settled, or whose answer was reversed."""
    reversed_answer = select(Resolution.id).where(
        Resolution.id == Finding.resolution_id, Resolution.reversed_at.is_not(None)
    ).exists()
    return or_(Finding.resolution_id.is_(None), reversed_answer)


# ── Reading questions ────────────────────────────────────────────────────────────────


def open_product_rows(conn: Connection) -> list[Any]:
    """Every row with an open product question, with what it was asked about."""
    return conn.execute(
        select(Finding.id.label("finding_id"), Finding.code, Finding.context, Finding.upload_id,
               RowResult.raw_row_id, RowResult.product_spelling, RowResult.product_code,
               RowResult.amount, RowResult.in_total, Branch.code.label("branch"))
        .join(RowResult, RowResult.raw_row_id == Finding.raw_row_id)
        .join(Branch, Branch.id == RowResult.branch_id)
        .where(Finding.code.in_(PRODUCT_CODES), _open())
        .order_by(Finding.id)
    ).all()


def open_other_questions(conn: Connection) -> list[Any]:
    """Held findings that are not product questions, counted per file and code."""
    return conn.execute(
        select(Finding.code, Finding.upload_id, Upload.file_name, Branch.code.label("branch"),
               func.count().filter(Finding.raw_row_id.is_not(None)).label("rows"),
               func.bool_or(Finding.raw_row_id.is_(None)).label("whole_file"),
               func.any_value(Finding.context).label("context"))
        .join(Upload, Upload.id == Finding.upload_id).join(Branch, Branch.id == Upload.branch_id)
        .where(Finding.severity == Severity.HELD.value, Finding.code.not_in(PRODUCT_CODES), _open())
        .group_by(Finding.code, Finding.upload_id, Upload.file_name, Branch.code)
        .order_by(Branch.code, Finding.upload_id, Finding.code)
    ).all()


def rows_with_product(conn: Connection, product_id: int) -> list[Any]:
    return conn.execute(
        select(RowResult.raw_row_id, RowResult.product_spelling, RowResult.product_code, RowResult.upload_id,
               Upload.processed_at)
        .join(Upload, Upload.id == RowResult.upload_id)
        .where(RowResult.product_id == product_id)
    ).all()


def findings_settled_by(conn: Connection, resolution_id: int) -> set[int]:
    return set(conn.execute(select(Finding.raw_row_id).where(Finding.resolution_id == resolution_id)).scalars())


def asked_as_conflict(conn: Connection, resolution_id: int) -> bool:
    """Whether the question this answer settled was a name/code conflict."""
    return conn.execute(
        select(Finding.id).where(Finding.resolution_id == resolution_id,
                                 Finding.code == ErrorCode.PRODUCT_NAME_CONFLICT.value).limit(1)
    ).first() is not None


# ── Answers ──────────────────────────────────────────────────────────────────────────


def record_answer(conn: Connection, *, spelling: str, code: str | None, product_id: int,
                  created_product: bool, by: str) -> int:
    return conn.execute(
        insert(Resolution).values(spelling=spelling, product_code=code, product_id=product_id,
                                  created_product=created_product, decided_by=by)
        .returning(Resolution.id)
    ).scalar_one()


def record_file_answer(conn: Connection, kind: str, by: str, **values: Any) -> int:
    """A VAT answer (branch_id, vat_rate) or a date-format answer (upload_id, date_order)."""
    return conn.execute(
        insert(Resolution).values(kind=kind, decided_by=by, **values).returning(Resolution.id)
    ).scalar_one()


def vat_answer_in_force(conn: Connection, branch_id: int) -> int | None:
    """The branch's VAT answer that has not been taken back, if any."""
    return conn.execute(
        select(Resolution.id).where(Resolution.kind == "vat", Resolution.branch_id == branch_id,
                                    Resolution.reversed_at.is_(None))
        .order_by(Resolution.id.desc()).limit(1)
    ).scalar_one_or_none()


def set_vat(conn: Connection, branch_id: int, rate: Any | None) -> None:
    """The branch's VAT basis, as a person decided it (D-021). None: held again."""
    values = ({"vat_basis": "excluded_add_vat", "vat_rate": rate} if rate is not None
              else {"vat_basis": "excluded_held", "vat_rate": None})
    conn.execute(update(Branch).where(Branch.id == branch_id).values(**values))


def branch_by_code(conn: Connection, code: str) -> Any | None:
    return conn.execute(select(Branch.id, Branch.code).where(Branch.code == code)).one_or_none()


def open_file_findings(conn: Connection, code: ErrorCode, *, branch_id: int | None = None,
                       upload_id: int | None = None) -> list[Any]:
    """Open file-level questions with this code, for a branch or for one upload."""
    query = (select(Finding.id, Finding.upload_id).join(Upload, Upload.id == Finding.upload_id)
             .where(Finding.code == code.value, Finding.raw_row_id.is_(None), _open()))
    if branch_id is not None:
        query = query.where(Upload.branch_id == branch_id)
    if upload_id is not None:
        query = query.where(Finding.upload_id == upload_id)
    return conn.execute(query.order_by(Finding.upload_id, Finding.id)).all()


def file_finding_in_force(conn: Connection, upload_id: int, code: ErrorCode) -> bool:
    """A statement about a file (e.g. FILE_VAT_ADDED) that still holds: made by no answer,
    or by an answer not taken back."""
    in_force = or_(Finding.resolution_id.is_(None), ~_open())
    return conn.execute(
        select(Finding.id).where(Finding.upload_id == upload_id, Finding.raw_row_id.is_(None),
                                 Finding.code == code.value, in_force).limit(1)
    ).first() is not None


def uploads_decided_by(conn: Connection, resolution_id: int) -> list[int]:
    """Every upload with a finding settled, or a statement made, by this answer."""
    return list(conn.execute(
        select(Finding.upload_id).where(Finding.resolution_id == resolution_id)
        .distinct().order_by(Finding.upload_id)
    ).scalars())


def upload_for_replay(conn: Connection, upload_id: int) -> Any | None:
    return conn.execute(
        select(Upload.id, Upload.branch_id, Upload.file_name, Upload.content, Upload.status,
               Upload.date_order, Branch.code.label("branch_code"))
        .join(Branch, Branch.id == Upload.branch_id).where(Upload.id == upload_id)
    ).one_or_none()


def rows_of(conn: Connection, upload_id: int) -> dict[int, Any]:
    """line → the row's id and the product it has now."""
    rows = conn.execute(
        select(RawRow.line, RawRow.id, RowResult.product_id)
        .join(RowResult, RowResult.raw_row_id == RawRow.id).where(RawRow.upload_id == upload_id)
    ).all()
    return {r.line: r for r in rows}


def file_held(conn: Connection, upload_id: int) -> bool:
    """The file still waits on a person (an open held file-level finding)."""
    return conn.execute(
        select(Finding.id).where(Finding.upload_id == upload_id, Finding.raw_row_id.is_(None),
                                 Finding.severity == Severity.HELD.value, _open()).limit(1)
    ).first() is not None


def rejected_by_a_finding(conn: Connection, upload_id: int) -> set[int]:
    """Rows a finding stored beside the reading rejects (a sale repeated from another file,
    M-010): reading the file again does not see it, and must not count them."""
    return set(conn.execute(
        select(Finding.raw_row_id).where(Finding.upload_id == upload_id, Finding.raw_row_id.is_not(None),
                                         Finding.severity == Severity.REJECTED.value, _open())
    ).scalars())


def set_figures(conn: Connection, raw_row_id: int, **values: Any) -> None:
    conn.execute(update(RowResult).where(RowResult.raw_row_id == raw_row_id).values(**values))


def answer(conn: Connection, resolution_id: int) -> Any | None:
    """The answer's columns (spelling, product_code, product_id, decided_at, reversed_at …)."""
    return conn.execute(select(*Resolution.__table__.c).where(Resolution.id == resolution_id)).one_or_none()


def record_reversal(conn: Connection, resolution_id: int, by: str) -> None:
    conn.execute(update(Resolution).where(Resolution.id == resolution_id)
                 .values(reversed_by=by, reversed_at=func.now()))


def answers(conn: Connection) -> list[dict[str, Any]]:
    held = Finding.severity == Severity.HELD.value
    decider, reverser = aliased(User), aliased(User)
    rows = conn.execute(
        select(*Resolution.__table__.c, Branch.code.label("branch"), Product.name.label("product_name"),
               Upload.file_name.label("file_name"), decider.display_name.label("decided_by_name"),
               reverser.display_name.label("reversed_by_name"),
               func.count(Finding.id).filter(held, Finding.raw_row_id.is_not(None)).label("rows_settled"),
               func.count(Finding.id).filter(held, Finding.raw_row_id.is_(None)).label("files_settled"))
        .outerjoin(Finding, Finding.resolution_id == Resolution.id)
        .outerjoin(Branch, Branch.id == Resolution.branch_id)
        # The product and file by name, so the record reads without a second lookup (M-015).
        .outerjoin(Product, Product.id == Resolution.product_id)
        .outerjoin(Upload, Upload.id == Resolution.upload_id)
        .outerjoin(decider, decider.username == Resolution.decided_by)
        .outerjoin(reverser, reverser.username == Resolution.reversed_by)
        .group_by(Resolution.id, Branch.code, Product.name, Upload.file_name, decider.display_name,
                  reverser.display_name).order_by(Resolution.id.desc())
    ).all()
    iso = lambda v: v.isoformat() if v else None  # noqa: E731
    return [
        {"id": r.id, "kind": r.kind, "spelling": r.spelling, "product_code": r.product_code,
         "product_id": r.product_id, "product_name": r.product_name, "created_product": r.created_product,
         "branch": r.branch, "file_name": r.file_name,
         "vat_rate": str(r.vat_rate) if r.vat_rate is not None else None, "upload_id": r.upload_id,
         "date_order": r.date_order, "decided_by": r.decided_by, "decided_by_name": r.decided_by_name,
         "decided_at": iso(r.decided_at), "reversed_by": r.reversed_by, "reversed_by_name": r.reversed_by_name,
         "reversed_at": iso(r.reversed_at),
         "rows_settled": r.rows_settled, "files_settled": r.files_settled}
        for r in rows
    ]


# ── Effect on rows ───────────────────────────────────────────────────────────────────


def settle(conn: Connection, finding_ids: list[int], resolution_id: int) -> None:
    if finding_ids:
        conn.execute(update(Finding).where(Finding.id.in_(finding_ids)).values(resolution_id=resolution_id))


def set_product(conn: Connection, raw_row_id: int, product_id: int | None) -> None:
    """A row's product, and the product and quantity figures that follow from it.
    The branch total does not change: a product question never withheld it."""
    if product_id is None:
        values: dict[str, Any] = {"product_id": None, "in_product": False, "in_quantity": False}
    else:
        values = {"product_id": product_id, "in_product": RowResult.in_total,
                  "in_quantity": and_(RowResult.in_total, RowResult.quantity.is_not(None),
                                      ~_open_quantity_finding(raw_row_id))}
    conn.execute(update(RowResult).where(RowResult.raw_row_id == raw_row_id).values(**values))


def _open_quantity_finding(raw_row_id: int):
    return select(Finding.id).where(
        Finding.raw_row_id == raw_row_id, Finding.code == ErrorCode.ROW_QUANTITY_UNPARSEABLE.value, _open()
    ).exists()


def add_finding(conn: Connection, upload_id: int, raw_row_id: int | None, code: ErrorCode, context: dict[str, Any],
                resolution_id: int | None = None) -> None:
    """raw_row_id None: a finding about the whole file."""
    conn.execute(insert(Finding).values(upload_id=upload_id, raw_row_id=raw_row_id, code=code.value,
                                        severity=SEVERITY[code].value, context=context,
                                        resolution_id=resolution_id))


def refresh_severity(conn: Connection, raw_row_ids: set[int]) -> None:
    """A row's severity is the worst of its open findings, and held while its file waits
    on a person (D-016, D-021)."""
    if not raw_row_ids:
        return
    open_row = conn.execute(
        select(Finding.raw_row_id, Finding.severity).where(Finding.raw_row_id.in_(raw_row_ids), _open())
    ).all()
    by_row: dict[int, list[Severity]] = defaultdict(list)
    for raw_row_id, severity in open_row:
        by_row[raw_row_id].append(Severity(severity))
    held_files = set(conn.execute(
        select(Finding.upload_id).where(Finding.raw_row_id.is_(None), Finding.severity == Severity.HELD.value, _open())
    ).scalars())
    uploads = dict(conn.execute(
        select(RowResult.raw_row_id, RowResult.upload_id).where(RowResult.raw_row_id.in_(raw_row_ids))
    ).all())
    for raw_row_id in raw_row_ids:
        severities = by_row[raw_row_id]
        kept = Severity.REJECTED not in severities
        if uploads[raw_row_id] in held_files and kept:
            severities = [*severities, Severity.HELD]
        worst_now = worst(severities)
        conn.execute(update(RowResult).where(RowResult.raw_row_id == raw_row_id)
                     .values(severity=worst_now.value if worst_now else None))
