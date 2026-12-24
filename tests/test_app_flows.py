"""End-to-end Streamlit UI flow tests using streamlit.testing.v1.AppTest."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select
from streamlit.testing.v1 import AppTest

import auth.authentication as auth_module
import auth.database as db_module
from auth.database import DatabaseManager
from auth.models import User


@pytest.fixture()
def isolated_app_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DatabaseManager:
    """Point Mentora's runtime database manager and auth service at a temp SQLite DB."""
    db_file = tmp_path / "app_e2e.db"
    test_manager = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    test_manager.init_db()

    monkeypatch.setattr(db_module, "db_manager", test_manager)
    monkeypatch.setattr(db_module, "init_db", test_manager.init_db)
    monkeypatch.setattr(auth_module.auth_service, "db", test_manager)
    return test_manager


def test_full_day1_user_journey(isolated_app_db: DatabaseManager) -> None:
    """Verify splash -> signup -> dashboard -> routing -> profile -> logout -> login."""
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(app_path, default_timeout=15)
    at.run()
    assert not at.exception

    # 1. Welcome splash screen
    assert at.session_state["splash_completed"] is False
    assert at.button(key="splash_start_learning_btn").label == "Start Learning"
    assert at.button(key="splash_skip_btn").label == "Skip intro →"

    at.button(key="splash_start_learning_btn").click().run()
    assert not at.exception
    assert at.session_state["splash_completed"] is True
    assert at.session_state["is_authenticated"] is False

    # 2. Login screen -> Forgot password notice -> Switch to Signup
    at.button(key="login_forgot_password_btn").click().run()
    assert len(at.info) >= 1

    at.button(key="goto_signup_btn").click().run()
    assert not at.exception
    assert at.session_state["auth_view"] == "signup"

    # 3. Signup with valid student details
    at.text_input(key="signup_full_name_input").input("Aarav Mehta").run()
    at.text_input(key="signup_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="signup_password_input").input("StudyPass2026").run()
    at.text_input(key="signup_confirm_password_input").input("StudyPass2026").run()
    at.checkbox(key="signup_terms_checkbox").check().run()
    at.button(key="signup_submit_btn").click().run()

    assert not at.exception
    assert at.session_state["is_authenticated"] is True
    assert at.session_state["user_name"] == "Aarav Mehta"
    assert at.session_state["current_page"] == "home"

    # Confirm password was hashed in SQLite (never plaintext)
    with isolated_app_db.session_scope() as session:
        stored_user = session.scalar(
            select(User).where(User.email == "aarav.mehta@mentora.edu")
        )
        assert stored_user is not None
        assert stored_user.password_hash != "StudyPass2026"
        assert stored_user.password_hash.startswith("$2")

    # 4. Sidebar navigation across all workspace pages
    for route_key in (
        "library",
        "chat",
        "summaries",
        "mcq_practice",
        "exam_preparation",
        "revision",
        "settings",
        "profile",
    ):
        at.sidebar.button(key=f"sidebar_nav_{route_key}").click().run()
        assert not at.exception
        assert at.session_state["current_page"] == route_key

    # 5. Update display name in Profile
    at.text_input(key="profile_edit_name_input").input("Aarav K. Mehta").run()
    at.button(key="profile_save_name_btn").click().run()
    assert not at.exception
    assert at.session_state["user_name"] == "Aarav K. Mehta"

    # 6. Logout returns to Login without replaying splash
    at.sidebar.button(key="sidebar_nav_logout").click().run()
    assert not at.exception
    assert at.session_state["is_authenticated"] is False
    assert at.session_state["splash_completed"] is True

    # 7. Invalid login rejected
    at.text_input(key="login_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="login_password_input").input("WrongPassword9").run()
    at.button(key="login_submit_btn").click().run()
    assert at.session_state["is_authenticated"] is False
    assert len(at.error) == 1

    # 8. Duplicate email signup rejected
    at.button(key="goto_signup_btn").click().run()
    at.text_input(key="signup_full_name_input").input("Another User").run()
    at.text_input(key="signup_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="signup_password_input").input("StudyPass2026").run()
    at.text_input(key="signup_confirm_password_input").input("StudyPass2026").run()
    at.checkbox(key="signup_terms_checkbox").check().run()
    at.button(key="signup_submit_btn").click().run()
    assert at.session_state["is_authenticated"] is False
    assert len(at.error) == 1

    # 9. Valid login succeeds and preserves updated name
    at.button(key="goto_login_btn").click().run()
    at.text_input(key="login_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="login_password_input").input("StudyPass2026").run()
    at.button(key="login_submit_btn").click().run()
    assert not at.exception
    assert at.session_state["is_authenticated"] is True
    assert at.session_state["user_name"] == "Aarav K. Mehta"
    assert at.session_state["current_page"] == "home"
