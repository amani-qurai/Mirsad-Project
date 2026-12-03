"""Migration 4: a person's answers to product questions, kept forever (M-014, D-027).

- resolutions: one row per answer, «this spelling (with this code) is this product»,
  with who and when. Reversing it is recorded on the same row, once. Never deleted
  (the client: "I want to see who decided what and when").
- findings.resolution_id: the answer that settled a finding. Open while null, or while
  that answer is reversed; the history stays.
- row_results.product_spelling / product_code: the name and code as the till wrote them,
  so an answer finds its rows, and a reversal knows what to ask again.

No downgrade: it would drop the record of every decision.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('resolutions',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('spelling', sa.Text(), nullable=False),
    sa.Column('product_code', sa.Text(), nullable=True),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('created_product', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('decided_by', sa.Text(), nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('reversed_by', sa.Text(), nullable=True),
    sa.Column('reversed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('(reversed_at IS NULL) = (reversed_by IS NULL)', name=op.f('ck_resolutions_reversal_complete')),
    sa.CheckConstraint('length(btrim(decided_by)) > 0', name=op.f('ck_resolutions_decided_by')),
    sa.CheckConstraint('reversed_at IS NULL OR reversed_at >= decided_at', name=op.f('ck_resolutions_reversed_after_decided')),
    sa.CheckConstraint('reversed_by IS NULL OR length(btrim(reversed_by)) > 0', name=op.f('ck_resolutions_reversed_by')),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_resolutions_product_id_products'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_resolutions'))
    )
    op.add_column('findings', sa.Column('resolution_id', sa.BigInteger(), nullable=True))
    op.create_index(op.f('ix_findings_resolution_id'), 'findings', ['resolution_id'], unique=False)
    op.create_foreign_key(op.f('fk_findings_resolution_id_resolutions'), 'findings', 'resolutions', ['resolution_id'], ['id'], ondelete='RESTRICT')
    op.add_column('row_results', sa.Column('product_spelling', sa.Text(), nullable=True))
    op.add_column('row_results', sa.Column('product_code', sa.Text(), nullable=True))

    # The record of a decision is never deleted (NN-7 applies to answers as well as to rows).
    for table in ("resolutions",):
        op.execute(
            f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_delete()"
        )
        op.execute(
            f"CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table} "
            f"FOR EACH STATEMENT EXECUTE FUNCTION mirsad_refuse_delete()"
        )
    # An answer is never edited. The only change is its reversal, once, recorded on it.
    op.execute(
        """
        CREATE FUNCTION mirsad_answer_only_reversed() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id OR NEW.spelling IS DISTINCT FROM OLD.spelling
               OR NEW.product_code IS DISTINCT FROM OLD.product_code
               OR NEW.product_id IS DISTINCT FROM OLD.product_id
               OR NEW.created_product IS DISTINCT FROM OLD.created_product
               OR NEW.decided_by IS DISTINCT FROM OLD.decided_by
               OR NEW.decided_at IS DISTINCT FROM OLD.decided_at
               OR OLD.reversed_at IS NOT NULL THEN
                RAISE EXCEPTION 'mirsad: an answer is never edited, only reversed once'
                    USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN NEW;
        END $$;
        """
    )
    op.execute(
        "CREATE TRIGGER resolutions_only_reversed BEFORE UPDATE ON resolutions "
        "FOR EACH ROW EXECUTE FUNCTION mirsad_answer_only_reversed()"
    )


def downgrade() -> None:
    raise NotImplementedError("0004 has no downgrade: it would drop the record of every decision")
