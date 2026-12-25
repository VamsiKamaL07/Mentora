"""End-to-end Streamlit UI flow tests using streamlit.testing.v1.AppTest."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest
from sqlalchemy import select
from streamlit.testing.v1 import AppTest

import auth.authentication as auth_module
import auth.database as db_module
import pages.library as library_page
import services.document_service as doc_service_module
from auth.database import DatabaseManager
from auth.models import Document, User
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.vector_store import ChromaVectorStore


def _make_sample_pdf_bytes() -> bytes:
    doc = fitz.open()
    for text in (
        "Page 1: Linear Algebra covers vector spaces, bases, and eigenvalues.",
        "Page 2: Singular Value Decomposition factorizes real or complex matrices.",
    ):
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.fixture()
def isolated_app_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[DatabaseManager, DocumentService, ChromaVectorStore]:
    """Point Mentora's runtime DB, uploads, and ChromaDB at isolated temp directories."""
    db_file = tmp_path / "app_e2e.db"
    test_manager = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    test_manager.init_db()

    test_store = ChromaVectorStore(
        persist_directory=tmp_path / "vector_store",
        collection_name="test_app_e2e",
    )
    test_doc_service = DocumentService(
        database=test_manager,
        store=test_store,
        embeddings=EmbeddingService(),
        uploads_dir=tmp_path / "uploads",
    )

    monkeypatch.setattr(db_module, "db_manager", test_manager)
    monkeypatch.setattr(db_module, "init_db", test_manager.init_db)
    monkeypatch.setattr(auth_module.auth_service, "db", test_manager)
    monkeypatch.setattr(doc_service_module, "document_service", test_doc_service)
    monkeypatch.setattr(library_page, "document_service", test_doc_service)
    return test_manager, test_doc_service, test_store


def test_full_day1_and_day2_user_journey(
    isolated_app_env: tuple[DatabaseManager, DocumentService, ChromaVectorStore],
) -> None:
    """Verify splash -> signup -> dashboard -> library upload/details/delete -> logout -> login."""
    test_db, test_doc_service, test_store = isolated_app_env
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(app_path, default_timeout=30)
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
    with test_db.session_scope() as session:
        stored_user = session.scalar(
            select(User).where(User.email == "aarav.mehta@mentora.edu")
        )
        assert stored_user is not None
        assert stored_user.password_hash != "StudyPass2026"
        assert stored_user.password_hash.startswith("$2")
        user_id = stored_user.id

    # 4. Navigate to My Library -> test PDF upload, details view, and deletion
    at.sidebar.button(key="sidebar_nav_library").click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "library"

    pdf_bytes = _make_sample_pdf_bytes()
    uploader = at.file_uploader(key="library_pdf_uploader_0")
    uploader.upload("Linear_Algebra.pdf", pdf_bytes, "application/pdf").run()
    assert not at.exception

    at.button(key="library_process_upload_btn").click().run()
    assert not at.exception
    assert len(at.success) >= 1

    docs = test_doc_service.list_user_documents(user_id)
    assert len(docs) == 1
    doc_id = docs[0].id
    assert docs[0].page_count == 2
    assert test_store.count_document_chunks(doc_id, user_id) >= 2

    # Open Document Details view
    at.button(key=f"lib_view_doc_{doc_id}").click().run()
    assert not at.exception
    assert at.session_state["selected_document_id"] == doc_id

    # Delete document via Document Details confirmation flow
    at.button(key=f"detail_delete_btn_{doc_id}").click().run()
    at.button(key=f"detail_confirm_del_{doc_id}").click().run()
    assert not at.exception
    assert test_doc_service.list_user_documents(user_id) == []
    assert test_store.count_document_chunks(doc_id, user_id) == 0

    with test_db.session_scope() as session:
        assert session.scalars(select(Document)).all() == []

    # 5. Sidebar navigation across remaining workspace pages
    for route_key in (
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

    # 6. Update display name in Profile
    at.text_input(key="profile_edit_name_input").input("Aarav K. Mehta").run()
    at.button(key="profile_save_name_btn").click().run()
    assert not at.exception
    assert at.session_state["user_name"] == "Aarav K. Mehta"

    # 7. Logout returns to Login without replaying splash
    at.sidebar.button(key="sidebar_nav_logout").click().run()
    assert not at.exception
    assert at.session_state["is_authenticated"] is False
    assert at.session_state["splash_completed"] is True

    # 8. Invalid login rejected
    at.text_input(key="login_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="login_password_input").input("WrongPassword9").run()
    at.button(key="login_submit_btn").click().run()
    assert at.session_state["is_authenticated"] is False
    assert len(at.error) == 1

    # 9. Duplicate email signup rejected
    at.button(key="goto_signup_btn").click().run()
    at.text_input(key="signup_full_name_input").input("Another User").run()
    at.text_input(key="signup_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="signup_password_input").input("StudyPass2026").run()
    at.text_input(key="signup_confirm_password_input").input("StudyPass2026").run()
    at.checkbox(key="signup_terms_checkbox").check().run()
    at.button(key="signup_submit_btn").click().run()
    assert at.session_state["is_authenticated"] is False
    assert len(at.error) == 1

    # 10. Valid login succeeds and preserves updated name
    at.button(key="goto_login_btn").click().run()
    at.text_input(key="login_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="login_password_input").input("StudyPass2026").run()
    at.button(key="login_submit_btn").click().run()
    assert not at.exception
    assert at.session_state["is_authenticated"] is True
    assert at.session_state["user_name"] == "Aarav K. Mehta"
    assert at.session_state["current_page"] == "home"
