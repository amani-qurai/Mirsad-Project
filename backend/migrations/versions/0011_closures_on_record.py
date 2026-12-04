"""Migration 11: a closure added by a person, and taken back, on record (M-031, D-040).

closed_days gains who added a row (created_by; null for those seeded from the client's own
letters), and who withdrew it and when (withdrawn_by, withdrawn_at). A closure is never
deleted: withdrawing it keeps the row, and the figures read only rows still in force, so
"Jenin was closed" added in February redraws October's comparisons, and taking it back
redraws them again, with both on record.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('closed_days', sa.Column('created_by', sa.Text(), nullable=True))
    op.add_column('closed_days', sa.Column('withdrawn_by', sa.Text(), nullable=True))
    op.add_column('closed_days', sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        op.f('ck_closed_days_withdrawn_with_who'), 'closed_days',
        '(withdrawn_at IS NULL) = (withdrawn_by IS NULL)',
    )


def downgrade() -> None:
    raise NotImplementedError("0011 has no downgrade: who added and withdrew a closure is the record")
