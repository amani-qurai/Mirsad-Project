"""Upload → background read → database (M-008, D-026). Synthetic files only (NN-11).

Each test uploads through the real endpoint, against a throwaway PostgreSQL database
(tests/db/conftest.py), and checks what was kept. TestClient runs background tasks before
it returns, so the file has been read by the time the request comes back.
"""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import db
from app.api.main import app
from app.config import UPLOAD_MAX_BYTES
from app.pipeline import ingest
from app.repositories import users
from app.security import hash_password
from app.repositories import uploads as repo
from tests.db.conftest import BACKEND

HEADER = "TXN_ID,TRX_DATE,ITEM_NO,ITEM_NAME,QTY,NET_AMOUNT,NOTES"
QALQILYA = "TXN,DATE,CODE,PRODUCT,QTY,AMOUNT_EXVAT,NOTE"


def csv(*rows: str, header: str = HEADER) -> bytes:
    return ("\n".join([header, *rows]) + "\n").encode()


WEEK = csv(
    "1,2026-11-14,0100,شاي أخضر,2,24.00,",
    "2,2026-11-15,0101,قهوة عربية,1,35.50,",
    "3,2026-11-16,0100,شاي أخضر,1,-12.00,",  # a refund, written negative
    "4,,0102,سكر,1,8.00,",  # no date: rejected, kept
)


# Synthetic accounts (NN-11): a password made for this run, hashed once.
PASSWORD = secrets.token_urlsafe(16)
PASSWORD_HASH = hash_password(PASSWORD)
PEOPLE = {"rania": ("resolver", "رانيا"), "suha": ("owner", "سهى")}


