"""Holidays and closures, added after the fact and taken back, on record (M-031, D-040).
HTTP only.

GET /closures: every one, in force or withdrawn, with who added and withdrew it.
POST /closures: a branch (or every branch) did not trade on these days, and why.
POST /closures/{id}/withdraw: it was not so; the row stays, the figures stop reading it.

The figures are worked out from the record each time they are read, so adding a closure
weeks later redraws every comparison that touches its days, at once (CLIENT-REPLY-002:
"add a closure afterwards ... and have the comparisons recalculate").

Either role may add or withdraw one: a closure is a fact about the shop, not a judgement
about the data, and Suha is the one who learns of it ("I do not get notice").
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.api.auth import Reader
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.repositories import closures as repo
from app.repositories.uploads import branch_id

router = APIRouter(prefix="/closures")


class NewClosure(BaseModel):
    branch: str | None = None  # None: every branch
    starts_on: dt.date
    ends_on: dt.date
    kind: Literal["holiday", "closure"]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    every_year: bool = False


@router.get("")
def list_closures(_: Reader) -> list[dict[str, Any]]:
    with engine().connect() as conn:
        return repo.every(conn)


@router.post("", status_code=201)
def add_closure(body: NewClosure, user: Reader) -> dict[str, Any]:
    if body.starts_on > body.ends_on:
        raise MirsadError(ErrorCode.RANGE_INVALID, {"start": body.starts_on.isoformat(), "end": body.ends_on.isoformat()})
    if body.every_year and body.starts_on.year != body.ends_on.year:
        raise MirsadError(ErrorCode.REQUEST_INVALID, {"fields": "every_year, ends_on"})
    with engine().begin() as conn:
        found = None
        if body.branch is not None:
            found = branch_id(conn, body.branch)
            if found is None:
                raise MirsadError(ErrorCode.BRANCH_NOT_FOUND, {"branch": body.branch})
        closure = repo.add(conn, branch_id=found, starts_on=body.starts_on, ends_on=body.ends_on, kind=body.kind,
                           name=body.name, every_year=body.every_year, by=user.username)
    return {"closure": closure}


@router.post("/{closure_id}/withdraw")
def withdraw_closure(closure_id: int, user: Reader) -> dict[str, Any]:
    with engine().begin() as conn:
        found = repo.get(conn, closure_id)
        if found is None:
            raise MirsadError(ErrorCode.CLOSURE_NOT_FOUND, {"closure": closure_id})
        if found.withdrawn_at is not None:
            raise MirsadError(ErrorCode.CLOSURE_ALREADY_WITHDRAWN, {"closure": closure_id})
        repo.withdraw(conn, closure_id, user.username)
    return {"closure": closure_id, "withdrawn": True}
