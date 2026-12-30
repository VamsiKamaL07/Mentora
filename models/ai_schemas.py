"""Pydantic models for Gemini RAG chat, citations, and chat modes."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ChatMode(str, Enum):
    """Supported conversational pedagogy modes for Ask Mentora."""

    LEARN = "Learn Mode"
    EXAM = "Exam Mode"
    QUICK = "Quick Answer Mode"


class SourceCitation(BaseModel):
    """Verified source citation backed by retrieved ChromaDB chunks."""

    document_id: str = ""
    document_name: str = Field(..., min_length=1)
    page_number: int = Field(..., ge=1)
    excerpt: str = Field(..., min_length=1)
    similarity_score: float = Field(default=0.0, ge=0.0, le=1.0)


class ChatMessageDTO(BaseModel):
    """Serializable chat message persisted per user in SQLite."""

    id: Optional[int] = None
    user_id: int
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str
    chat_mode: ChatMode = ChatMode.LEARN
    selected_document_ids: list[int] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)
    is_grounded: bool = True
    created_at: Optional[datetime] = None


class RAGAnswerResult(BaseModel):
    """Structured outcome returned by the Ask Mentora RAG pipeline."""

    success: bool
    answer: str
    citations: list[SourceCitation] = Field(default_factory=list)
    is_grounded: bool = True
    retrieved_chunk_count: int = 0
    used_document_names: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None
