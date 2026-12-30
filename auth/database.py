"""SQLite + SQLAlchemy engine, session factory, and schema initialization."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from auth.models import Base, Document
from core.config import settings

logger = logging.getLogger("mentora.database")


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a configured SQLAlchemy engine for SQLite or compatible backends."""
    url = database_url or settings.database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, future=True)

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


class DatabaseManager:
    """Encapsulates engine and session lifecycle for clean dependency injection."""

    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = database_url or settings.database_url
        self.engine = create_db_engine(self.database_url)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )

    def _migrate_sqlite_users_table(self) -> None:
        """Safely add Day 5 user preference columns to an existing SQLite users table."""
        if not self.database_url.startswith("sqlite"):
            return

        with self.engine.begin() as conn:
            rows = conn.execute(text("PRAGMA table_info(users)")).fetchall()
            existing_cols = {row[1] for row in rows}
            if existing_cols and "onboarding_dismissed" not in existing_cols:
                conn.execute(
                    text(
                        "ALTER TABLE users ADD COLUMN onboarding_dismissed "
                        "BOOLEAN NOT NULL DEFAULT 0"
                    )
                )
                logger.info("Migrated SQLite users table: added onboarding_dismissed")

    def _migrate_sqlite_documents_table(self) -> None:
        """Safely upgrade a Day 1 SQLite documents table to the Day 2 schema."""
        if not self.database_url.startswith("sqlite"):
            return

        with self.engine.begin() as conn:
            rows = conn.execute(text("PRAGMA table_info(documents)")).fetchall()
            existing_cols = {row[1] for row in rows}
            if not existing_cols:
                return

            legacy_cols = {"filename", "file_size_bytes", "status"}
            has_legacy_cols = bool(existing_cols & legacy_cols)
            constraints = {
                uc["name"]
                for uc in inspect(conn).get_unique_constraints("documents")
                if uc.get("name")
            }
            needs_rebuild = has_legacy_cols or "uq_user_document_hash" not in constraints

            if not needs_rebuild:
                return

            filename_expr = (
                "COALESCE(NULLIF(original_filename, ''), filename, '')"
                if "original_filename" in existing_cols and "filename" in existing_cols
                else (
                    "COALESCE(original_filename, '')"
                    if "original_filename" in existing_cols
                    else ("COALESCE(filename, '')" if "filename" in existing_cols else "''")
                )
            )
            stored_expr = (
                "COALESCE(stored_filename, '')"
                if "stored_filename" in existing_cols
                else "''"
            )
            hash_expr = (
                "COALESCE(file_hash, '')"
                if "file_hash" in existing_cols
                else "''"
            )
            size_expr = (
                "CASE WHEN COALESCE(file_size, 0) > 0 THEN file_size ELSE COALESCE(file_size_bytes, 0) END"
                if "file_size" in existing_cols and "file_size_bytes" in existing_cols
                else (
                    "COALESCE(file_size, 0)"
                    if "file_size" in existing_cols
                    else ("COALESCE(file_size_bytes, 0)" if "file_size_bytes" in existing_cols else "0")
                )
            )
            chars_expr = (
                "COALESCE(extracted_character_count, 0)"
                if "extracted_character_count" in existing_cols
                else "0"
            )
            chunks_expr = (
                "COALESCE(chunk_count, 0)" if "chunk_count" in existing_cols else "0"
            )
            status_expr = (
                "COALESCE(NULLIF(processing_status, ''), status, 'ready')"
                if "processing_status" in existing_cols and "status" in existing_cols
                else (
                    "COALESCE(NULLIF(processing_status, ''), 'ready')"
                    if "processing_status" in existing_cols
                    else ("COALESCE(NULLIF(status, ''), 'ready')" if "status" in existing_cols else "'ready'")
                )
            )
            error_expr = "error_message" if "error_message" in existing_cols else "NULL"
            updated_expr = (
                "COALESCE(updated_at, created_at)"
                if "updated_at" in existing_cols
                else "created_at"
            )
            viewed_expr = (
                "last_viewed_at" if "last_viewed_at" in existing_cols else "NULL"
            )

            conn.execute(text("DROP INDEX IF EXISTS ix_documents_user_id"))
            conn.execute(text("DROP INDEX IF EXISTS ix_documents_file_hash"))
            conn.execute(text("ALTER TABLE documents RENAME TO _documents_legacy"))
            Document.__table__.create(bind=conn)
            conn.execute(
                text(
                    f"""
                    INSERT INTO documents (
                        id, user_id, title, original_filename, stored_filename,
                        file_hash, file_size, page_count, extracted_character_count,
                        chunk_count, processing_status, error_message,
                        created_at, updated_at, last_viewed_at
                    )
                    SELECT
                        id, user_id, title, {filename_expr}, {stored_expr},
                        {hash_expr}, {size_expr}, COALESCE(page_count, 0), {chars_expr},
                        {chunks_expr}, {status_expr}, {error_expr},
                        created_at, {updated_expr}, {viewed_expr}
                    FROM _documents_legacy
                    """
                )
            )
            conn.execute(text("DROP TABLE _documents_legacy"))
            logger.info("Rebuilt legacy SQLite documents table to Day 2 schema.")

    def init_db(self) -> None:
        """Create all tables if missing and apply additive SQLite migrations."""
        Base.metadata.create_all(bind=self.engine)
        self._migrate_sqlite_users_table()
        self._migrate_sqlite_documents_table()
        logger.debug("Database schema verified at %s", self.database_url)

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Provide a transactional database session scope."""
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


db_manager = DatabaseManager()


def init_db() -> None:
    """Initialize the default application database schema."""
    db_manager.init_db()


@contextmanager
def get_db_session() -> Iterator[Session]:
    """Yield a transactional session from the default DatabaseManager."""
    with db_manager.session_scope() as session:
        yield session
