"""Migration 2: an upload's processing state, and the product catalogue between uploads (M-008).

- uploads.status: received → processing → read | failed. "failed" means the job broke,
  not the file: a file that cannot be read is "read", with its file-level finding.
- uploads.detected_format may be empty: a file is stored the moment it arrives, before it
  is read, and a file in a format we do not read is still kept (NN-7), with its finding.
- uploads.date_order: how the file wrote dates, so the next file of the same branch can
  be compared with it (FILE_DATE_FORMAT_CHANGED, D-016).
- A copy of a file is a copy of the same branch's same bytes, at an earlier upload, and
  each branch's bytes have one read original (D-008). The lowest id is the original,
  whatever order the files are read in; the schema refuses two originals.
- The catalogue (app.domain.matching.Catalogue) is pure and in memory while a file is read;
  these tables keep it between files, so «شاي» this week is the same product as last week
  (D-018, D-026).

No downgrade: the catalogue holds a person's answers, and AC-4 says an answer is given once.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('code_owners',
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_code_owners_product_id_products'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('code', name=op.f('pk_code_owners'))
    )
    op.create_index(op.f('ix_code_owners_product_id'), 'code_owners', ['product_id'], unique=False)
    op.create_table('pending_matches',
    sa.Column('key', sa.Text(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_pending_matches_product_id_products'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('key', 'product_id', name=op.f('pk_pending_matches'))
    )
    op.create_table('product_codes',
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_product_codes_product_id_products'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('product_id', 'code', name=op.f('pk_product_codes'))
    )
    op.create_table('product_keys',
    sa.Column('key', sa.Text(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_product_keys_product_id_products'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_product_keys'))
    )
    op.create_index(op.f('ix_product_keys_product_id'), 'product_keys', ['product_id'], unique=False)
    op.create_table('product_spellings',
    sa.Column('spelling', sa.Text(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_product_spellings_product_id_products'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('spelling', name=op.f('pk_product_spellings'))
    )
    op.create_index(op.f('ix_product_spellings_product_id'), 'product_spellings', ['product_id'], unique=False)
    op.add_column('uploads', sa.Column('status', sa.Text(), server_default=sa.text("'received'"), nullable=False))
    op.add_column('uploads', sa.Column('date_order', sa.Text(), nullable=True))
    op.add_column('uploads', sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True))
    op.alter_column("uploads", "detected_format", nullable=True)
    op.drop_constraint(op.f("ck_uploads_detected_format"), "uploads", type_="check")
    op.create_check_constraint(
        "detected_format", "uploads", "detected_format IS NULL OR detected_format IN ('xlsx', 'csv', 'docx')"
    )
    op.create_check_constraint(
        "status", "uploads", "status IN ('received', 'processing', 'read', 'failed')"
    )
    op.create_check_constraint(
        "date_order", "uploads", "date_order IS NULL OR date_order IN ('DMY', 'MDY', 'YMD', 'TEXT')"
    )

    # D-008 in the schema: two uploads of the same bytes, read in either order, can never
    # both be counted (Imam's review of #15).
    op.create_unique_constraint(op.f("uq_uploads_id_branch_id_sha256"), "uploads", ["id", "branch_id", "sha256"])
    op.drop_constraint(op.f("fk_uploads_duplicate_of_upload_id_uploads"), "uploads", type_="foreignkey")
    op.create_foreign_key(
        op.f("fk_uploads_duplicate_of_upload_id_uploads"), "uploads", "uploads",
        ["duplicate_of_upload_id", "branch_id", "sha256"], ["id", "branch_id", "sha256"], ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "duplicate_of_earlier", "uploads", "duplicate_of_upload_id IS NULL OR duplicate_of_upload_id < id"
    )
    op.create_index(
        op.f("uq_uploads_one_read_original"), "uploads", ["branch_id", "sha256"], unique=True,
        postgresql_where=sa.text("status = 'read' AND duplicate_of_upload_id IS NULL"),
    )


def downgrade() -> None:
    # The catalogue holds a person's answers; dropping it would make her answer again (AC-4).
    raise NotImplementedError("0002 has no downgrade: it would drop the product catalogue")
