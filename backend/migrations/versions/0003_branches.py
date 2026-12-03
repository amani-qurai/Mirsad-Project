"""Migration 3: the eleven branches, with what is already decided about each (M-008, D-026).

A file can only be stored under a branch, so the branches exist before the first upload.
The codes are the ones the branch files are named with (``nablus-2026-09-27.xlsx``). The
Arabic names are the usual names of the places; the client has not written them for us,
so Rania may rename any of them, and nothing depends on a name (the code is the key).

Settings come from decisions already in the log, not from guesses:

- return_convention: «rtn_note» for Jericho and Salfit, «negative» for the eight others
  (D-020). Tulkarem's files have no refunds at all, so it stays unknown (null).
- vat_basis: Qalqilya's amounts are before VAT and wait for one decision (D-021:
  «excluded_held»); every other branch includes VAT.
- opened_at / closed_at: unknown. Salfit "opened in March", but no day was given, and a
  date that only looks exact is the kind of figure this project refuses to invent.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

BRANCHES = [
    # code, name, return_convention, vat_basis
    ("albireh", "البيرة", "negative", "included"),
    ("bethlehem", "بيت لحم", "negative", "included"),
    ("hebron", "الخليل", "negative", "included"),
    ("jenin", "جنين", "negative", "included"),
    ("jericho", "أريحا", "rtn_note", "included"),
    ("nablus", "نابلس", "negative", "included"),
    ("qalqilya", "قلقيلية", "negative", "excluded_held"),
    ("rafidia", "رفيديا", "negative", "included"),
    ("ramallah", "رام الله", "negative", "included"),
    ("salfit", "سلفيت", "rtn_note", "included"),
    ("tulkarem", "طولكرم", None, "included"),
]


def upgrade() -> None:
    branches = sa.table(
        "branches",
        sa.column("code", sa.Text),
        sa.column("name", sa.Text),
        sa.column("return_convention", sa.Text),
        sa.column("vat_basis", sa.Text),
    )
    op.bulk_insert(
        branches,
        [{"code": c, "name": n, "return_convention": r, "vat_basis": v} for c, n, r, v in BRANCHES],
    )


def downgrade() -> None:
    raise NotImplementedError("0003 has no downgrade: uploads are stored under these branches")
