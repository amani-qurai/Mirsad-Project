"""Date ranges: the comparison period, the days a branch traded, and the change between two
figures (M-018, D-035). Pure: values in, values out.

The client looks at any range she chooses, "a quarter, a season, since we opened the new
branch" (ANSWERS), so nothing here knows what a week is.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from decimal import Decimal

DAY = dt.timedelta(days=1)


def previous_period(start: dt.date, end: dt.date) -> tuple[dt.date, dt.date]:
    """The same number of days, ending the day before ``start``."""
    length = (end - start).days + 1
    return start - length * DAY, start - DAY


def trading_days(
    start: dt.date, end: dt.date, closed_weekdays: Iterable[int],
    opened: dt.date | None = None, closed: dt.date | None = None,
) -> list[dt.date]:
    """The days in the range the branch was open for trade: not a weekday every branch
    closes (Friday), not before it opened, not after it closed. Holidays (M-032) and
    closures (M-031) are not known yet; until they are, such a day counts as a trading
    day, so a closure shows as a day with no figures rather than disappearing."""
    shut = set(closed_weekdays)
    first = max(start, opened) if opened else start
    last = min(end, closed) if closed else end
    days, day = [], first
    while day <= last:
        if day.weekday() not in shut:
            days.append(day)
        day += DAY
    return days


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
