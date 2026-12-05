"""Signing in, and who may do what (M-007, D-030). Synthetic accounts only (NN-11)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import db
from app.api.main import app
from app.security import token_hash, verify_password, hash_password
from tests.db.test_upload import PASSWORD, WEEK, client, fresh_schema, query, signed_in_client, upload  # noqa: F401


@pytest.fixture
def anonymous(database_url: str) -> TestClient:
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client


@pytest.fixture
def suha(database_url: str) -> TestClient:
    with signed_in_client("suha") as test_client:
        yield test_client


PROTECTED = [
    ("get", "/branches"), ("get", "/reports/weeks"), ("get", "/reports/weeks/2026-11-14"), ("get", "/queue"), ("get", "/resolutions"), ("get", "/uploads/1"), ("get", "/auth/me"),
    ("post", "/uploads"), ("post", "/queue/products/answer"), ("post", "/queue/vat/answer"),
    ("post", "/queue/date-format/answer"), ("post", "/resolutions/1/reverse"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_nothing_is_open_without_signing_in(anonymous: TestClient, method: str, path: str) -> None:
    response = getattr(anonymous, method)(path)
    assert response.status_code == 401
    assert response.json() == {"error": {"code": "AUTH_REQUIRED", "context": {}}}


def test_health_stays_open(anonymous: TestClient) -> None:
    assert anonymous.get("/health").status_code == 200


def test_rania_uploads_and_her_name_is_on_the_file_and_the_answer(client: TestClient) -> None:
    assert client.get("/auth/me").json() == {"username": "rania", "display_name": "رانيا", "role": "resolver"}
    result = upload(client, "nablus-2026-11-14.csv", WEEK)
    assert result["uploaded_by"] == "rania"
    with db.engine().begin() as conn, pytest.raises(DBAPIError):  # kept with the file
        conn.execute(text("UPDATE uploads SET uploaded_by = 'suha'"))


@pytest.mark.parametrize(("method", "path"), [p for p in PROTECTED if p[0] == "post"])
def test_suha_reads_everything_and_decides_nothing(client: TestClient, suha: TestClient, method: str,
                                                   path: str) -> None:
    upload(client, "nablus-2026-11-14.csv", WEEK)
    for read in ("/branches", "/queue", "/resolutions", "/uploads/1"):
        assert suha.get(read).status_code == 200, read
    response = suha.post(path, json={})
    assert response.status_code == 403  # "Rania, and only Rania" decides (ANSWERS.md §8)
    assert response.json() == {"error": {"code": "AUTH_FORBIDDEN", "context": {"role": "owner"}}}


@pytest.mark.parametrize("username", ["rania", "nobody"])
def test_a_wrong_name_and_a_wrong_password_get_the_same_answer(client: TestClient, anonymous: TestClient,
                                                                username: str) -> None:
    response = anonymous.post("/auth/login", json={"username": username, "password": "not-the-password"})
    assert response.status_code == 401
    assert response.json() == {"error": {"code": "AUTH_INVALID", "context": {}}}
    assert "set-cookie" not in response.headers


def test_the_cookie_is_httponly_secure_and_only_its_hash_is_stored(client: TestClient, anonymous: TestClient) -> None:
    response = anonymous.post("/auth/login", json={"username": "RANIA ", "password": PASSWORD})
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie
    token = response.cookies["mirsad_session"]
    stored = [h for (h,) in query("SELECT token_hash FROM sessions")]
    assert token not in stored and token_hash(token) in stored


def test_signing_out_ends_the_session(client: TestClient) -> None:
    token = client.cookies["mirsad_session"]
    assert client.post("/auth/logout").status_code == 200
    client.cookies.set("mirsad_session", token)  # the same token, replayed
    assert client.get("/auth/me").status_code == 401


def test_an_expired_or_disabled_session_is_signed_out(client: TestClient) -> None:
    with db.engine().begin() as conn:
        conn.execute(text("UPDATE sessions SET created_at = now() - interval '15 days', "
                          "expires_at = now() - interval '1 day'"))
    assert client.get("/auth/me").status_code == 401

    fresh = signed_in_client("rania")
    with db.engine().begin() as conn:
        conn.execute(text("UPDATE users SET disabled_at = now() WHERE username = 'rania'"))
    assert fresh.get("/auth/me").status_code == 401
    again = fresh.post("/auth/login", json={"username": "rania", "password": PASSWORD})
    assert again.status_code == 401


def test_a_user_is_never_deleted_or_renamed(client: TestClient) -> None:
    for sql in ("DELETE FROM users WHERE username = 'rania'",
                "UPDATE users SET username = 'someone' WHERE username = 'rania'",
                "UPDATE users SET password_hash = 'plain-text' WHERE username = 'rania'"):
        with db.engine().begin() as conn, pytest.raises(DBAPIError):
            conn.execute(text(sql))


def test_passwords_are_hashed_with_their_parameters() -> None:
    stored = hash_password("a long synthetic password")
    assert stored.startswith("scrypt$131072$8$1$") and "a long synthetic password" not in stored
    assert verify_password("a long synthetic password", stored)
    assert not verify_password("a long synthetic passworD", stored)
    assert not verify_password("anything", "not-a-hash")


# ── Failed sign-ins (M-026) ──────────────────────────────────────────────────────


def test_five_wrong_passwords_lock_the_account_for_a_while_and_say_so(database_url: str) -> None:
    from app.api import auth
    from app.config import LOGIN_MAX_FAILURES
    from tests.db.test_upload import PASSWORD, signed_in_client

    auth.throttle._failures.clear()
    with signed_in_client("rania") as signed:  # makes the account
        signed.post("/auth/logout")
    from app.api.main import app
    from fastapi.testclient import TestClient

    browser = TestClient(app, base_url="https://testserver")
    try:
        for _ in range(LOGIN_MAX_FAILURES):
            wrong = browser.post("/auth/login", json={"username": "rania", "password": "not-it"})
            assert wrong.status_code == 401
        locked = browser.post("/auth/login", json={"username": "rania", "password": PASSWORD})
        assert locked.status_code == 429
        assert locked.json()["error"] == {"code": "AUTH_TOO_MANY_ATTEMPTS", "context": {"minutes": 15}}
        # A name with no account is refused the same way after as many guesses: the lock
        # says nothing about who has an account.
        for _ in range(LOGIN_MAX_FAILURES):
            browser.post("/auth/login", json={"username": "nobody", "password": "x"})
        assert browser.post("/auth/login", json={"username": "nobody", "password": "x"}).status_code == 429
    finally:
        auth.throttle._failures.clear()
