"""The same sale in two files of one branch is counted once (M-010, D-029).

Within a file, D-013 already holds: identical lines are one sale, a reused id with other
content is another sale. Here, across a branch's files. Synthetic files only (NN-11).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import db
from app.pipeline import ingest
from app.repositories import uploads as repo
from tests.db.test_upload import QALQILYA, client, csv, fresh_schema, query, upload  # noqa: F401  (fixtures)

SALE_1 = "1,2026-11-14,0100,شاي أخضر,2,24.00,"
SALE_2 = "2,2026-11-15,0200,قهوة عربية,1,35.00,"
SALE_3 = "3,2026-11-16,0100,شاي أخضر,1,12.00,"
WEEK = csv(SALE_1, SALE_2)
RESENT = csv(SALE_2, SALE_3)  # the week sent again, corrected: one line repeats


def counted() -> Decimal:
    return query("SELECT coalesce(sum(amount), 0) FROM row_results WHERE in_total")[0][0]


def repeats() -> list[tuple]:
    return [tuple(r) for r in query(
        """SELECT u.file_name, w.line, f.context->>'same_as_file', (f.context->>'same_as_line')::int, r.in_total
           FROM findings f JOIN raw_rows w ON w.id = f.raw_row_id JOIN uploads u ON u.id = f.upload_id
           JOIN row_results r ON r.raw_row_id = w.id
           WHERE f.code = 'TXN_DUPLICATE_IN_BRANCH' ORDER BY u.id, w.line""")]


def test_a_sale_sent_again_is_counted_once(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", WEEK)
    resent = upload(client, "nablus-2026-11-14-v2.csv", RESENT)
    assert resent["rows"]["rows_rejected"] == 1 and resent["rows"]["rows_in_totals"] == 1
    assert repeats() == [("nablus-2026-11-14-v2.csv", 2, "nablus-2026-11-14.csv", 3, False)]
    assert counted() == Decimal("71.00")  # 24 + 35 + 12: the 35 once
    assert query("SELECT count(*) FROM raw_rows")[0][0] == 4  # nothing thrown away (NN-7)


@pytest.mark.parametrize("read_first", ["later", "earlier"])
def test_the_earlier_file_is_the_original_whichever_is_read_first(client: TestClient, read_first: str) -> None:
    with db.engine().begin() as conn:
        nablus = repo.branch_id(conn, "nablus")
        first = repo.store_upload(conn, nablus, "nablus-2026-11-14.csv", WEEK)
        second = repo.store_upload(conn, nablus, "nablus-2026-11-14-v2.csv", RESENT)
    for upload_id in ([second, first] if read_first == "later" else [first, second]):
        ingest.process_upload(db.engine(), upload_id)
    assert repeats() == [("nablus-2026-11-14-v2.csv", 2, "nablus-2026-11-14.csv", 3, False)]
    assert counted() == Decimal("71.00")
    assert client.get(f"/uploads/{second}").json()["rows"]["rows_rejected"] == 1


def test_a_reused_id_with_another_sale_is_two_sales(client: TestClient) -> None:
    # Salfit and Ramallah restart their numbering (D-013): id 1 next week is another sale.
    upload(client, "salfit-2026-11-14.csv", csv(SALE_1))
    upload(client, "salfit-2026-11-21.csv", csv("1,2026-11-21,0100,شاي أخضر,2,24.00,"))
    assert repeats() == [] and counted() == Decimal("48.00")


def test_the_same_sale_in_two_branches_is_two_sales(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", WEEK)
    upload(client, "hebron-2026-11-14.csv", WEEK)
    assert repeats() == [] and counted() == Decimal("118.00")


def test_without_an_id_two_identical_lines_may_be_two_sales(client: TestClient) -> None:
    # Two teas at the same price on the same day, from a till that writes no id: nothing in
    # the line tells them apart, so nothing is taken out (D-029).
    line = ",2026-11-14,0100,شاي أخضر,1,12.00,"
    upload(client, "nablus-2026-11-14.csv", csv(line))
    upload(client, "nablus-2026-11-14-v2.csv", csv(line, ",2026-11-15,0200,قهوة عربية,1,35.00,"))
    assert repeats() == [] and counted() == Decimal("59.00")


def test_the_schema_counts_a_sale_once(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", WEEK)
    upload(client, "nablus-2026-11-14-v2.csv", RESENT)
    copy = query("SELECT raw_row_id FROM row_results WHERE severity = 'rejected'")[0][0]
    with pytest.raises(DBAPIError), db.engine().begin() as conn:
        conn.execute(text("UPDATE row_results SET severity = NULL, in_total = true WHERE raw_row_id = :r"), {"r": copy})
    with db.engine().begin() as conn:  # the fingerprint is the database's, not anyone's to set
        conn.execute(text("UPDATE row_results SET content_hash = 'x' WHERE raw_row_id = :r"), {"r": copy})
    assert query("SELECT content_hash <> 'x' FROM row_results WHERE raw_row_id = :r", r=copy)[0][0]


def test_reading_a_file_again_keeps_a_copy_out(client: TestClient) -> None:
    upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0100,ترمس,1,100.00,", header=QALQILYA))
    upload(client, "qalqilya-2026-11-14-v2.csv",
           csv("1,2026-11-14,0100,ترمس,1,100.00,", "2,2026-11-15,0100,ترمس,1,50.00,", header=QALQILYA))
    response = client.post("/queue/vat/answer", json={"branch": "qalqilya", "by": "rania"})
    assert response.status_code == 201, response.text
    assert counted() == Decimal("174.00")  # (100 + 50) × 1.16: the repeated 100 once
