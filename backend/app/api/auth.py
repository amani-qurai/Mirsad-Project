"""Signing in and out, and who may do what (M-007, D-030). HTTP only.

POST /auth/login sets an HttpOnly cookie holding a random token; the database keeps only
its hash. POST /auth/logout ends the session. GET /auth/me says who is signed in.

Two roles in block one (PROJECT-PLAN §7.1):

- ``resolver`` (Rania): uploads files and answers questions. "Rania, and only Rania"
  decides (ANSWERS.md §8), so answering and taking an answer back need this role.
- ``owner`` (Suha): reads everything (the queue, every answer, every upload).

Every answer is recorded under the signed-in user's username: the client's "who decided
what and when" no longer rests on a name typed into a request.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel, StringConstraints

from app.config import LOGIN_LOCK_MINUTES, LOGIN_MAX_FAILURES, SECURE_COOKIES, SESSION_COOKIE, SESSION_DAYS
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.repositories import users as repo
from app.security import DUMMY_HASH, SCRYPT_SLOTS, LoginThrottle, new_token, token_hash, verify_password

router = APIRouter(prefix="/auth")
throttle = LoginThrottle(LOGIN_MAX_FAILURES, dt.timedelta(minutes=LOGIN_LOCK_MINUTES))


@dataclass(frozen=True)
class SignedIn:
    id: int
    username: str
    display_name: str
    role: str

    def to_dict(self) -> dict[str, Any]:
        return {"username": self.username, "display_name": self.display_name, "role": self.role}


SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def signed_in(mirsad_session: SessionCookie = None) -> SignedIn:
    """Any signed-in user. No cookie, or a session that ended or expired → AUTH_REQUIRED."""
    if mirsad_session:
        with engine().connect() as conn:
            found = repo.signed_in(conn, token_hash(mirsad_session))
        if found is not None:
            return SignedIn(found.id, found.username, found.display_name, found.role)
    raise MirsadError(ErrorCode.AUTH_REQUIRED, {})


def resolver(user: Annotated[SignedIn, Depends(signed_in)]) -> SignedIn:
    """Uploading and deciding: Rania's role."""
    if user.role != "resolver":
        raise MirsadError(ErrorCode.AUTH_FORBIDDEN, {"role": user.role})
    return user


Reader = Annotated[SignedIn, Depends(signed_in)]
Resolver = Annotated[SignedIn, Depends(resolver)]


class Login(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=64)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=1024)]


@router.post("/login")
def login(body: Login, response: Response) -> dict[str, Any]:
    # Too many wrong guesses for this name: refused before any password work (M-026). The
    # same for a name that does not exist, so the refusal says nothing about who has an account.
    wait = throttle.wait(body.username)
    if wait is not None:
        raise MirsadError(ErrorCode.AUTH_TOO_MANY_ATTEMPTS, {"minutes": max(1, math.ceil(wait.total_seconds() / 60))})
    with engine().begin() as conn:
        found = repo.by_username(conn, body.username)
        # The same answer, after the same work, for an unknown name and a wrong password.
        with SCRYPT_SLOTS:
            valid = verify_password(body.password, found.password_hash if found else DUMMY_HASH)
        if found is None or not valid or found.disabled_at is not None:
            throttle.failed(body.username)
            raise MirsadError(ErrorCode.AUTH_INVALID, {})
        throttle.succeeded(body.username)
        token = new_token()
        repo.start_session(conn, found.id, token_hash(token), SESSION_DAYS)
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_DAYS * 24 * 3600, httponly=True, secure=SECURE_COOKIES,
        samesite="lax", path="/",
    )
    return SignedIn(found.id, found.username, found.display_name, found.role).to_dict()


@router.post("/logout")
def logout(response: Response, mirsad_session: SessionCookie = None) -> dict[str, Any]:
    if mirsad_session:
        with engine().begin() as conn:
            repo.end_session(conn, token_hash(mirsad_session))
    response.delete_cookie(SESSION_COOKIE, path="/", secure=SECURE_COOKIES, httponly=True, samesite="lax")
    return {"signed_out": True}


@router.get("/me")
def me(user: Reader) -> dict[str, Any]:
    return user.to_dict()
