"""Holidays and closures on record, as a person adds and withdraws them (M-031, D-040)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import Connection, func, insert, select, update

from app.models import Branch, ClosedDay, User


def every(conn: Connection) -> list[dict[str, Any]]:
    """Every holiday and closure, in force or withdrawn, newest days first, with names."""
    added = User.__table__.alias("added")
    withdrew = User.__table__.alias("withdrew")
    rows = conn.execute(
        select(ClosedDay.id, Branch.code.label("branch"), ClosedDay.starts_on, ClosedDay.ends_on,
               ClosedDay.every_year, ClosedDay.kind, ClosedDay.name, ClosedDay.created_at, ClosedDay.created_by,
               added.c.display_name.label("created_by_name"), ClosedDay.withdrawn_at, ClosedDay.withdrawn_by,
               withdrew.c.display_name.label("withdrawn_by_name"))
        .outerjoin(Branch, Branch.id == ClosedDay.branch_id)
        .outerjoin(added, added.c.username == ClosedDay.created_by)
        .outerjoin(withdrew, withdrew.c.username == ClosedDay.withdrawn_by)
        .order_by(ClosedDay.starts_on.desc(), ClosedDay.id.desc())
    ).all()
    iso = lambda v: v.isoformat() if v is not None else None  # noqa: E731
    return [{
        "id": r.id, "branch": r.branch, "starts_on": iso(r.starts_on), "ends_on": iso(r.ends_on),
        "every_year": r.every_year, "kind": r.kind, "name": r.name,
        "created_at": iso(r.created_at), "created_by": r.created_by, "created_by_name": r.created_by_name,
        "withdrawn_at": iso(r.withdrawn_at), "withdrawn_by": r.withdrawn_by, "withdrawn_by_name": r.withdrawn_by_name,
    } for r in rows]


def add(conn: Connection, *, branch_id: int | None, starts_on: dt.date, ends_on: dt.date, kind: str, name: str,
        every_year: bool, by: str) -> int:
    return int(conn.execute(
        insert(ClosedDay).values(branch_id=branch_id, starts_on=starts_on, ends_on=ends_on, kind=kind, name=name,
                                 every_year=every_year, created_by=by).returning(ClosedDay.id)
    ).scalar_one())


def get(conn: Connection, closure_id: int) -> Any | None:
    return conn.execute(select(ClosedDay.id, ClosedDay.withdrawn_at).where(ClosedDay.id == closure_id)).one_or_none()


def withdraw(conn: Connection, closure_id: int, by: str) -> None:
    conn.execute(update(ClosedDay).where(ClosedDay.id == closure_id)
                 .values(withdrawn_at=func.now(), withdrawn_by=by))
