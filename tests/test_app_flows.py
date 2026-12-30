"""End-to-end Streamlit UI flow tests using streamlit.testing.v1.AppTest."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
from sqlalchemy import select
from streamlit.testing.v1 import AppTest

import auth.authentication as auth_module
import auth.database as db_module
import pages.components as components_page
import pages.library as library_page
import services.conversation_service as conv_service_module
import services.document_service as doc_service_module
import services.mcq_service as mcq_service_module
import services.rag_service as rag_service_module
from auth.database import DatabaseManager
from auth.models import Document, User
from models.quiz_schemas import DifficultyLevel, MCQQuestion, MCQQuizSet
from services.conversation_service import ConversationService
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService
from services.mcq_service import MCQService
from services.rag_service import RAGService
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


def _build_ui_mock_llm() -> LLMService:
    class _FakeModels:
        def generate_content(self, **kwargs):
            schema = kwargs["config"].response_schema
            if schema is MCQQuizSet:
                return SimpleNamespace(
                    text=MCQQuizSet(
                        document_name="Linear_Algebra.pdf",
                        topic_or_scope="Full Document",
                        difficulty=DifficultyLevel.MEDIUM,
                        questions=[
                            MCQQuestion(
                                question=f"Question {i + 1}: What does SVD factorize?",
                                options=[
                                    "Matrices",
                                    "Integers only",
                                    "HTML trees",
                                    "Sockets",
                                ],
                                correct_option_index=0,
                                explanation="SVD factorizes real or complex matrices.",
                                document_name="Linear_Algebra.pdf",
                                page_number=2,
                            )
                            for i in range(5)
                        ],
                    ).model_dump_json()
                )
            return SimpleNamespace(
                text="Linear Algebra studies vector spaces and eigenvalues. (Source: Linear_Algebra.pdf, Page 1)"
            )

    return LLMService(
        api_key="test-ui-key",
        client_factory=lambda _k: SimpleNamespace(models=_FakeModels()),
        retry_delays=(),
    )


@pytest.fixture()
def isolated_app_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[DatabaseManager, DocumentService, ChromaVectorStore]:
    """Point Mentora's runtime DB, uploads, ChromaDB, and mocked AI at temp directories."""
    db_file = tmp_path / "app_e2e.db"
    test_manager = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    test_manager.init_db()

    test_store = ChromaVectorStore(
        persist_directory=tmp_path / "vector_store",
        collection_name="test_app_e2e",
    )
    embeddings = EmbeddingService()
    test_doc_service = DocumentService(
        database=test_manager,
        store=test_store,
        embeddings=embeddings,
        uploads_dir=tmp_path / "uploads",
    )
    test_conv = ConversationService(database=test_manager)
    mock_llm = _build_ui_mock_llm()
    test_rag = RAGService(
        database=test_manager,
        store=test_store,
        embeddings=embeddings,
        docs_service=test_doc_service,
        conv_service=test_conv,
        ai_service=mock_llm,
    )
    test_mcq = MCQService(
        ai_service=mock_llm,
        database=test_manager,
        store=test_store,
        embeddings=embeddings,
        docs_service=test_doc_service,
    )

    monkeypatch.setattr(db_module, "db_manager", test_manager)
    monkeypatch.setattr(db_module, "init_db", test_manager.init_db)
    monkeypatch.setattr(auth_module.auth_service, "db", test_manager)
    monkeypatch.setattr(doc_service_module, "document_service", test_doc_service)
    monkeypatch.setattr(library_page, "document_service", test_doc_service)
    monkeypatch.setattr(components_page, "document_service", test_doc_service)
    monkeypatch.setattr(components_page, "llm_service", mock_llm)
    monkeypatch.setattr(conv_service_module, "conversation_service", test_conv)
    monkeypatch.setattr(rag_service_module, "rag_service", test_rag)
    monkeypatch.setattr(mcq_service_module, "mcq_service", test_mcq)
    return test_manager, test_doc_service, test_store


