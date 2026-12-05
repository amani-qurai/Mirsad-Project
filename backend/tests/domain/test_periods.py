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


# ── Trading hours (M-030, D-038) ─────────────────────────────────────────────────

T = dt.time
WEEK = (5, 6, 0, 1, 2, 3)  # Saturday to Thursday
STANDARD = [periods.Opening(w, T(9), T(20)) for w in WEEK]
HEBRON = [periods.Opening(w, T(9), T(15) if w == 3 else T(20)) for w in WEEK]
SATURDAY = d(2026, 11, 14)


def test_a_day_has_the_hours_of_its_weekday() -> None:
    assert periods.hours_on(SATURDAY, STANDARD) == Decimal(11)
    assert periods.hours_on(d(2026, 11, 19), HEBRON) == Decimal(6)  # Thursday, closes at three
    assert periods.hours_on(d(2026, 11, 20), STANDARD) == 0  # Friday: no row, closed


def test_a_week_of_hours() -> None:
    days = periods.trading_days(SATURDAY, d(2026, 11, 20), CLOSED_WEEKDAYS, schedule=HEBRON)
    assert periods.scheduled_hours(days, STANDARD, Decimal(11)) == Decimal(66)
    assert periods.scheduled_hours(days, HEBRON, Decimal(11)) == Decimal(61)  # CLIENT-REPLY-003


def test_half_hours_count() -> None:
    assert periods.Opening(0, T(9, 30), T(20)).hours == Decimal("10.5")


def test_a_change_of_hours_starts_on_its_day_and_the_past_keeps_the_old() -> None:
    schedule = [periods.Opening(5, T(9), T(20), valid_to=d(2026, 11, 13)),
                periods.Opening(5, T(10), T(19), valid_from=d(2026, 11, 14))]
    assert periods.hours_on(d(2026, 11, 7), schedule) == Decimal(11)
    assert periods.hours_on(SATURDAY, schedule) == Decimal(9)


def test_a_weekday_a_branch_does_not_open_is_not_a_trading_day() -> None:
    no_sundays = [o for o in STANDARD if o.weekday != 6]
    days = periods.trading_days(SATURDAY, d(2026, 11, 20), CLOSED_WEEKDAYS, schedule=no_sundays)
    assert d(2026, 11, 15) not in days and len(days) == 5


def test_unknown_hours_are_never_a_shortfall() -> None:
    days = periods.trading_days(SATURDAY, d(2026, 11, 20), CLOSED_WEEKDAYS)
    assert len(days) == 6 and periods.scheduled_hours(days, None, Decimal(11)) == Decimal(66)


# ── Holidays and closures (M-032, D-039) ─────────────────────────────────────────

CHRISTMAS = periods.Closed(d(2026, 12, 24), d(2026, 12, 26), "holiday", "عيد الميلاد", every_year=True)


def test_a_holiday_is_not_a_trading_day() -> None:
    days = periods.trading_days(d(2026, 12, 19), d(2026, 12, 31), CLOSED_WEEKDAYS, closures=[CHRISTMAS])
    assert d(2026, 12, 24) not in days and d(2026, 12, 26) not in days
    assert d(2026, 12, 23) in days and d(2026, 12, 27) in days


def test_a_yearly_holiday_comes_back_every_year() -> None:
    assert CHRISTMAS.covers(d(2027, 12, 25)) and CHRISTMAS.covers(d(2025, 12, 24))
    assert not CHRISTMAS.covers(d(2027, 12, 27))
    once = periods.Closed(d(2026, 10, 5), d(2026, 10, 15), "closure", "إغلاق الطرق")
    assert once.covers(d(2026, 10, 9)) and not once.covers(d(2027, 10, 9))


def test_the_closed_days_are_named_with_why() -> None:
    shut = periods.closed_days(d(2026, 12, 19), d(2026, 12, 31), CLOSED_WEEKDAYS, [CHRISTMAS])
    # 24 and 26 December 2026 are Thursday and Saturday; the 25th is a Friday, closed anyway.
    assert [day for day, _ in shut] == [d(2026, 12, 24), d(2026, 12, 26)]
    assert shut[0][1].name == "عيد الميلاد"


def test_a_range_is_drawn_in_whole_trading_weeks() -> None:
    # Wednesday 18 November to Monday 30 November: three weeks, each Saturday to Friday.
    assert periods.weeks_covering(d(2026, 11, 18), d(2026, 11, 30)) == [
        (d(2026, 11, 14), d(2026, 11, 20)), (d(2026, 11, 21), d(2026, 11, 27)), (d(2026, 11, 28), d(2026, 12, 4))]
    assert periods.weeks_covering(d(2026, 11, 14), d(2026, 11, 14)) == [(d(2026, 11, 14), d(2026, 11, 20))]
