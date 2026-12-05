"""Values that belong in configuration, not in code (CLAUDE.md: never a literal).

Read once here, so a change is one edit, reviewed in one place.
"""

from __future__ import annotations

import os
from decimal import Decimal

# Every branch trades on Hebron time (PROJECT-PLAN §1.9). A sale's day is the day on the
# branch's own clock: a 23:30 sale is that evening's, and a time sent in UTC is moved to
# Hebron before its day is taken (M-033, D-033). All eleven branches share it; a branch
# elsewhere would need its own, and nothing here assumes otherwise silently.
TIME_ZONE = "Asia/Hebron"

# The trading week runs Saturday to Thursday; Friday is closed at every branch (CLAUDE.md).
# Python's weekday numbers: Monday is 0, Friday is 4. A branch's own schedule (Ramallah's
# Sunday morning, Hebron's early Thursday) is M-030's, and will be data, not this.
CLOSED_WEEKDAYS = (4,)

# The standard day: 09:00 to 20:00, eleven hours, six days a week, 66 hours (CLIENT-REPLY-003).
# What a branch's own hours are measured against, never what its figures are adjusted by
# (PROJECT-PLAN §1.13: "Adjusting is not the remedy for a hidden handicap. Declaring is.").
STANDARD_DAY_HOURS = Decimal("11")

# Palestinian VAT. Used only to *suggest* the correction for a branch whose
# amounts are pre-VAT; the correction itself is a person's decision (D-021).
VAT_RATE = Decimal("0.16")

MONEY_PLACES = Decimal("0.01")

# A weekly branch file is well under 1 MB; anything this large is not one (UPLOAD_TOO_LARGE).
UPLOAD_MAX_BYTES = 20 * 1024 * 1024
# An xlsx or docx is a zip: a small file can unpack to gigabytes ("a zip bomb"). A week's
# real export unpacks to well under 2 MB; past this it is refused unread (M-026).
UNPACKED_MAX_BYTES = 200 * 1024 * 1024

# Sign-in (M-007, D-030). A session lasts two weeks: Suha checks figures from her phone
# while travelling, and signing in every day is how a password ends up on a sticky note.
SESSION_DAYS = 14
SESSION_COOKIE = "mirsad_session"
# Failed sign-ins (M-026): after this many for one account, that account cannot sign in
# until the window has passed. Each attempt costs 128 MiB of scrypt, so a flood of guesses is
# also a way to take the server down; at most SCRYPT_AT_ONCE are worked out together.
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_MINUTES = 15
SCRYPT_AT_ONCE = 2
# Secure cookies: sent over HTTPS only. Off only for a local http setup, by environment.
SECURE_COOKIES = os.environ.get("MIRSAD_INSECURE_COOKIES") != "1"

# Lines shown at a time when a figure is opened to its rows (M-021). A week of one branch
# is up to ~2,500 lines; the count and the sum always cover all of them, a page only shows.
LINES_PAGE_SIZE = 100
