"""Answers about a whole file or branch, and reading the stored file again (M-016, D-028).

A branch's VAT (D-021) and a file's changed date format (D-016), answered once through the
API, on PostgreSQL, with synthetic files (NN-11). Every answer can be taken back, and the
files it touched are held again.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import db
from tests.db.test_upload import QALQILYA, client, csv, fresh_schema, query, upload  # noqa: F401  (fixtures)


def post(client: TestClient, path: str, **body: object) -> dict:
    response = client.post(path, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def state(client: TestClient, upload_id: int) -> tuple[str, int, int, dict[str, bool]]:
    """total, rows counted, rows held, and which file findings are current."""
    u = client.get(f"/uploads/{upload_id}").json()
    current = {f["code"]: f["current"] for f in u["file_findings"]}
    return u["total_amount"], u["rows"]["rows_in_totals"], u["rows"]["rows_held"], current


@pytest.fixture
def pre_vat(client: TestClient) -> tuple[int, int]:
    first = upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    # Named after nothing: still Qalqilya's, because that is the branch it was sent for.
    second = upload(client, "week 47.csv", csv("2,2026-11-21,0100,ترمس,2,200.00,", header=QALQILYA),
                    branch="qalqilya")
    return first["id"], second["id"]


def test_vat_is_one_answer_for_the_branch(client: TestClient, pre_vat: tuple[int, int]) -> None:
    queue = client.get("/queue").json()
    assert [(o["code"], o["answerable"]) for o in queue["other"]] == [("FILE_AMOUNTS_EX_VAT", True)] * 2
    assert queue["other"][0]["context"]["suggested_rate"] == "0.16"

    result = post(client, "/queue/vat/answer", branch="qalqilya")
    assert result["uploads"] == list(pre_vat)  # both files read again
    assert state(client, pre_vat[0]) == ("116.00", 1, 0, {"FILE_AMOUNTS_EX_VAT": False, "FILE_VAT_ADDED": True})
    assert state(client, pre_vat[1])[:3] == ("232.00", 1, 0)
    assert client.get("/queue").json()["counts"]["other_questions"] == 0

    # The raw rows are what arrived; only the figure read from them changed.
    assert query("SELECT cells->>5 FROM raw_rows ORDER BY id") == [("100.00",), ("200.00",)]
    # Later files follow on their own.
    later = upload(client, "qalqilya-2026-11-28.csv", csv("3,2026-11-28,0100,ترمس,1,100.00,", header=QALQILYA))
    assert later["total_amount"] == "116.00" and later["file_findings"][0]["code"] == "FILE_VAT_ADDED"

    [record] = client.get("/resolutions").json()
    assert (record["kind"], record["branch"], record["vat_rate"], record["files_settled"]) == ("vat", "qalqilya", "0.1600", 2)


def test_taking_vat_back_holds_every_file_it_touched(client: TestClient, pre_vat: tuple[int, int]) -> None:
    resolution = post(client, "/queue/vat/answer", branch="qalqilya")["resolution"]
    later = upload(client, "qalqilya-2026-11-28.csv", csv("3,2026-11-28,0100,ترمس,1,100.00,", header=QALQILYA))

    response = client.post(f"/resolutions/{resolution}/reverse", json={})
    assert response.status_code == 200, response.text
    for upload_id in (*pre_vat, later["id"]):
        total, counted, held, current = state(client, upload_id)
        assert (total, counted, held) == ("0", 0, 1)
        assert current["FILE_AMOUNTS_EX_VAT"] is True and current["FILE_VAT_ADDED"] is False
    assert query("SELECT amount FROM row_results ORDER BY raw_row_id") == [
        (Decimal("100.00"),), (Decimal("200.00"),), (Decimal("100.00"),)]  # as they arrived
    assert query("SELECT vat_basis, vat_rate FROM branches WHERE code = 'qalqilya'") == [("excluded_held", None)]
    assert client.get("/queue").json()["counts"]["other_questions"] == 3

    # Answered again, at another rate: a new answer; the first stays on record.
    second = post(client, "/queue/vat/answer", branch="qalqilya", rate="0.17")["resolution"]
    assert state(client, later["id"])[:2] == ("117.00", 1)
    assert [r["id"] for r in client.get("/resolutions").json()] == [second, resolution]


@pytest.fixture
def changed_dates(client: TestClient) -> int:
    upload(client, "ramallah-2026-11-14.csv", csv("1,16/11/2026,0100,شاي أخضر,1,12.00,"))  # day first
    held = upload(client, "ramallah-2026-11-21.csv", csv("2,11/21/2026,0100,شاي أخضر,1,12.00,"))  # month first
    assert held["rows"]["rows_held"] == 1
    return held["id"]


def test_a_changed_date_format_is_confirmed_once(client: TestClient, changed_dates: int) -> None:
    [question] = client.get("/queue").json()["other"]
    assert question["code"] == "FILE_DATE_FORMAT_CHANGED" and question["answerable"] is True
    assert question["context"]["previous"] == "DMY" and question["context"]["current"] == "MDY"

    resolution = post(client, "/queue/date-format/answer", upload_id=changed_dates)["resolution"]
    assert state(client, changed_dates) == ("12.00", 1, 0, {"FILE_DATE_FORMAT_CHANGED": False})
    assert query("SELECT sale_date::text FROM row_results ORDER BY raw_row_id")[-1] == ("2026-11-21",)
    [record] = client.get("/resolutions").json()
    assert (record["kind"], record["upload_id"], record["date_order"]) == ("date_format", changed_dates, "MDY")
    assert record["file_name"].endswith(".csv") and record["product_name"] is None  # named, for the screen

    client.post(f"/resolutions/{resolution}/reverse", json={})
    assert state(client, changed_dates) == ("0", 0, 1, {"FILE_DATE_FORMAT_CHANGED": True})


def test_a_file_waiting_on_two_answers_counts_only_after_both(client: TestClient) -> None:
    upload(client, "qalqilya-2026-11-14.csv", csv("1,16/11/2026,0100,ترمس,1,100.00,", header=QALQILYA))
    both = upload(client, "qalqilya-2026-11-21.csv", csv("2,11/21/2026,0100,ترمس,1,100.00,", header=QALQILYA))
    post(client, "/queue/vat/answer", branch="qalqilya")
    assert state(client, both["id"])[:3] == ("0", 0, 1)  # VAT answered, dates not yet
    post(client, "/queue/date-format/answer", upload_id=both["id"])
    assert state(client, both["id"])[:3] == ("116.00", 1, 0)


@pytest.mark.parametrize(
    ("path", "body", "status", "code"),
    [
        ("/queue/vat/answer", {"branch": "nablus"}, 409, "VAT_QUESTION_NOT_OPEN"),
        ("/queue/vat/answer", {"branch": "gaza"}, 404, "BRANCH_NOT_FOUND"),
        ("/queue/vat/answer", {"branch": "qalqilya", "rate": "1.16"}, 422, "REQUEST_INVALID"),
        ("/queue/date-format/answer", {"upload_id": 999999}, 404, "UPLOAD_NOT_FOUND"),
    ],
)
def test_refused_answers_change_nothing(client: TestClient, pre_vat: tuple[int, int], path: str, body: dict,
                                        status: int, code: str) -> None:
    response = client.post(path, json=body)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert query("SELECT count(*) FROM resolutions")[0][0] == 0
    assert state(client, pre_vat[0])[:3] == ("0", 0, 1)


def test_a_file_not_waiting_on_its_dates_is_not_asked(client: TestClient, pre_vat: tuple[int, int]) -> None:
    response = client.post("/queue/date-format/answer", json={"upload_id": pre_vat[0]})
    assert response.status_code == 409
    assert response.json() == {"error": {"code": "DATE_FORMAT_QUESTION_NOT_OPEN",
                                         "context": {"file": "qalqilya-2026-11-14.csv"}}}


def test_a_file_answer_is_never_edited(client: TestClient, pre_vat: tuple[int, int]) -> None:
    resolution = post(client, "/queue/vat/answer", branch="qalqilya")["resolution"]
    for sql in (
        "UPDATE resolutions SET vat_rate = 0.2 WHERE id = :r",
        "UPDATE resolutions SET branch_id = branch_id + 1 WHERE id = :r",
        "UPDATE resolutions SET kind = 'product' WHERE id = :r",
        "DELETE FROM resolutions WHERE id = :r",
    ):
        with pytest.raises(DBAPIError), db.engine().begin() as conn:
            conn.execute(text(sql), {"r": resolution})
    with pytest.raises(DBAPIError), db.engine().begin() as conn:  # a VAT answer about a product
        conn.execute(text("INSERT INTO resolutions (kind, decided_by, branch_id, vat_rate, spelling) "
                          "VALUES ('vat', 'x', 1, 0.16, 'شاي')"))
