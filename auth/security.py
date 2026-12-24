"""Password hashing and verification using bcrypt."""

from __future__ import annotations

import logging

import bcrypt

from core.config import settings

logger = logging.getLogger("mentora.security")


def hash_password(plain_password: str, rounds: int | None = None) -> str:
    """Hash a plaintext password using salted bcrypt."""
    if not plain_password:
        raise ValueError("Password cannot be empty.")

    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("Password exceeds bcrypt 72-byte maximum length.")

    work_factor = rounds if rounds is not None else settings.bcrypt_rounds
    salt = bcrypt.gensalt(rounds=work_factor)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False

    try:
        password_bytes = plain_password.encode("utf-8")
        if len(password_bytes) > 72:
            return False
        return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        logger.warning("Password verification failed due to malformed hash: %s", exc)
        return False
