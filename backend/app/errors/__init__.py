"""The error-code catalogue — the only source of API error strings (NN-6).

The server never returns prose. It returns a code and structured context; the
frontend renders ``t('errors.<CODE>', context)`` from ``ar.json`` / ``en.json``.

Codes are added here only when something in the code actually raises them, and
each one ships with its message in both locales in the same commit. The design
intent for the full set is in
``.claude/skills/mirsad-conventions/references/error-codes.md``.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    WARNING = "warning"    # usable, flagged
    HELD = "held"          # a human must decide before it is trusted
    REJECTED = "rejected"  # unusable; kept and listed with its reason


class ErrorCode(StrEnum):
    # ── File level ──────────────────────────────────────────────────────────
    FILE_FORMAT_UNSUPPORTED = "FILE_FORMAT_UNSUPPORTED"
    FILE_ENCODING_UNDETECTED = "FILE_ENCODING_UNDETECTED"
    FILE_DELIMITER_UNDETECTED = "FILE_DELIMITER_UNDETECTED"
    FILE_TABLE_AMBIGUOUS = "FILE_TABLE_AMBIGUOUS"
    FILE_EMPTY = "FILE_EMPTY"
    FILE_UNPACKS_TOO_LARGE = "FILE_UNPACKS_TOO_LARGE"
    FILE_HEADERS_UNRECOGNISED = "FILE_HEADERS_UNRECOGNISED"
    FILE_EXACT_DUPLICATE = "FILE_EXACT_DUPLICATE"
    # ── An upload the API could not accept (the file is not stored) ──────────
    UPLOAD_BRANCH_UNKNOWN = "UPLOAD_BRANCH_UNKNOWN"
    UPLOAD_BRANCH_MISMATCH = "UPLOAD_BRANCH_MISMATCH"
    UPLOAD_TOO_LARGE = "UPLOAD_TOO_LARGE"
    UPLOAD_NOT_FOUND = "UPLOAD_NOT_FOUND"
    WEEK_NOT_FOUND = "WEEK_NOT_FOUND"
    RANGE_INVALID = "RANGE_INVALID"
    CLOSURE_NOT_FOUND = "CLOSURE_NOT_FOUND"
    CLOSURE_ALREADY_WITHDRAWN = "CLOSURE_ALREADY_WITHDRAWN"
    # ── An answer the API could not take (nothing changed) ──────────────────
    QUESTION_NOT_OPEN = "QUESTION_NOT_OPEN"
    VAT_QUESTION_NOT_OPEN = "VAT_QUESTION_NOT_OPEN"
    DATE_FORMAT_QUESTION_NOT_OPEN = "DATE_FORMAT_QUESTION_NOT_OPEN"
    BRANCH_NOT_FOUND = "BRANCH_NOT_FOUND"
    PRODUCT_NOT_FOUND = "PRODUCT_NOT_FOUND"
    RESOLUTION_NOT_FOUND = "RESOLUTION_NOT_FOUND"
    RESOLUTION_ALREADY_REVERSED = "RESOLUTION_ALREADY_REVERSED"
    REQUEST_INVALID = "REQUEST_INVALID"
    # ── Signing in (M-007) ──────────────────────────────────────────────────
    AUTH_REQUIRED = "AUTH_REQUIRED"
    AUTH_INVALID = "AUTH_INVALID"
    AUTH_FORBIDDEN = "AUTH_FORBIDDEN"
    AUTH_TOO_MANY_ATTEMPTS = "AUTH_TOO_MANY_ATTEMPTS"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    # ── Row level ───────────────────────────────────────────────────────────
    ROW_MISSING_DATE = "ROW_MISSING_DATE"
    ROW_MISSING_AMOUNT = "ROW_MISSING_AMOUNT"
    ROW_MISSING_PRODUCT = "ROW_MISSING_PRODUCT"
    ROW_MISSING_QUANTITY = "ROW_MISSING_QUANTITY"
    ROW_AMOUNT_UNPARSEABLE = "ROW_AMOUNT_UNPARSEABLE"
    ROW_AMOUNT_AMBIGUOUS = "ROW_AMOUNT_AMBIGUOUS"
    ROW_QUANTITY_UNPARSEABLE = "ROW_QUANTITY_UNPARSEABLE"
    ROW_RETURN_SIGN_FLIPPED = "ROW_RETURN_SIGN_FLIPPED"
    FILE_NO_RETURNS = "FILE_NO_RETURNS"
    FILE_AMOUNTS_EX_VAT = "FILE_AMOUNTS_EX_VAT"
    FILE_VAT_ADDED = "FILE_VAT_ADDED"
    FILE_DISCOUNT_DEDUCTED = "FILE_DISCOUNT_DEDUCTED"
    ROW_DISCOUNT_UNPARSEABLE = "ROW_DISCOUNT_UNPARSEABLE"
    # ── Transactions ────────────────────────────────────────────────────────
    TXN_ID_MISSING = "TXN_ID_MISSING"
    TXN_ID_REUSED = "TXN_ID_REUSED"
    TXN_DUPLICATE_WITHIN_FILE = "TXN_DUPLICATE_WITHIN_FILE"
    TXN_DUPLICATE_IN_BRANCH = "TXN_DUPLICATE_IN_BRANCH"
    # ── Dates ───────────────────────────────────────────────────────────────
    ROW_DATE_UNPARSEABLE = "ROW_DATE_UNPARSEABLE"
    ROW_DATE_OUT_OF_RANGE = "ROW_DATE_OUT_OF_RANGE"
    DATE_FORMAT_AMBIGUOUS = "DATE_FORMAT_AMBIGUOUS"
    DATE_FORMAT_INFERRED = "DATE_FORMAT_INFERRED"
    FILE_DATE_FORMAT_CHANGED = "FILE_DATE_FORMAT_CHANGED"
    # ── Products ────────────────────────────────────────────────────────────
    PRODUCT_NEW = "PRODUCT_NEW"
    PRODUCT_MATCH_UNCONFIRMED = "PRODUCT_MATCH_UNCONFIRMED"
    PRODUCT_NAME_CONFLICT = "PRODUCT_NAME_CONFLICT"


SEVERITY: dict[ErrorCode, Severity] = {
    ErrorCode.FILE_FORMAT_UNSUPPORTED: Severity.REJECTED,
    ErrorCode.FILE_ENCODING_UNDETECTED: Severity.REJECTED,
    ErrorCode.FILE_DELIMITER_UNDETECTED: Severity.REJECTED,
    # A person can say which sheet or table holds the sales, so it is held.
    ErrorCode.FILE_TABLE_AMBIGUOUS: Severity.HELD,
    ErrorCode.FILE_EMPTY: Severity.REJECTED,
    # A zip that unpacks past UNPACKED_MAX_BYTES: refused unread, kept (M-026).
    ErrorCode.FILE_UNPACKS_TOO_LARGE: Severity.REJECTED,
    # A person says once what the column is, and the answer is remembered.
    ErrorCode.FILE_HEADERS_UNRECOGNISED: Severity.HELD,
    ErrorCode.FILE_EXACT_DUPLICATE: Severity.REJECTED,
    ErrorCode.ROW_MISSING_DATE: Severity.REJECTED,
    ErrorCode.ROW_MISSING_AMOUNT: Severity.REJECTED,
    # Counted in the branch total, left out of the product breakdown, and said so.
    ErrorCode.ROW_MISSING_PRODUCT: Severity.WARNING,
    ErrorCode.ROW_MISSING_QUANTITY: Severity.WARNING,
    ErrorCode.ROW_AMOUNT_UNPARSEABLE: Severity.REJECTED,
    # "1,500": one and a half, or fifteen hundred. A person decides (D-019).
    ErrorCode.ROW_AMOUNT_AMBIGUOUS: Severity.HELD,
    ErrorCode.ROW_QUANTITY_UNPARSEABLE: Severity.WARNING,
    # A positive RTN row read as the refund it is. Recorded so the correction is visible.
    ErrorCode.ROW_RETURN_SIGN_FLIPPED: Severity.WARNING,
    # Many sales, not one refund: returns are probably recorded elsewhere, or not at all.
    ErrorCode.FILE_NO_RETURNS: Severity.WARNING,
    # Pre-VAT amounts and no decision yet for this branch: held, not silently
    # multiplied (Imam's letter; D-021). One answer per branch releases every file.
    ErrorCode.FILE_AMOUNTS_EX_VAT: Severity.HELD,
    # The request is refused; nothing was stored, so there is nothing to hold or list.
    ErrorCode.UPLOAD_BRANCH_UNKNOWN: Severity.REJECTED,
    ErrorCode.UPLOAD_BRANCH_MISMATCH: Severity.REJECTED,
    ErrorCode.UPLOAD_TOO_LARGE: Severity.REJECTED,
    ErrorCode.UPLOAD_NOT_FOUND: Severity.REJECTED,
    ErrorCode.WEEK_NOT_FOUND: Severity.REJECTED,
    ErrorCode.RANGE_INVALID: Severity.REJECTED,
    ErrorCode.CLOSURE_NOT_FOUND: Severity.REJECTED,
    ErrorCode.CLOSURE_ALREADY_WITHDRAWN: Severity.REJECTED,
    ErrorCode.QUESTION_NOT_OPEN: Severity.REJECTED,
    ErrorCode.VAT_QUESTION_NOT_OPEN: Severity.REJECTED,
    ErrorCode.DATE_FORMAT_QUESTION_NOT_OPEN: Severity.REJECTED,
    ErrorCode.BRANCH_NOT_FOUND: Severity.REJECTED,
    ErrorCode.PRODUCT_NOT_FOUND: Severity.REJECTED,
    ErrorCode.RESOLUTION_NOT_FOUND: Severity.REJECTED,
    ErrorCode.RESOLUTION_ALREADY_REVERSED: Severity.REJECTED,
    ErrorCode.REQUEST_INVALID: Severity.REJECTED,
    ErrorCode.AUTH_REQUIRED: Severity.REJECTED,
    ErrorCode.AUTH_INVALID: Severity.REJECTED,
    ErrorCode.AUTH_FORBIDDEN: Severity.REJECTED,
    ErrorCode.AUTH_TOO_MANY_ATTEMPTS: Severity.REJECTED,
    ErrorCode.INTERNAL_ERROR: Severity.REJECTED,
    ErrorCode.FILE_VAT_ADDED: Severity.WARNING,
    # Jenin's amounts are before discount; the file's own discount column is deducted.
    ErrorCode.FILE_DISCOUNT_DEDUCTED: Severity.WARNING,
    ErrorCode.ROW_DISCOUNT_UNPARSEABLE: Severity.HELD,
    ErrorCode.TXN_ID_MISSING: Severity.WARNING,
    # Same id, different sale: the till restarted its numbering. Not a duplicate (D-013).
    ErrorCode.TXN_ID_REUSED: Severity.WARNING,
    # Same id and every cell identical: the same line exported twice.
    ErrorCode.TXN_DUPLICATE_WITHIN_FILE: Severity.REJECTED,
    # The same sale, every cell the same, in an earlier file of the branch: counted there,
    # kept here with the line it repeats (M-010, D-029).
    ErrorCode.TXN_DUPLICATE_IN_BRANCH: Severity.REJECTED,
    ErrorCode.ROW_DATE_UNPARSEABLE: Severity.REJECTED,
    # Parses, but not inside the week the file covers: a person decides.
    ErrorCode.ROW_DATE_OUT_OF_RANGE: Severity.HELD,
    # Day/month order undecidable. Never guessed (AC-6).
    ErrorCode.DATE_FORMAT_AMBIGUOUS: Severity.HELD,
    ErrorCode.DATE_FORMAT_INFERRED: Severity.WARNING,
    # A branch's till changed how it writes dates. Loud by design: one
    # confirmation from a person releases the whole file.
    ErrorCode.FILE_DATE_FORMAT_CHANGED: Severity.HELD,
    # Recorded as a new canonical product rather than forced into a near one.
    ErrorCode.PRODUCT_NEW: Severity.WARNING,
    # Block one has no fuzzy scores: a spelling nobody has confirmed, with a
    # candidate product, waits for a person (D-018). Held from product figures only.
    ErrorCode.PRODUCT_MATCH_UNCONFIRMED: Severity.HELD,
    ErrorCode.PRODUCT_NAME_CONFLICT: Severity.HELD,
}

_RANK = {Severity.WARNING: 1, Severity.HELD: 2, Severity.REJECTED: 3}


def worst(severities: Iterable[Severity]) -> Severity | None:
    """The most serious severity in a set, or None if there is nothing to report."""
    return max(severities, key=_RANK.__getitem__, default=None)


class MirsadError(Exception):
    """An error that reaches the client as a code, never as a sentence."""

    def __init__(self, code: ErrorCode, context: dict[str, Any] | None = None) -> None:
        self.code = code
        self.context = dict(context or {})
        super().__init__(code.value)

    @property
    def severity(self) -> Severity:
        return SEVERITY[self.code]

    def to_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code.value, "context": self.context}}
