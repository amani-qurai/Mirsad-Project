"""Migration 7: who is signed in, and who did what (M-007, D-030).

- users: the people who sign in. Block one has two roles (PROJECT-PLAN §7.1): ``owner``
  (Suha: reads everything) and ``resolver`` (Rania, "and only Rania": uploads and answers).
  The read-only guest comes in block two. A user is never deleted and keeps their
  username, because answers name them by it for ever (ANSWERS.md §8: "who decided what
  and when"); a user who leaves is disabled.
- sessions: a sign-in. Only the SHA-256 of the token is stored; the token itself lives in
  the browser's cookie and nowhere else.
- uploads.uploaded_by: who sent the file (D-026 left it to this task). Set once, kept.

Passwords are never in the repository (NN-11): accounts are made with
``python -m app.manage create-user``, which reads the password from the terminal.

No downgrade: it would drop the names on every answer's record.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('username', sa.Text(), nullable=False),
    sa.Column('display_name', sa.Text(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('password_hash', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('disabled_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("role IN ('owner', 'resolver')", name=op.f('ck_users_role')),
    sa.CheckConstraint("username ~ '^[a-z][a-z0-9._-]{1,31}$'", name=op.f('ck_users_username_format')),
    sa.CheckConstraint('length(btrim(display_name)) > 0', name=op.f('ck_users_display_name')),
    sa.CheckConstraint("password_hash LIKE 'scrypt$%'", name=op.f('ck_users_password_hashed')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('username', name=op.f('uq_users_username'))
    )
    op.create_table('sessions',
    sa.Column('token_hash', sa.Text(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name=op.f('ck_sessions_token_hash_hex')),
    sa.CheckConstraint('expires_at > created_at', name=op.f('ck_sessions_expires_after_created')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sessions_user_id_users'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('token_hash', name=op.f('pk_sessions'))
    )
    op.create_index(op.f('ix_sessions_user_id'), 'sessions', ['user_id'], unique=False)
    op.add_column('uploads', sa.Column('uploaded_by', sa.Text(), nullable=True))

    # A user is never deleted, and keeps the username answers are recorded under.
    op.execute("CREATE TRIGGER users_no_delete BEFORE DELETE ON users FOR EACH ROW EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute("CREATE TRIGGER users_no_truncate BEFORE TRUNCATE ON users FOR EACH STATEMENT EXECUTE FUNCTION mirsad_refuse_delete()")
    op.execute(
        """
        CREATE FUNCTION mirsad_username_kept() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.username IS DISTINCT FROM OLD.username OR NEW.id IS DISTINCT FROM OLD.id THEN
                RAISE EXCEPTION 'mirsad: a user keeps their username; answers are recorded under it'
                    USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN NEW;
        END $$;
        """
    )
    op.execute("CREATE TRIGGER users_keep_username BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION mirsad_username_kept()")

    # Who sent a file is kept with the file, like its name and branch (NN-7).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION mirsad_refuse_upload_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.content IS DISTINCT FROM OLD.content OR NEW.sha256 IS DISTINCT FROM OLD.sha256
               OR NEW.size_bytes IS DISTINCT FROM OLD.size_bytes OR NEW.file_name IS DISTINCT FROM OLD.file_name
               OR NEW.branch_id IS DISTINCT FROM OLD.branch_id
               OR NEW.uploaded_by IS DISTINCT FROM OLD.uploaded_by THEN
                RAISE EXCEPTION 'mirsad: an upload keeps its file, name, branch and sender (NN-7)'
                    USING ERRCODE = 'restrict_violation';
            END IF;
            RETURN NEW;
        END $$;
        """
    )


def downgrade() -> None:
    raise NotImplementedError("0007 has no downgrade: it would drop the names on every answer's record")
