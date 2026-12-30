"""User-isolated conversation history persistence for Ask Mentora."""

from __future__ import annotations

import json
import logging
from typing import Iterable

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError

from auth.database import DatabaseManager, db_manager
from auth.models import ConversationMessage
from core.config import settings
from models.ai_schemas import ChatMessageDTO, ChatMode, SourceCitation

logger = logging.getLogger("mentora.conversation")


def _safe_load_int_list(raw_json: str) -> list[int]:
    try:
        parsed = json.loads(raw_json or "[]")
        if isinstance(parsed, list):
            return [int(item) for item in parsed]
    except (ValueError, TypeError, json.JSONDecodeError):
        pass
    return []


def _safe_load_citations(raw_json: str) -> list[SourceCitation]:
    try:
        parsed = json.loads(raw_json or "[]")
        if isinstance(parsed, list):
            return [SourceCitation.model_validate(item) for item in parsed]
    except (ValueError, TypeError, json.JSONDecodeError):
        pass
    return []


def _to_dto(row: ConversationMessage) -> ChatMessageDTO:
    try:
        mode = ChatMode(row.chat_mode)
    except ValueError:
        mode = ChatMode.LEARN

    return ChatMessageDTO(
        id=row.id,
        user_id=row.user_id,
        role=row.role,
        content=row.content,
        chat_mode=mode,
        selected_document_ids=_safe_load_int_list(row.selected_document_ids_json),
        citations=_safe_load_citations(row.citations_json),
        is_grounded=row.is_grounded,
        created_at=row.created_at,
    )


class ConversationService:
    """Persists and retrieves Ask Mentora chat histories scoped per user_id."""

    def __init__(self, database: DatabaseManager | None = None) -> None:
        self.db = database or db_manager

    def add_message(
        self,
        *,
        user_id: int,
        role: str,
        content: str,
        chat_mode: ChatMode = ChatMode.LEARN,
        selected_document_ids: Iterable[int] = (),
        citations: Iterable[SourceCitation] = (),
        is_grounded: bool = True,
    ) -> ChatMessageDTO:
        """Persist a single chat turn for an authenticated user."""
        cleaned = (content or "").strip()
        if not cleaned:
            raise ValueError("Conversation message content cannot be empty.")
        if role not in ("user", "assistant"):
            raise ValueError("Role must be 'user' or 'assistant'.")

        doc_ids_json = json.dumps([int(d) for d in selected_document_ids])
        citations_json = json.dumps([c.model_dump() for c in citations])

        with self.db.session_scope() as session:
            row = ConversationMessage(
                user_id=user_id,
                role=role,
                content=cleaned[:16000],
                chat_mode=chat_mode.value,
                selected_document_ids_json=doc_ids_json,
                citations_json=citations_json,
                is_grounded=is_grounded,
            )
            session.add(row)
            session.flush()
            return _to_dto(row)

    def get_history(
        self, user_id: int, limit: int | None = None
    ) -> list[ChatMessageDTO]:
        """Return chronological chat messages owned exclusively by user_id."""
        try:
            with self.db.session_scope() as session:
                stmt = (
                    select(ConversationMessage)
                    .where(ConversationMessage.user_id == user_id)
                    .order_by(ConversationMessage.id.asc())
                )
                rows = session.scalars(stmt).all()
                if limit is not None and limit > 0 and len(rows) > limit:
                    rows = rows[-limit:]
                return [_to_dto(row) for row in rows]
        except SQLAlchemyError as exc:
            logger.exception("Failed to load conversation history for user %s: %s", user_id, exc)
            return []

    def get_recent_context_window(
        self, user_id: int, max_messages: int | None = None
    ) -> list[ChatMessageDTO]:
        """Return a bounded sliding window of recent messages for LLM context."""
        window = max_messages if max_messages is not None else settings.chat_history_limit
        return self.get_history(user_id, limit=max(1, window))

    def clear_history(self, user_id: int) -> int:
        """Delete all conversation messages belonging exclusively to user_id."""
        try:
            with self.db.session_scope() as session:
                result = session.execute(
                    delete(ConversationMessage).where(
                        ConversationMessage.user_id == user_id
                    )
                )
                return int(result.rowcount or 0)
        except SQLAlchemyError as exc:
            logger.exception("Failed to clear conversation for user %s: %s", user_id, exc)
            return 0


conversation_service = ConversationService()