def test_full_day1_to_day4_user_journey(
    isolated_app_env: tuple[DatabaseManager, DocumentService, ChromaVectorStore],
) -> None:
    """Verify splash -> signup -> library upload -> Ask Mentora -> MCQ quiz -> delete -> logout -> login."""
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

    # Dismiss onboarding guide on Dashboard and confirm persistence
    assert at.session_state["onboarding_dismissed"] is False
    at.button(key="dash_dismiss_onboarding_btn").click().run()
    assert not at.exception
    assert at.session_state["onboarding_dismissed"] is True

    with test_db.session_scope() as session:
        stored_user = session.scalar(
            select(User).where(User.email == "aarav.mehta@mentora.edu")
        )
        assert stored_user is not None
        assert stored_user.password_hash != "StudyPass2026"
        assert stored_user.password_hash.startswith("$2")
        user_id = stored_user.id

    # 4. Navigate to My Library -> upload PDF -> verify indexed
    at.sidebar.button(key="sidebar_nav_library").click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "library"

    pdf_bytes = _make_sample_pdf_bytes()
    at.file_uploader(key="library_pdf_uploader_0").upload(
        "Linear_Algebra.pdf", pdf_bytes, "application/pdf"
    ).run()
    at.button(key="library_process_upload_btn").click().run()
    assert not at.exception
    assert len(at.success) >= 1

    docs = test_doc_service.list_user_documents(user_id)
    assert len(docs) == 1
    doc_id = docs[0].id

    # 5. Ask Mentora RAG Chat (suggested question + citations + clear)
    at.sidebar.button(key="sidebar_nav_chat").click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "chat"

    at.button(key="chat_suggest_0").click().run()
    assert not at.exception
    assert len(at.expander) >= 1  # Citations expander rendered

    at.button(key="chat_clear_btn").click().run()
    assert not at.exception

    # 6. Interactive MCQ Practice (generate -> answer -> next -> submit -> score)
    at.sidebar.button(key="sidebar_nav_mcq_practice").click().run()
    assert not at.exception
    at.button(key="mcq_generate_btn").click().run()
    assert not at.exception
    assert at.session_state["mentora_quiz_submitted"] is False

    # Answer question 1 and move to question 2, then submit
    at.radio[0].set_value(0).run()
    at.button(key="quiz_next_btn").click().run()
    assert at.session_state["mentora_quiz_current_idx"] == 1
    at.button(key="quiz_submit_btn").click().run()
    assert not at.exception
    assert at.session_state["mentora_quiz_submitted"] is True
    assert len(at.metric) == 4

    # 7. Navigate across remaining study & account pages
    for route_key in (
        "summaries",
        "exam_preparation",
        "revision",
        "flashcards",
        "topic_explorer",
        "settings",
        "profile",
    ):
        at.sidebar.button(key=f"sidebar_nav_{route_key}").click().run()
        assert not at.exception
        assert at.session_state["current_page"] == route_key

    # 8. Delete uploaded PDF via Library Details and confirm cleanup
    at.sidebar.button(key="sidebar_nav_library").click().run()
    at.button(key=f"lib_view_doc_{doc_id}").click().run()
    at.button(key=f"detail_delete_btn_{doc_id}").click().run()
    at.button(key=f"detail_confirm_del_{doc_id}").click().run()
    assert not at.exception
    assert test_doc_service.list_user_documents(user_id) == []
    assert test_store.count_document_chunks(doc_id, user_id) == 0
    with test_db.session_scope() as session:
        assert session.scalars(select(Document)).all() == []

    # 9. Update display name in Profile
    at.sidebar.button(key="sidebar_nav_profile").click().run()
    at.text_input(key="profile_edit_name_input").input("Aarav K. Mehta").run()
    at.button(key="profile_save_name_btn").click().run()
    assert not at.exception
    assert at.session_state["user_name"] == "Aarav K. Mehta"

    # 10. Logout -> invalid login -> duplicate signup -> valid login
    at.sidebar.button(key="sidebar_nav_logout").click().run()
    assert at.session_state["is_authenticated"] is False
    assert at.session_state["splash_completed"] is True

    at.text_input(key="login_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="login_password_input").input("WrongPassword9").run()
    at.button(key="login_submit_btn").click().run()
    assert at.session_state["is_authenticated"] is False
    assert len(at.error) == 1

    at.button(key="goto_signup_btn").click().run()
    at.text_input(key="signup_full_name_input").input("Another User").run()
    at.text_input(key="signup_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="signup_password_input").input("StudyPass2026").run()
    at.text_input(key="signup_confirm_password_input").input("StudyPass2026").run()
    at.checkbox(key="signup_terms_checkbox").check().run()
    at.button(key="signup_submit_btn").click().run()
    assert at.session_state["is_authenticated"] is False
    assert len(at.error) == 1

    at.button(key="goto_login_btn").click().run()
    at.text_input(key="login_email_input").input("aarav.mehta@mentora.edu").run()
    at.text_input(key="login_password_input").input("StudyPass2026").run()
    at.button(key="login_submit_btn").click().run()
    assert not at.exception
    assert at.session_state["is_authenticated"] is True
    assert at.session_state["user_name"] == "Aarav K. Mehta"
