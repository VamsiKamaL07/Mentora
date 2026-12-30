"""Unit tests for Mentora SQLite + SQLAlchemy database layer."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from auth.database import DatabaseManager
from auth.models import Document, User
from auth.security import hash_password


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseManager:
    """Create an isolated temporary SQLite database for each test."""
    db_file = tmp_path / "test_mentora.db"
    manager = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    manager.init_db()
    return manager


def test_schema_creates_users_and_documents_tables(temp_db: DatabaseManager) -> None:
    inspector = inspect(temp_db.engine)
    tables = set(inspector.get_table_names())
    assert "users" in tables
    assert "documents" in tables

    doc_cols = {col["name"] for col in inspector.get_columns("documents")}
    assert {
        "id",
        "user_id",
        "title",
        "original_filename",
        "stored_filename",
        "file_hash",
        "file_size",
        "page_count",
        "extracted_character_count",
        "chunk_count",
        "processing_status",
    }.issubset(doc_cols)


def test_create_user_and_enforce_unique_email(temp_db: DatabaseManager) -> None:
    hashed = hash_password("StudyPass123", rounds=4)
    with temp_db.session_scope() as session:
        session.add(
            User(
                full_name="Aarav Sharma",
                email="aarav@example.edu",
                password_hash=hashed,
            )
        )

    with temp_db.session_scope() as session:
        stored = session.scalar(select(User).where(User.email == "aarav@example.edu"))
        assert stored is not None
        assert stored.full_name == "Aarav Sharma"
        assert stored.password_hash != "StudyPass123"
        assert stored.password_hash.startswith("$2")

    with pytest.raises(IntegrityError):
        with temp_db.session_scope() as session:
            session.add(
                User(
                    full_name="Duplicate User",
                    email="aarav@example.edu",
                    password_hash=hashed,
                )
            )


def test_document_cascade_delete_and_unique_hash_per_user(
    temp_db: DatabaseManager,
) -> None:
    hashed = hash_password("StudyPass123", rounds=4)
    with temp_db.session_scope() as session:
        user1 = User(
            full_name="Meera Patel",
            email="meera@example.edu",
            password_hash=hashed,
        )
        user2 = User(
            full_name="Kabir Sen",
            email="kabir@example.edu",
            password_hash=hashed,
        )
        session.add_all([user1, user2])
        session.flush()
        session.add(
            Document(
                user_id=user1.id,
                title="Linear Algebra Notes",
                original_filename="linear_algebra.pdf",
                stored_filename="u1_linear_algebra.pdf",
                file_hash="abc123hash",
                file_size=204800,
                page_count=24,
                extracted_character_count=12500,
                chunk_count=14,
                processing_status="ready",
            )
        )
        # Another user can store a PDF with the same hash independently
        session.add(
            Document(
                user_id=user2.id,
                title="Linear Algebra Notes",
                original_filename="linear_algebra.pdf",
                stored_filename="u2_linear_algebra.pdf",
                file_hash="abc123hash",
                file_size=204800,
                page_count=24,
            )
        )

    with pytest.raises(IntegrityError):
        with temp_db.session_scope() as session:
            u1 = session.scalar(select(User).where(User.email == "meera@example.edu"))
            assert u1 is not None
            session.add(
                Document(
                    user_id=u1.id,
                    title="Duplicate",
                    original_filename="dup.pdf",
                    stored_filename="u1_dup.pdf",
                    file_hash="abc123hash",
                    file_size=204800,
                    page_count=24,
                )
            )

    with temp_db.session_scope() as session:
        u1 = session.scalar(select(User).where(User.email == "meera@example.edu"))
        assert u1 is not None
        session.delete(u1)

    with temp_db.session_scope() as session:
        remaining_docs = session.scalars(select(Document)).all()
        assert len(remaining_docs) == 1
        assert remaining_docs[0].stored_filename == "u2_linear_algebra.pdf"


def test_day1_documents_table_migrates_cleanly(tmp_path: Path) -> None:
    db_file = tmp_path / "legacy_day1.db"
    manager = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    with manager.engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name VARCHAR(120) NOT NULL,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    is_active BOOLEAN NOT NULL DEFAULT 1,
                    notifications_enabled BOOLEAN NOT NULL DEFAULT 1,
                    study_reminders_enabled BOOLEAN NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    last_login_at DATETIME
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    filename VARCHAR(255) NOT NULL,
                    file_size_bytes INTEGER NOT NULL DEFAULT 0,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    status VARCHAR(40) NOT NULL DEFAULT 'ready',
                    created_at DATETIME NOT NULL,
                    last_viewed_at DATETIME
                )
                """
            )
        )

    manager.init_db()
    inspector = inspect(manager.engine)
    cols = {col["name"] for col in inspector.get_columns("documents")}
    assert "original_filename" in cols
    assert "file_hash" in cols
    assert "chunk_count" in cols
    assert "processing_status" in cols
    assert "filename" not in cols

    hashed = hash_password("StudyPass123", rounds=4)
    with manager.session_scope() as session:
        user = User(
            full_name="Vamsi Kamal",
            email="vamsi@example.edu",
            password_hash=hashed,
        )
        session.add(user)
        session.flush()
        session.add(
            Document(
                user_id=user.id,
                title="Pneumonia Paper",
                original_filename="Pneumonia paper final.pdf",
                stored_filename="u1_pneumonia.pdf",
                file_hash="deadbeef1234",
                file_size=1980000,
                page_count=12,
                extracted_character_count=24000,
                chunk_count=18,
                processing_status="ready",
            )
        )

    with manager.session_scope() as session:
        docs = session.scalars(select(Document)).all()
        assert len(docs) == 1
        assert docs[0].original_filename == "Pneumonia paper final.pdf"
