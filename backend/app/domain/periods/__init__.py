"""Date ranges: the comparison period, the days a branch traded, and the change between two
figures (M-018, D-035). Pure: values in, values out.

The client looks at any range she chooses, "a quarter, a season, since we opened the new
branch" (ANSWERS), so nothing here knows what a week is.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

DAY = dt.timedelta(days=1)
HOUR_SECONDS = Decimal(3600)


@dataclass(frozen=True)
class Opening:
    """A branch open on one weekday (Python's numbering: Monday is 0), from ``opens`` to
    ``closes``, for the days between ``valid_from`` and ``valid_to`` (None: unbounded)."""

    weekday: int
    opens: dt.time
    closes: dt.time
    valid_from: dt.date | None = None
    valid_to: dt.date | None = None

    def applies(self, day: dt.date) -> bool:
        return (day.weekday() == self.weekday
                and (self.valid_from is None or self.valid_from <= day)
                and (self.valid_to is None or day <= self.valid_to))

    @property
    def hours(self) -> Decimal:
        seconds = (dt.datetime.combine(dt.date.min, self.closes) - dt.datetime.combine(dt.date.min, self.opens)).seconds
        return Decimal(seconds) / HOUR_SECONDS


def hours_on(day: dt.date, schedule: Sequence[Opening]) -> Decimal:
    """The hours a branch is open on a day, by its schedule. Zero: closed."""
    return sum((o.hours for o in schedule if o.applies(day)), Decimal(0))


def previous_period(start: dt.date, end: dt.date) -> tuple[dt.date, dt.date]:
    """The same number of days, ending the day before ``start``."""
    length = (end - start).days + 1
    return start - length * DAY, start - DAY


def trading_days(
    start: dt.date, end: dt.date, closed_weekdays: Iterable[int],
    opened: dt.date | None = None, closed: dt.date | None = None,
    schedule: Sequence[Opening] | None = None,
) -> list[dt.date]:
    """The days in the range the branch was open for trade: not a weekday every branch
    closes (Friday), not before it opened, not after it closed, and, given its schedule,
    a day it has hours on (M-030). Without a schedule every other weekday counts: a branch
    whose hours are not known is never made to look as if it had nothing to trade.
    Holidays (M-032) and closures (M-031) are not known yet; until they are, such a day
    counts as a trading day, so a closure shows as a day with no figures rather than
    disappearing."""
    shut = set(closed_weekdays)
    first = max(start, opened) if opened else start
    last = min(end, closed) if closed else end
    days, day = [], first
    while day <= last:
        if day.weekday() not in shut and (not schedule or hours_on(day, schedule) > 0):
            days.append(day)
        day += DAY
    return days


def scheduled_hours(days: Iterable[dt.date], schedule: Sequence[Opening] | None, standard_day: Decimal) -> Decimal:
    """The hours a branch was due to trade on these days. Without a schedule, the standard
    day: an unknown is not a shortfall."""
    if not schedule:
        return standard_day * sum(1 for _ in days)
    return sum((hours_on(d, schedule) for d in days), Decimal(0))


def uncovered(days: Iterable[dt.date], spans: Iterable[tuple[dt.date, dt.date]]) -> list[dt.date]:
    """The days no span covers. A span is a file's first and last day, inclusive."""
    spans = list(spans)
    return [d for d in days if not any(first <= d <= last for first, last in spans)]


def opened_within(opened: dt.date | None, start: dt.date) -> bool:
    """Whether the branch opened after the period began: comparing with a period it was
    not open for would show a decline against days it did not exist (IMPACT §3.4)."""
    return opened is not None and opened > start


def change(current: Decimal, previous: Decimal) -> tuple[Decimal, Decimal | None]:
    """The difference, and the rate when there is something to divide by. A previous
    figure of zero or less has no meaningful rate: the difference alone is given."""
    difference = current - previous
    if previous <= 0:
        return difference, None
    return difference, (difference / previous).quantize(Decimal("0.0001"))
