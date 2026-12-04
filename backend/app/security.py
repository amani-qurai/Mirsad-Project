"""Passwords and session tokens (M-007, D-030). Pure: values in, values out, no I/O.

scrypt from the standard library (RFC 7914), so no new dependency carries the most
sensitive code in the system. A stored hash names its parameters, so they can be raised
later without breaking the hashes already stored.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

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
