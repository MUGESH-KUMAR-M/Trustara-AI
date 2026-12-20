"""
Password hashing (M2-03): Argon2id (m=64 MiB, t=3, p=1). Legacy bcrypt hashes
are still accepted and transparently upgraded on the next successful login.
No truncation: the full password is hashed (bcrypt's 72-byte cut was legacy only).
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_LENGTH = 12
MAX_LENGTH = 256

_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=1)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str | None) -> tuple[bool, str | None]:
    """Return (matches, upgraded_hash). `upgraded_hash` is set when the stored
    hash is legacy or uses outdated parameters and should be replaced."""
    if not stored_hash:
        return False, None
    if stored_hash.startswith("$argon2"):
        try:
            _hasher.verify(stored_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False, None
        return True, (hash_password(password) if _hasher.check_needs_rehash(stored_hash) else None)
    if stored_hash.startswith(("$2a$", "$2b$", "$2y$")):
        import bcrypt

        # Legacy accounts were hashed with bcrypt after truncating to 72 bytes.
        candidate = password.encode("utf-8")[:72]
        try:
            ok = bcrypt.checkpw(candidate, stored_hash.encode("utf-8"))
        except ValueError:
            return False, None
        return ok, (hash_password(password) if ok else None)
    return False, None


# A real hash of a random string: verifying against it when the account does
# not exist keeps response timing the same for known and unknown emails.
DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")
