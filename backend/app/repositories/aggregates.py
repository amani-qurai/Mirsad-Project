"""What the branch figures for a date range read (M-018, D-035). SQL only; the figures and
their completeness are assembled in ``app.pipeline.aggregates``."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import Connection, Date, Numeric, and_, cast, func, or_, select

from app.config import TIME_ZONE
from app.errors import ErrorCode, Severity
from app.models import Branch, Finding, RowResult, Upload
from app.repositories.uploads import current_finding, unverified_source


def branches(conn: Connection) -> list[Any]:
    return conn.execute(
        select(Branch.id, Branch.code, Branch.opened_at, Branch.closed_at).order_by(Branch.code)
    ).all()


def _spans() -> Any:
    """Each upload's first and last day: the week its name gave; without one, the days of
    its own rows; without those, the day it arrived (on Hebron's calendar, D-033)."""
    arrived = cast(func.timezone(TIME_ZONE, Upload.received_at), Date)
    return (
        select(
            Upload.id.label("upload_id"),
            func.coalesce(Upload.period_start, func.min(RowResult.sale_date), arrived).label("first"),
            func.coalesce(Upload.period_end, Upload.period_start, func.max(RowResult.sale_date), arrived).label("last"),
        )
        .outerjoin(RowResult, RowResult.upload_id == Upload.id)
        .group_by(Upload.id)
        .subquery()
    )


def rows(conn: Connection, start: dt.date, end: dt.date) -> list[Any]:
    """Per branch, and per verified or hand-recorded source: what is in the total, and
    what is missing from it.

    A row with a date belongs to the range by its date. A row whose date could not be
    read (an ambiguous or missing date, held or rejected) is placed by its file: it may
    belong to any day the file covers, so it is stated for every range the file touches.
    """
    spans = _spans()
    zero = cast(0, Numeric(14, 2))
    money = lambda condition: func.coalesce(func.sum(RowResult.amount).filter(condition), zero)  # noqa: E731
    count = lambda condition: func.count().filter(condition)  # noqa: E731
    dated = RowResult.sale_date.between(start, end)
    undated = and_(RowResult.sale_date.is_(None), spans.c.first <= end, spans.c.last >= start)
    held_out = and_(RowResult.severity == Severity.HELD.value, ~RowResult.in_total)
    rejected = RowResult.severity == Severity.REJECTED.value
    outside_product = and_(RowResult.in_total, ~RowResult.in_product)
    unverified = unverified_source().label("unverified")
    return conn.execute(
        select(
            RowResult.branch_id, unverified,
            count(RowResult.in_total).label("rows"),
            money(RowResult.in_total).label("total"),
            count(outside_product).label("outside_product_rows"),
            money(outside_product).label("outside_product"),
            count(held_out).label("held_rows"),
            money(held_out).label("held"),
            count(and_(held_out, RowResult.sale_date.is_(None))).label("held_rows_date_unknown"),
            count(rejected).label("rejected_rows"),
            money(rejected).label("rejected"),
            count(and_(rejected, RowResult.amount.is_(None))).label("rejected_rows_amount_unknown"),
            count(and_(rejected, RowResult.sale_date.is_(None))).label("rejected_rows_date_unknown"),
        )
        .join(Upload, Upload.id == RowResult.upload_id)
        .join(spans, spans.c.upload_id == Upload.id)
        .where(or_(dated, undated))
        .group_by(RowResult.branch_id, unverified)
    ).all()


def files(conn: Connection, start: dt.date, end: dt.date) -> list[Any]:
    """Every upload whose days touch the range, with what became of it: whether it was
    read, whether anything in it was usable, and whether it says the branch took no
    returns (a total that may be too high, D-020)."""
    spans = _spans()
    unusable = (
        select(Finding.id)
        .where(Finding.upload_id == Upload.id, Finding.raw_row_id.is_(None),
               Finding.severity == Severity.REJECTED.value, current_finding())
        .exists()
    )
    no_returns = (
        select(Finding.id)
        .where(Finding.upload_id == Upload.id, Finding.raw_row_id.is_(None),
               Finding.code == ErrorCode.FILE_NO_RETURNS.value, current_finding())
        .exists()
    )
    return conn.execute(
        select(
            Upload.id, Upload.branch_id, Upload.status, Upload.duplicate_of_upload_id,
            spans.c.first, spans.c.last, unusable.label("unusable"), no_returns.label("no_returns"),
            unverified_source().label("unverified"),
        )
        .join(spans, spans.c.upload_id == Upload.id)
        .where(spans.c.first <= end, spans.c.last >= start)
        .order_by(Upload.branch_id, Upload.id)
    ).all()
