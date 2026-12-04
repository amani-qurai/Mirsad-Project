"""The schema (M-003): lineage first, because F8 outranks every other force (ADR-0001 §2).

Every figure on the dashboard must trace back to the raw rows it came from. The chain is

    branches ← uploads ← raw_rows ← row_results → products
                    ↖ findings (on a row, or on the whole file)

and the database, not the application, keeps it intact (DECISIONS.md D-025):

- **Foreign keys everywhere, ON DELETE RESTRICT.** A row result points at its raw row
  and, through a composite key, at the same upload and branch, so a row cannot end up
  attributed to a branch other than its file's.
- **Nothing is deleted (NN-7).** Triggers in the migration refuse DELETE and TRUNCATE on
  uploads, raw rows, row results and findings, and refuse any change to what arrived:
  a raw row's cells and an upload's bytes.
- **Scope is a constraint, not a convention.** A row counted in totals has a date and an
  amount; in product figures it also has a product; in quantity figures, also a
  quantity. A rejected row counts nowhere.

The migration (``migrations/versions/0001_lineage.py``) is written by hand and is the
source of truth; these models describe the same tables for queries, and
``tests/db/test_schema.py`` fails if the two ever disagree.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    SmallInteger,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Stable constraint names, so a migration can name what it changes.
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

SEVERITIES = ("warning", "held", "rejected")  # app.errors.Severity
RETURN_CONVENTIONS = ("negative", "rtn_note")  # D-020
VAT_BASES = ("included", "excluded_held", "excluded_add_vat")  # D-021
RESOLUTION_KINDS = ("product", "vat", "date_format")  # D-027, D-028
ROLES = ("owner", "resolver")  # D-030; the read-only guest comes in block two
FORMATS = ("xlsx", "csv", "docx")  # app.pipeline.readers.table.Format
UPLOAD_STATUSES = ("received", "processing", "read", "failed")  # D-026
DATE_ORDERS = ("DMY", "MDY", "YMD", "TEXT")  # app.domain.dates.Order


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class Branch(Base):
    __tablename__ = "branches"
    __table_args__ = (
        CheckConstraint("closed_at IS NULL OR opened_at IS NULL OR closed_at >= opened_at", name="closed_after_opened"),
        CheckConstraint(f"return_convention IS NULL OR {_one_of('return_convention', RETURN_CONVENTIONS)}", name="return_convention"),
        CheckConstraint(_one_of("vat_basis", VAT_BASES), name="vat_basis"),
        # A rate exists exactly when a person decided to add VAT (D-021).
        CheckConstraint("(vat_basis = 'excluded_add_vat') = (vat_rate IS NOT NULL)", name="vat_rate_with_decision"),
        CheckConstraint("vat_rate IS NULL OR (vat_rate > 0 AND vat_rate < 1)", name="vat_rate_fraction"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)  # a stable ASCII key: "nablus"
    name: Mapped[str] = mapped_column(Text)  # as the client writes it
    opened_at: Mapped[dt.date | None] = mapped_column(Date)  # None: open before our records
    closed_at: Mapped[dt.date | None] = mapped_column(Date)
    return_convention: Mapped[str | None] = mapped_column(Text)  # None: not yet seen
    vat_basis: Mapped[str] = mapped_column(Text, server_default=text("'included'"))
    vat_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


UNVERIFIED_REASONS = ("hand_recorded",)  # D-034


class UnverifiedPeriod(Base):
    """A span of a branch's sales no till recorded (M-034, D-003): read, kept and shown,
    and never in a comparison, a ranking or a combined total."""

    __tablename__ = "unverified_periods"
    __table_args__ = (
        CheckConstraint(_one_of("reason", UNVERIFIED_REASONS), name="reason"),
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="ends_after_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True)
    starts_on: Mapped[dt.date] = mapped_column(Date)
    ends_on: Mapped[dt.date | None] = mapped_column(Date)  # None: still unverified
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TradingHours(Base):
    """When a branch is open on one weekday (M-030, D-038): the hours a figure was earned in.
    A branch's week is these rows; a weekday with none is closed. A change of hours is a new
    row from the day it starts (valid_from), and the old row gets its last day (valid_to):
    rows are never deleted, so last year's figures keep last year's hours."""

    __tablename__ = "trading_hours"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),  # Python's: Monday is 0
        CheckConstraint("closes > opens", name="closes_after_opens"),
        CheckConstraint("valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from", name="valid_to_after_from"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True)
    weekday: Mapped[int] = mapped_column(SmallInteger)
    opens: Mapped[dt.time] = mapped_column(Time)  # on the branch's own clock (Asia/Hebron)
    closes: Mapped[dt.time] = mapped_column(Time)
    valid_from: Mapped[dt.date | None] = mapped_column(Date)  # None: since before our records
    valid_to: Mapped[dt.date | None] = mapped_column(Date)  # None: still so
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


CLOSED_DAY_KINDS = ("holiday", "closure")  # D-039; closures added by a person are M-031's


class ClosedDay(Base):
    """Days a branch, or every branch, did not trade (M-032, D-039): a holiday, or a closure.
    Not a missing file: a day nobody could have sold on is not a day with no figures. A row
    with no branch applies to all eleven. ``every_year`` repeats it on the same dates."""

    __tablename__ = "closed_days"
    __table_args__ = (
        CheckConstraint(_one_of("kind", CLOSED_DAY_KINDS), name="kind"),
        CheckConstraint("ends_on >= starts_on", name="ends_after_start"),
        # A yearly span stays inside one year, so it can be moved to any year whole.
        CheckConstraint("NOT every_year OR EXTRACT(YEAR FROM ends_on) = EXTRACT(YEAR FROM starts_on)",
                        name="every_year_within_a_year"),
        CheckConstraint("(withdrawn_at IS NULL) = (withdrawn_by IS NULL)", name="withdrawn_with_who"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True)
    starts_on: Mapped[dt.date] = mapped_column(Date)
    ends_on: Mapped[dt.date] = mapped_column(Date)
    every_year: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    kind: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)  # as a person would say it: «عيد الميلاد»
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Who added it (M-031); None: from the client's own letters, in a migration.
    created_by: Mapped[str | None] = mapped_column(Text)
    # Taken back: the row stays, and the figures stop reading it (D-040).
    withdrawn_by: Mapped[str | None] = mapped_column(Text)
    withdrawn_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)  # the first spelling seen; a person may rename it
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Upload(Base):
    """One received file, with its bytes: it can always be read again (NN-7)."""

    __tablename__ = "uploads"
    __table_args__ = (
        UniqueConstraint("id", "branch_id", name="uq_uploads_id_branch_id"),
        CheckConstraint("size_bytes >= 0 AND octet_length(content) = size_bytes", name="size_matches_content"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_hex"),
        CheckConstraint(f"detected_format IS NULL OR {_one_of('detected_format', FORMATS)}", name="detected_format"),
        CheckConstraint("header IS NULL OR jsonb_typeof(header) = 'array'", name="header_array"),
        CheckConstraint("header_line IS NULL OR header_line >= 1", name="header_line_positive"),
        CheckConstraint("period_end IS NULL OR period_start IS NULL OR period_end >= period_start", name="period_order"),
        CheckConstraint("duplicate_of_upload_id IS NULL OR duplicate_of_upload_id <> id", name="not_own_duplicate"),
        Index("ix_uploads_branch_id_sha256", "branch_id", "sha256"),  # is this file already here?
        # D-008, in the schema (Imam's review of #15): a copy points at the same branch's same
        # bytes, at an earlier upload; and a branch's bytes are counted by one read original.
        UniqueConstraint("id", "branch_id", "sha256", name="uq_uploads_id_branch_id_sha256"),
        ForeignKeyConstraint(
            ["duplicate_of_upload_id", "branch_id", "sha256"], ["uploads.id", "uploads.branch_id", "uploads.sha256"],
            name="fk_uploads_duplicate_of_upload_id_uploads", ondelete="RESTRICT",
        ),
        CheckConstraint("duplicate_of_upload_id IS NULL OR duplicate_of_upload_id < id", name="duplicate_of_earlier"),
        Index("uq_uploads_one_read_original", "branch_id", "sha256", unique=True,
              postgresql_where=text("status = 'read' AND duplicate_of_upload_id IS NULL")),
        CheckConstraint(_one_of("status", UPLOAD_STATUSES), name="status"),
        CheckConstraint(f"date_order IS NULL OR {_one_of('date_order', DATE_ORDERS)}", name="date_order"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"))
    file_name: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(Text)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    declared_extension: Mapped[str] = mapped_column(Text)
    detected_format: Mapped[str | None] = mapped_column(Text)  # None: not read yet, or not a format we read
    encoding: Mapped[str | None] = mapped_column(Text)
    had_bom: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    delimiter: Mapped[str | None] = mapped_column(Text)
    container: Mapped[str | None] = mapped_column(Text)  # sheet name, or "table 1" in Word
    header: Mapped[list[Any] | None] = mapped_column(JSONB)
    header_line: Mapped[int | None] = mapped_column(Integer)
    period_start: Mapped[dt.date | None] = mapped_column(Date)  # the week the file covers (D-015)
    period_end: Mapped[dt.date | None] = mapped_column(Date)
    # Byte-identical to an earlier upload: kept, counted once (D-008).
    duplicate_of_upload_id: Mapped[int | None] = mapped_column(BigInteger)
    received_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # received → processing → read (rows stored, whatever they say) | failed (the job itself
    # broke; the file is kept and can be processed again). D-026.
    status: Mapped[str] = mapped_column(Text, server_default=text("'received'"))
    date_order: Mapped[str | None] = mapped_column(Text)  # how this file wrote dates (D-016)
    processed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[str | None] = mapped_column(Text)  # the username of who sent it (M-007)


class RawRow(Base):
    """A row exactly as the file presented it: cells as text or null, never cleaned."""

    __tablename__ = "raw_rows"
    __table_args__ = (
        UniqueConstraint("upload_id", "line", name="uq_raw_rows_upload_id_line"),
        UniqueConstraint("id", "upload_id", name="uq_raw_rows_id_upload_id"),
        CheckConstraint("line >= 1", name="line_positive"),
        CheckConstraint("jsonb_typeof(cells) = 'array'", name="cells_array"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("uploads.id", ondelete="RESTRICT"))
    line: Mapped[int] = mapped_column(Integer)  # where a person would look in the original file
    cells: Mapped[list[Any]] = mapped_column(JSONB)


class RowResult(Base):
    """What reading one raw row produced. Exactly one per raw row."""

    __tablename__ = "row_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["raw_row_id", "upload_id"], ["raw_rows.id", "raw_rows.upload_id"],
            name="fk_row_results_raw_row_upload", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["upload_id", "branch_id"], ["uploads.id", "uploads.branch_id"],
            name="fk_row_results_upload_branch", ondelete="RESTRICT",
        ),
        CheckConstraint(f"severity IS NULL OR {_one_of('severity', SEVERITIES)}", name="severity"),
        # Scope: each level needs the one before it, and the values it counts (validate._scope).
        CheckConstraint("NOT in_total OR (sale_date IS NOT NULL AND amount IS NOT NULL)", name="total_has_date_and_amount"),
        CheckConstraint("NOT in_product OR (in_total AND product_id IS NOT NULL)", name="product_needs_total_and_product"),
        CheckConstraint("NOT in_quantity OR (in_product AND quantity IS NOT NULL)", name="quantity_needs_product_and_quantity"),
        CheckConstraint("severity IS DISTINCT FROM 'rejected' OR NOT (in_total OR in_product OR in_quantity)", name="rejected_counts_nowhere"),
        # A refund is a negative amount, however the till wrote it (D-020).
        CheckConstraint("NOT is_return OR amount IS NULL OR amount <= 0", name="return_not_positive"),
        Index("ix_row_results_branch_id_sale_date", "branch_id", "sale_date"),  # totals by branch and period
        Index("ix_row_results_upload_id", "upload_id"),
        # One sale counts once in its branch, however many files repeat it (M-010, D-029).
        Index("uq_row_results_one_counted_sale", "branch_id", "content_hash", unique=True,
              postgresql_where=text("in_total AND txn_id IS NOT NULL")),
    )

    raw_row_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    upload_id: Mapped[int] = mapped_column(BigInteger)
    branch_id: Mapped[int] = mapped_column(Integer)
    severity: Mapped[str | None] = mapped_column(Text)  # the worst finding; None: clean
    in_total: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    in_product: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    in_quantity: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    sale_date: Mapped[dt.date | None] = mapped_column(Date)  # certain or inferred, never guessed
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))  # signed
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    is_return: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    # The raw row's fingerprint, every cell as it arrived; filled by the database (migration 6).
    content_hash: Mapped[str] = mapped_column(Text)
    txn_id: Mapped[str | None] = mapped_column(Text)  # as the till wrote it
    # The name and code as the till wrote them: what a product answer is matched against,
    # and what reversing one re-asks about (M-014, D-027).
    product_spelling: Mapped[str | None] = mapped_column(Text)
    product_code: Mapped[str | None] = mapped_column(Text)


class Finding(Base):
    """One reason code with its context, on a row or on the whole file."""

    __tablename__ = "findings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["raw_row_id", "upload_id"], ["raw_rows.id", "raw_rows.upload_id"],
            name="fk_findings_raw_row_upload", ondelete="RESTRICT",
        ),
        CheckConstraint(_one_of("severity", SEVERITIES), name="severity"),
        CheckConstraint("jsonb_typeof(context) = 'object'", name="context_object"),
        Index("ix_findings_upload_id", "upload_id"),
        Index("ix_findings_raw_row_id", "raw_row_id"),
        Index("ix_findings_code", "code"),  # the report groups by reason
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("uploads.id", ondelete="RESTRICT"))
    raw_row_id: Mapped[int | None] = mapped_column(BigInteger)  # None: about the whole file
    code: Mapped[str] = mapped_column(Text)  # an app.errors.ErrorCode
    severity: Mapped[str] = mapped_column(Text)
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # The answer that settled this finding. Open while null, or while that answer is reversed.
    resolution_id: Mapped[int | None] = mapped_column(ForeignKey("resolutions.id", ondelete="RESTRICT"), index=True)


# ── The product catalogue, kept between uploads (D-018, D-026) ──────────────────────
# app.domain.matching.Catalogue is pure and lives in memory while a file is read; these
# tables are where it waits between files. Product ids are the catalogue's own (1, 2, 3 …).


class ProductSpelling(Base):
    """A spelling known to belong to a product: exact match, rung 2 of the ladder."""

    __tablename__ = "product_spellings"

    spelling: Mapped[str] = mapped_column(Text, primary_key=True)  # exactly as written
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)


class ProductKey(Base):
    """A comparison key (domain/arabic) known to belong to a product: rung 3."""

    __tablename__ = "product_keys"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)


class ProductCode(Base):
    """A till code seen with a product. Evidence, never identity (M-012)."""

    __tablename__ = "product_codes"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), primary_key=True)
    code: Mapped[str] = mapped_column(Text, primary_key=True)


class CodeOwner(Base):
    """The product a code first arrived with: the candidate it suggests."""

    __tablename__ = "code_owners"

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)


class PendingMatch(Base):
    """A comparison key waiting for a person, and one of its candidate products."""

    __tablename__ = "pending_matches"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), primary_key=True)


class User(Base):
    """A person who signs in (M-007, D-030). Never deleted; keeps the username answers
    are recorded under. A user who leaves is disabled."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(_one_of("role", ROLES), name="role"),
        CheckConstraint("username ~ '^[a-z][a-z0-9._-]{1,31}$'", name="username_format"),
        CheckConstraint("length(btrim(display_name)) > 0", name="display_name"),
        CheckConstraint("password_hash LIKE 'scrypt$%'", name="password_hashed"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    disabled_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Session(Base):
    """A sign-in. The token is in the browser's cookie; only its SHA-256 is here."""

    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="token_hash_hex"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        Index("ix_sessions_user_id", "user_id"),
    )

    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Resolution(Base):
    """A person's answer, kept forever with who and when (ANSWERS.md §8, D-027).

    Reversing an answer does not delete it: the reversal is recorded on the same row, once.
    """

    __tablename__ = "resolutions"
    __table_args__ = (
        CheckConstraint("length(btrim(decided_by)) > 0", name="decided_by"),
        CheckConstraint("(reversed_at IS NULL) = (reversed_by IS NULL)", name="reversal_complete"),
        CheckConstraint("reversed_by IS NULL OR length(btrim(reversed_by)) > 0", name="reversed_by"),
        CheckConstraint("reversed_at IS NULL OR reversed_at >= decided_at", name="reversed_after_decided"),
        CheckConstraint(_one_of("kind", RESOLUTION_KINDS), name="kind"),
        CheckConstraint(
            "(kind = 'product' AND spelling IS NOT NULL AND product_id IS NOT NULL"
            " AND branch_id IS NULL AND upload_id IS NULL AND vat_rate IS NULL AND date_order IS NULL)"
            " OR (kind = 'vat' AND branch_id IS NOT NULL AND vat_rate IS NOT NULL"
            " AND spelling IS NULL AND product_code IS NULL AND product_id IS NULL AND NOT created_product"
            " AND upload_id IS NULL AND date_order IS NULL)"
            " OR (kind = 'date_format' AND upload_id IS NOT NULL"
            " AND spelling IS NULL AND product_code IS NULL AND product_id IS NULL AND NOT created_product"
            " AND branch_id IS NULL AND vat_rate IS NULL)",
            name="kind_columns",
        ),
        CheckConstraint("vat_rate IS NULL OR (vat_rate > 0 AND vat_rate < 1)", name="vat_rate_fraction"),
        CheckConstraint("date_order IS NULL OR date_order IN ('DMY', 'MDY', 'YMD', 'TEXT')", name="date_order"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # What was asked: a product, a branch's VAT, or a file's date format (M-016, D-028).
    kind: Mapped[str] = mapped_column(Text, server_default=text("'product'"))
    # product: this spelling (and, for a name/code conflict, with this code) …
    spelling: Mapped[str | None] = mapped_column(Text)
    product_code: Mapped[str | None] = mapped_column(Text)
    # … is this product. created_product: the answer was "a product we did not have".
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"))
    created_product: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # vat: add this rate to this branch's pre-VAT amounts.
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"))
    vat_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    # date_format: this file's way of writing dates (as read) is right.
    upload_id: Mapped[int | None] = mapped_column(ForeignKey("uploads.id", ondelete="RESTRICT"))
    date_order: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str] = mapped_column(Text)  # who, until M-007 brings logins
    decided_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reversed_by: Mapped[str | None] = mapped_column(Text)
    reversed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
