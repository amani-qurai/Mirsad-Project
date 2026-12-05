"""Passwords, session tokens and failed sign-ins (M-007, D-030, M-026). No I/O.

scrypt from the standard library (RFC 7914), so no new dependency carries the most
sensitive code in the system. A stored hash names its parameters, so they can be raised
later without breaking the hashes already stored.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import secrets
import threading
from collections import defaultdict, deque
from collections.abc import Callable

from app.config import SCRYPT_AT_ONCE

# OWASP's scrypt minimum is N=2^17, r=8, p=1: 128 MiB of memory per hash (128·N·r bytes).
N, R, P = 2**17, 8, 1
_MAXMEM = 256 * 1024 * 1024
MIN_PASSWORD_LENGTH = 12


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, maxmem=_MAXMEM, dklen=32)
    return f"scrypt${N}${R}${P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        computed = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                                  maxmem=_MAXMEM, dklen=len(digest) // 2)
    except ValueError:
        return False
    return hmac.compare_digest(computed.hex(), digest)


# Checked against when the username is unknown, so a wrong username and a wrong password
# take the same time and give the same answer.
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def new_token() -> str:
    """The session token: 256 random bits. Only its hash is stored."""
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ── Failed sign-ins (M-026) ─────────────────────────────────────────────────────────


class LoginThrottle:
    """Counts failed sign-ins per account, in this process. After ``limit`` within
    ``window``, the account is refused until the oldest of them is older than the window,
    without any password work done. Two accounts and one API process (D-030): a table in
    memory is enough, and a restart forgets, which is the safe direction for Rania."""

    def __init__(self, limit: int, window: dt.timedelta, clock: Callable[[], dt.datetime] | None = None) -> None:
        self.limit, self.window = limit, window
        self.clock = clock or (lambda: dt.datetime.now(dt.UTC))
        self._failures: dict[str, deque[dt.datetime]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _recent(self, username: str) -> deque[dt.datetime]:
        times, now = self._failures[username], self.clock()
        while times and now - times[0] >= self.window:
            times.popleft()
        return times

    def wait(self, username: str) -> dt.timedelta | None:
        """How long until this account may try again, or None: it may now."""
        with self._lock:
            times = self._recent(username)
            if len(times) < self.limit:
                return None
            return times[0] + self.window - self.clock()

    def failed(self, username: str) -> None:
        with self._lock:
            self._recent(username).append(self.clock())

    def succeeded(self, username: str) -> None:
        with self._lock:
            self._failures.pop(username, None)


# Each scrypt check holds 128 MiB; this many at once, the rest wait their turn.
SCRYPT_SLOTS = threading.BoundedSemaphore(SCRYPT_AT_ONCE)
