"""Branch figures for any date range, each with what it is missing (M-018, D-035).

Every figure carries its **completeness block** (IMPACT §3.1): the client's own sentence,
"this branch's total includes 34 rows with no product, worth ₪2,100", as data. Codes,
counts and money, never sentences (NN-6); the screen words them.

A block says, for one branch and one period:

- ``total`` and ``rows``: what is counted.
- ``outside_product``: counted in the total, not yet in product figures.
- ``held``: out of the total until a person answers; some may have no readable date and
  are stated for every range their file touches.
- ``rejected``: out of everything, each with its reason in the data quality report.
- ``days``: the trading days in the range, and the ones no usable file covers. A day in
  the future is not a missing day; it is ``not_yet``.
- ``files_unread`` / ``files_unusable``: files that arrived and gave nothing yet.
- ``files_without_returns``: files that say the branch refunded nothing, so the total may
  be too high (D-020).
- ``unverified``: the part from hand-recorded weeks (D-034).

A change against the comparison period is given only when the comparison is fair enough
to read as a fact; otherwise the reason it is withheld. A −60% built on two missing files
is the failure this project exists to prevent.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Engine

from app.config import CLOSED_WEEKDAYS, LINES_PAGE_SIZE, STANDARD_DAY_HOURS, TIME_ZONE
from app.domain import periods
from app.errors import Severity
from app.repositories import aggregates as repo
from app.repositories import reports as reports_repo

ZERO = Decimal("0.00")
MONEY = ("total", "outside_product", "held", "rejected")
COUNTS = ("rows", "outside_product_rows", "held_rows", "held_rows_date_unknown", "rejected_rows",
          "rejected_rows_amount_unknown", "rejected_rows_date_unknown")

# Why a change is not given, in the order they are checked.
UNVERIFIED, NOT_OPEN, NO_TRADING_DAYS, DAYS_MISSING, HELD = (
    "unverified", "not_open", "no_trading_days", "days_missing", "held")
NO_FIGURES = "no_figures"


def today() -> dt.date:
    return dt.datetime.now(ZoneInfo(TIME_ZONE)).date()


def _empty() -> dict[str, Any]:
    return {**{k: ZERO for k in MONEY}, **{k: 0 for k in COUNTS}}


def _add(into: dict[str, Any], row: Any) -> None:
    for k in MONEY:
        into[k] += getattr(row, k)
    for k in COUNTS:
        into[k] += getattr(row, k)


def _block(sums: dict[str, Any], unverified: dict[str, Any], days: dict[str, Any], files: dict[str, int]) -> dict[str, Any]:
    return {
        "total": str(sums["total"]),
        "rows": sums["rows"],
        "completeness": {
            "outside_product": {"rows": sums["outside_product_rows"], "amount": str(sums["outside_product"])},
            "held": {"rows": sums["held_rows"], "amount": str(sums["held"]),
                     "rows_date_unknown": sums["held_rows_date_unknown"]},
            "rejected": {"rows": sums["rejected_rows"], "amount": str(sums["rejected"]),
                         "rows_amount_unknown": sums["rejected_rows_amount_unknown"],
                         "rows_date_unknown": sums["rejected_rows_date_unknown"]},
            "days": days,
            **files,
        },
        "unverified": {"rows": unverified["rows"], "total": str(unverified["total"])},
    }


def _period(engine_rows: list[Any], engine_files: list[Any], branches: list[Any], schedules: dict[int, Any],
            closures: dict[int | None, Any], start: dt.date, end: dt.date, now: dt.date) -> dict[int, dict[str, Any]]:
    """One period, every branch: its block, and the facts the comparison needs."""
    sums: dict[int, dict[str, Any]] = defaultdict(_empty)
    hand: dict[int, dict[str, Any]] = defaultdict(_empty)
    for r in engine_rows:
        _add(sums[r.branch_id], r)
        if r.unverified:
            _add(hand[r.branch_id], r)
    by_branch: dict[int, list[Any]] = defaultdict(list)
    for f in engine_files:
        by_branch[f.branch_id].append(f)

    out = {}
    for b in branches:
        mine = by_branch[b.id]
        copies = [f for f in mine if f.duplicate_of_upload_id is not None]
        own = [f for f in mine if f.duplicate_of_upload_id is None]
        unread = [f for f in own if f.status != "read"]
        unusable = [f for f in own if f.status == "read" and f.unusable]
        usable = [f for f in own if f.status == "read" and not f.unusable] + [f for f in copies if f.status == "read"]
        hours = schedules.get(b.id)
        shut = [*closures.get(None, []), *closures.get(b.id, [])]
        trading = periods.trading_days(start, min(end, now), CLOSED_WEEKDAYS, b.opened_at, b.closed_at, hours, shut)
        not_yet = periods.trading_days(max(start, now + periods.DAY), end, CLOSED_WEEKDAYS, b.opened_at, b.closed_at,
                                       hours, shut) if end > now else []
        closed = periods.closed_days(start, end, CLOSED_WEEKDAYS, shut, hours)
        missing = periods.uncovered(trading, [(f.first, f.last) for f in usable])
        days = {
            "trading": len(trading), "without_figures": [d.isoformat() for d in missing], "not_yet": len(not_yet),
            # The hours the branch was due to trade on those days, beside a standard day's:
            # stated, never used to adjust the figure (M-030, PROJECT-PLAN §1.13).
            "hours": str(periods.scheduled_hours(trading, hours, STANDARD_DAY_HOURS)),
            "standard_hours": str(STANDARD_DAY_HOURS * len(trading)),
            "hours_known": bool(hours),
            # Days it would have traded, shut by a holiday or closure on record (M-032):
            # not missing, and named, so a fall over them is not read as the branch's.
            "closed": [{"day": d.isoformat(), "kind": c.kind, "name": c.name} for d, c in closed],
        }
        files = {"files_unread": len(unread), "files_unusable": len(unusable),
                 "files_without_returns": sum(1 for f in own if f.no_returns)}
        unverified = hand[b.id]["rows"] > 0 or any(f.unverified for f in mine)
        due = periods.scheduled_hours(trading, hours, STANDARD_DAY_HOURS)
        block = _block(sums[b.id], hand[b.id], days, files)
        # Beside the total, never instead of it: the absolute figure is what pays the rent
        # (PROJECT-PLAN §1.13). Per hour the branch was due to trade, on days it traded.
        rate = _per_hour(sums[b.id]["total"], due)
        block["per_hour"] = None if rate is None else str(rate)
        out[b.id] = {
            "block": block, "hours": due, "standard": STANDARD_DAY_HOURS * len(trading), "closed": len(closed),
            "hours_known": bool(hours), "per_hour": rate,
            "sums": sums[b.id], "hand": hand[b.id], "unverified": unverified,
            "trading": len(trading), "missing": len(missing), "has_figures": bool(usable) or sums[b.id]["rows"] > 0,
        }
    return out


def _per_hour(total: Decimal, hours: Decimal) -> Decimal | None:
    return (total / hours).quantize(Decimal("0.01")) if hours > 0 else None


def _markers(now: dict[str, Any], before: dict[str, Any], compared: bool) -> list[dict[str, Any]]:
    """What makes this branch's figure unfair to set beside another's, or beside its own
    last period: said with the figure, not under it (ANSWERS §7: "a shorter month, three
    closed days, a holiday — if any of that is behind the number, say so")."""
    found: list[dict[str, Any]] = []
    if now["hours_known"] and now["hours"] < now["standard"]:
        deficit = (1 - now["hours"] / now["standard"]).quantize(Decimal("0.0001"))
        found.append({"code": "short_hours", "hours": str(now["hours"]), "standard": str(now["standard"]),
                      "deficit": str(deficit)})
    for period, side in (("current", now), ("previous", before)):
        if side["closed"]:
            found.append({"code": "closed_days", "period": period, "days": side["closed"]})
    if compared and now["hours"] != before["hours"]:
        found.append({"code": "hours_differ", "current": str(now["hours"]), "previous": str(before["hours"])})
    return found


def _withheld(now: dict[str, Any], before: dict[str, Any], opened: dt.date | None, compare_start: dt.date) -> str | None:
    if now["unverified"] or before["unverified"]:
        return UNVERIFIED
    if periods.opened_within(opened, compare_start):
        return NOT_OPEN
    if not now["trading"] or not before["trading"]:
        return NO_TRADING_DAYS
    if now["missing"] or before["missing"]:
        return DAYS_MISSING
    if now["sums"]["held_rows"] or before["sums"]["held_rows"]:
        return HELD
    return None


def _not_ranked(now: dict[str, Any]) -> str | None:
    """Why a branch is left out of the ranking, or None. A ranking places a branch against
    the others, so only a whole figure may be placed: a branch at the bottom because two
    files are missing, or because its money waits on a VAT answer, is the broken file
    that nearly closed a branch (CLAUDE.md). It is listed after, with its figure and why."""
    if now["unverified"]:
        return UNVERIFIED
    if not now["has_figures"]:
        return NO_FIGURES
    if now["missing"]:
        return DAYS_MISSING
    if now["sums"]["held_rows"]:
        return HELD
    return None


def _change(current: Decimal, previous: Decimal) -> dict[str, str | None]:
    amount, rate = periods.change(current, previous)
    return {"amount": str(amount), "rate": None if rate is None else str(rate)}


def branch_figures(engine: Engine, start: dt.date, end: dt.date,
                   compare: tuple[dt.date, dt.date] | None = None, now: dt.date | None = None) -> dict[str, Any]:
    compare_start, compare_end = compare or periods.previous_period(start, end)
    now = now or today()
    with engine.connect() as conn:
        branches = repo.branches(conn)
        schedules, closures = repo.schedules(conn), repo.closures(conn)
        current = _period(repo.rows(conn, start, end), repo.files(conn, start, end), branches, schedules, closures,
                          start, end, now)
        previous = _period(repo.rows(conn, compare_start, compare_end), repo.files(conn, compare_start, compare_end),
                           branches, schedules, closures, compare_start, compare_end, now)

    listed = []
    for b in branches:
        now_b, before_b = current[b.id], previous[b.id]
        reason = _withheld(now_b, before_b, b.opened_at, compare_start)
        not_ranked = _not_ranked(now_b)
        per_hour = None
        if not reason and now_b["per_hour"] is not None and before_b["per_hour"] is not None:
            per_hour = _change(now_b["per_hour"], before_b["per_hour"])
        listed.append({
            "branch": b.code,
            "not_ranked": not_ranked,
            "current": now_b["block"],
            "previous": before_b["block"],
            "change": None if reason else _change(now_b["sums"]["total"], before_b["sums"]["total"]),
            # The same change per trading hour, always beside it: when the hours differ
            # (a closure, a holiday, a change of hours) it is the fairer of the two.
            "change_per_hour": per_hour,
            "change_withheld": reason,
            "markers": _markers(now_b, before_b, compared=reason is None),
        })
    # Ranked by total; a branch that cannot be ranked is listed after, with the reason.
    ranked = sorted((x for x in listed if x["not_ranked"] is None), key=lambda x: (-Decimal(x["current"]["total"]), x["branch"]))
    for i, x in enumerate(ranked, 1):
        x["rank"] = i
    # And its place per trading hour, beside it: both numbers, always (PROJECT-PLAN §1.13).
    by_hour = sorted((x for x in ranked if x["current"]["per_hour"] is not None),
                     key=lambda x: (-Decimal(x["current"]["per_hour"]), x["branch"]))
    for x in ranked:
        x["rank_per_hour"] = None
    for i, x in enumerate(by_hour, 1):
        x["rank_per_hour"] = i
    order = (HELD, DAYS_MISSING, NO_FIGURES, UNVERIFIED)  # the nearest to rankable first
    rest = sorted((x for x in listed if x["not_ranked"] is not None),
                  key=lambda x: (order.index(x["not_ranked"]), x["branch"]))
    for x in rest:
        x["rank"] = None
        x["rank_per_hour"] = None

    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "comparison": {"start": compare_start.isoformat(), "end": compare_end.isoformat()},
        "branches": ranked + rest,
        "all": _all(branches, current, previous, compare_start),
    }


