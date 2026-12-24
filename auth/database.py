"""SQLite + SQLAlchemy engine, session factory, and schema initialization."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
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

    def init_db(self) -> None:
        """Create all tables if they do not yet exist."""
        Base.metadata.create_all(bind=self.engine)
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
