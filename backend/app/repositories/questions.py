"""Open questions, answers and their effect on rows (M-014, D-027).

A finding is **open** while it has no resolution, or while its resolution is reversed.
Nothing here is ever deleted: a settled finding keeps the answer that settled it, and a
reversed answer stays on record with who reversed it and when.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import Connection, and_, func, insert, or_, select, update

from app.errors import SEVERITY, ErrorCode, Severity, worst
from app.models import Branch, Finding, Resolution, RowResult, Upload

PRODUCT_CODES = (ErrorCode.PRODUCT_MATCH_UNCONFIRMED.value, ErrorCode.PRODUCT_NAME_CONFLICT.value)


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
               func.bool_or(Finding.raw_row_id.is_(None)).label("whole_file"))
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


def answer(conn: Connection, resolution_id: int) -> Any | None:
    """The answer's columns (spelling, product_code, product_id, decided_at, reversed_at …)."""
    return conn.execute(select(*Resolution.__table__.c).where(Resolution.id == resolution_id)).one_or_none()


def record_reversal(conn: Connection, resolution_id: int, by: str) -> None:
    conn.execute(update(Resolution).where(Resolution.id == resolution_id)
                 .values(reversed_by=by, reversed_at=func.now()))


def answers(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        select(*Resolution.__table__.c, func.count(Finding.id).label("rows_settled"))
        .outerjoin(Finding, Finding.resolution_id == Resolution.id)
        .group_by(Resolution.id).order_by(Resolution.id.desc())
    ).all()
    iso = lambda v: v.isoformat() if v else None  # noqa: E731
    return [
        {"id": r.id, "spelling": r.spelling, "product_code": r.product_code, "product_id": r.product_id,
         "created_product": r.created_product, "decided_by": r.decided_by, "decided_at": iso(r.decided_at),
         "reversed_by": r.reversed_by, "reversed_at": iso(r.reversed_at), "rows_settled": r.rows_settled}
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


def add_finding(conn: Connection, upload_id: int, raw_row_id: int, code: ErrorCode, context: dict[str, Any]) -> None:
    conn.execute(insert(Finding).values(upload_id=upload_id, raw_row_id=raw_row_id, code=code.value,
                                        severity=SEVERITY[code].value, context=context))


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