def _all(branches: list[Any], current: dict[int, Any], previous: dict[int, Any], compare_start: dt.date) -> dict[str, Any]:
    """Every branch added together, hand-recorded weeks left out (D-034) and stated beside."""

    def verified(period: dict[int, Any]) -> dict[str, Any]:
        sums, hand = _empty(), _empty()
        for b in branches:
            for k in (*MONEY, *COUNTS):
                sums[k] += period[b.id]["sums"][k] - period[b.id]["hand"][k]
                hand[k] += period[b.id]["hand"][k]
        days_missing = sorted(b.code for b in branches if period[b.id]["missing"] and not period[b.id]["unverified"])
        files = {k: sum(period[b.id]["block"]["completeness"][k] for b in branches)
                 for k in ("files_unread", "files_unusable", "files_without_returns")}
        block = _block(sums, hand, {"branches_with_days_missing": days_missing}, files)
        block["unverified"]["branches"] = sorted(b.code for b in branches if period[b.id]["unverified"])
        return {"block": block, "total": sums["total"], "days_missing": days_missing, "held": sums["held_rows"] > 0,
                "without_figures": sorted(b.code for b in branches if not period[b.id]["has_figures"])}

    now_all, before_all = verified(current), verified(previous)
    now_all["block"]["completeness"]["branches_without_figures"] = now_all["without_figures"]
    before_all["block"]["completeness"]["branches_without_figures"] = before_all["without_figures"]
    # Added up across branches, the change is only fair when every branch is whole on
    # both sides; one missing file anywhere would read as the whole business falling.
    whole = not (now_all["days_missing"] or before_all["days_missing"]
                 or now_all["without_figures"] or before_all["without_figures"])
    opened_since = any(periods.opened_within(b.opened_at, compare_start) for b in branches)
    held = now_all["held"] or before_all["held"]
    reason = NOT_OPEN if opened_since else DAYS_MISSING if not whole else HELD if held else None
    closed = sorted({b.code for b in branches for side in (current, previous) if side[b.id]["closed"]})
    return {
        "current": now_all["block"],
        "previous": before_all["block"],
        "change": None if reason else _change(now_all["total"], before_all["total"]),
        "change_withheld": reason,
        "markers": [{"code": "closed_days", "branches": closed}] if closed else [],
    }


