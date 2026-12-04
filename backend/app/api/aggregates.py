"""Branch figures for any date range (M-018, D-035). HTTP only.

GET /aggregates/branches?start=&end=: every branch's total for the range, ranked, each
with its completeness block and its change against the comparison period. The comparison
is the same number of days just before, unless compare_start and compare_end name one.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter

from app.api.auth import Reader
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.pipeline import aggregates

router = APIRouter(prefix="/aggregates")


@router.get("/branches")
def branch_figures(
    start: dt.date, end: dt.date, _: Reader,
    compare_start: dt.date | None = None, compare_end: dt.date | None = None,
) -> dict[str, Any]:
    if start > end:
        raise MirsadError(ErrorCode.RANGE_INVALID, {"start": start.isoformat(), "end": end.isoformat()})
    if (compare_start is None) != (compare_end is None):
        raise MirsadError(ErrorCode.REQUEST_INVALID, {"fields": "compare_start, compare_end"})
    compare = None
    if compare_start is not None and compare_end is not None:
        if compare_start > compare_end:
            raise MirsadError(ErrorCode.RANGE_INVALID,
                              {"start": compare_start.isoformat(), "end": compare_end.isoformat()})
        compare = (compare_start, compare_end)
    return aggregates.branch_figures(engine(), start, end, compare)
