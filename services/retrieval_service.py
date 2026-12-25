"""Reusable semantic retrieval foundation for Day 3+ RAG features."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select

from auth.database import DatabaseManager, db_manager
from auth.models import Document
from services.embedding_service import EmbeddingService, embedding_service
from services.vector_store import ChromaVectorStore, vector_store

logger = logging.getLogger("mentora.retrieval")


@dataclass(frozen=True)
class RetrievedChunk:
    """Structured semantic retrieval match ready for Day 3 RAG prompting."""

    chunk_id: str
    text: str
    document_id: str
    document_name: str
    page_number: int
    chunk_index: int
    distance: float
    similarity_score: float


def _filter_owned_document_ids(
    *,
    database: DatabaseManager,
    user_id: int,
    requested_document_ids: list[int | str] | None,
) -> Optional[list[str]]:
    """Validate document_ids against SQLite ownership when specific IDs are requested."""
    if requested_document_ids is None:
        return None

    numeric_ids: list[int] = []
    for raw_id in requested_document_ids:
        try:
            numeric_ids.append(int(raw_id))
        except (TypeError, ValueError):
            continue

    if not numeric_ids:
        return []

    with database.session_scope() as session:
        owned_ids = session.scalars(
            select(Document.id).where(
                Document.user_id == user_id,
                Document.id.in_(numeric_ids),
                Document.processing_status == "ready",
            )
        ).all()
        return [str(doc_id) for doc_id in owned_ids]


def retrieve_relevant_chunks(
    query: str,
    user_id: int,
    document_ids: list[int | str] | None = None,
    top_k: int = 5,
    *,
    database: DatabaseManager | None = None,
    store: ChromaVectorStore | None = None,
    embeddings: EmbeddingService | None = None,
) -> list[RetrievedChunk]:
    """Embed a natural-language query and retrieve top-k user-owned document chunks."""
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        raise ValueError("Query cannot be empty.")
    if user_id is None:
        raise ValueError("Authenticated user_id is required for retrieval.")
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    active_db = database or db_manager
    active_store = store or vector_store
    active_embeddings = embeddings or embedding_service

    allowed_doc_ids = _filter_owned_document_ids(
        database=active_db,
        user_id=user_id,
        requested_document_ids=document_ids,
    )
    if allowed_doc_ids is not None and len(allowed_doc_ids) == 0:
        return []

    query_vector = active_embeddings.embed_query(cleaned_query)
    hits = active_store.similarity_search(
        query_embedding=query_vector,
        user_id=user_id,
        document_ids=allowed_doc_ids,
        top_k=top_k,
    )

    results: list[RetrievedChunk] = []
    for hit in hits:
        meta = hit.metadata
        similarity = max(0.0, min(1.0, 1.0 - hit.distance))
        results.append(
            RetrievedChunk(
                chunk_id=hit.chunk_id,
                text=hit.text,
                document_id=str(meta.get("document_id", "")),
                document_name=str(
                    meta.get("document_name") or meta.get("source") or "Document"
                ),
                page_number=int(meta.get("page_number", 0)),
                chunk_index=int(meta.get("chunk_index", 0)),
                distance=round(hit.distance, 6),
                similarity_score=round(similarity, 4),
            )
        )

    results.sort(key=lambda item: item.distance)
    return results
