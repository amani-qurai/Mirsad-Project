"""A throwaway database per test session, migrated with Alembic, dropped at the end.

Each test runs inside a transaction that is rolled back, so tests never see each
other's rows (and the no-delete triggers never get in the way of cleaning up).

Needs a PostgreSQL server: ``DATABASE_URL`` points at it (Docker Compose's ``db``
locally, a service container in CI). Without it these tests are skipped, unless
``MIRSAD_REQUIRE_DB=1``, which CI sets so that a missing database fails the build
instead of passing it quietly.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import make_url

from app import db

BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    base = os.environ.get("DATABASE_URL")
    if not base:
        if os.environ.get("MIRSAD_REQUIRE_DB") == "1":
            pytest.fail("MIRSAD_REQUIRE_DB=1 but DATABASE_URL is not set")
        pytest.skip("DATABASE_URL is not set: database tests need PostgreSQL")
    admin_url = make_url(db.database_url())
    name = f"mirsad_test_{uuid.uuid4().hex[:8]}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    test_url = admin_url.set(database=name).render_as_string(hide_password=False)
    previous = os.environ["DATABASE_URL"]
    os.environ["DATABASE_URL"] = test_url
    db.engine.cache_clear()
    try:
        command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
        yield test_url
    finally:
        db.engine().dispose()
        db.engine.cache_clear()
        os.environ["DATABASE_URL"] = previous
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def conn(database_url: str) -> Iterator[Connection]:
    with db.engine().connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()