# ── A figure, opened to its lines (M-021, D-037) ─────────────────────────────────────


def figure_lines(engine: Engine, branch: str, start: dt.date, end: dt.date, part: str, page: int) -> dict[str, Any] | None:
    """The lines behind one part of a branch's figure for a range: every one a person can
    open, with its file, its line, the cells as they arrived, and why it is where it is.
    The count and the sum cover every line, and equal the figure they open (AC-5)."""
    with engine.connect() as conn:
        branch_id = repo.branch_id(conn, branch)
        if branch_id is None:
            return None
        summary, found = repo.lines(conn, branch_id, start, end, part, LINES_PAGE_SIZE, (page - 1) * LINES_PAGE_SIZE)
        findings = repo.line_findings(conn, [r.raw_row_id for r in found])
        whole = reports_repo.file_findings(conn, sorted({r.upload_id for r in found})) if found else []
    # A line is often held for its file, not for itself: Qalqilya's VAT question is asked
    # once of the file, and every line waits on it. That reason comes first on each line.
    why: dict[int, list[dict[str, Any]]] = defaultdict(list)
    by_file: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for w in whole:
        if w.severity in (Severity.HELD.value, Severity.REJECTED.value):
            by_file[w.upload_id].append({"code": w.code, "severity": w.severity, "whole_file": True})
    for r in found:
        why[r.raw_row_id].extend(by_file[r.upload_id])
    for f in findings:
        why[f.raw_row_id].append({"code": f.code, "severity": f.severity, "whole_file": False})
    return {
        "branch": branch,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "part": part,
        "rows": summary.rows,
        "amount": str(summary.amount),
        "rows_amount_unknown": summary.rows_amount_unknown,
        "page": page,
        "pages": max(1, -(-summary.rows // LINES_PAGE_SIZE)),
        "lines": [
            {
                "upload_id": r.upload_id, "file_name": r.file_name, "line": r.line,
                "header": r.header, "cells": r.cells,  # exactly as they arrived (NN-7)
                "sale_date": r.sale_date.isoformat() if r.sale_date else None,
                "amount": None if r.amount is None else str(r.amount),
                "severity": r.severity, "in_total": r.in_total, "in_product": r.in_product,
                "unverified": r.unverified, "findings": why[r.raw_row_id],
            }
            for r in found
        ],
    }



# ── A branch, week by week (M-019, D-042) ────────────────────────────────────────────


def branch_weeks(engine: Engine, branch: str, start: dt.date, end: dt.date, now: dt.date | None = None) -> dict[str, Any] | None:
    """One branch's figure for each whole trading week the range touches, each saying what
    it is missing and what makes it unlike the others, so a chart can draw that on the
    point itself rather than under it (ANSWERS §7)."""
    now = now or today()
    with engine.connect() as conn:
        found = repo.branch_id(conn, branch)
        if found is None:
            return None
        b = next(x for x in repo.branches(conn) if x.id == found)
        schedules, closures = repo.schedules(conn), repo.closures(conn)
        weeks = []
        for first, last in periods.weeks_covering(start, end):
            week = _period(repo.rows(conn, first, last), repo.files(conn, first, last), [b], schedules, closures,
                           first, last, now)[b.id]
            days = week["block"]["completeness"]["days"]
            weeks.append({
                "start": first.isoformat(), "end": last.isoformat(),
                "total": week["block"]["total"], "per_hour": week["block"]["per_hour"],
                "hours": days["hours"], "standard_hours": days["standard_hours"],
                "days_missing": len(days["without_figures"]), "not_yet": days["not_yet"],
                "held_rows": week["sums"]["held_rows"], "closed_days": len(days["closed"]),
                "unverified": week["unverified"], "has_figures": week["has_figures"],
            })
    return {"branch": branch, "period": {"start": start.isoformat(), "end": end.isoformat()}, "weeks": weeks}
