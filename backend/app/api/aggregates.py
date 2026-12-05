"""Branch figures for any date range (M-018, D-035). HTTP only.

GET /aggregates/branches/{branch}/lines?start=&end=&part=&page=: the lines behind one part
of a branch's figure (M-021): what is counted, or each thing missing from it.

GET /aggregates/branches/{branch}/weeks?start=&end=: one branch, each whole trading week the
range touches, with what each week is missing (M-019): what a chart of it draws.

GET /aggregates/branches?start=&end=: every branch's total for the range, ranked, each
with its completeness block and its change against the comparison period. The comparison
is the same number of days just before, unless compare_start and compare_end name one.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from fastapi import APIRouter, Query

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


Part = Literal["total", "outside_product", "held", "rejected"]


@router.get("/branches/{branch}/lines")
def figure_lines(
    branch: str, start: dt.date, end: dt.date, _: Reader,
    part: Part = "total", page: int = Query(1, ge=1),
) -> dict[str, Any]:
    if start > end:
        raise MirsadError(ErrorCode.RANGE_INVALID, {"start": start.isoformat(), "end": end.isoformat()})
    found = aggregates.figure_lines(engine(), branch, start, end, part, page)
    if found is None:
        raise MirsadError(ErrorCode.BRANCH_NOT_FOUND, {"branch": branch})
    return found


@router.get("/branches/{branch}/weeks")
def branch_weeks(branch: str, start: dt.date, end: dt.date, _: Reader) -> dict[str, Any]:
    if start > end:
        raise MirsadError(ErrorCode.RANGE_INVALID, {"start": start.isoformat(), "end": end.isoformat()})
    found = aggregates.branch_weeks(engine(), branch, start, end)
    if found is None:
        raise MirsadError(ErrorCode.BRANCH_NOT_FOUND, {"branch": branch})
    return found
