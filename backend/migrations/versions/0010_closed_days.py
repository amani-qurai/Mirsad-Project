"""Migration 10: holidays, as data (M-032, D-039).

- closed_days: days a branch (or, with no branch, every branch) did not trade, with why:
  a holiday or a closure. Such a day is not a trading day, so it is not "a day with no
  file", and a comparison over it is not read as a fall.
- Seeded with the one the client dated: Bethlehem closes 24–26 December, every year
  (CLIENT-REPLY-003 §3). Eid al-Fitr and Eid al-Adha are four days each, but their dates
  move with the moon and the client has not sent them; they are added as data when she
  does, never guessed here.

Rows are never deleted. No downgrade.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('closed_days',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=True),
    sa.Column('starts_on', sa.Date(), nullable=False),
    sa.Column('ends_on', sa.Date(), nullable=False),
    sa.Column('every_year', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('holiday', 'closure')", name=op.f('ck_closed_days_kind')),
    sa.CheckConstraint('ends_on >= starts_on', name=op.f('ck_closed_days_ends_after_start')),
    sa.CheckConstraint('NOT every_year OR EXTRACT(YEAR FROM ends_on) = EXTRACT(YEAR FROM starts_on)', name=op.f('ck_closed_days_every_year_within_a_year')),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], name=op.f('fk_closed_days_branch_id_branches'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_closed_days'))
    )
    op.create_index(op.f('ix_closed_days_branch_id'), 'closed_days', ['branch_id'], unique=False)
    op.execute("CREATE TRIGGER closed_days_no_delete BEFORE DELETE ON closed_days FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute("CREATE TRIGGER closed_days_no_truncate BEFORE TRUNCATE ON closed_days FOR EACH STATEMENT EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute(
        "INSERT INTO closed_days (branch_id, starts_on, ends_on, every_year, kind, name) "
        "SELECT id, DATE '2026-12-24', DATE '2026-12-26', true, 'holiday', 'عيد الميلاد' FROM branches WHERE code = 'bethlehem'"
    )


def downgrade() -> None:
    raise NotImplementedError("0010 has no downgrade: holidays would turn back into missing days")
