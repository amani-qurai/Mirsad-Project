"""Tulkarem's hand-recorded months: read, kept, shown, and never added to anything
(M-034, D-003, D-034). Synthetic files only (NN-11)."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app import db
from tests.db.test_upload import client, csv, fresh_schema, query, upload  # noqa: F401  (fixtures)

WEEK = "2026-11-14"
SALE = csv("1,2026-11-14,0100,شاي أخضر,2,24.00,")
HAND_TYPED = csv("1,2026-11-14,0100,شاي أخضر,1,50.00,")


def test_tulkarem_is_unverified_from_august_and_open_ended() -> None:
    assert query(
        "SELECT b.code, p.starts_on::text, p.ends_on, p.reason FROM unverified_periods p JOIN branches b ON b.id = p.branch_id"
    ) == [("tulkarem", "2026-08-01", None, "hand_recorded")]


def test_a_hand_recorded_file_is_read_and_shown_but_left_out_of_the_weeks_totals(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", SALE)
    tulkarem = upload(client, "tulkarem-2026-11-14.csv", HAND_TYPED)
    assert tulkarem["unverified"] is True and tulkarem["status"] == "read"

    week = client.get(f"/reports/weeks/{WEEK}").json()
    files = {f["branch"]: f for f in week["files"]}
    assert files["tulkarem"]["unverified"] is True and files["nablus"]["unverified"] is False
    assert files["tulkarem"]["worth"]["in_totals"] == "50.00"  # read and counted in its own figure
    assert week["worth"]["in_totals"] == "24.00"  # never added to a verified one
    assert week["rows"]["rows_in_totals"] == 1
    assert week["unverified"] == {"branches": ["tulkarem"], "rows_in_totals": 1, "in_totals": "50.00"}
    assert "tulkarem" not in week["branches_missing"]  # it did send a file


def test_a_week_before_the_period_counts_like_any_other(client: TestClient) -> None:
    upload(client, "tulkarem-2026-07-25.csv", csv("1,2026-07-25,0100,شاي أخضر,1,50.00,"))
    week = client.get("/reports/weeks/2026-07-25").json()
    assert week["files"][0]["unverified"] is False
    assert week["worth"]["in_totals"] == "50.00" and week["unverified"]["branches"] == []


def test_closing_the_period_lets_later_weeks_count(client: TestClient) -> None:
    with db.engine().begin() as conn:
        conn.execute(sa.text("UPDATE unverified_periods SET ends_on = DATE '2026-11-07'"))
    upload(client, "tulkarem-2026-11-14.csv", HAND_TYPED)
    assert client.get(f"/reports/weeks/{WEEK}").json()["worth"]["in_totals"] == "50.00"


def test_a_period_is_never_deleted() -> None:
    with pytest.raises(sa.exc.DBAPIError, match="mirsad"):
        with db.engine().begin() as conn:
            conn.execute(sa.text("DELETE FROM unverified_periods"))
