"""Unit tests for Mentora SQLite + SQLAlchemy database layer."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, select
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


def test_document_cascade_delete_on_user_removal(temp_db: DatabaseManager) -> None:
    hashed = hash_password("StudyPass123", rounds=4)
    with temp_db.session_scope() as session:
        user = User(
            full_name="Meera Patel",
            email="meera@example.edu",
            password_hash=hashed,
        )
        session.add(user)
        session.flush()
        session.add(
            Document(
                user_id=user.id,
                title="Linear Algebra Notes",
                filename="linear_algebra.pdf",
                file_size_bytes=204800,
                page_count=24,
            )
        )

    with temp_db.session_scope() as session:
        user = session.scalar(select(User).where(User.email == "meera@example.edu"))
        assert user is not None
        session.delete(user)

    with temp_db.session_scope() as session:
        remaining_docs = session.scalars(select(Document)).all()
        assert remaining_docs == []
