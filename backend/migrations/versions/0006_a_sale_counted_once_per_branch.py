"""Migration 6: the same sale, in two files of one branch, is counted once (M-010, D-029).

- mirsad_row_hash(cells): the fingerprint of a raw row, every cell as it arrived.
- row_results.content_hash: filled by the database from the raw row (a trigger), never by
  the application; the raw row cannot change (migration 1), so neither can its hash.
- A partial unique index: within a branch, one row with a transaction id and the same
  content may count in the branch total. A repeated sale cannot be counted twice, by any
  path: an upload, an answer read again (M-016), or a hand-written UPDATE.

No downgrade: it would remove the guard while the rows it guards stay.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION mirsad_row_hash(cells jsonb) RETURNS text
        LANGUAGE sql IMMUTABLE STRICT AS $$
            SELECT encode(sha256(convert_to(cells::text, 'UTF8')), 'hex')
        $$;
        """
    )
    op.add_column('row_results', sa.Column('content_hash', sa.Text(), nullable=True))
    op.execute(
        "UPDATE row_results r SET content_hash = mirsad_row_hash(w.cells) FROM raw_rows w WHERE w.id = r.raw_row_id"
    )
    op.alter_column('row_results', 'content_hash', nullable=False)
    op.execute(
        """
        CREATE FUNCTION mirsad_fill_row_hash() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.content_hash := (SELECT mirsad_row_hash(cells) FROM raw_rows WHERE id = NEW.raw_row_id);
            RETURN NEW;
        END $$;
        """
    )
    op.execute(
        "CREATE TRIGGER row_results_hash BEFORE INSERT OR UPDATE OF raw_row_id, content_hash ON row_results "
        "FOR EACH ROW EXECUTE FUNCTION mirsad_fill_row_hash()"
    )
    op.create_index(
        op.f('uq_row_results_one_counted_sale'), 'row_results', ['branch_id', 'content_hash'], unique=True,
        postgresql_where=sa.text('in_total AND txn_id IS NOT NULL'),
    )


def downgrade() -> None:
    raise NotImplementedError("0006 has no downgrade: it would let a sale be counted twice")
