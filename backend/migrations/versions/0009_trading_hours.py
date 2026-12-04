"""Migration 9: each branch's trading week, as data (M-030, D-038).

- trading_hours: one row per branch and weekday it opens, with its opening and closing
  times on the branch's own clock. A weekday with no row is closed. Friday has none,
  anywhere (CLIENT-REPLY-002: "Friday is closed, everywhere, always").
- Seeded with the hours Rania took from the staff rotas (CLIENT-REPLY-003 §2): 09:00–20:00
  Saturday to Thursday, except Ramallah (Sunday from 12:00), Hebron (Thursday to 15:00),
  Qalqilya (to 19:00, every day), Jericho (08:00–19:00: shifted, not shorter) and Salfit
  (10:00–19:00, since it opened in March; the day was not given, so the row has no start).

Rows are never deleted: a change of hours closes the old row (valid_to) and adds a new one,
so a past period keeps the hours it was traded in. No downgrade.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None

SATURDAY, SUNDAY, MONDAY, TUESDAY, WEDNESDAY, THURSDAY = 5, 6, 0, 1, 2, 3
WEEK = (SATURDAY, SUNDAY, MONDAY, TUESDAY, WEDNESDAY, THURSDAY)
STANDARD = ("09:00", "20:00")
HOURS = {
    "nablus": {},
    "rafidia": {},
    "ramallah": {SUNDAY: ("12:00", "20:00")},
    "albireh": {},
    "hebron": {THURSDAY: ("09:00", "15:00")},
    "jenin": {},
    "tulkarem": {},
    "qalqilya": {d: ("09:00", "19:00") for d in WEEK},
    "bethlehem": {},
    "jericho": {d: ("08:00", "19:00") for d in WEEK},
    "salfit": {d: ("10:00", "19:00") for d in WEEK},
}


def upgrade() -> None:
    op.create_table('trading_hours',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=False),
    sa.Column('weekday', sa.SmallInteger(), nullable=False),
    sa.Column('opens', sa.Time(), nullable=False),
    sa.Column('closes', sa.Time(), nullable=False),
    sa.Column('valid_from', sa.Date(), nullable=True),
    sa.Column('valid_to', sa.Date(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('weekday BETWEEN 0 AND 6', name=op.f('ck_trading_hours_weekday')),
    sa.CheckConstraint('closes > opens', name=op.f('ck_trading_hours_closes_after_opens')),
    sa.CheckConstraint('valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from', name=op.f('ck_trading_hours_valid_to_after_from')),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], name=op.f('fk_trading_hours_branch_id_branches'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_trading_hours'))
    )
    op.create_index(op.f('ix_trading_hours_branch_id'), 'trading_hours', ['branch_id'], unique=False)
    op.execute("CREATE TRIGGER trading_hours_no_delete BEFORE DELETE ON trading_hours FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute("CREATE TRIGGER trading_hours_no_truncate BEFORE TRUNCATE ON trading_hours FOR EACH STATEMENT EXECUTE FUNCTION mirsad_refuse_delete()")
    for code, exceptions in HOURS.items():
        for day in WEEK:
            opens, closes = exceptions.get(day, STANDARD)
            op.execute(sa.text(
                "INSERT INTO trading_hours (branch_id, weekday, opens, closes) "
                "SELECT id, :day, CAST(:opens AS time), CAST(:closes AS time) FROM branches WHERE code = :code"
            ).bindparams(day=day, opens=opens, closes=closes, code=code))


def downgrade() -> None:
    raise NotImplementedError("0009 has no downgrade: figures would lose the hours they were traded in")
