"""What makes a comparison unfair is said with the figure (M-022, D-041): fewer hours, days
closed, hours that differ between the two periods; and every figure per trading hour
beside the total, never instead of it. Synthetic files only (NN-11)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.pipeline import aggregates
from tests.db.test_aggregates import WEEK, figures, of
from tests.db.test_closures import RANGE, ROADS, WEEK_1, WEEK_2
from tests.db.test_upload import client, csv, fresh_schema, upload  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def december(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(aggregates, "today", lambda: dt.date(2026, 12, 5))
    yield


def sale(day: str, amount: str) -> str:
    return f"1,{day},0100,شاي أخضر,1,{amount},"


def test_jenins_closed_week_says_why_and_gives_the_change_per_hour(client: TestClient) -> None:
    upload(client, "jenin-2026-10-03.csv", WEEK_1)
    upload(client, "jenin-2026-10-10.csv", WEEK_2)
    client.post("/closures", json=ROADS)
    jenin = of(figures(client, **RANGE), "jenin")
    assert {"code": "closed_days", "period": "current", "days": 4} in jenin["markers"]
    assert {"code": "hours_differ", "current": "22", "previous": "66"} in jenin["markers"]
    # −90% on the totals; per hour it traded, −70%: still a fall, but not a collapse.
    assert jenin["change"]["rate"] == "-0.9000"
    assert jenin["current"]["per_hour"] == "0.91" and jenin["previous"]["per_hour"] == "3.03"
    assert jenin["change_per_hour"] == {"amount": "-2.12", "rate": "-0.6997"}


def test_a_branch_with_fewer_hours_says_by_how_much(client: TestClient) -> None:
    upload(client, "ramallah-2026-11-14.csv", csv(sale("2026-11-14", "630.00")))
    ramallah = of(figures(client, **WEEK), "ramallah")
    assert {"code": "short_hours", "hours": "63", "standard": "66", "deficit": "0.0455"} in ramallah["markers"]
    assert ramallah["current"]["per_hour"] == "10.00"


def test_shifted_hours_are_not_short_hours(client: TestClient) -> None:
    upload(client, "jericho-2026-11-14.csv", csv(sale("2026-11-14", "66.00")))
    assert of(figures(client, **WEEK), "jericho")["markers"] == []  # 08:00–19:00 is eleven hours


def test_the_place_per_hour_is_given_beside_the_place_by_total(client: TestClient) -> None:
    # Salfit sells less, and trades 54 hours to Nablus's 66: per hour it sells more.
    upload(client, "nablus-2026-11-14.csv", csv(sale("2026-11-14", "660.00")))
    upload(client, "salfit-2026-11-14.csv", csv(sale("2026-11-14", "594.00")))
    result = figures(client, **WEEK)
    nablus, salfit = of(result, "nablus"), of(result, "salfit")
    assert (nablus["rank"], salfit["rank"]) == (1, 2)
    assert (nablus["rank_per_hour"], salfit["rank_per_hour"]) == (2, 1)
    assert (nablus["current"]["per_hour"], salfit["current"]["per_hour"]) == ("10.00", "11.00")


def test_every_branch_together_names_the_branches_with_closed_days(client: TestClient) -> None:
    upload(client, "jenin-2026-10-10.csv", WEEK_2)
    client.post("/closures", json=ROADS)
    assert figures(client, **RANGE)["all"]["markers"] == [{"code": "closed_days", "branches": ["jenin"]}]


def test_no_markers_on_a_whole_standard_week(client: TestClient) -> None:
    upload(client, "nablus-2026-11-07.csv", csv(sale("2026-11-07", "50.00")))
    upload(client, "nablus-2026-11-14.csv", csv(sale("2026-11-14", "60.00")))
    nablus = of(figures(client, **WEEK), "nablus")
    assert nablus["markers"] == [] and nablus["change"]["rate"] == "0.2000"
    assert nablus["change_per_hour"] == {"amount": "0.15", "rate": "0.1974"}  # 0.91 against 0.76


# ── A branch, week by week (M-019, D-042) ────────────────────────────────────────


def test_a_branch_week_by_week_says_what_each_week_is_missing(client: TestClient) -> None:
    upload(client, "jenin-2026-10-03.csv", WEEK_1)
    upload(client, "jenin-2026-10-10.csv", WEEK_2)
    client.post("/closures", json=ROADS)
    response = client.get("/aggregates/branches/jenin/weeks", params={"start": "2026-10-05", "end": "2026-10-20"})
    assert response.status_code == 200, response.text
    weeks = response.json()["weeks"]
    assert [w["start"] for w in weeks] == ["2026-10-03", "2026-10-10", "2026-10-17"]  # whole weeks only
    assert (weeks[0]["total"], weeks[0]["days_missing"], weeks[0]["closed_days"]) == ("200.00", 0, 0)
    assert (weeks[1]["total"], weeks[1]["closed_days"], weeks[1]["hours"]) == ("20.00", 4, "22")
    assert weeks[2]["has_figures"] is False and weeks[2]["days_missing"] == 6
    missing = client.get("/aggregates/branches/gaza/weeks", params={"start": "2026-10-05", "end": "2026-10-20"})
    assert missing.status_code == 404
