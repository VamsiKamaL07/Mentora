"""Modular authentication and user profile service for Mentora."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Protocol

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from auth.database import DatabaseManager, db_manager
from auth.models import Document, User, utc_now
from auth.security import hash_password, verify_password
from utils.validators import (
    normalize_email,
    validate_email,
    validate_full_name,
    validate_password,
    validate_password_match,
)

logger = logging.getLogger("mentora.auth")


@dataclass(frozen=True)
class UserDTO:
    """Safe user representation exposed to the UI layer (excludes password hashes)."""

    id: int
    full_name: str
    email: str
    notifications_enabled: bool
    study_reminders_enabled: bool
    onboarding_dismissed: bool = False
    created_at: datetime = None  # type: ignore[assignment]
    last_login_at: Optional[datetime] = None


@dataclass(frozen=True)
class DocumentSummaryDTO:
    """Lightweight metadata for a student's document displayed on the dashboard."""

    id: int
    title: str
    filename: str
    page_count: int
    chunk_count: int
    file_size: int
    processing_status: str
    created_at: datetime
    last_viewed_at: Optional[datetime]


@dataclass(frozen=True)
class AuthResult:
    """Consistent response object for authentication and profile operations."""

    success: bool
    message: str
    user: Optional[UserDTO] = None
    error_code: Optional[str] = None


class AuthProvider(Protocol):
    """Protocol defining the auth contract so cloud providers can replace SQLite later."""

    def register_user(
        self,
        full_name: str,
        email: str,
        password: str,
        confirm_password: str,
        accepted_terms: bool,
    ) -> AuthResult: ...

    def authenticate_user(self, email: str, password: str) -> AuthResult: ...

    def get_user_by_id(self, user_id: int) -> Optional[UserDTO]: ...


