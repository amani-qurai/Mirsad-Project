"""Migration 8: a branch's hand-recorded months are marked, not left out (M-034, D-003, D-034).

- unverified_periods: a span of a branch's sales that no till recorded. Its rows are read,
  kept and shown (NN-7), and kept out of every comparison, ranking and combined total; only
  the branch's own figure shows them, said to be unverified (PROJECT-PLAN §1.10).
- Tulkarem from 1 August 2026, open-ended: its till died "in August" (RANIA-MEETING) and the
  manager has typed sales into Word since. The day in August was not given; the first is
  the cautious reading, because marking a verified week as unverified hides nothing, and the
  reverse would put a hand-typed figure in a ranking. When the new till arrives, the period
  is closed by setting ends_on.

A period is never deleted: it is the reason a figure was left out. No downgrade.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('unverified_periods',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=False),
    sa.Column('starts_on', sa.Date(), nullable=False),
    sa.Column('ends_on', sa.Date(), nullable=True),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("reason IN ('hand_recorded')", name=op.f('ck_unverified_periods_reason')),
    sa.CheckConstraint('ends_on IS NULL OR ends_on >= starts_on', name=op.f('ck_unverified_periods_ends_after_start')),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], name=op.f('fk_unverified_periods_branch_id_branches'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_unverified_periods'))
    )
    op.create_index(op.f('ix_unverified_periods_branch_id'), 'unverified_periods', ['branch_id'], unique=False)
    op.execute("CREATE TRIGGER unverified_periods_no_delete BEFORE DELETE ON unverified_periods FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute("CREATE TRIGGER unverified_periods_no_truncate BEFORE TRUNCATE ON unverified_periods FOR EACH STATEMENT EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute(
        "INSERT INTO unverified_periods (branch_id, starts_on, reason) "
        "SELECT id, DATE '2026-08-01', 'hand_recorded' FROM branches WHERE code = 'tulkarem'"
    )


def downgrade() -> None:
    raise NotImplementedError("0008 has no downgrade: it would put hand-recorded figures back into comparisons")
