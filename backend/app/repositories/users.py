"""Users and their sessions (M-007, D-030). All SQL here; nothing else touches these tables."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import Connection, func, insert, select, update

from app.models import Session, User


def create(conn: Connection, *, username: str, display_name: str, role: str, password_hash: str) -> int:
    return conn.execute(
        insert(User).values(username=username, display_name=display_name, role=role, password_hash=password_hash)
        .returning(User.id)
    ).scalar_one()


def set_password(conn: Connection, username: str, password_hash: str) -> bool:
    return conn.execute(
        update(User).where(User.username == username).values(password_hash=password_hash)
    ).rowcount == 1


def by_username(conn: Connection, username: str) -> Any | None:
    return conn.execute(
        select(User.id, User.username, User.display_name, User.role, User.password_hash, User.disabled_at)
        .where(User.username == username)
    ).one_or_none()


def start_session(conn: Connection, user_id: int, token_hash: str, days: int) -> None:
    conn.execute(insert(Session).values(
        token_hash=token_hash, user_id=user_id, expires_at=func.now() + dt.timedelta(days=days)))


def end_session(conn: Connection, token_hash: str) -> None:
    conn.execute(update(Session).where(Session.token_hash == token_hash, Session.revoked_at.is_(None))
                 .values(revoked_at=func.now()))


def signed_in(conn: Connection, token_hash: str) -> Any | None:
    """The user behind a session that is open, unexpired, and whose user is not disabled."""
    return conn.execute(
        select(User.id, User.username, User.display_name, User.role)
        .join(Session, Session.user_id == User.id)
        .where(Session.token_hash == token_hash, Session.revoked_at.is_(None),
               Session.expires_at > func.now(), User.disabled_at.is_(None))
    ).one_or_none()
