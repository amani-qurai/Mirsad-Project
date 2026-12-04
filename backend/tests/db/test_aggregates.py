"""Branch figures for any date range, each with what it is missing (M-018, D-035).
Synthetic files only (NN-11)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import db
from app.pipeline import aggregates
from tests.db.test_upload import QALQILYA, client, csv, fresh_schema, upload  # noqa: F401  (fixtures)

WEEK = {"start": "2026-11-14", "end": "2026-11-20"}  # Saturday to Friday
BEFORE = "2026-11-07"
NABLUS = csv(
    "1,2026-11-14,0100,شاي أخضر,2,24.00,",
    "2,2026-11-15,0101,قهوة عربية,1,35.50,",
    "3,2026-11-16,0100,شاي أخضر,1,-12.00,",  # a refund
    "4,,0102,سكر,1,8.00,",  # no date: rejected, and placed by its file
    "5,2026-11-17,,,1,10.00,",  # no product: in the total, not in product figures
)


@pytest.fixture(autouse=True)
def december(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(aggregates, "today", lambda: dt.date(2026, 12, 5))
    yield


def figures(client: TestClient, **params: str) -> dict:
    response = client.get("/aggregates/branches", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def of(result: dict, branch: str) -> dict:
    return next(b for b in result["branches"] if b["branch"] == branch)


def test_a_branch_total_carries_what_it_is_missing(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    nablus = of(figures(client, **WEEK), "nablus")
    current = nablus["current"]
    assert current["total"] == "57.50" and current["rows"] == 4
    completeness = current["completeness"]
    # The client's own sentence: "includes 1 row with no product, worth ₪10".
    assert completeness["outside_product"] == {"rows": 1, "amount": "10.00"}
    assert completeness["rejected"] == {"rows": 1, "amount": "8.00", "rows_amount_unknown": 0, "rows_date_unknown": 1}
    assert completeness["held"]["rows"] == 0
    assert completeness["days"] == {"trading": 6, "without_figures": [], "not_yet": 0,
                                    "hours": "66", "standard_hours": "66", "hours_known": True,
                                    "closed": []}
    assert nablus["rank"] == 1 and nablus["not_ranked"] is None


def test_a_row_with_no_date_is_stated_only_where_its_file_reaches(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    later = of(figures(client, start="2026-11-21", end="2026-11-27"), "nablus")["current"]
    assert later["completeness"]["rejected"]["rows"] == 0 and later["total"] == "0.00"


def test_no_change_is_given_against_days_no_file_covers(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    nablus = of(figures(client, **WEEK), "nablus")
    assert nablus["change"] is None and nablus["change_withheld"] == "days_missing"
    assert nablus["previous"]["completeness"]["days"]["without_figures"] == [
        "2026-11-07", "2026-11-08", "2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12"]


def test_a_whole_comparison_gives_the_change(client: TestClient) -> None:
    upload(client, f"nablus-{BEFORE}.csv", csv("1,2026-11-07,0100,شاي أخضر,5,50.00,"))
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    nablus = of(figures(client, **WEEK), "nablus")
    assert nablus["previous"]["total"] == "50.00"
    assert nablus["change"] == {"amount": "7.50", "rate": "0.1500"} and nablus["change_withheld"] is None


def test_a_comparison_period_can_be_named(client: TestClient) -> None:
    upload(client, "nablus-2026-10-31.csv", csv("1,2026-10-31,0100,شاي أخضر,5,115.00,"))
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    result = figures(client, **WEEK, compare_start="2026-10-31", compare_end="2026-11-06")
    assert result["comparison"] == {"start": "2026-10-31", "end": "2026-11-06"}
    assert of(result, "nablus")["change"] == {"amount": "-57.50", "rate": "-0.5000"}


def test_branches_are_ranked_and_the_rest_say_why_not(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    upload(client, "jenin-2026-11-14.csv", csv("1,2026-11-14,0100,شاي أخضر,1,90.00,"))
    result = figures(client, **WEEK)
    assert [(b["branch"], b["rank"]) for b in result["branches"][:2]] == [("jenin", 1), ("nablus", 2)]
    hebron = of(result, "hebron")
    assert hebron["rank"] is None and hebron["not_ranked"] == "no_figures"
    assert len(hebron["current"]["completeness"]["days"]["without_figures"]) == 6
    assert len(result["branches"]) == 11  # every branch is listed, none inferred from a gap


def test_held_money_is_out_of_the_total_and_counted_out_loud(client: TestClient) -> None:
    upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    qalqilya = of(figures(client, **WEEK), "qalqilya")["current"]
    assert qalqilya["total"] == "0.00"
    assert qalqilya["completeness"]["held"] == {"rows": 1, "amount": "100.00", "rows_date_unknown": 0}
    assert qalqilya["completeness"]["days"]["without_figures"] == []  # the file arrived; it waits on a person


def test_a_branch_whose_money_waits_on_a_person_is_not_ranked_at_the_bottom(client: TestClient) -> None:
    # ₪0 counted and ₪100 held is not the smallest branch: it is one waiting on an answer.
    upload(client, f"qalqilya-{BEFORE}.csv", csv("1,2026-11-07,0100,ترمس,1,80.00,", header=QALQILYA))
    upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    result = figures(client, **WEEK)
    qalqilya = of(result, "qalqilya")
    assert qalqilya["rank"] is None and qalqilya["not_ranked"] == "held"
    assert qalqilya["change"] is None and qalqilya["change_withheld"] == "held"
    assert [b["branch"] for b in result["branches"][:2]] == ["nablus", "qalqilya"]  # first after the ranked


def test_a_branch_with_days_missing_is_not_ranked(client: TestClient) -> None:
    upload(client, f"nablus-{BEFORE}.csv", csv("1,2026-11-07,0100,شاي أخضر,5,50.00,"))
    nablus = of(figures(client, start=BEFORE, end="2026-11-20"), "nablus")
    assert nablus["rank"] is None and nablus["not_ranked"] == "days_missing"


def test_hand_recorded_weeks_are_shown_never_ranked_compared_or_added(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    upload(client, "tulkarem-2026-11-14.csv", csv("1,2026-11-14,0100,شاي أخضر,1,500.00,"))
    result = figures(client, **WEEK)
    tulkarem = of(result, "tulkarem")
    assert tulkarem["current"]["total"] == "500.00"  # its own figure, indicative
    assert tulkarem["current"]["unverified"] == {"rows": 1, "total": "500.00"}
    assert tulkarem["rank"] is None and tulkarem["not_ranked"] == "unverified"
    assert tulkarem["change"] is None and tulkarem["change_withheld"] == "unverified"
    everything = result["all"]["current"]
    assert everything["total"] == "57.50"  # never added to a verified figure (D-034)
    assert everything["unverified"] == {"rows": 1, "total": "500.00", "branches": ["tulkarem"]}


def test_all_branches_together_give_no_change_while_any_is_incomplete(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    everything = figures(client, **WEEK)["all"]
    assert everything["change"] is None and everything["change_withheld"] == "days_missing"
    assert "hebron" in everything["current"]["completeness"]["branches_without_figures"]


def test_a_branch_opened_inside_the_comparison_has_no_change(client: TestClient) -> None:
    with db.engine().begin() as conn:
        conn.execute(sa.text("UPDATE branches SET opened_at = DATE '2026-11-10' WHERE code = 'salfit'"))
    salfit = of(figures(client, **WEEK), "salfit")
    assert salfit["change"] is None and salfit["change_withheld"] == "not_open"
    assert salfit["previous"]["completeness"]["days"]["trading"] == 3  # 10, 11 and 12 November


def test_days_still_to_come_are_not_missing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aggregates, "today", lambda: dt.date(2026, 11, 16))
    days = of(figures(client, **WEEK), "nablus")["current"]["completeness"]["days"]
    assert days["trading"] == 3 and days["not_yet"] == 3
    assert days["without_figures"] == ["2026-11-14", "2026-11-15", "2026-11-16"]


def test_a_file_that_gave_nothing_is_counted(client: TestClient) -> None:
    upload(client, "jericho-2026-11-14.pdf", b"%PDF-1.7\n" + bytes(range(256)) * 4)
    jericho = of(figures(client, **WEEK), "jericho")["current"]["completeness"]
    assert jericho["files_unusable"] == 1 and len(jericho["days"]["without_figures"]) == 6
    assert of(figures(client, **WEEK), "jericho")["not_ranked"] == "no_figures"


def test_a_range_that_ends_before_it_starts_is_refused(client: TestClient) -> None:
    response = client.get("/aggregates/branches", params={"start": "2026-11-20", "end": "2026-11-14"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "RANGE_INVALID"
    half = client.get("/aggregates/branches", params={**WEEK, "compare_start": BEFORE})
    assert half.status_code == 422 and half.json()["error"]["code"] == "REQUEST_INVALID"


def test_signed_out_readers_get_nothing(database_url: str) -> None:
    from app.api.main import app

    response = TestClient(app, base_url="https://testserver").get("/aggregates/branches", params=WEEK)
    assert response.status_code == 401


# ── Trading hours (M-030, D-038) ─────────────────────────────────────────────────


def test_each_branch_states_the_hours_it_was_due_to_trade(client: TestClient) -> None:
    result = figures(client, **WEEK)
    hours = {b["branch"]: (b["current"]["completeness"]["days"]["hours"],
                           b["current"]["completeness"]["days"]["standard_hours"]) for b in result["branches"]}
    # CLIENT-REPLY-003: a standard week is 66 hours.
    assert hours["nablus"] == ("66", "66")
    assert hours["ramallah"] == ("63", "66")  # Sunday from noon
    assert hours["hebron"] == ("61", "66")  # Thursday to three
    assert hours["qalqilya"] == ("60", "66")  # an hour short, every day
    assert hours["jericho"] == ("66", "66")  # shifted earlier, not shorter
    assert hours["salfit"] == ("54", "66")


def test_hours_are_never_deleted_and_a_change_keeps_the_past(client: TestClient) -> None:
    with pytest.raises(sa.exc.DBAPIError, match="mirsad"):
        with db.engine().begin() as conn:
            conn.execute(sa.text("DELETE FROM trading_hours"))
    # Nablus opens an hour later from 16 November: a new row, and the old one closed.
    with db.engine().begin() as conn:
        conn.execute(sa.text(
            "UPDATE trading_hours SET valid_to = DATE '2026-11-15' "
            "WHERE branch_id = (SELECT id FROM branches WHERE code = 'nablus')"))
        conn.execute(sa.text(
            "INSERT INTO trading_hours (branch_id, weekday, opens, closes, valid_from) "
            "SELECT b.id, w, TIME '10:00', TIME '20:00', DATE '2026-11-16' FROM branches b, "
            "unnest(ARRAY[5, 6, 0, 1, 2, 3]) AS w WHERE b.code = 'nablus'"))
    days = of(figures(client, **WEEK), "nablus")["current"]["completeness"]["days"]
    assert days["hours"] == "62"  # 11 + 11 on Saturday and Sunday, then 10 a day for four
    before = of(figures(client, start="2026-11-07", end="2026-11-13"), "nablus")["current"]["completeness"]["days"]
    assert before["hours"] == "66"


# ── Holidays (M-032, D-039) ──────────────────────────────────────────────────────

CHRISTMAS_WEEK = {"start": "2026-12-19", "end": "2026-12-25"}


def test_bethlehem_is_closed_for_christmas_every_year_and_it_is_not_a_missing_day(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(aggregates, "today", lambda: dt.date(2027, 1, 5))
    result = figures(client, **CHRISTMAS_WEEK)
    bethlehem = of(result, "bethlehem")["current"]["completeness"]["days"]
    assert bethlehem["closed"] == [{"day": "2026-12-24", "kind": "holiday", "name": "عيد الميلاد"}]
    assert bethlehem["trading"] == 5 and "2026-12-24" not in bethlehem["without_figures"]
    assert bethlehem["hours"] == "55"
    nablus = of(result, "nablus")["current"]["completeness"]["days"]
    assert nablus["closed"] == [] and nablus["trading"] == 6  # no other branch closes
    # In 2027 the 24th is a Friday, closed anyway; the 25th and 26th are the holiday's.
    next_year = of(figures(client, start="2027-12-24", end="2027-12-30"), "bethlehem")
    assert [c["day"] for c in next_year["current"]["completeness"]["days"]["closed"]] == ["2027-12-25", "2027-12-26"]


def test_a_holiday_for_every_branch(client: TestClient) -> None:
    with db.engine().begin() as conn:
        conn.execute(sa.text("INSERT INTO closed_days (starts_on, ends_on, kind, name) "
                             "VALUES (DATE '2026-11-15', DATE '2026-11-16', 'holiday', 'عطلة')"))
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    for b in figures(client, **WEEK)["branches"]:
        assert [c["day"] for c in b["current"]["completeness"]["days"]["closed"]] == ["2026-11-15", "2026-11-16"]
    assert of(figures(client, **WEEK), "nablus")["current"]["completeness"]["days"]["trading"] == 4


def test_holidays_are_never_deleted() -> None:
    with pytest.raises(sa.exc.DBAPIError, match="mirsad"):
        with db.engine().begin() as conn:
            conn.execute(sa.text("DELETE FROM closed_days"))
