"""SQLite + SQLAlchemy engine, session factory, and schema initialization."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from auth.models import Base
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

        expected_columns: dict[str, str] = {
            "original_filename": "VARCHAR(255) NOT NULL DEFAULT ''",
            "stored_filename": "VARCHAR(255) NOT NULL DEFAULT ''",
            "file_hash": "VARCHAR(64) NOT NULL DEFAULT ''",
            "file_size": "INTEGER NOT NULL DEFAULT 0",
            "extracted_character_count": "INTEGER NOT NULL DEFAULT 0",
            "chunk_count": "INTEGER NOT NULL DEFAULT 0",
            "processing_status": "VARCHAR(40) NOT NULL DEFAULT 'ready'",
            "error_message": "VARCHAR(500)",
            "updated_at": "DATETIME",
        }

        with self.engine.begin() as conn:
            rows = conn.execute(text("PRAGMA table_info(documents)")).fetchall()
            existing_cols = {row[1] for row in rows}
            if not existing_cols:
                return

            for col_name, col_def in expected_columns.items():
                if col_name not in existing_cols:
                    conn.execute(
                        text(f"ALTER TABLE documents ADD COLUMN {col_name} {col_def}")
                    )
                    logger.info("Migrated SQLite documents table: added %s", col_name)

            if "filename" in existing_cols and "original_filename" in expected_columns:
                conn.execute(
                    text(
                        "UPDATE documents SET original_filename = filename "
                        "WHERE original_filename = ''"
                    )
                )
            if "file_size_bytes" in existing_cols:
                conn.execute(
                    text(
                        "UPDATE documents SET file_size = file_size_bytes "
                        "WHERE file_size = 0"
                    )
                )
            if "status" in existing_cols:
                conn.execute(
                    text(
                        "UPDATE documents SET processing_status = status "
                        "WHERE processing_status = 'ready' AND status IS NOT NULL"
                    )
                )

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
