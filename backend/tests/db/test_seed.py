"""Seeding a fresh database fills every screen through the real pipeline (M-024, D-043)."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app import db
from app.seed import generate
from app.seed.load import SEEDED_BY, NotEmpty, load
from tests.db.test_upload import client, fresh_schema, query  # noqa: F401  (fixtures)

LAST = dt.date(2026, 10, 31)


def test_a_seeded_database_has_something_on_every_screen(client: TestClient) -> None:
    files = generate(LAST, 6, scale=0.25)
    load(db.engine(), files)
    assert query("SELECT count(*) FROM uploads WHERE status = 'read'")[0][0] == len(files)
    assert {r[0] for r in query("SELECT DISTINCT uploaded_by FROM uploads")} == {SEEDED_BY}

    queue = client.get("/queue").json()
    codes = {q["code"] for q in queue["other"]}
    assert "FILE_AMOUNTS_EX_VAT" in codes  # Qalqilya's VAT
    assert "FILE_DATE_FORMAT_CHANGED" in codes  # Ramallah's till update
    assert queue["counts"]["product_questions"] > 0

    week = client.get("/reports/weeks/2026-10-03").json()
    attention = {f["attention"] for f in week["files"]}
    assert "copy" in attention  # Jenin's FINAL
    assert week["unverified"]["branches"] == ["tulkarem"]
    shut = client.get("/reports/weeks/2026-10-10").json()
    assert "jenin" in shut["branches_missing"]  # shut all week, sent nothing, named

    figures = client.get("/aggregates/branches", params={"start": "2026-10-24", "end": "2026-10-30"}).json()
    assert any(b["rank"] for b in figures["branches"])


def test_seeding_twice_is_refused_and_nothing_is_deleted(client: TestClient) -> None:
    files = generate(LAST, 1, scale=0.1, only=("nablus",))
    load(db.engine(), files)
    with pytest.raises(NotEmpty):
        load(db.engine(), files)
    assert query("SELECT count(*) FROM uploads")[0][0] == 1
