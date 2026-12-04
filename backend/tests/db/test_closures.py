"""A closure added weeks later redraws every comparison over its days, and taking it back
redraws them again, both on record (M-031, D-040). Synthetic files only (NN-11)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.pipeline import aggregates
from tests.db.test_aggregates import figures, of
from tests.db.test_upload import client, csv, fresh_schema, signed_in_client, upload  # noqa: F401  (fixtures)

# Jenin's pattern: two weeks of files, and in the second it was shut from Monday to
# Thursday, roads closed, no notice (CLIENT-REPLY-002). Its file has only two days of sales.
WEEK_1 = csv("1,2026-10-03,0100,شاي أخضر,10,100.00,", "2,2026-10-08,0100,شاي أخضر,10,100.00,")
WEEK_2 = csv("1,2026-10-10,0100,شاي أخضر,1,10.00,", "2,2026-10-11,0100,شاي أخضر,1,10.00,")
RANGE = {"start": "2026-10-10", "end": "2026-10-16"}
ROADS = {"branch": "jenin", "starts_on": "2026-10-12", "ends_on": "2026-10-15", "kind": "closure", "name": "إغلاق الطرق"}


@pytest.fixture(autouse=True)
def december(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(aggregates, "today", lambda: dt.date(2026, 12, 5))
    yield


def test_a_closure_added_afterwards_says_why_the_week_was_small(client: TestClient) -> None:
    upload(client, "jenin-2026-10-03.csv", WEEK_1)
    upload(client, "jenin-2026-10-10.csv", WEEK_2)
    before = of(figures(client, **RANGE), "jenin")
    assert before["change"] == {"amount": "-180.00", "rate": "-0.9000"}  # a "collapse", unexplained

    response = client.post("/closures", json=ROADS)
    assert response.status_code == 201, response.text
    after = of(figures(client, **RANGE), "jenin")
    days = after["current"]["completeness"]["days"]
    assert days["trading"] == 2 and [c["day"] for c in days["closed"]] == [
        "2026-10-12", "2026-10-13", "2026-10-14", "2026-10-15"]
    assert days["hours"] == "22"  # two days traded, not six: the figure now says so
    # The −90% is no longer unexplained: the closure sits beside it. Marking that
    # comparison as unfair, hours against hours, is M-022's.
    assert after["change"] == {"amount": "-180.00", "rate": "-0.9000"}


def test_taking_it_back_redraws_them_again_and_both_stay_on_record(client: TestClient) -> None:
    upload(client, "jenin-2026-10-10.csv", WEEK_2)
    closure = client.post("/closures", json=ROADS).json()["closure"]
    assert client.post(f"/closures/{closure}/withdraw").status_code == 200
    days = of(figures(client, **RANGE), "jenin")["current"]["completeness"]["days"]
    assert days["closed"] == [] and days["trading"] == 6
    record = client.get("/closures").json()
    mine = next(c for c in record if c["id"] == closure)
    assert mine["created_by"] == "rania" and mine["created_by_name"] == "رانيا"
    assert mine["withdrawn_by"] == "rania" and mine["withdrawn_at"] is not None
    again = client.post(f"/closures/{closure}/withdraw")
    assert again.status_code == 409 and again.json()["error"]["code"] == "CLOSURE_ALREADY_WITHDRAWN"


def test_suha_can_add_one_she_is_the_one_who_learns_of_them(database_url: str) -> None:
    with signed_in_client("suha") as suha:
        response = suha.post("/closures", json={**ROADS, "branch": None, "kind": "holiday", "name": "عيد الفطر"})
        assert response.status_code == 201
        eid = next(c for c in suha.get("/closures").json() if c["name"] == "عيد الفطر")
        assert eid["branch"] is None and eid["created_by"] == "suha"  # every branch, and on record as hers


def test_the_seeded_christmas_is_listed_with_no_one_as_its_author(client: TestClient) -> None:
    christmas = next(c for c in client.get("/closures").json() if c["branch"] == "bethlehem")
    assert christmas["every_year"] is True and christmas["created_by"] is None


def test_what_cannot_be_a_closure_is_refused(client: TestClient) -> None:
    backwards = client.post("/closures", json={**ROADS, "starts_on": "2026-10-15", "ends_on": "2026-10-12"})
    assert backwards.status_code == 400 and backwards.json()["error"]["code"] == "RANGE_INVALID"
    nowhere = client.post("/closures", json={**ROADS, "branch": "gaza"})
    assert nowhere.status_code == 404 and nowhere.json()["error"]["code"] == "BRANCH_NOT_FOUND"
    unnamed = client.post("/closures", json={**ROADS, "name": "  "})
    assert unnamed.status_code == 422 and unnamed.json()["error"]["code"] == "REQUEST_INVALID"
    yearly = client.post("/closures", json={**ROADS, "ends_on": "2027-01-02", "every_year": True})
    assert yearly.status_code == 422
    missing = client.post("/closures/999/withdraw")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "CLOSURE_NOT_FOUND"


def test_signed_out_nobody_adds_one(database_url: str) -> None:
    from app.api.main import app

    assert TestClient(app, base_url="https://testserver").post("/closures", json=ROADS).status_code == 401
