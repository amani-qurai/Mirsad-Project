"""Date ranges, the comparison period and the change between two figures (M-018, D-035)."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from app.config import CLOSED_WEEKDAYS
from app.domain import periods

d = dt.date


def test_the_comparison_is_the_same_number_of_days_just_before() -> None:
    assert periods.previous_period(d(2026, 11, 14), d(2026, 11, 20)) == (d(2026, 11, 7), d(2026, 11, 13))
    # A quarter, not a week: nothing here knows what a week is (ANSWERS).
    assert periods.previous_period(d(2026, 10, 1), d(2026, 12, 31)) == (d(2026, 7, 1), d(2026, 9, 30))
    assert periods.previous_period(d(2026, 11, 14), d(2026, 11, 14)) == (d(2026, 11, 13), d(2026, 11, 13))


def test_friday_is_not_a_trading_day() -> None:
    days = periods.trading_days(d(2026, 11, 14), d(2026, 11, 20), CLOSED_WEEKDAYS)
    assert days == [d(2026, 11, n) for n in range(14, 20)]  # Saturday to Thursday
    assert d(2026, 11, 20).weekday() == 4  # a Friday


def test_a_branch_trades_only_while_it_is_open() -> None:
    days = periods.trading_days(d(2026, 11, 14), d(2026, 11, 20), CLOSED_WEEKDAYS,
                                opened=d(2026, 11, 17), closed=d(2026, 11, 18))
    assert days == [d(2026, 11, 17), d(2026, 11, 18)]
    assert periods.trading_days(d(2026, 11, 14), d(2026, 11, 20), CLOSED_WEEKDAYS, opened=d(2026, 12, 1)) == []


def test_the_days_no_file_covers_are_named() -> None:
    days = periods.trading_days(d(2026, 11, 7), d(2026, 11, 20), CLOSED_WEEKDAYS)
    missing = periods.uncovered(days, [(d(2026, 11, 7), d(2026, 11, 13))])
    assert missing == [d(2026, 11, n) for n in range(14, 20)]
    assert periods.uncovered(days, [(d(2026, 11, 7), d(2026, 11, 13)), (d(2026, 11, 14), d(2026, 11, 20))]) == []


def test_a_branch_that_opened_inside_the_comparison_has_none() -> None:
    assert periods.opened_within(d(2026, 3, 10), d(2026, 1, 1))
    assert not periods.opened_within(d(2026, 3, 10), d(2026, 3, 10))
    assert not periods.opened_within(None, d(2026, 1, 1))  # open before our records


def test_the_change_and_its_rate() -> None:
    assert periods.change(Decimal("110.00"), Decimal("100.00")) == (Decimal("10.00"), Decimal("0.1000"))
    assert periods.change(Decimal("40.00"), Decimal("120.00")) == (Decimal("-80.00"), Decimal("-0.6667"))


def test_no_rate_against_nothing() -> None:
    # Against zero there is no percentage to give; the difference alone is a fact.
    assert periods.change(Decimal("50.00"), Decimal("0.00")) == (Decimal("50.00"), None)
    assert periods.change(Decimal("50.00"), Decimal("-5.00")) == (Decimal("55.00"), None)
