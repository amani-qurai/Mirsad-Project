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


@dataclass(frozen=True)
class Closed:
    """Days a branch did not trade (M-032): a holiday or a closure, with its name. A
    yearly one repeats on the same dates every year."""

    starts_on: dt.date
    ends_on: dt.date
    kind: str
    name: str
    every_year: bool = False

    def covers(self, day: dt.date) -> bool:
        if not self.every_year:
            return self.starts_on <= day <= self.ends_on
        try:
            first, last = self.starts_on.replace(year=day.year), self.ends_on.replace(year=day.year)
        except ValueError:  # 29 February in a year without one
            return False
        return first <= day <= last


def closed_on(day: dt.date, closures: Sequence[Closed]) -> Closed | None:
    """The holiday or closure that kept the branch shut on a day, if any."""
    return next((c for c in closures if c.covers(day)), None)


SATURDAY = 5  # the trading week starts on Saturday (CLIENT-REPLY-002)


def weeks_covering(start: dt.date, end: dt.date) -> list[tuple[dt.date, dt.date]]:
    """Whole trading weeks, Saturday to Friday, from the one holding ``start`` to the one
    holding ``end``. Never a part-week: a week cut short at the edge of a range would be
    drawn as a fall it never had."""
    first = start - ((start.weekday() - SATURDAY) % 7) * DAY
    found = []
    while first <= end:
        found.append((first, first + 6 * DAY))
        first += 7 * DAY
    return found


def previous_period(start: dt.date, end: dt.date) -> tuple[dt.date, dt.date]:
    """The same number of days, ending the day before ``start``."""
    length = (end - start).days + 1
    return start - length * DAY, start - DAY


def trading_days(
    start: dt.date, end: dt.date, closed_weekdays: Iterable[int],
    opened: dt.date | None = None, closed: dt.date | None = None,
    schedule: Sequence[Opening] | None = None,
    closures: Sequence[Closed] = (),
) -> list[dt.date]:
    """The days in the range the branch was open for trade: not a weekday every branch
    closes (Friday), not before it opened, not after it closed, and, given its schedule,
    a day it has hours on (M-030). Without a schedule every other weekday counts: a branch
    whose hours are not known is never made to look as if it had nothing to trade.
    A holiday or closure on record (M-032) is not a trading day either; one not on record
    still counts, so it shows as a day with no figures rather than disappearing."""
    shut = set(closed_weekdays)
    first = max(start, opened) if opened else start
    last = min(end, closed) if closed else end
    days, day = [], first
    while day <= last:
        if (day.weekday() not in shut and (not schedule or hours_on(day, schedule) > 0)
                and closed_on(day, closures) is None):
            days.append(day)
        day += DAY
    return days


def closed_days(
    start: dt.date, end: dt.date, closed_weekdays: Iterable[int], closures: Sequence[Closed],
    schedule: Sequence[Opening] | None = None,
) -> list[tuple[dt.date, Closed]]:
    """The days in the range a branch would have traded, but a holiday or closure shut it:
    each with why, so a figure can say "three days closed for Eid" rather than nothing."""
    shut = set(closed_weekdays)
    found, day = [], start
    while day <= end:
        why = closed_on(day, closures)
        if why and day.weekday() not in shut and (not schedule or hours_on(day, schedule) > 0):
            found.append((day, why))
        day += DAY
    return found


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