def signed_in_client(username: str, **options: object) -> TestClient:
    """A client signed in as one of PEOPLE, over HTTPS (the cookie is Secure)."""
    role, name = PEOPLE[username]
    with db.engine().begin() as conn:
        if users.by_username(conn, username) is None:
            users.create(conn, username=username, display_name=name, role=role, password_hash=PASSWORD_HASH)
    test_client = TestClient(app, base_url="https://testserver", **options)
    response = test_client.post("/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return test_client


@pytest.fixture
def client(database_url: str) -> Iterator[TestClient]:
    """Rania: uploads and answers (M-007)."""
    with signed_in_client("rania") as test_client:
        yield test_client


def upload(client: TestClient, name: str, data: bytes, branch: str | None = None) -> dict:
    response = client.post("/uploads", files={"file": (name, data)}, data={"branch": branch} if branch else {})
    assert response.status_code == 202, response.text
    return client.get(f"/uploads/{response.json()['id']}").json()


def query(sql: str, **params: object) -> list:
    with db.engine().connect() as conn:
        return conn.execute(text(sql), params).all()


@pytest.fixture(autouse=True)
def fresh_schema(database_url: str) -> Iterator[None]:
    """These tests commit (the job runs in its own transaction) and uploads cannot be deleted
    (NN-7), so each test runs on a freshly migrated schema, and leaves one behind for the
    tests that follow (tests/db/test_schema.py expects an empty database)."""
    _reset_schema()
    yield
    _reset_schema()


def _reset_schema() -> None:
    with db.engine().begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")


def test_the_eleven_branches_are_ready(client: TestClient) -> None:
    codes = [b["code"] for b in client.get("/branches").json()]
    assert len(codes) == 11 and "nablus" in codes and "tulkarem" in codes


def test_a_file_is_stored_read_and_traceable(client: TestClient) -> None:
    result = upload(client, "nablus-2026-11-14.csv", WEEK)
    assert result["status"] == "read" and result["branch"] == "nablus"
    assert result["rows"] == {"rows_in": 4, "rows_kept": 3, "rows_rejected": 1, "rows_held": 0, "rows_in_totals": 3}
    assert Decimal(result["total_amount"]) == Decimal("47.50")  # 24 + 35.50 − 12
    assert result["period"] == {"start": "2026-11-14", "end": "2026-11-20"}

    [(content,)] = query("SELECT content FROM uploads WHERE id = :id", id=result["id"])
    assert bytes(content) == WEEK  # the file itself, byte for byte

    # Every counted amount leads back to the line and cells it came from (F8).
    rows = query(
        """SELECT w.line, w.cells, r.amount, r.is_return, r.txn_id, p.name
           FROM row_results r JOIN raw_rows w ON w.id = r.raw_row_id
           LEFT JOIN products p ON p.id = r.product_id
           WHERE r.in_total ORDER BY w.line"""
    )
    assert [(r.line, r.amount, r.is_return, r.txn_id, r.name) for r in rows] == [
        (2, Decimal("24.00"), False, "1", "شاي أخضر"),
        (3, Decimal("35.50"), False, "2", "قهوة عربية"),
        (4, Decimal("-12.00"), True, "3", "شاي أخضر"),
    ]
    assert rows[0].cells == ["1", "2026-11-14", "0100", "شاي أخضر", "2", "24.00", None]

    # The rejected row is kept, with its reason (NN-7).
    [(line, cells, code)] = query(
        """SELECT w.line, w.cells, f.code FROM findings f JOIN raw_rows w ON w.id = f.raw_row_id
           JOIN row_results r ON r.raw_row_id = w.id
           WHERE r.severity = 'rejected' AND f.severity = 'rejected'"""
    )
    assert (line, code) == (5, "ROW_MISSING_DATE") and cells[3] == "سكر"


def test_the_catalogue_carries_to_the_next_week(client: TestClient) -> None:
    upload(client, "nablus-2026-11-14.csv", WEEK)
    products_after_first = query("SELECT count(*) FROM products")[0][0]
    second = csv("10,2026-11-21,0100,شاي أخضر,3,36.00,", "11,2026-11-21,0101,قهوه عربيه,1,35.50,")
    upload(client, "nablus-2026-11-21.csv", second)
    # The same spelling, and the same name written with ه for ة, are the same products.
    assert query("SELECT count(*) FROM products")[0][0] == products_after_first
    assert query("SELECT count(*) FROM findings WHERE code = 'PRODUCT_NEW'")[0][0] == products_after_first


def test_a_second_copy_is_kept_and_counted_once(client: TestClient) -> None:
    first = upload(client, "nablus-2026-11-14.csv", WEEK)
    copy = upload(client, "nablus-2026-11-14-FINAL.csv", WEEK)
    assert copy["status"] == "read" and copy["duplicate_of"] == first["id"]
    assert copy["rows"]["rows_in"] == 0 and copy["file_findings"][0]["code"] == "FILE_EXACT_DUPLICATE"
    assert copy["file_findings"][0]["context"] == {"file": "nablus-2026-11-14-FINAL.csv", "same_as": "nablus-2026-11-14.csv"}
    assert query("SELECT count(*) FROM uploads")[0][0] == 2  # both kept
    totals = query("SELECT sum(amount) FROM row_results WHERE in_total")[0][0]
    assert totals == Decimal("47.50")  # counted once


@pytest.mark.parametrize("read_first", ["copy", "original"])
def test_two_copies_sent_together_are_counted_once_whichever_is_read_first(client: TestClient, read_first: str) -> None:
    # Imam's review of #15: two copies arrive before either is read, and the lock lets the
    # later one in first. The lowest id is the original either way.
    with db.engine().begin() as conn:
        nablus = repo.branch_id(conn, "nablus")
        first = repo.store_upload(conn, nablus, "jenin-like-FINAL.csv", WEEK)
        second = repo.store_upload(conn, nablus, "jenin-like.csv", WEEK)
    order = [second, first] if read_first == "copy" else [first, second]
    for upload_id in order:
        assert ingest.process_upload(db.engine(), upload_id) is True

    original, copy = (client.get(f"/uploads/{i}").json() for i in (first, second))
    assert original["duplicate_of"] is None and original["rows"]["rows_in_totals"] == 3
    assert copy["duplicate_of"] == first and copy["rows"]["rows_in"] == 0
    assert copy["file_findings"][0]["code"] == "FILE_EXACT_DUPLICATE"
    assert query("SELECT sum(amount) FROM row_results WHERE in_total")[0][0] == Decimal("47.50")


def test_the_schema_refuses_two_counted_copies(client: TestClient) -> None:
    first = upload(client, "nablus-2026-11-14.csv", WEEK)
    copy = upload(client, "nablus-2026-11-14-FINAL.csv", WEEK)
    other = upload(client, "nablus-2026-11-21.csv", csv("9,2026-11-21,0100,شاي أخضر,1,12.00,"))
    for sql in (
        "UPDATE uploads SET duplicate_of_upload_id = NULL WHERE id = :copy",  # a second original
        "UPDATE uploads SET duplicate_of_upload_id = :other WHERE id = :copy",  # a copy of other bytes
    ):
        with pytest.raises(DBAPIError), db.engine().begin() as conn:
            conn.execute(text(sql), {"copy": copy["id"], "other": other["id"]})
    with pytest.raises(DBAPIError), db.engine().begin() as conn:  # the original cannot be the copy
        conn.execute(text("UPDATE uploads SET duplicate_of_upload_id = :copy WHERE id = :first"),
                     {"copy": copy["id"], "first": first["id"]})


def test_pre_vat_file_is_held_until_a_person_decides(client: TestClient) -> None:
    held = upload(client, "qalqilya-2026-11-14.csv", csv("1,2026-11-14,0023,ترمس,1,100.00,", header=QALQILYA))
    assert held["file_findings"][0]["code"] == "FILE_AMOUNTS_EX_VAT"
    assert held["rows"]["rows_held"] == 1 and held["rows"]["rows_in_totals"] == 0
    [(amount,)] = query("SELECT amount FROM row_results")
    assert amount == Decimal("100.00")  # kept as it arrived, not multiplied

    with db.engine().begin() as conn:  # the decision (its screen comes with the resolve queue)
        conn.execute(text("UPDATE branches SET vat_basis = 'excluded_add_vat', vat_rate = 0.16 WHERE code = 'qalqilya'"))
    added = upload(client, "qalqilya-2026-11-21.csv", csv("2,2026-11-21,0023,ترمس,1,100.00,", header=QALQILYA))
    assert added["file_findings"][0]["code"] == "FILE_VAT_ADDED"
    assert Decimal(added["total_amount"]) == Decimal("116.00")


def test_a_change_in_date_format_is_caught_across_uploads(client: TestClient) -> None:
    upload(client, "ramallah-2026-11-14.csv", csv("1,25/11/2026,0100,شاي أخضر,1,12.00,"))  # day/month
    second = upload(client, "ramallah-2026-11-21.csv", csv("2,11/27/2026,0100,شاي أخضر,1,12.00,"))  # month/day
    codes = [f["code"] for f in second["file_findings"]]
    assert "FILE_DATE_FORMAT_CHANGED" in codes and second["rows"]["rows_in_totals"] == 0


def test_a_file_we_cannot_read_is_still_kept(client: TestClient) -> None:
    result = upload(client, "jenin-2026-11-14.pdf", b"%PDF-1.7\n" + bytes(range(256)) * 4)  # binary, like a real PDF
    assert result["status"] == "read" and result["detected_format"] is None
    assert result["file_findings"][0]["code"] == "FILE_FORMAT_UNSUPPORTED"
    assert query("SELECT octet_length(content) FROM uploads")[0][0] > 0


@pytest.mark.parametrize(
    ("name", "branch", "status", "code"),
    [
        ("week.csv", None, 422, "UPLOAD_BRANCH_UNKNOWN"),  # the name says nothing, none chosen
        ("gaza-2026-11-14.csv", None, 422, "UPLOAD_BRANCH_UNKNOWN"),  # not one of the eleven
        ("nablus-2026-11-14.csv", "jenin", 422, "UPLOAD_BRANCH_MISMATCH"),
    ],
)
def test_the_branch_is_never_guessed(client: TestClient, name: str, branch: str | None, status: int, code: str) -> None:
    response = client.post("/uploads", files={"file": (name, WEEK)}, data={"branch": branch} if branch else {})
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert query("SELECT count(*) FROM uploads")[0][0] == 0


def test_a_chosen_branch_covers_a_file_with_any_name(client: TestClient) -> None:
    result = upload(client, "week 46 final.csv", WEEK, branch="hebron")
    assert result["branch"] == "hebron" and result["status"] == "read"


def test_too_large_is_refused_with_a_code(client: TestClient) -> None:
    response = client.post("/uploads", files={"file": ("nablus-2026-11-14.csv", b"x" * (UPLOAD_MAX_BYTES + 1))})
    assert response.status_code == 413 and response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"


def test_unknown_upload_is_a_code_not_a_sentence(client: TestClient) -> None:
    response = client.get("/uploads/999999")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "UPLOAD_NOT_FOUND", "context": {"id": 999999}}}


def test_a_failed_job_writes_nothing_and_keeps_the_file(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("simulated crash half way")

    monkeypatch.setattr(ingest.repo, "store_results", broken)
    with pytest.raises(RuntimeError):
        client.post("/uploads", files={"file": ("nablus-2026-11-14.csv", WEEK)})
    [(upload_id, status)] = query("SELECT id, status FROM uploads")
    assert status == "failed"
    assert query("SELECT count(*) FROM raw_rows")[0][0] == 0  # nothing half-written
    assert query("SELECT count(*) FROM products")[0][0] == 0

    monkeypatch.undo()  # fixed: the same file is read again, from what was kept
    assert ingest.process_upload(db.engine(), upload_id) is True
    assert client.get(f"/uploads/{upload_id}").json()["rows"]["rows_in_totals"] == 3
