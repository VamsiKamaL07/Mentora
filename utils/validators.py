"""Input validation utilities with clear, student-friendly error messages."""

from __future__ import annotations

import re
from dataclasses import dataclass

from core.config import settings

EMAIL_REGEX = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


@dataclass(frozen=True)
class ValidationResult:
    """Structured result returned by field validators."""

    is_valid: bool
    message: str = ""
    normalized_value: str = ""


def normalize_email(email: str) -> str:
    """Trim whitespace and lowercase an email address."""
    return (email or "").strip().lower()


def validate_full_name(full_name: str) -> ValidationResult:
    """Validate a student's display name."""
    cleaned = " ".join((full_name or "").strip().split())
    if not cleaned:
        return ValidationResult(False, "Please enter your full name.")
    if len(cleaned) < 2:
        return ValidationResult(
            False, "Your name must be at least 2 characters long."
        )
    if len(cleaned) > 100:
        return ValidationResult(
            False, "Your name must be 100 characters or fewer."
        )
    return ValidationResult(True, normalized_value=cleaned)


def validate_email(email: str) -> ValidationResult:
    """Validate and normalize an email address."""
    cleaned = normalize_email(email)
    if not cleaned:
        return ValidationResult(False, "Please enter your email address.")
    if len(cleaned) > 255 or not EMAIL_REGEX.match(cleaned):
        return ValidationResult(
            False, "Please enter a valid email address (e.g., student@university.edu)."
        )
    return ValidationResult(True, normalized_value=cleaned)


def validate_password(
    password: str, min_length: int | None = None
) -> ValidationResult:
    """Validate password strength and bcrypt byte-length constraints."""
    required_length = min_length or settings.min_password_length
    raw = password or ""
    if not raw:
        return ValidationResult(False, "Please enter a password.")
    if len(raw) < required_length:
        return ValidationResult(
            False, f"Password must be at least {required_length} characters long."
        )
    if len(raw.encode("utf-8")) > 72:
        return ValidationResult(
            False, "Password must be 72 bytes or fewer."
        )
    if not any(ch.isalpha() for ch in raw) or not any(ch.isdigit() for ch in raw):
        return ValidationResult(
            False, "Password must include at least one letter and one number."
        )
    return ValidationResult(True, normalized_value=raw)


def validate_password_match(
    password: str, confirm_password: str
) -> ValidationResult:
    """Verify password confirmation matches the chosen password."""
    if not confirm_password:
        return ValidationResult(False, "Please confirm your password.")
    if password != confirm_password:
        return ValidationResult(
            False, "Passwords do not match. Please re-enter them."
        )
    return ValidationResult(True)
