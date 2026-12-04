"""The data quality report (M-017, D-031). HTTP only.

GET /reports/weeks: the weeks files have arrived for, and uploads whose name gave no week.
GET /reports/weeks/{start}: one week, every file in the order to open them.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter

from app.api.auth import Reader
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.pipeline import weekly

router = APIRouter(prefix="/reports")


@router.get("/weeks")
def list_weeks(_: Reader) -> dict[str, Any]:
    return weekly.weeks(engine())


@router.get("/weeks/{start}")
def get_week(start: dt.date, _: Reader) -> dict[str, Any]:
    found = weekly.week(engine(), start)
    if found is None:
        raise MirsadError(ErrorCode.WEEK_NOT_FOUND, {"week": start.isoformat()})
    return found
