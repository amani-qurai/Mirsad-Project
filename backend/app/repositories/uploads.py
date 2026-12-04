"""Uploads, their raw rows, row results and findings (M-008, D-026)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import PurePath
from typing import Any

from sqlalchemy import Connection, Date, and_, case, cast, func, insert, or_, select, update

from app.config import TIME_ZONE
from app.models import Branch, Finding, RawRow, Resolution, RowResult, UnverifiedPeriod, Upload


def _json(value: Any) -> str:
    # Contexts carry Decimals and dates; they are stored as the text a translation shows.
    return json.dumps(value, ensure_ascii=False, default=str)


# ── Branches ─────────────────────────────────────────────────────────────────────────


def branch_id(conn: Connection, code: str) -> int | None:
    return conn.execute(select(Branch.id).where(Branch.code == code)).scalar_one_or_none()


def branches(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(select(Branch.code, Branch.name).order_by(Branch.code))
    return [{"code": code, "name": name} for code, name in rows]


def vat_decisions(conn: Connection) -> dict[str, Decimal]:
    """branch code → the VAT rate a person decided to add (D-021)."""
    rows = conn.execute(
        select(Branch.code, Branch.vat_rate).where(Branch.vat_basis == "excluded_add_vat")
    ).all()
    return {code: rate for code, rate in rows if rate is not None}


# ── Uploads ──────────────────────────────────────────────────────────────────────────


def store_upload(conn: Connection, branch: int, file_name: str, data: bytes, by: str | None = None) -> int:
    """Keep the file the moment it arrives, before anything reads it (NN-7), with who sent it."""
    return conn.execute(
        insert(Upload).values(
            branch_id=branch, file_name=file_name, size_bytes=len(data), uploaded_by=by,
            sha256=hashlib.sha256(data).hexdigest(), content=data,
            declared_extension=PurePath(file_name).suffix.lower().lstrip("."),
        ).returning(Upload.id)
    ).scalar_one()


@dataclass(frozen=True)
class Claimed:
    id: int
    branch_id: int
    branch_code: str
    file_name: str
    sha256: str
    content: bytes


def claim(conn: Connection, upload: int) -> Claimed | None:
    """Mark an upload as being processed. None if it is not waiting (already read, or gone)."""
    row = conn.execute(
        update(Upload).where(Upload.id == upload, Upload.status.in_(("received", "failed")))
        .values(status="processing")
        .returning(Upload.id, Upload.branch_id, Upload.file_name, Upload.sha256, Upload.content)
    ).one_or_none()
    if row is None:
        return None
    code = conn.execute(select(Branch.code).where(Branch.id == row.branch_id)).scalar_one()
    return Claimed(row.id, row.branch_id, code, row.file_name, row.sha256, bytes(row.content))


def waiting(conn: Connection) -> list[int]:
    """Uploads stored but not read: picked up again when the API starts."""
    return list(conn.execute(
        select(Upload.id).where(Upload.status.in_(("received", "processing"))).order_by(Upload.id)
    ).scalars())


def mark_failed(conn: Connection, upload: int) -> None:
    conn.execute(update(Upload).where(Upload.id == upload).values(status="failed"))


def earlier_copy(conn: Connection, branch: int, sha256: str, before: int) -> tuple[int, str] | None:
    """The original of these bytes for this branch: the lowest id, read or not yet (D-008).

    Anchored on the id, not on what has been read: uploads sent together may be read in
    any order (the lock gives one at a time, not first come first served), and the answer
    must not depend on which won it (Imam's review of #15)."""
    row = conn.execute(
        select(Upload.id, Upload.file_name)
        .where(Upload.branch_id == branch, Upload.sha256 == sha256, Upload.id < before)
        .order_by(Upload.id).limit(1)
    ).one_or_none()
    return (row.id, row.file_name) if row else None


def previous_date_order(conn: Connection, branch: int, before: int) -> str | None:
    """How this branch's latest earlier file wrote dates (D-016)."""
    return conn.execute(
        select(Upload.date_order)
        .where(Upload.branch_id == branch, Upload.id < before, Upload.status == "read",
               Upload.date_order.is_not(None))
        .order_by(Upload.period_start.desc().nulls_last(), Upload.id.desc()).limit(1)
    ).scalar_one_or_none()


def finish(conn: Connection, upload: int, **source: Any) -> None:
    """What the file turned out to be, and that it has been read."""
    if source.get("header") is not None:
        source["header"] = list(source["header"])
    conn.execute(
        update(Upload).where(Upload.id == upload)
        .values(status="read", processed_at=func.now(), **source)
    )


# ── Rows, results and findings ───────────────────────────────────────────────────────


def store_raw_rows(conn: Connection, upload: int, rows: list[tuple[int, list[str | None]]]) -> dict[int, int]:
    """line → raw row id."""
    if not rows:
        return {}
    result = conn.execute(
        insert(RawRow).returning(RawRow.line, RawRow.id),
        [{"upload_id": upload, "line": line, "cells": cells} for line, cells in rows],
    )
    return {line: raw_id for line, raw_id in result}


def store_results(conn: Connection, results: list[dict[str, Any]]) -> None:
    if results:
        conn.execute(insert(RowResult), results)


def store_findings(conn: Connection, findings: list[dict[str, Any]]) -> None:
    if findings:
        # Round-trip through JSON text, so Decimals and dates are stored as strings.
        conn.execute(insert(Finding), [{**f, "context": json.loads(_json(f["context"]))} for f in findings])


def repeated_sales(conn: Connection, branch: int, upload: int) -> list[Any]:
    """Rows of this upload whose every cell repeats a counted-or-held row of another upload
    of the same branch, both with a transaction id (M-010, D-029). Each pair once: this
    upload's raw row, and the other row with its file and line."""
    mine = (select(RawRow.id, RawRow.line, func.mirsad_row_hash(RawRow.cells).label("hash"))
            .where(RawRow.upload_id == upload).subquery())
    other_raw = RawRow.__table__.alias("other_raw")
    return conn.execute(
        select(mine.c.id.label("raw_row_id"), mine.c.line,
               RowResult.raw_row_id.label("other_row"), RowResult.upload_id.label("other_upload"),
               RowResult.txn_id.label("other_txn"), Upload.file_name.label("other_file"),
               other_raw.c.line.label("other_line"))
        .join(RowResult, and_(RowResult.content_hash == mine.c.hash, RowResult.branch_id == branch,
                              RowResult.upload_id != upload))
        .join(Upload, Upload.id == RowResult.upload_id)
        .join(other_raw, other_raw.c.id == RowResult.raw_row_id)
        .where(RowResult.txn_id.is_not(None), RowResult.severity.is_distinct_from("rejected"))
        .order_by(mine.c.line, RowResult.upload_id)
    ).all()


def count_nowhere(conn: Connection, raw_row_id: int) -> None:
    conn.execute(update(RowResult).where(RowResult.raw_row_id == raw_row_id)
                 .values(in_total=False, in_product=False, in_quantity=False))


# ── What the API shows about an upload ───────────────────────────────────────────────


def current_finding() -> Any:
    """SQL: whether a finding still holds. A held question: not answered, or its answer
    taken back. Any other finding: made by no answer, or by one still in force (M-016)."""
    reversed_answer = select(Resolution.id).where(
        Resolution.id == Finding.resolution_id, Resolution.reversed_at.is_not(None)).exists()
    return case(
        (Finding.severity == "held", or_(Finding.resolution_id.is_(None), reversed_answer)),
        else_=or_(Finding.resolution_id.is_(None), ~reversed_answer),
    )


def unverified_source() -> Any:
    """True for an upload whose branch and week fall in an unverified period (M-034, D-034):
    hand-recorded sales, kept and shown, never compared or added to another branch's.
    A file with no week in its name is placed by the day it arrived, on Hebron's calendar."""
    arrived = cast(func.timezone(TIME_ZONE, Upload.received_at), Date)
    first = func.coalesce(Upload.period_start, arrived)
    last = func.coalesce(Upload.period_end, Upload.period_start, arrived)
    return (
        select(UnverifiedPeriod.id)
        .where(UnverifiedPeriod.branch_id == Upload.branch_id, UnverifiedPeriod.starts_on <= last,
               or_(UnverifiedPeriod.ends_on.is_(None), UnverifiedPeriod.ends_on >= first))
        .exists()
    )


def summary(conn: Connection, upload: int) -> dict[str, Any] | None:
    row = conn.execute(
        select(Upload.id, Upload.file_name, Upload.status, Upload.detected_format, Upload.received_at,
               Upload.processed_at, Upload.duplicate_of_upload_id, Upload.period_start, Upload.period_end,
               Upload.uploaded_by, unverified_source().label("unverified"),
               Branch.code.label("branch"))
        .join(Branch, Branch.id == Upload.branch_id).where(Upload.id == upload)
    ).one_or_none()
    if row is None:
        return None
    counts = conn.execute(
        select(
            func.count().label("rows_in"),
            func.count().filter(RowResult.severity.is_distinct_from("rejected")).label("rows_kept"),
            func.count().filter(RowResult.severity == "rejected").label("rows_rejected"),
            func.count().filter(RowResult.severity == "held").label("rows_held"),
            func.count().filter(RowResult.in_total).label("rows_in_totals"),
            func.coalesce(func.sum(RowResult.amount).filter(RowResult.in_total), 0).label("total_amount"),
        ).where(RowResult.upload_id == upload)
    ).one()
    current = current_finding()
    file_findings = conn.execute(
        select(Finding.code, Finding.severity, Finding.context, Finding.resolution_id, current.label("current"))
        .where(Finding.upload_id == upload, Finding.raw_row_id.is_(None)).order_by(Finding.id)
    ).all()
    by_code = conn.execute(
        select(Finding.code, Finding.severity, func.count())
        .where(Finding.upload_id == upload, Finding.raw_row_id.is_not(None))
        .group_by(Finding.code, Finding.severity).order_by(Finding.code)
    ).all()
    iso = lambda v: v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v  # noqa: E731
    return {
        "id": row.id, "branch": row.branch, "file_name": row.file_name, "status": row.status,
        "detected_format": row.detected_format, "received_at": iso(row.received_at),
        "processed_at": iso(row.processed_at), "duplicate_of": row.duplicate_of_upload_id,
        "uploaded_by": row.uploaded_by, "unverified": row.unverified,
        "period": {"start": iso(row.period_start), "end": iso(row.period_end)},
        "rows": {k: getattr(counts, k) for k in ("rows_in", "rows_kept", "rows_rejected", "rows_held", "rows_in_totals")},
        "total_amount": str(counts.total_amount),  # a decimal string: formatted by the interface (NN-4)
        "file_findings": [{"code": f.code, "severity": f.severity, "context": f.context,
                           "resolution": f.resolution_id, "current": f.current} for f in file_findings],
        "row_findings": [{"code": c, "severity": s, "rows": n} for c, s, n in by_code],
    }
