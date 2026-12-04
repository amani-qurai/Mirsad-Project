"""Every figure opens to the lines it came from, and those lines add up to it (M-021,
AC-5, D-037). Synthetic files only (NN-11)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app import config
from app.pipeline import aggregates
from tests.db.test_aggregates import NABLUS, WEEK, figures, of
from tests.db.test_upload import QALQILYA, client, csv, fresh_schema, upload  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def december(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(aggregates, "today", lambda: dt.date(2026, 12, 5))
    yield


def lines(client: TestClient, branch: str, **params: str) -> dict:
    response = client.get(f"/aggregates/branches/{branch}/lines", params={**WEEK, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_each_part_of_a_figure_adds_up_to_it(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    block = of(figures(client, **WEEK), "nablus")["current"]
    c = block["completeness"]
    expected = {
        "total": (block["rows"], block["total"]),
        "outside_product": (c["outside_product"]["rows"], c["outside_product"]["amount"]),
        "held": (c["held"]["rows"], c["held"]["amount"]),
        "rejected": (c["rejected"]["rows"], c["rejected"]["amount"]),
    }
    for part, (rows, amount) in expected.items():
        opened = lines(client, "nablus", part=part)
        assert (opened["rows"], opened["amount"]) == (rows, amount), part
        assert len(opened["lines"]) == rows


def test_a_line_shows_its_file_its_line_and_the_cells_as_they_arrived(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    first = lines(client, "nablus")["lines"][0]
    assert first["file_name"] == "nablus-2026-11-14.csv"
    assert first["line"] == 2  # line 1 is the header: where a person would look in the file
    assert first["header"] == ["TXN_ID", "TRX_DATE", "ITEM_NO", "ITEM_NAME", "QTY", "NET_AMOUNT", "NOTES"]
    assert first["cells"] == ["1", "2026-11-14", "0100", "شاي أخضر", "2", "24.00", None]  # an empty cell, kept empty
    assert first["sale_date"] == "2026-11-14" and first["amount"] == "24.00"


def test_a_line_says_why_it_is_where_it_is(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    rejected = lines(client, "nablus", part="rejected")["lines"]
    assert "ROW_MISSING_DATE" in [f["code"] for f in rejected[0]["findings"]]
    assert rejected[0]["sale_date"] is None and rejected[0]["severity"] == "rejected"
    no_product = lines(client, "nablus", part="outside_product")["lines"]
    assert "ROW_MISSING_PRODUCT" in [f["code"] for f in no_product[0]["findings"]]


def test_held_money_opens_to_the_lines_waiting_on_an_answer(client: TestClient) -> None:
    upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    held = lines(client, "qalqilya", part="held")
    assert held["rows"] == 1 and held["amount"] == "100.00"
    assert held["lines"][0]["in_total"] is False
    # Held for its file: the VAT question is asked once of the file, and the line says so.
    assert held["lines"][0]["findings"][0] == {"code": "FILE_AMOUNTS_EX_VAT", "severity": "held", "whole_file": True}
    assert lines(client, "qalqilya")["rows"] == 0


def test_hand_recorded_lines_are_marked(client: TestClient) -> None:
    upload(client, "tulkarem-2026-11-14.csv", csv("1,2026-11-14,0100,شاي أخضر,1,500.00,"))
    assert lines(client, "tulkarem")["lines"][0]["unverified"] is True


def test_many_lines_come_a_page_at_a_time_and_the_sum_covers_them_all(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(aggregates, "LINES_PAGE_SIZE", 2)
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    first, second = lines(client, "nablus"), lines(client, "nablus", page="2")
    assert first["rows"] == second["rows"] == 4 and first["amount"] == "57.50"
    assert first["pages"] == 2 and len(first["lines"]) == len(second["lines"]) == 2
    assert [x["line"] for x in first["lines"] + second["lines"]] == [2, 3, 4, 6]  # by date, then file and line
    assert config.LINES_PAGE_SIZE == 100  # the setting itself is untouched


def test_an_unknown_branch_or_part_is_refused(client: TestClient) -> None:
    response = client.get("/aggregates/branches/gaza/lines", params=WEEK)
    assert response.status_code == 404 and response.json()["error"]["code"] == "BRANCH_NOT_FOUND"
    response = client.get("/aggregates/branches/nablus/lines", params={**WEEK, "part": "everything"})
    assert response.status_code == 422 and response.json()["error"]["code"] == "REQUEST_INVALID"
    response = client.get("/aggregates/branches/nablus/lines", params={"start": "2026-11-20", "end": "2026-11-14"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "RANGE_INVALID"
