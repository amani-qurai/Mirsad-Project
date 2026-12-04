"""What the branch figures for a date range read (M-018, D-035). SQL only; the figures and
their completeness are assembled in ``app.pipeline.aggregates``."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import Connection, Date, Numeric, and_, cast, func, or_, select

from app.config import TIME_ZONE
from app.errors import ErrorCode, Severity
from app.domain.periods import Closed, Opening
from app.models import Branch, ClosedDay, Finding, RawRow, RowResult, TradingHours, Upload
from app.repositories.uploads import current_finding, unverified_source


def branches(conn: Connection) -> list[Any]:
    return conn.execute(
        select(Branch.id, Branch.code, Branch.opened_at, Branch.closed_at).order_by(Branch.code)
    ).all()


def schedules(conn: Connection) -> dict[int, list[Opening]]:
    """Every branch's trading hours (M-030), as the domain reads them."""
    found: dict[int, list[Opening]] = {}
    h = TradingHours
    rows = conn.execute(select(h.branch_id, h.weekday, h.opens, h.closes, h.valid_from, h.valid_to)
                        .order_by(h.branch_id, h.weekday, h.id))
    for r in rows:
        found.setdefault(r.branch_id, []).append(Opening(r.weekday, r.opens, r.closes, r.valid_from, r.valid_to))
    return found


def closures(conn: Connection) -> dict[int | None, list[Closed]]:
    """Holidays and closures on record (M-032), by branch; None: every branch's."""
    c = ClosedDay
    found: dict[int | None, list[Closed]] = {}
    rows = conn.execute(select(c.branch_id, c.starts_on, c.ends_on, c.kind, c.name, c.every_year)
                        .where(c.withdrawn_at.is_(None)).order_by(c.id))
    for r in rows:
        found.setdefault(r.branch_id, []).append(Closed(r.starts_on, r.ends_on, r.kind, r.name, r.every_year))
    return found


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


# The parts of a branch figure a person can open (M-021): what is counted, and each thing
# missing from it. The same conditions add the figure up and list its lines, so the lines
# always add up to the figure.
PARTS = ("total", "outside_product", "held", "rejected")


def _part(name: str) -> Any:
    return {
        "total": RowResult.in_total,
        "outside_product": and_(RowResult.in_total, ~RowResult.in_product),
        "held": and_(RowResult.severity == Severity.HELD.value, ~RowResult.in_total),
        "rejected": RowResult.severity == Severity.REJECTED.value,
    }[name]


def _in_range(spans: Any, start: dt.date, end: dt.date) -> Any:
    """A row with a date belongs to the range by its date. A row whose date could not be
    read (an ambiguous or missing date, held or rejected) is placed by its file: it may
    belong to any day the file covers, so it is stated for every range the file touches."""
    dated = RowResult.sale_date.between(start, end)
    undated = and_(RowResult.sale_date.is_(None), spans.c.first <= end, spans.c.last >= start)
    return or_(dated, undated)


def rows(conn: Connection, start: dt.date, end: dt.date) -> list[Any]:
    """Per branch, and per verified or hand-recorded source: what is in the total, and
    what is missing from it."""
    spans = _spans()
    zero = cast(0, Numeric(14, 2))
    money = lambda condition: func.coalesce(func.sum(RowResult.amount).filter(condition), zero)  # noqa: E731
    count = lambda condition: func.count().filter(condition)  # noqa: E731
    total, outside_product, held_out, rejected = (_part(p) for p in PARTS)
    unverified = unverified_source().label("unverified")
    return conn.execute(
        select(
            RowResult.branch_id, unverified,
            count(total).label("rows"),
            money(total).label("total"),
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
        .where(_in_range(spans, start, end))
        .group_by(RowResult.branch_id, unverified)
    ).all()


def branch_id(conn: Connection, code: str) -> int | None:
    return conn.execute(select(Branch.id).where(Branch.code == code)).scalar_one_or_none()


def lines(conn: Connection, branch: int, start: dt.date, end: dt.date, part: str,
          limit: int, offset: int) -> tuple[Any, list[Any]]:
    """The lines behind one part of a branch figure, each with its file, its line number,
    the cells exactly as they arrived (NN-7), and why it is where it is. Returns how many
    there are and what they add up to, then one page of them."""
    spans = _spans()
    where = and_(RowResult.branch_id == branch, _part(part), _in_range(spans, start, end))
    summary = conn.execute(
        select(func.count().label("rows"),
               func.coalesce(func.sum(RowResult.amount), cast(0, Numeric(14, 2))).label("amount"),
               func.count().filter(RowResult.amount.is_(None)).label("rows_amount_unknown"))
        .join(Upload, Upload.id == RowResult.upload_id)
        .join(spans, spans.c.upload_id == Upload.id)
        .where(where)
    ).one()
    found = conn.execute(
        select(RowResult.raw_row_id, RowResult.upload_id, Upload.file_name, Upload.header, RawRow.line,
               RawRow.cells, RowResult.sale_date, RowResult.amount, RowResult.severity, RowResult.in_total,
               RowResult.in_product, unverified_source().label("unverified"))
        .join(Upload, Upload.id == RowResult.upload_id)
        .join(spans, spans.c.upload_id == Upload.id)
        .join(RawRow, RawRow.id == RowResult.raw_row_id)
        .where(where)
        .order_by(RowResult.sale_date.asc().nulls_last(), Upload.id, RawRow.line)
        .limit(limit).offset(offset)
    ).all()
    return summary, found


def line_findings(conn: Connection, raw_row_ids: list[int]) -> list[Any]:
    """The findings that still hold on these lines: why each is where it is."""
    if not raw_row_ids:
        return []
    return conn.execute(
        select(Finding.raw_row_id, Finding.code, Finding.severity)
        .where(Finding.raw_row_id.in_(raw_row_ids), current_finding())
        .order_by(Finding.raw_row_id, Finding.id)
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
