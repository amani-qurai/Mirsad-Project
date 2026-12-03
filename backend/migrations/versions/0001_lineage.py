"""Migration 1: lineage, scope, and the branch settings that change how a file is read (M-003).

Every figure must trace back to the raw rows it came from (F8, ADR-0001), and nothing that
arrived is ever deleted (NN-7). This migration makes both properties of the database
itself, not of the code that happens to use it today (DECISIONS.md D-025):

- branches ← uploads ← raw_rows ← row_results → products, with findings on a row or a
  file. Every foreign key is ON DELETE RESTRICT; a row result's upload and branch are
  bound to its raw row's by composite keys.
- Scope rules as CHECK constraints: in totals → date and amount; in product figures →
  also a product; in quantity figures → also a quantity; rejected → in no figure.
- Triggers refuse DELETE and TRUNCATE on uploads, raw_rows, row_results and findings, and
  refuse changes to what arrived (a raw row, an upload's file and its fingerprint).
- No downgrade: undoing this migration means dropping every table with its data.

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('branches',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('opened_at', sa.Date(), nullable=True),
    sa.Column('closed_at', sa.Date(), nullable=True),
    sa.Column('return_convention', sa.Text(), nullable=True),
    sa.Column('vat_basis', sa.Text(), server_default=sa.text("'included'"), nullable=False),
    sa.Column('vat_rate', sa.Numeric(precision=5, scale=4), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(vat_basis = 'excluded_add_vat') = (vat_rate IS NOT NULL)", name=op.f('ck_branches_vat_rate_with_decision')),
    sa.CheckConstraint("return_convention IS NULL OR return_convention IN ('negative', 'rtn_note')", name=op.f('ck_branches_return_convention')),
    sa.CheckConstraint("vat_basis IN ('included', 'excluded_held', 'excluded_add_vat')", name=op.f('ck_branches_vat_basis')),
    sa.CheckConstraint('closed_at IS NULL OR opened_at IS NULL OR closed_at >= opened_at', name=op.f('ck_branches_closed_after_opened')),
    sa.CheckConstraint('vat_rate IS NULL OR (vat_rate > 0 AND vat_rate < 1)', name=op.f('ck_branches_vat_rate_fraction')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_branches')),
    sa.UniqueConstraint('code', name=op.f('uq_branches_code'))
    )
    op.create_table('products',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_products'))
    )
    op.create_table('uploads',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=False),
    sa.Column('file_name', sa.Text(), nullable=False),
    sa.Column('size_bytes', sa.BigInteger(), nullable=False),
    sa.Column('sha256', sa.Text(), nullable=False),
    sa.Column('content', sa.LargeBinary(), nullable=False),
    sa.Column('declared_extension', sa.Text(), nullable=False),
    sa.Column('detected_format', sa.Text(), nullable=False),
    sa.Column('encoding', sa.Text(), nullable=True),
    sa.Column('had_bom', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('delimiter', sa.Text(), nullable=True),
    sa.Column('container', sa.Text(), nullable=True),
    sa.Column('header', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('header_line', sa.Integer(), nullable=True),
    sa.Column('period_start', sa.Date(), nullable=True),
    sa.Column('period_end', sa.Date(), nullable=True),
    sa.Column('duplicate_of_upload_id', sa.BigInteger(), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("detected_format IN ('xlsx', 'csv', 'docx')", name=op.f('ck_uploads_detected_format')),
    sa.CheckConstraint("header IS NULL OR jsonb_typeof(header) = 'array'", name=op.f('ck_uploads_header_array')),
    sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name=op.f('ck_uploads_sha256_hex')),
    sa.CheckConstraint('duplicate_of_upload_id IS NULL OR duplicate_of_upload_id <> id', name=op.f('ck_uploads_not_own_duplicate')),
    sa.CheckConstraint('header_line IS NULL OR header_line >= 1', name=op.f('ck_uploads_header_line_positive')),
    sa.CheckConstraint('period_end IS NULL OR period_start IS NULL OR period_end >= period_start', name=op.f('ck_uploads_period_order')),
    sa.CheckConstraint('size_bytes >= 0 AND octet_length(content) = size_bytes', name=op.f('ck_uploads_size_matches_content')),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], name=op.f('fk_uploads_branch_id_branches'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['duplicate_of_upload_id'], ['uploads.id'], name=op.f('fk_uploads_duplicate_of_upload_id_uploads'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_uploads')),
    sa.UniqueConstraint('id', 'branch_id', name='uq_uploads_id_branch_id')
    )
    op.create_table('raw_rows',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('upload_id', sa.BigInteger(), nullable=False),
    sa.Column('line', sa.Integer(), nullable=False),
    sa.Column('cells', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.CheckConstraint("jsonb_typeof(cells) = 'array'", name=op.f('ck_raw_rows_cells_array')),
    sa.CheckConstraint('line >= 1', name=op.f('ck_raw_rows_line_positive')),
    sa.ForeignKeyConstraint(['upload_id'], ['uploads.id'], name=op.f('fk_raw_rows_upload_id_uploads'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_rows')),
    sa.UniqueConstraint('id', 'upload_id', name='uq_raw_rows_id_upload_id'),
    sa.UniqueConstraint('upload_id', 'line', name='uq_raw_rows_upload_id_line')
    )
    op.create_table('findings',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('upload_id', sa.BigInteger(), nullable=False),
    sa.Column('raw_row_id', sa.BigInteger(), nullable=True),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('severity', sa.Text(), nullable=False),
    sa.Column('context', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("jsonb_typeof(context) = 'object'", name=op.f('ck_findings_context_object')),
    sa.CheckConstraint("severity IN ('warning', 'held', 'rejected')", name=op.f('ck_findings_severity')),
    sa.ForeignKeyConstraint(['raw_row_id', 'upload_id'], ['raw_rows.id', 'raw_rows.upload_id'], name='fk_findings_raw_row_upload', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['upload_id'], ['uploads.id'], name=op.f('fk_findings_upload_id_uploads'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_findings'))
    )
    op.create_table('row_results',
    sa.Column('raw_row_id', sa.BigInteger(), nullable=False),
    sa.Column('upload_id', sa.BigInteger(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=False),
    sa.Column('severity', sa.Text(), nullable=True),
    sa.Column('in_total', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('in_product', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('in_quantity', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('sale_date', sa.Date(), nullable=True),
    sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('quantity', sa.Numeric(precision=14, scale=3), nullable=True),
    sa.Column('is_return', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=True),
    sa.Column('txn_id', sa.Text(), nullable=True),
    sa.CheckConstraint("severity IS DISTINCT FROM 'rejected' OR NOT (in_total OR in_product OR in_quantity)", name=op.f('ck_row_results_rejected_counts_nowhere')),
    sa.CheckConstraint("severity IS NULL OR severity IN ('warning', 'held', 'rejected')", name=op.f('ck_row_results_severity')),
    sa.CheckConstraint('NOT in_product OR (in_total AND product_id IS NOT NULL)', name=op.f('ck_row_results_product_needs_total_and_product')),
    sa.CheckConstraint('NOT in_quantity OR (in_product AND quantity IS NOT NULL)', name=op.f('ck_row_results_quantity_needs_product_and_quantity')),
    sa.CheckConstraint('NOT in_total OR (sale_date IS NOT NULL AND amount IS NOT NULL)', name=op.f('ck_row_results_total_has_date_and_amount')),
    sa.CheckConstraint('NOT is_return OR amount IS NULL OR amount <= 0', name=op.f('ck_row_results_return_not_positive')),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_row_results_product_id_products'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['raw_row_id', 'upload_id'], ['raw_rows.id', 'raw_rows.upload_id'], name='fk_row_results_raw_row_upload', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['upload_id', 'branch_id'], ['uploads.id', 'uploads.branch_id'], name='fk_row_results_upload_branch', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('raw_row_id', name=op.f('pk_row_results'))
    )
    op.create_index("ix_uploads_branch_id_sha256", "uploads", ["branch_id", "sha256"])
    op.create_index("ix_row_results_branch_id_sale_date", "row_results", ["branch_id", "sale_date"])
    op.create_index("ix_row_results_upload_id", "row_results", ["upload_id"])
    op.create_index("ix_findings_upload_id", "findings", ["upload_id"])
    op.create_index("ix_findings_raw_row_id", "findings", ["raw_row_id"])
    op.create_index("ix_findings_code", "findings", ["code"])

    # Nothing that arrived is deleted (NN-7). The message is for developers and logs,
    # never shown to a user: the API answers with an error code (NN-6).
    op.execute(
        """
        CREATE FUNCTION mirsad_refuse_delete() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'mirsad: % rows are never deleted (NN-7)', TG_TABLE_NAME
                USING ERRCODE = 'restrict_violation';
        END $$;
        """
    )
    for table in ("uploads", "raw_rows", "row_results", "findings"):
        op.execute(
            f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_delete()"
        )
        op.execute(
            f"CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table} "
            f"FOR EACH STATEMENT EXECUTE FUNCTION mirsad_refuse_delete()"
        )

    # What arrived does not change: the row a person is shown when she asks where a number
    # came from must be the row the till sent.
    op.execute(
        """
        CREATE FUNCTION mirsad_refuse_raw_row_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'mirsad: a raw row is kept exactly as it arrived (NN-7)'
                USING ERRCODE = 'restrict_violation';
        END $$;
        """
    )
    op.execute(
        "CREATE TRIGGER raw_rows_no_update BEFORE UPDATE ON raw_rows "
        "FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_raw_row_change()"
    )
    op.execute(
        """
        CREATE FUNCTION mirsad_refuse_upload_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.content IS DISTINCT FROM OLD.content OR NEW.sha256 IS DISTINCT FROM OLD.sha256
               OR NEW.size_bytes IS DISTINCT FROM OLD.size_bytes OR NEW.file_name IS DISTINCT FROM OLD.file_name
               OR NEW.branch_id IS DISTINCT FROM OLD.branch_id THEN
                RAISE EXCEPTION 'mirsad: an upload keeps its file, name and branch (NN-7)'
                    USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN NEW;
        END $$;
        """
    )
    op.execute(
        "CREATE TRIGGER uploads_keep_file BEFORE UPDATE ON uploads "
        "FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_upload_change()"
    )


def downgrade() -> None:
    # Undoing the first migration means dropping every upload and raw row: the one thing
    # this system must never do (NN-7). A development database is reset by recreating it.
    raise NotImplementedError("0001_lineage has no downgrade: it would delete every upload and raw row (NN-7)")
