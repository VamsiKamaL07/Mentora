"""Unit tests for Mentora authentication, password hashing, and validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from auth.authentication import LocalSQLiteAuthService
from auth.database import DatabaseManager
from auth.security import hash_password, verify_password


@pytest.fixture()
def auth_service_fixture(tmp_path: Path) -> LocalSQLiteAuthService:
    """Create an isolated AuthService backed by a temporary SQLite DB."""
    db_file = tmp_path / "test_auth.db"
    manager = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    manager.init_db()
    return LocalSQLiteAuthService(database=manager)


def test_password_hashing_and_verification() -> None:
    plain = "MentoraPass2026"
    hashed = hash_password(plain, rounds=4)

    assert hashed != plain
    assert hashed.startswith("$2")
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPass2026", hashed) is False
    assert verify_password(plain, "not-a-valid-bcrypt-hash") is False


def test_signup_success_and_login_flow(
    auth_service_fixture: LocalSQLiteAuthService,
) -> None:
    signup_result = auth_service_fixture.register_user(
        full_name="Ananya Rao",
        email="Ananya.Rao@University.edu",
        password="Learn2026!",
        confirm_password="Learn2026!",
        accepted_terms=True,
    )
    assert signup_result.success is True
    assert signup_result.user is not None
    assert signup_result.user.email == "ananya.rao@university.edu"
    assert signup_result.user.full_name == "Ananya Rao"

    login_ok = auth_service_fixture.authenticate_user(
        email="ananya.rao@university.edu",
        password="Learn2026!",
    )
    assert login_ok.success is True
    assert login_ok.user is not None
    assert login_ok.user.last_login_at is not None


def test_duplicate_email_registration_prevented(
    auth_service_fixture: LocalSQLiteAuthService,
) -> None:
    first = auth_service_fixture.register_user(
        full_name="Rohan Verma",
        email="rohan@college.edu",
        password="StudyPass99",
        confirm_password="StudyPass99",
        accepted_terms=True,
    )
    assert first.success is True

    duplicate = auth_service_fixture.register_user(
        full_name="Rohan Duplicate",
        email="ROHAN@COLLEGE.EDU",
        password="StudyPass99",
        confirm_password="StudyPass99",
        accepted_terms=True,
    )
    assert duplicate.success is False
    assert duplicate.error_code == "duplicate_email"


def test_invalid_login_rejected(
    auth_service_fixture: LocalSQLiteAuthService,
) -> None:
    auth_service_fixture.register_user(
        full_name="Kavya Nair",
        email="kavya@college.edu",
        password="StrongPass1",
        confirm_password="StrongPass1",
        accepted_terms=True,
    )

    wrong_pw = auth_service_fixture.authenticate_user("kavya@college.edu", "Wrong1234")
    assert wrong_pw.success is False
    assert wrong_pw.error_code == "invalid_credentials"

    unknown_email = auth_service_fixture.authenticate_user(
        "nobody@college.edu", "StrongPass1"
    )
    assert unknown_email.success is False
    assert unknown_email.error_code == "invalid_credentials"


def test_signup_validation_rules(
    auth_service_fixture: LocalSQLiteAuthService,
) -> None:
    bad_email = auth_service_fixture.register_user(
        full_name="Test Student",
        email="not-an-email",
        password="ValidPass1",
        confirm_password="ValidPass1",
        accepted_terms=True,
    )
    assert bad_email.success is False
    assert bad_email.error_code == "invalid_email"

    weak_pw = auth_service_fixture.register_user(
        full_name="Test Student",
        email="valid@student.edu",
        password="short",
        confirm_password="short",
        accepted_terms=True,
    )
    assert weak_pw.success is False
    assert weak_pw.error_code == "invalid_password"

    mismatch = auth_service_fixture.register_user(
        full_name="Test Student",
        email="valid@student.edu",
        password="ValidPass1",
        confirm_password="ValidPass2",
        accepted_terms=True,
    )
    assert mismatch.success is False
    assert mismatch.error_code == "password_mismatch"

    no_terms = auth_service_fixture.register_user(
        full_name="Test Student",
        email="valid@student.edu",
        password="ValidPass1",
        confirm_password="ValidPass1",
        accepted_terms=False,
    )
    assert no_terms.success is False
    assert no_terms.error_code == "terms_not_accepted"


def test_profile_update_and_document_stats(
    auth_service_fixture: LocalSQLiteAuthService,
) -> None:
    created = auth_service_fixture.register_user(
        full_name="Devansh Gupta",
        email="devansh@college.edu",
        password="ValidPass1",
        confirm_password="ValidPass1",
        accepted_terms=True,
    )
    assert created.user is not None

    updated = auth_service_fixture.update_user_profile(
        user_id=created.user.id,
        full_name="Devansh K. Gupta",
        notifications_enabled=False,
        study_reminders_enabled=True,
    )
    assert updated.success is True
    assert updated.user is not None
    assert updated.user.full_name == "Devansh K. Gupta"
    assert updated.user.notifications_enabled is False
    assert updated.user.study_reminders_enabled is True

    total_docs, recent_docs = auth_service_fixture.get_user_document_stats(
        created.user.id
    )
    assert total_docs == 0
    assert recent_docs == []
