"""Migration 5: answers about a whole file or a whole branch, kept like product answers (M-016, D-028).

A product answer says «this spelling is that product». Two more kinds now:

- ``vat``: «add VAT at this rate to this branch's pre-VAT amounts» (D-021). Once per branch.
- ``date_format``: «this file's new way of writing dates is right» (D-016). Once per file.

Each kind fills its own columns, and only those (checked). The record stays as it was:
never deleted, never edited, reversed once.

No downgrade: it would drop the record of every decision.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

KIND_COLUMNS = """
    (kind = 'product' AND spelling IS NOT NULL AND product_id IS NOT NULL
        AND branch_id IS NULL AND upload_id IS NULL AND vat_rate IS NULL AND date_order IS NULL)
 OR (kind = 'vat' AND branch_id IS NOT NULL AND vat_rate IS NOT NULL
        AND spelling IS NULL AND product_code IS NULL AND product_id IS NULL AND NOT created_product
        AND upload_id IS NULL AND date_order IS NULL)
 OR (kind = 'date_format' AND upload_id IS NOT NULL
        AND spelling IS NULL AND product_code IS NULL AND product_id IS NULL AND NOT created_product
        AND branch_id IS NULL AND vat_rate IS NULL)
"""


def upgrade() -> None:
    op.add_column('resolutions', sa.Column('kind', sa.Text(), server_default=sa.text("'product'"), nullable=False))
    op.add_column('resolutions', sa.Column('branch_id', sa.Integer(), nullable=True))
    op.add_column('resolutions', sa.Column('upload_id', sa.BigInteger(), nullable=True))
    op.add_column('resolutions', sa.Column('vat_rate', sa.Numeric(5, 4), nullable=True))
    op.add_column('resolutions', sa.Column('date_order', sa.Text(), nullable=True))
    op.alter_column('resolutions', 'spelling', nullable=True)
    op.alter_column('resolutions', 'product_id', nullable=True)
    op.create_foreign_key(op.f('fk_resolutions_branch_id_branches'), 'resolutions', 'branches',
                          ['branch_id'], ['id'], ondelete='RESTRICT')
    op.create_foreign_key(op.f('fk_resolutions_upload_id_uploads'), 'resolutions', 'uploads',
                          ['upload_id'], ['id'], ondelete='RESTRICT')
    op.create_check_constraint(op.f('ck_resolutions_kind'), 'resolutions',
                               "kind IN ('product', 'vat', 'date_format')")
    op.create_check_constraint(op.f('ck_resolutions_kind_columns'), 'resolutions', KIND_COLUMNS)
    op.create_check_constraint(op.f('ck_resolutions_vat_rate_fraction'), 'resolutions',
                               'vat_rate IS NULL OR (vat_rate > 0 AND vat_rate < 1)')
    op.create_check_constraint(op.f('ck_resolutions_date_order'), 'resolutions',
                               "date_order IS NULL OR date_order IN ('DMY', 'MDY', 'YMD', 'TEXT')")

    # Still never edited, now including the new columns; still reversed once.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION mirsad_answer_only_reversed() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id OR NEW.kind IS DISTINCT FROM OLD.kind
               OR NEW.spelling IS DISTINCT FROM OLD.spelling
               OR NEW.product_code IS DISTINCT FROM OLD.product_code
               OR NEW.product_id IS DISTINCT FROM OLD.product_id
               OR NEW.created_product IS DISTINCT FROM OLD.created_product
               OR NEW.branch_id IS DISTINCT FROM OLD.branch_id
               OR NEW.upload_id IS DISTINCT FROM OLD.upload_id
               OR NEW.vat_rate IS DISTINCT FROM OLD.vat_rate
               OR NEW.date_order IS DISTINCT FROM OLD.date_order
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


def downgrade() -> None:
    raise NotImplementedError("0005 has no downgrade: it would drop the record of every decision")
