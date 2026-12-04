"""What the data quality report reads (M-017, D-031). SQL only; the report is assembled in
``app.pipeline.weekly``."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import Connection, Numeric, and_, cast, func, select

from app.errors import ErrorCode
from app.models import Branch, Finding, RowResult, Upload
from app.repositories.uploads import current_finding, unverified_source

# Said once per file, not counted beside warnings that need a person (D-016's revisit).
INFORMATIONAL = (ErrorCode.DATE_FORMAT_INFERRED.value,)


def weeks(conn: Connection) -> list[Any]:
    return conn.execute(
        select(Upload.period_start, Upload.period_end, func.count().label("files"),
               func.count(func.distinct(Upload.branch_id)).label("branches"))
        .where(Upload.period_start.is_not(None))
        .group_by(Upload.period_start, Upload.period_end).order_by(Upload.period_start.desc())
    ).all()


def undated(conn: Connection) -> list[Any]:
    """Uploads whose name gave no week: listed, never left out of sight."""
    return conn.execute(
        select(Upload.id, Upload.file_name, Branch.code.label("branch"), Upload.received_at,
               unverified_source().label("unverified"))
        .join(Branch, Branch.id == Upload.branch_id)
        .where(Upload.period_start.is_(None)).order_by(Upload.id)
    ).all()


def branches(conn: Connection) -> list[str]:
    return list(conn.execute(select(Branch.code).order_by(Branch.code)).scalars())


def files_of_week(conn: Connection, week_start: dt.date) -> list[Any]:
    zero = cast(0, Numeric(14, 2))
    money = lambda condition: func.coalesce(func.sum(RowResult.amount).filter(condition), zero)  # noqa: E731
    rows = (
        select(
            RowResult.upload_id,
            func.count().label("rows_in"),
            func.count().filter(RowResult.severity.is_distinct_from("rejected")).label("rows_kept"),
            func.count().filter(RowResult.severity == "rejected").label("rows_rejected"),
            func.count().filter(RowResult.severity == "held").label("rows_held"),
            func.count().filter(RowResult.severity == "held", ~RowResult.in_total).label("rows_held_from_totals"),
            func.count().filter(RowResult.in_total).label("rows_in_totals"),
            func.count().filter(RowResult.in_product).label("rows_in_product_figures"),
            money(RowResult.in_total).label("in_totals"),
            # Held and out of the branch total. A row held only for its product is in the
            # total already; its money is in outside_product_figures instead.
            money(and_(RowResult.severity == "held", ~RowResult.in_total)).label("held_from_totals"),
            money(RowResult.severity == "rejected").label("rejected"),
            money(and_(RowResult.in_total, ~RowResult.in_product)).label("outside_product_figures"),
        ).group_by(RowResult.upload_id).subquery()
    )
    return conn.execute(
        select(Upload.id, Upload.file_name, Upload.status, Upload.uploaded_by, Upload.duplicate_of_upload_id,
               Upload.detected_format, Upload.date_order, Branch.code.label("branch"),
               unverified_source().label("unverified"), *[
                   func.coalesce(c, 0).label(c.name) for c in rows.c if c.name != "upload_id"])
        .join(Branch, Branch.id == Upload.branch_id)
        .outerjoin(rows, rows.c.upload_id == Upload.id)
        .where(Upload.period_start == week_start).order_by(Branch.code, Upload.id)
    ).all()


def file_findings(conn: Connection, upload_ids: list[int]) -> list[Any]:
    """Findings about whole files that still hold."""
    return conn.execute(
        select(Finding.upload_id, Finding.code, Finding.severity, Finding.context)
        .where(Finding.upload_id.in_(upload_ids), Finding.raw_row_id.is_(None), current_finding())
        .order_by(Finding.upload_id, Finding.id)
    ).all()


def row_codes(conn: Connection, upload_ids: list[int]) -> list[Any]:
    """Per file and code: how many rows carry a finding that still holds."""
    return conn.execute(
        select(Finding.upload_id, Finding.code, Finding.severity,
               func.count(func.distinct(Finding.raw_row_id)).label("rows"))
        .where(Finding.upload_id.in_(upload_ids), Finding.raw_row_id.is_not(None), current_finding())
        .group_by(Finding.upload_id, Finding.code, Finding.severity)
        .order_by(Finding.upload_id, Finding.code)
    ).all()


def rows_needing_a_look(conn: Connection, upload_ids: list[int]) -> dict[int, int]:
    """Per file: kept rows with a current warning other than an informational one."""
    rows = conn.execute(
        select(Finding.upload_id, func.count(func.distinct(Finding.raw_row_id)))
        .join(RowResult, RowResult.raw_row_id == Finding.raw_row_id)
        .where(Finding.upload_id.in_(upload_ids), Finding.severity == "warning",
               Finding.code.not_in(INFORMATIONAL), RowResult.severity == "warning", current_finding())
        .group_by(Finding.upload_id)
    ).all()
    return dict(rows)
