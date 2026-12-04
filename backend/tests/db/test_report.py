"""The data quality report for a week (M-017, D-031): which file to open first, and what is
missing from each figure. Synthetic files only (NN-11)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from tests.db.test_upload import QALQILYA, client, csv, fresh_schema, upload  # noqa: F401  (fixtures)

WEEK = "2026-11-14"
NABLUS = csv("1,2026-11-14,0100,شاي أخضر,2,24.00,", "2,2026-11-15,0200,قهوة عربية,1,35.00,")


@pytest.fixture
def week(client: TestClient) -> dict:
    upload(client, "nablus-2026-11-14.csv", NABLUS)  # new products: warnings
    upload(client, "hebron-2026-11-14.csv", NABLUS.replace(b"24.00", b"25.00"))  # known: clean
    upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    upload(client, "ramallah-2026-11-14.csv", csv("1,2026-11-14,0100,شاي أخضر,1,12.00,", "2,,0100,شاي أخضر,1,8.00,"))
    upload(client, "jenin-2026-11-14.csv", csv("1,2026-11-14,0100,شاي اخضر ممتاز,1,15.00,"))  # a question
    upload(client, "nablus-2026-11-14-FINAL.csv", NABLUS)  # a copy
    upload(client, "jericho-2026-11-14.pdf", b"%PDF-1.7\n" + bytes(range(256)) * 4)  # unreadable
    response = client.get(f"/reports/weeks/{WEEK}")
    assert response.status_code == 200, response.text
    return response.json()


def test_files_come_in_the_order_to_open_them(week: dict) -> None:
    assert [(f["attention"], f["file_name"]) for f in week["files"]] == [
        ("unusable", "jericho-2026-11-14.pdf"),
        ("held", "qalqilya-2026-11-14.csv"),
        ("rejected", "ramallah-2026-11-14.csv"),
        ("questions", "jenin-2026-11-14.csv"),
        ("warning", "nablus-2026-11-14.csv"),
        ("clean", "hebron-2026-11-14.csv"),
        ("copy", "nablus-2026-11-14-FINAL.csv"),
    ]
    assert week["week"] == {"start": WEEK, "end": "2026-11-20"}


def test_every_figure_says_what_is_missing_from_it(week: dict) -> None:
    worth = {k: Decimal(v) for k, v in week["worth"].items()}
    assert worth == {
        "in_totals": Decimal("146.00"),  # 59 + 60 + 12 + 15; the copy is counted once, in nablus
        "held_from_totals": Decimal("100.00"),  # Qalqilya, waiting on VAT
        "rejected": Decimal("8.00"),  # Ramallah's row with no date
        "outside_product_figures": Decimal("15.00"),  # Jenin's question: in the total, not by product
    }
    held = next(f for f in week["files"] if f["attention"] == "held")
    assert [x["code"] for x in held["file_findings"]] == ["FILE_AMOUNTS_EX_VAT"]
    assert week["codes"]["ROW_MISSING_DATE"] == {"severity": "rejected", "rows": 1, "files": 1, "informational": False}


def test_the_branches_that_sent_nothing_are_named(week: dict) -> None:
    assert week["branches_missing"] == ["albireh", "bethlehem", "rafidia", "salfit", "tulkarem"]


def test_an_answer_moves_a_file_down_the_list(client: TestClient, week: dict) -> None:
    assert client.post("/queue/vat/answer", json={"branch": "qalqilya"}).status_code == 201
    after = client.get(f"/reports/weeks/{WEEK}").json()
    qalqilya = next(f for f in after["files"] if f["branch"] == "qalqilya")
    # In the branch total now, with VAT added and said so. Its product (code 0100, already
    # Nablus's tea) is still a question, which no longer holds money out of the total.
    assert qalqilya["attention"] == "questions"
    assert [x["code"] for x in qalqilya["file_findings"]] == ["FILE_VAT_ADDED"]
    assert Decimal(after["worth"]["held_from_totals"]) == Decimal("0.00")


def test_how_dates_were_read_is_said_once_not_counted_as_a_warning(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", NABLUS)
    # 13/11 can only be day first; 09/11 is read the same way, from the rest of the file.
    upload(client, "salfit-2026-11-07.csv", csv("1,09/11/2026,0100,شاي أخضر,1,12.00,", "2,13/11/2026,0100,شاي أخضر,1,12.00,"))
    [salfit] = client.get("/reports/weeks/2026-11-07").json()["files"]
    assert salfit["attention"] == "clean" and salfit["dates_inferred_rows"] == 1
    assert salfit["rows"]["rows_needing_a_look"] == 0 and "DATE_FORMAT_INFERRED" not in salfit["row_codes"]
    codes = client.get("/reports/weeks/2026-11-07").json()["codes"]
    assert codes["DATE_FORMAT_INFERRED"]["informational"] is True


def test_the_weeks_and_the_files_without_one(client: TestClient, week: dict) -> None:
    upload(client, "week 47.csv", csv("9,2026-11-21,0100,شاي أخضر,1,12.00,"), branch="nablus")
    listing = client.get("/reports/weeks").json()
    assert listing["weeks"] == [{"start": WEEK, "end": "2026-11-20", "files": 7, "branches": 6}]
    assert [(u["file_name"], u["branch"]) for u in listing["undated"]] == [("week 47.csv", "nablus")]


def test_a_week_with_no_files_is_a_code(client: TestClient) -> None:
    response = client.get("/reports/weeks/2026-01-03")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "WEEK_NOT_FOUND", "context": {"week": "2026-01-03"}}}
