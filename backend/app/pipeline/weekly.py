"""The data quality report for one week (M-017, D-031): Rania's "tell me which file to open
first", as data. Codes, counts and money, never sentences (NN-6); the screen words them.

Every file the week has is listed, **in the order to open them**:

1. ``unread``: not read yet, or the job failed: nothing from it is in any figure.
2. ``unusable``: read, but nothing in it could be used (a format we do not read, an
   unrecognised table).
3. ``held``: money out of the branch total until a person answers (VAT, a changed date
   format, an ambiguous value).
4. ``rejected``: rows that cannot be used, each with its reason.
5. ``questions``: rows in the branch total, waiting on a product answer before they count
   in product figures. Block one is about branches (PROJECT-PLAN §7.1), so these come
   after anything that changes a branch total.
6. ``warning``: usable, but something needs a look.
7. ``clean``.
8. ``copy``: the same bytes as a file already counted; listed, counted once (D-008).

Within a step, the most money missing from the branch totals first. The eleven branches
that sent nothing for the week are named, not inferred from a gap in a chart.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine

from app.errors import ErrorCode
from app.repositories import reports as repo

ORDER = ("unread", "unusable", "held", "rejected", "questions", "warning", "clean", "copy")
MONEY = ("in_totals", "held_from_totals", "rejected", "outside_product_figures")
ROWS = ("rows_in", "rows_kept", "rows_rejected", "rows_held", "rows_held_from_totals", "rows_in_totals",
        "rows_in_product_figures")


def attention(f: Any, file_codes: list[dict[str, Any]], needing_a_look: int) -> str:
    if f.status != "read":
        return "unread"
    if f.duplicate_of_upload_id is not None:
        return "copy"
    if any(c["severity"] == "rejected" for c in file_codes):
        return "unusable"
    if f.rows_held_from_totals or any(c["severity"] == "held" for c in file_codes):
        return "held"
    if f.rows_rejected:
        return "rejected"
    if f.rows_held:
        return "questions"
    if needing_a_look or any(c["severity"] == "warning" for c in file_codes):
        return "warning"
    return "clean"


def weeks(engine: Engine) -> dict[str, Any]:
    with engine.connect() as conn:
        found, undated = repo.weeks(conn), repo.undated(conn)
    return {
        "weeks": [{"start": w.period_start.isoformat(), "end": w.period_end.isoformat() if w.period_end else None,
                   "files": w.files, "branches": w.branches} for w in found],
        "undated": [{"upload_id": u.id, "file_name": u.file_name, "branch": u.branch,
                     "received_at": u.received_at.isoformat(), "unverified": u.unverified} for u in undated],
    }


def week(engine: Engine, start: dt.date) -> dict[str, Any] | None:
    with engine.connect() as conn:
        files = repo.files_of_week(conn, start)
        if not files:
            return None
        ids = [f.id for f in files]
        file_rows = repo.file_findings(conn, ids)
        code_rows = repo.row_codes(conn, ids)
        needing = repo.rows_needing_a_look(conn, ids)
        every_branch = repo.branches(conn)

    by_file: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in file_rows:
        by_file[r.upload_id].append({"code": r.code, "severity": r.severity, "context": r.context})
    codes_by_file: dict[int, dict[str, Any]] = defaultdict(dict)
    week_codes: dict[str, dict[str, Any]] = {}
    for r in code_rows:
        codes_by_file[r.upload_id][r.code] = {"severity": r.severity, "rows": r.rows}
        entry = week_codes.setdefault(r.code, {"severity": r.severity, "rows": 0, "files": 0,
                                               "informational": r.code in repo.INFORMATIONAL})
        entry["rows"] += r.rows
        entry["files"] += 1
    for r in file_rows:
        entry = week_codes.setdefault(r.code, {"severity": r.severity, "rows": 0, "files": 0,
                                               "informational": False})
        entry["files"] += 1

    listed = []
    for f in files:
        codes = codes_by_file[f.id]
        listed.append({
            "upload_id": f.id, "branch": f.branch, "file_name": f.file_name, "status": f.status,
            "uploaded_by": f.uploaded_by, "duplicate_of": f.duplicate_of_upload_id, "unverified": f.unverified,
            "detected_format": f.detected_format, "date_order": f.date_order,
            "attention": attention(f, by_file[f.id], needing.get(f.id, 0)),
            "rows": {**{k: getattr(f, k) for k in ROWS}, "rows_needing_a_look": needing.get(f.id, 0)},
            # How the dates were read, said once for the file (D-016's revisit).
            "dates_inferred_rows": codes.pop(ErrorCode.DATE_FORMAT_INFERRED.value, {"rows": 0})["rows"],
            "worth": {k: str(getattr(f, k)) for k in MONEY},
            "file_findings": by_file[f.id],
            "row_codes": codes,
        })
    missing_money = lambda x: Decimal(x["worth"]["held_from_totals"]) + Decimal(x["worth"]["rejected"])  # noqa: E731
    listed.sort(key=lambda x: (ORDER.index(x["attention"]), -missing_money(x), x["branch"], x["upload_id"]))

    counted = [x for x in listed if x["attention"] != "copy"]
    sent = {x["branch"] for x in counted}
    # Hand-recorded files (M-034, D-034) are listed, read and checked like any other, and
    # kept out of the week's combined figures: those are added up across branches, and a
    # figure nobody can verify is not added to ones that can be. Their own total is stated
    # beside, said to be unverified.
    verified = [x for x in counted if not x["unverified"]]
    unverified = [x for x in counted if x["unverified"]]
    return {
        "week": {"start": start.isoformat(), "end": (start + dt.timedelta(days=6)).isoformat()},
        "files": listed,
        "branches_missing": [b for b in every_branch if b not in sent],
        "by_attention": {a: sum(x["attention"] == a for x in listed) for a in ORDER},
        "rows": {k: sum(x["rows"][k] for x in verified) for k in (*ROWS, "rows_needing_a_look")},
        "worth": {k: str(sum((Decimal(x["worth"][k]) for x in verified), Decimal("0.00"))) for k in MONEY},
        "unverified": {
            "branches": sorted({x["branch"] for x in unverified}),
            "rows_in_totals": sum(x["rows"]["rows_in_totals"] for x in unverified),
            "in_totals": str(sum((Decimal(x["worth"]["in_totals"]) for x in unverified), Decimal("0.00"))),
        },
        "codes": dict(sorted(week_codes.items(), key=lambda kv: (kv[1]["informational"], -kv[1]["rows"], kv[0]))),
    }
