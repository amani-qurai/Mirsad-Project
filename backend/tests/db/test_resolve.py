"""The resolve queue (M-014, D-027): answer once, reverse, and the record of who and when.

Rania's path through the real endpoints, on PostgreSQL, with synthetic files (NN-11).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import db
from app.api.main import app
from app.pipeline import resolve
from tests.db.test_upload import QALQILYA, client, csv, fresh_schema, query, upload  # noqa: F401  (fixtures)

WEEK_1 = csv("1,2026-11-14,0100,شاي أخضر,2,24.00,", "2,2026-11-14,0200,قهوة عربية,1,35.00,")
# A new spelling arriving with a code the catalogue knows: a question, never a guess (D-018).
WEEK_2 = csv("3,2026-11-21,0100,شاي اخضر ممتاز,1,15.00,", "4,2026-11-22,0100,شاي اخضر ممتاز,2,30.00,")
WEEK_3 = csv("5,2026-11-28,0100,شاي اخضر ممتاز,1,15.00,")


def answer(client: TestClient, **body: object) -> dict:
    response = client.post("/queue/products/answer", json={"by": "rania", **body})
    assert response.status_code == 201, response.text
    return response.json()


def products_of(spelling: str) -> list[tuple]:
    return [tuple(r) for r in query(
        """SELECT r.product_id, r.in_total, r.in_product, r.in_quantity, r.severity FROM row_results r
           WHERE r.product_spelling = :s ORDER BY r.raw_row_id""", s=spelling)]


@pytest.fixture
def asked(client: TestClient) -> TestClient:
    upload(client, "nablus-2026-11-14.csv", WEEK_1)
    upload(client, "nablus-2026-11-21.csv", WEEK_2)
    return client


def test_a_question_is_named_counted_and_still_in_the_branch_total(asked: TestClient) -> None:
    queue = asked.get("/queue").json()
    assert queue["counts"] == {"product_questions": 1, "product_rows": 2, "other_questions": 0}
    [q] = queue["products"]
    assert q["code"] == "PRODUCT_MATCH_UNCONFIRMED" and q["spelling"] == "شاي اخضر ممتاز"
    assert q["rows"] == 2 and q["branches"] == ["nablus"] and q["answerable"] is True
    assert Decimal(q["amount_in_totals"]) == Decimal("45.00")  # in the branch total, not in product figures
    assert q["product_code"] == "0100"  # named back by the answer
    assert q["candidates"] == [{"product_id": 1, "name": "شاي أخضر"}]  # suggested by its code, not decided by it
    assert products_of("شاي اخضر ممتاز") == [(None, True, False, False, "held")] * 2


def test_one_answer_settles_every_row_with_that_spelling(asked: TestClient) -> None:
    result = answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)
    assert products_of("شاي اخضر ممتاز") == [(1, True, True, True, None)] * 2
    assert asked.get("/queue").json()["counts"]["product_questions"] == 0
    [record] = asked.get("/resolutions").json()
    assert record["id"] == result["resolution"] and record["decided_by"] == "rania"
    assert record["rows_settled"] == 2 and record["reversed_at"] is None and record["decided_at"]


def test_the_answer_carries_to_later_uploads(asked: TestClient) -> None:
    answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)
    week_3 = upload(asked, "nablus-2026-11-28.csv", WEEK_3)
    assert week_3["row_findings"] == []  # matched on its own: no question, no finding
    assert products_of("شاي اخضر ممتاز")[-1] == (1, True, True, True, None)


def test_reversing_asks_again_about_every_row_it_decided(asked: TestClient) -> None:
    resolution = answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)["resolution"]
    upload(asked, "nablus-2026-11-28.csv", WEEK_3)  # matched through the answer

    response = asked.post(f"/resolutions/{resolution}/reverse", json={"by": "suha"})
    assert response.status_code == 200
    # The two rows it settled, and the later row it matched: all questions again.
    assert products_of("شاي اخضر ممتاز") == [(None, True, False, False, "held")] * 3
    queue = asked.get("/queue").json()
    assert queue["counts"]["product_rows"] == 3
    [record] = asked.get("/resolutions").json()
    assert record["reversed_by"] == "suha" and record["reversed_at"]  # the answer stays on record
    # The settled findings keep their (reversed) answer; the later row got a new question.
    assert query("SELECT count(*) FROM findings WHERE resolution_id = :r", r=resolution)[0][0] == 2
    # Exactly one open question per row: reopened, not duplicated.
    open_per_row = query(
        """SELECT f.raw_row_id, count(*) FROM findings f LEFT JOIN resolutions s ON s.id = f.resolution_id
           WHERE f.code = 'PRODUCT_MATCH_UNCONFIRMED' AND (f.resolution_id IS NULL OR s.reversed_at IS NOT NULL)
           GROUP BY f.raw_row_id""")
    assert len(open_per_row) == 3 and all(n == 1 for _, n in open_per_row)

    again = asked.post(f"/resolutions/{resolution}/reverse", json={"by": "suha"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "RESOLUTION_ALREADY_REVERSED"


def test_reversed_then_answered_differently(asked: TestClient) -> None:
    first = answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)["resolution"]
    asked.post(f"/resolutions/{first}/reverse", json={"by": "rania"})
    second = answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", new_product=True)
    new_product = query("SELECT product_id, created_product FROM resolutions WHERE id = :r",
                        r=second["resolution"])[0]
    assert new_product.created_product is True and new_product.product_id == 3
    assert products_of("شاي اخضر ممتاز") == [(3, True, True, True, None)] * 2
    assert [r["id"] for r in asked.get("/resolutions").json()] == [second["resolution"], first]


def test_a_name_code_conflict_is_answered_for_that_pair(client: TestClient) -> None:
    upload(client, "jenin-2026-11-14.csv", WEEK_1)
    # A known name (product 1) with a code that belongs to product 2: shown, not resolved quietly.
    upload(client, "jenin-2026-11-21.csv", csv("9,2026-11-21,0200,شاي أخضر,1,12.00,"))
    [q] = client.get("/queue").json()["products"]
    assert q["code"] == "PRODUCT_NAME_CONFLICT" and q["product_code"] == "0200"
    answer(client, spelling="شاي أخضر", product_code="0200", product_id=1)
    assert client.get("/queue").json()["counts"]["product_questions"] == 0
    later = upload(client, "jenin-2026-11-28.csv", csv("10,2026-11-28,0200,شاي أخضر,1,12.00,"))
    assert later["row_findings"] == []  # the pair is accepted from now on


def test_a_held_file_stays_held_when_its_product_is_answered(client: TestClient) -> None:
    upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    upload(client, "qalqilya-2026-11-21.csv", csv("2,2026-11-21,0100,ترمس كبير,1,100.00,", header=QALQILYA))
    queue = client.get("/queue").json()
    assert [o["code"] for o in queue["other"]] == ["FILE_AMOUNTS_EX_VAT", "FILE_AMOUNTS_EX_VAT"]
    assert all(o["whole_file"] and o["answerable"] is True for o in queue["other"])  # M-016
    answer(client, spelling="ترمس كبير", product_code="0100", product_id=1)
    # The product is known now, but the file still waits on the VAT decision.
    assert products_of("ترمس كبير") == [(1, False, False, False, "held")]


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"spelling": "لا يوجد", "product_id": 1, "by": "rania"}, 409, "QUESTION_NOT_OPEN"),
        ({"spelling": "شاي اخضر ممتاز", "product_code": "0100", "product_id": 99, "by": "rania"}, 404, "PRODUCT_NOT_FOUND"),
        # A product_id that was not sent is never read as «a new product» (Imam's review).
        ({"spelling": "شاي اخضر ممتاز", "product_code": "0100", "by": "rania"}, 422, "REQUEST_INVALID"),
        ({"spelling": "شاي اخضر ممتاز", "product_code": "0100", "product_id": 1, "new_product": True,
          "by": "rania"}, 422, "REQUEST_INVALID"),
        # The question is named with the code its rows arrived with.
        ({"spelling": "شاي اخضر ممتاز", "product_id": 1, "by": "rania"}, 409, "QUESTION_NOT_OPEN"),
        ({"spelling": "شاي اخضر ممتاز", "product_id": 1}, 422, "REQUEST_INVALID"),
        ({"spelling": "شاي اخضر ممتاز", "product_id": 1, "by": "   "}, 422, "REQUEST_INVALID"),
    ],
)
def test_refused_answers_change_nothing(asked: TestClient, body: dict, status: int, code: str) -> None:
    response = asked.post("/queue/products/answer", json=body)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert query("SELECT count(*) FROM resolutions")[0][0] == 0
    assert products_of("شاي اخضر ممتاز") == [(None, True, False, False, "held")] * 2


def test_an_invalid_request_names_fields_not_sentences(asked: TestClient) -> None:
    response = asked.post("/queue/products/answer", json={"spelling": "شاي"})
    assert response.json() == {"error": {"code": "REQUEST_INVALID", "context": {"fields": "by"}}}


def test_an_answer_is_never_deleted_or_edited(asked: TestClient) -> None:
    resolution = answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)["resolution"]
    for sql in (
        "DELETE FROM resolutions WHERE id = :r",
        "UPDATE resolutions SET decided_by = 'someone else' WHERE id = :r",
        "UPDATE resolutions SET product_id = 2 WHERE id = :r",
    ):
        with pytest.raises(DBAPIError), db.engine().begin() as conn:
            conn.execute(text(sql), {"r": resolution})
    asked.post(f"/resolutions/{resolution}/reverse", json={"by": "rania"})
    with pytest.raises(DBAPIError), db.engine().begin() as conn:  # reversed once; never un-reversed
        conn.execute(text("UPDATE resolutions SET reversed_at = NULL, reversed_by = NULL WHERE id = :r"),
                     {"r": resolution})


def test_reversing_never_invents_a_product(asked: TestClient) -> None:
    # Imam's review of #16: a reversal crashed writing a product id the tables did not have
    # yet. A later row, written with hamza and without a code, matched through the answer;
    # reversing must ask about it again, not make it a new product.
    resolution = answer(asked, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)["resolution"]
    upload(asked, "nablus-2026-11-28.csv", csv("6,2026-11-28,,شاي أخضر ممتاز,1,15.00,"))
    products_before = query("SELECT count(*) FROM products")[0][0]

    response = asked.post(f"/resolutions/{resolution}/reverse", json={"by": "rania"})
    assert response.status_code == 200, response.text
    assert products_of("شاي أخضر ممتاز") == [(None, True, False, False, "held")]
    assert query("SELECT count(*) FROM products")[0][0] == products_before
    queue = asked.get("/queue").json()
    assert queue["counts"]["product_rows"] == 3  # the two it settled, and the later row

    # And the next file asks too, rather than quietly making a product of it.
    later = upload(asked, "nablus-2026-12-05.csv", csv("7,2026-12-05,,شاي اخضر ممتاز,1,15.00,"))
    assert [f["code"] for f in later["row_findings"]] == ["PRODUCT_MATCH_UNCONFIRMED"]


def test_the_number_beside_a_question_is_the_number_its_answer_moves(client: TestClient) -> None:
    # Imam's review of #16: one spelling, arriving with two codes, was one question of 487
    # rows whose answer moved 33. Now each code is its own question.
    upload(client, "nablus-2026-11-14.csv", WEEK_1)
    upload(client, "hebron-2026-11-21.csv", csv(
        "3,2026-11-21,0100,شاي اخضر ممتاز,1,15.00,", "4,2026-11-22,0100,شاي اخضر ممتاز,2,30.00,",
        "5,2026-11-22,0200,شاي اخضر ممتاز,1,15.00,"))
    shown = {q["product_code"]: q["rows"] for q in client.get("/queue").json()["products"]}
    assert shown == {"0100": 2, "0200": 1}

    result = answer(client, spelling="شاي اخضر ممتاز", product_code="0100", product_id=1)
    assert result["rows_settled"] == shown["0100"]
    left = client.get("/queue").json()["products"]
    assert [(q["product_code"], q["rows"]) for q in left] == [("0200", 1)]


def test_an_unexpected_failure_is_a_code_not_a_sentence(database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("simulated")

    monkeypatch.setattr(resolve, "queue", broken)
    with TestClient(app, raise_server_exceptions=False) as plain:
        response = plain.get("/queue")
    assert response.status_code == 500
    assert response.json() == {"error": {"code": "INTERNAL_ERROR", "context": {}}}