def _to_user_dto(user: User) -> UserDTO:
    """Convert an ORM User entity into a safe UserDTO."""
    return UserDTO(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        notifications_enabled=user.notifications_enabled,
        study_reminders_enabled=user.study_reminders_enabled,
        onboarding_dismissed=bool(getattr(user, "onboarding_dismissed", False)),
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


class LocalSQLiteAuthService:
    """Local MVP authentication service backed by SQLite, SQLAlchemy, and bcrypt."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self.db = database or db_manager

    def register_user(
        self,
        full_name: str,
        email: str,
        password: str,
        confirm_password: str,
        accepted_terms: bool,
    ) -> AuthResult:
        """Validate inputs, enforce unique email, hash password, and create a user."""
        name_check = validate_full_name(full_name)
        if not name_check.is_valid:
            return AuthResult(False, name_check.message, error_code="invalid_name")

        email_check = validate_email(email)
        if not email_check.is_valid:
            return AuthResult(False, email_check.message, error_code="invalid_email")

        password_check = validate_password(password)
        if not password_check.is_valid:
            return AuthResult(
                False, password_check.message, error_code="invalid_password"
            )

        match_check = validate_password_match(password, confirm_password)
        if not match_check.is_valid:
            return AuthResult(
                False, match_check.message, error_code="password_mismatch"
            )

        if not accepted_terms:
            return AuthResult(
                False,
                "Please accept the Terms of Service and Privacy Notice to continue.",
                error_code="terms_not_accepted",
            )

        normalized_email = email_check.normalized_value
        cleaned_name = name_check.normalized_value

        try:
            with self.db.session_scope() as session:
                existing = session.scalar(
                    select(User).where(User.email == normalized_email)
                )
                if existing is not None:
                    return AuthResult(
                        False,
                        "An account with this email already exists. Please log in instead.",
                        error_code="duplicate_email",
                    )

                new_user = User(
                    full_name=cleaned_name,
                    email=normalized_email,
                    password_hash=hash_password(password),
                    last_login_at=utc_now(),
                )
                session.add(new_user)
                session.flush()
                dto = _to_user_dto(new_user)

            logger.info("Registered new Mentora user id=%s", dto.id)
            return AuthResult(
                True,
                "Your Mentora account is ready. Welcome aboard!",
                user=dto,
            )
        except IntegrityError:
            logger.warning("Duplicate email registration prevented for %s", normalized_email)
            return AuthResult(
                False,
                "An account with this email already exists. Please log in instead.",
                error_code="duplicate_email",
            )
        except SQLAlchemyError as exc:
            logger.exception("Database error during registration: %s", exc)
            return AuthResult(
                False,
                "We could not create your account right now. Please try again.",
                error_code="database_error",
            )

    def authenticate_user(self, email: str, password: str) -> AuthResult:
        """Verify student credentials and update last login timestamp."""
        email_check = validate_email(email)
        if not email_check.is_valid:
            return AuthResult(False, email_check.message, error_code="invalid_email")

        if not password:
            return AuthResult(
                False, "Please enter your password.", error_code="missing_password"
            )

        normalized_email = normalize_email(email)
        invalid_msg = (
            "Invalid email or password. Please check your credentials and try again."
        )

        try:
            with self.db.session_scope() as session:
                user = session.scalar(
                    select(User).where(User.email == normalized_email)
                )
                if user is None or not user.is_active:
                    return AuthResult(False, invalid_msg, error_code="invalid_credentials")

                if not verify_password(password, user.password_hash):
                    return AuthResult(False, invalid_msg, error_code="invalid_credentials")

                user.last_login_at = utc_now()
                session.flush()
                dto = _to_user_dto(user)

            logger.info("Authenticated user id=%s", dto.id)
            return AuthResult(True, "Welcome back to Mentora!", user=dto)
        except SQLAlchemyError as exc:
            logger.exception("Database error during authentication: %s", exc)
            return AuthResult(
                False,
                "Unable to sign in right now due to a temporary storage error.",
                error_code="database_error",
            )

    def get_user_by_id(self, user_id: int) -> Optional[UserDTO]:
        """Fetch an active user profile by primary key."""
        try:
            with self.db.session_scope() as session:
                user = session.get(User, user_id)
                if user is None or not user.is_active:
                    return None
                return _to_user_dto(user)
        except SQLAlchemyError as exc:
            logger.exception("Failed to fetch user id=%s: %s", user_id, exc)
            return None

    def update_user_profile(
        self,
        user_id: int,
        full_name: str,
        notifications_enabled: bool | None = None,
        study_reminders_enabled: bool | None = None,
    ) -> AuthResult:
        """Update display name and notification preferences for an authenticated user."""
        name_check = validate_full_name(full_name)
        if not name_check.is_valid:
            return AuthResult(False, name_check.message, error_code="invalid_name")

        try:
            with self.db.session_scope() as session:
                user = session.get(User, user_id)
                if user is None or not user.is_active:
                    return AuthResult(
                        False, "User account not found.", error_code="user_not_found"
                    )

                user.full_name = name_check.normalized_value
                if notifications_enabled is not None:
                    user.notifications_enabled = notifications_enabled
                if study_reminders_enabled is not None:
                    user.study_reminders_enabled = study_reminders_enabled
                user.updated_at = utc_now()
                session.flush()
                dto = _to_user_dto(user)

            logger.info("Updated profile for user id=%s", user_id)
            return AuthResult(
                True, "Your profile settings have been saved.", user=dto
            )
        except SQLAlchemyError as exc:
            logger.exception("Failed to update user id=%s: %s", user_id, exc)
            return AuthResult(
                False,
                "Could not save changes right now. Please try again.",
                error_code="database_error",
            )

    def set_onboarding_dismissed(self, user_id: int, dismissed: bool = True) -> bool:
        """Persist onboarding dismissal state so returning students are not prompted repeatedly."""
        try:
            with self.db.session_scope() as session:
                user = session.get(User, user_id)
                if user is None:
                    return False
                user.onboarding_dismissed = bool(dismissed)
                user.updated_at = utc_now()
            return True
        except SQLAlchemyError as exc:
            logger.exception("Failed to persist onboarding state for user id=%s: %s", user_id, exc)
            return False

    def get_user_document_stats(
        self, user_id: int, recent_limit: int = 4
    ) -> tuple[int, list[DocumentSummaryDTO]]:
        """Return total uploaded PDF count and recent documents for a user."""
        try:
            with self.db.session_scope() as session:
                total = session.scalar(
                    select(func.count(Document.id)).where(Document.user_id == user_id)
                )
                rows = session.scalars(
                    select(Document)
                    .where(Document.user_id == user_id)
                    .order_by(
                        Document.last_viewed_at.desc().nullslast(),
                        Document.created_at.desc(),
                    )
                    .limit(recent_limit)
                ).all()
                recent = [
                    DocumentSummaryDTO(
                        id=doc.id,
                        title=doc.title,
                        filename=doc.original_filename,
                        page_count=doc.page_count,
                        chunk_count=doc.chunk_count,
                        file_size=doc.file_size,
                        processing_status=doc.processing_status,
                        created_at=doc.created_at,
                        last_viewed_at=doc.last_viewed_at,
                    )
                    for doc in rows
                ]
                return int(total or 0), recent
        except SQLAlchemyError as exc:
            logger.exception("Failed to fetch document stats for user id=%s: %s", user_id, exc)
            return 0, []


auth_service = LocalSQLiteAuthService()
