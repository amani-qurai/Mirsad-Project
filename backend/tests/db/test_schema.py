"""Migration 1 (M-003): the database itself keeps lineage, scope and NN-7.

These tests do not trust the application to behave: each one tries what a bug, a
hurried script or a future feature might do, and expects the database to refuse.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.models import Base

BACKEND = Path(__file__).resolve().parents[2]
FILE = "التاريخ,المنتج,المبلغ\n2026-11-14,شاي,12.50\n".encode()


def _insert(conn: Connection, table: str, **values: object) -> int:
    columns = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    returning = "raw_row_id" if table == "row_results" else "id"
    return conn.execute(
        text(f"INSERT INTO {table} ({columns}) VALUES ({params}) RETURNING {returning}"), values
    ).scalar_one()


def _branch(conn: Connection, code: str = "test-a", **extra: object) -> int:
    # Test-only codes: migration 3 already holds the eleven real ones.
    return _insert(conn, "branches", code=code, name="فرع تجريبي", **extra)


def _upload(conn: Connection, branch_id: int, content: bytes = FILE) -> int:
    return _insert(
        conn, "uploads", branch_id=branch_id, file_name="nablus-week-46.csv", size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(), content=content, declared_extension="csv",
        detected_format="csv", header=json.dumps(["التاريخ", "المنتج", "المبلغ"]), header_line=1,
    )


def _raw_row(conn: Connection, upload_id: int, line: int = 2) -> int:
    return _insert(conn, "raw_rows", upload_id=upload_id, line=line, cells=json.dumps(["2026-11-14", "شاي", "12.50"]))


@pytest.fixture
def chain(conn: Connection) -> dict[str, int]:
    """A branch, a file, one raw row and its result, a product, and two findings."""
    branch = _branch(conn)
    upload = _upload(conn, branch)
    raw = _raw_row(conn, upload)
    product = _insert(conn, "products", name="شاي")
    _insert(
        conn, "row_results", raw_row_id=raw, upload_id=upload, branch_id=branch, in_total=True, in_product=True,
        sale_date="2026-11-14", amount=Decimal("12.50"), product_id=product,
    )
    row_finding = _insert(
        conn, "findings", upload_id=upload, raw_row_id=raw, code="ROW_MISSING_QUANTITY", severity="warning",
        context=json.dumps({"line": 2}),
    )
    file_finding = _insert(
        conn, "findings", upload_id=upload, code="FILE_NO_RETURNS", severity="warning",
        context=json.dumps({"file": "nablus-week-46.csv", "rows": 1}),
    )
    return {"branch": branch, "upload": upload, "raw": raw, "product": product,
            "row_finding": row_finding, "file_finding": file_finding}


def _refused(conn: Connection, sql: str, **params: object) -> str:
    """Run `sql` and expect the database to refuse it; return the error text."""
    savepoint = conn.begin_nested()
    with pytest.raises((IntegrityError, DBAPIError)) as error:
        conn.execute(text(sql), params)
    savepoint.rollback()
    return str(error.value.orig)


# ── The migration and the models describe the same database ─────────────────────────


def test_models_match_the_migration(conn: Connection) -> None:
    context = MigrationContext.configure(conn, opts={"compare_type": True})
    assert compare_metadata(context, Base.metadata) == []


def test_no_migration_can_be_undone(database_url: str) -> None:
    # Each one would drop data a person relies on: uploads and raw rows (NN-7), the
    # catalogue's answers (AC-4), the branches uploads are stored under.
    config = Config(str(BACKEND / "alembic.ini"))
    script = ScriptDirectory.from_config(config)
    revisions = list(script.walk_revisions())
    assert len(revisions) >= 3
    for revision in revisions:
        with pytest.raises(NotImplementedError, match="has no downgrade"):
            revision.module.downgrade()


# ── Lineage (F8, AC-5) ────────────────────────────────────────────────────────────


def test_a_figure_traces_back_to_its_raw_row_and_file(conn: Connection, chain: dict[str, int]) -> None:
    row = conn.execute(
        text(
            """
            SELECT r.amount, w.line, w.cells, u.file_name, b.name, f.code
            FROM row_results r
            JOIN raw_rows w ON (w.id, w.upload_id) = (r.raw_row_id, r.upload_id)
            JOIN uploads u ON (u.id, u.branch_id) = (r.upload_id, r.branch_id)
            JOIN branches b ON b.id = r.branch_id
            JOIN findings f ON f.raw_row_id = w.id
            WHERE r.in_total
            """
        )
    ).one()
    assert row.amount == Decimal("12.50")
    assert (row.line, row.cells) == (2, ["2026-11-14", "شاي", "12.50"])
    assert (row.file_name, row.name, row.code) == ("nablus-week-46.csv", "فرع تجريبي", "ROW_MISSING_QUANTITY")


def test_the_original_file_is_kept_byte_for_byte(conn: Connection, chain: dict[str, int]) -> None:
    content = conn.execute(text("SELECT content FROM uploads WHERE id = :id"), {"id": chain["upload"]}).scalar_one()
    assert bytes(content) == FILE


def test_a_row_cannot_be_attributed_to_another_branch(conn: Connection, chain: dict[str, int]) -> None:
    other = _branch(conn, code="test-b")
    raw = _raw_row(conn, chain["upload"], line=3)
    error = _refused(
        conn, "INSERT INTO row_results (raw_row_id, upload_id, branch_id) VALUES (:raw, :upload, :branch)",
        raw=raw, upload=chain["upload"], branch=other,
    )
    assert "fk_row_results_upload_branch" in error


def test_a_result_cannot_point_at_a_row_of_another_file(conn: Connection, chain: dict[str, int]) -> None:
    raw = _raw_row(conn, chain["upload"], line=4)  # belongs to the first file, has no result yet
    second = _upload(conn, chain["branch"], content=FILE + b"\n")
    error = _refused(
        conn, "INSERT INTO row_results (raw_row_id, upload_id, branch_id) VALUES (:raw, :upload, :branch)",
        raw=raw, upload=second, branch=chain["branch"],
    )
    assert "fk_row_results_raw_row_upload" in error


def test_one_result_per_raw_row(conn: Connection, chain: dict[str, int]) -> None:
    error = _refused(
        conn, "INSERT INTO row_results (raw_row_id, upload_id, branch_id) VALUES (:raw, :upload, :branch)",
        raw=chain["raw"], upload=chain["upload"], branch=chain["branch"],
    )
    assert "pk_row_results" in error


def test_a_file_can_be_marked_a_duplicate_and_kept(conn: Connection, chain: dict[str, int]) -> None:
    second = _upload(conn, chain["branch"])  # byte-identical (D-008)
    conn.execute(text("UPDATE uploads SET duplicate_of_upload_id = :first WHERE id = :id"),
                 {"first": chain["upload"], "id": second})
    count = conn.execute(text("SELECT count(*) FROM uploads WHERE sha256 = :h"),
                         {"h": hashlib.sha256(FILE).hexdigest()}).scalar_one()
    assert count == 2


# ── Nothing is deleted, and what arrived does not change (NN-7) ─────────────────────


@pytest.mark.parametrize(
    ("table", "key"),
    [("uploads", "upload"), ("raw_rows", "raw"), ("row_results", "raw"), ("findings", "file_finding")],
)
def test_delete_is_refused(conn: Connection, chain: dict[str, int], table: str, key: str) -> None:
    column = "raw_row_id" if table == "row_results" else "id"
    error = _refused(conn, f"DELETE FROM {table} WHERE {column} = :id", id=chain[key])
    assert "never deleted" in error


@pytest.mark.parametrize("table", ["uploads", "raw_rows", "row_results", "findings"])
def test_truncate_is_refused(conn: Connection, chain: dict[str, int], table: str) -> None:
    assert "never deleted" in _refused(conn, f"TRUNCATE {table} CASCADE")


def test_a_raw_row_cannot_be_edited(conn: Connection, chain: dict[str, int]) -> None:
    error = _refused(conn, "UPDATE raw_rows SET cells = '[\"cleaned\"]' WHERE id = :id", id=chain["raw"])
    assert "exactly as it arrived" in error


@pytest.mark.parametrize(
    "change",
    ["content = 'x'::bytea, size_bytes = 1", "file_name = 'renamed.csv'", "branch_id = branch_id + 1000"],
)
def test_an_upload_keeps_its_file_name_and_branch(conn: Connection, chain: dict[str, int], change: str) -> None:
    error = _refused(conn, f"UPDATE uploads SET {change} WHERE id = :id", id=chain["upload"])
    assert "keeps its file" in error or "fk_uploads_branch_id_branches" in error


def test_a_result_can_be_updated_when_a_person_resolves_it(conn: Connection, chain: dict[str, int]) -> None:
    conn.execute(text("UPDATE row_results SET severity = 'warning' WHERE raw_row_id = :id"), {"id": chain["raw"]})


# ── Scope is a constraint (CLAUDE.md, "Three outcomes for a bad row, not two") ──────


def _result(conn: Connection, chain: dict[str, int], line: int) -> Callable[..., str | None]:
    raw = _raw_row(conn, chain["upload"], line=line)

    def insert(**values: object) -> str | None:
        columns = {"raw_row_id": raw, "upload_id": chain["upload"], "branch_id": chain["branch"], **values}
        sql = (f"INSERT INTO row_results ({', '.join(columns)}) "
               f"VALUES ({', '.join(':' + k for k in columns)})")
        savepoint = conn.begin_nested()
        try:
            conn.execute(text(sql), columns)
        except IntegrityError as error:
            savepoint.rollback()
            return str(error.orig)
        savepoint.rollback()
        return None

    return insert


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"in_total": True, "amount": Decimal("5")}, "total_has_date_and_amount"),
        ({"in_total": True, "sale_date": "2026-11-14"}, "total_has_date_and_amount"),
        ({"in_product": True}, "product_needs_total_and_product"),
        ({"in_total": True, "in_product": True, "sale_date": "2026-11-14", "amount": Decimal("5")},
         "product_needs_total_and_product"),
        ({"in_quantity": True, "quantity": Decimal("2")}, "quantity_needs_product_and_quantity"),
        ({"severity": "rejected", "in_total": True, "sale_date": "2026-11-14", "amount": Decimal("5")},
         "rejected_counts_nowhere"),
        ({"is_return": True, "amount": Decimal("5")}, "return_not_positive"),
        ({"severity": "fine"}, "ck_row_results_severity"),
    ],
)
def test_scope_needs_its_values(conn: Connection, chain: dict[str, int], values: dict, constraint: str) -> None:
    error = _result(conn, chain, line=10)(**values)
    assert error is not None and constraint in error


@pytest.mark.parametrize(
    "values",
    [
        {},  # rejected or unread: counts nowhere
        {"severity": "held", "in_total": True, "sale_date": "2026-11-14", "amount": Decimal("5")},  # held product match: total only
        {"severity": "warning", "in_total": True, "sale_date": "2026-11-14", "amount": Decimal("-5"), "is_return": True},
    ],
)
def test_scope_combinations_the_pipeline_produces(conn: Connection, chain: dict[str, int], values: dict) -> None:
    assert _result(conn, chain, line=11)(**values) is None


# ── Branch settings that change how a file is read ──────────────────────────────────


@pytest.mark.parametrize(
    ("extra", "constraint"),
    [
        ({"vat_basis": "excluded_add_vat"}, "vat_rate_with_decision"),  # a decision needs a rate (D-021)
        ({"vat_basis": "included", "vat_rate": Decimal("0.16")}, "vat_rate_with_decision"),
        ({"vat_basis": "excluded_add_vat", "vat_rate": Decimal("16")}, "numeric field overflow"),  # 16, not 0.16
        ({"vat_basis": "excluded_add_vat", "vat_rate": Decimal("0")}, "vat_rate_fraction"),
        ({"vat_basis": "guessed"}, "ck_branches_vat_basis"),
        ({"return_convention": "refund"}, "ck_branches_return_convention"),  # only what D-020 recognises
        ({"opened_at": "2026-03-01", "closed_at": "2026-02-01"}, "closed_after_opened"),
    ],
)
def test_branch_settings_are_checked(conn: Connection, extra: dict, constraint: str) -> None:
    columns = {"code": "test-e", "name": "فرع تجريبي", **extra}
    assert constraint in _refused(
        conn, f"INSERT INTO branches ({', '.join(columns)}) VALUES ({', '.join(':' + k for k in columns)})", **columns
    )


def test_a_vat_decision_is_stored_with_its_rate(conn: Connection) -> None:
    branch = _branch(conn, code="test-c", vat_basis="excluded_add_vat", vat_rate=Decimal("0.16"),
                     return_convention="negative", opened_at="2019-04-01")
    row = conn.execute(text("SELECT vat_basis, vat_rate FROM branches WHERE id = :id"), {"id": branch}).one()
    assert (row.vat_basis, row.vat_rate) == ("excluded_add_vat", Decimal("0.1600"))


def test_a_new_branch_includes_vat_until_told_otherwise(conn: Connection) -> None:
    branch = _branch(conn, code="test-d")
    assert conn.execute(text("SELECT vat_basis FROM branches WHERE id = :id"), {"id": branch}).scalar_one() == "included"


# ── Uploads ─────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("change", "constraint"),
    [
        ({"size_bytes": 999}, "size_matches_content"),
        ({"sha256": "A" * 64}, "sha256_hex"),
        ({"detected_format": "xls"}, "ck_uploads_detected_format"),  # what it claimed, not what it is
        ({"header": json.dumps({"a": 1})}, "header_array"),
        ({"period_start": "2026-11-20", "period_end": "2026-11-14"}, "period_order"),
    ],
)
def test_upload_values_are_checked(conn: Connection, change: dict, constraint: str) -> None:
    branch = _branch(conn)
    values = {"branch_id": branch, "file_name": "f.csv", "size_bytes": len(FILE), "sha256": hashlib.sha256(FILE).hexdigest(),
              "content": FILE, "declared_extension": "csv", "detected_format": "csv", **change}
    assert constraint in _refused(
        conn, f"INSERT INTO uploads ({', '.join(values)}) VALUES ({', '.join(':' + k for k in values)})", **values
    )


def test_findings_need_an_object_context_and_a_known_severity(conn: Connection, chain: dict[str, int]) -> None:
    assert "context_object" in _refused(
        conn, "INSERT INTO findings (upload_id, code, severity, context) VALUES (:u, 'X', 'warning', '[1]')",
        u=chain["upload"])
    assert "ck_findings_severity" in _refused(
        conn, "INSERT INTO findings (upload_id, code, severity) VALUES (:u, 'X', 'info')", u=chain["upload"])
