"""Password hashing, password policy, session and CSRF tokens."""
from __future__ import annotations

import hashlib
import re
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Argon2id with explicit, documented parameters (OWASP-recommended ballpark).
_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # 64 MiB
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

_COMMON_PASSWORDS = {
    "password123", "password1234", "1234567890", "qwertyuiop", "letmein123",
    "welcome12345", "admin123456", "iloveyou123", "changeme123", "frostcare123",
}


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def validate_password(password: str, *, email: str | None = None, full_name: str | None = None) -> list[str]:
    """Return a list of human-readable problems; empty means acceptable."""
    problems: list[str] = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        problems.append(f"Password must be at most {MAX_PASSWORD_LENGTH} characters.")
    if not re.search(r"[A-Za-z]", password):
        problems.append("Password must contain at least one letter.")
    if not re.search(r"\d", password):
        problems.append("Password must contain at least one digit.")
    if password.lower() in _COMMON_PASSWORDS:
        problems.append("That password is too common; choose another.")
    if email and password.lower() == email.lower():
        problems.append("Password must not be your email address.")
    if email and password.lower() == email.split("@")[0].lower():
        problems.append("Password must not be your email name.")
    if full_name and password.lower() == full_name.lower().replace(" ", ""):
        problems.append("Password must not be your name.")
    return problems


def new_session_token() -> tuple[str, str]:
    """Return (raw token for the cookie, sha256 hash for storage)."""
    raw = secrets.token_urlsafe(32)
    return raw, token_hash(raw)


def new_csrf_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(24)
    return raw, token_hash(raw)


def token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
