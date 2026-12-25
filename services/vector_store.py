"""Persistent ChromaDB vector storage with per-user metadata isolation."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from core.config import settings
from services.text_splitter import DocumentChunk

logger = logging.getLogger("mentora.vector_store")


@dataclass(frozen=True)
class VectorSearchHit:
    """Raw similarity search match returned from ChromaDB."""

    chunk_id: str
    text: str
    metadata: dict[str, Any]
    distance: float


def _build_user_where_filter(
    user_id: int | str,
    document_ids: list[int | str] | None = None,
) -> dict[str, Any]:
    """Construct a ChromaDB where-filter enforcing strict user ownership."""
    user_clause: dict[str, Any] = {"user_id": {"$eq": str(user_id)}}
    if document_ids is None:
        return user_clause

    doc_id_list = [str(doc_id) for doc_id in document_ids]
    if len(doc_id_list) == 1:
        return {
            "$and": [
                user_clause,
                {"document_id": {"$eq": doc_id_list[0]}},
            ]
        }
    return {
        "$and": [
            user_clause,
            {"document_id": {"$in": doc_id_list}},
        ]
    }


class ChromaVectorStore:
    """Manages persistent ChromaDB storage and isolated similarity retrieval."""

    def __init__(
        self,
        persist_directory: Path | str | None = None,
        collection_name: str | None = None,
    ) -> None:
        self.persist_directory = Path(
            persist_directory or settings.vector_store_dir
        ).resolve()
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name or settings.chroma_collection_name
        self._client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(
        self,
        chunks: list[DocumentChunk],
        embeddings: list[list[float]],
        batch_size: int = 200,
    ) -> int:
        """Persist document chunks and embeddings using idempotent upsert."""
        if not chunks:
            return 0
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"Chunk count ({len(chunks)}) does not match embedding count ({len(embeddings)})."
            )

        total_added = 0
        for start in range(0, len(chunks), batch_size):
            batch_chunks = chunks[start : start + batch_size]
            batch_embeddings = embeddings[start : start + batch_size]
            self._collection.upsert(
                ids=[c.chunk_id for c in batch_chunks],
                embeddings=batch_embeddings,
                documents=[c.text for c in batch_chunks],
                metadatas=[c.metadata for c in batch_chunks],
            )
            total_added += len(batch_chunks)

        logger.info(
            "Upserted %s chunks into ChromaDB collection '%s'",
            total_added,
            self.collection_name,
        )
        return total_added

    def count_document_chunks(
        self, document_id: int | str, user_id: int | str
    ) -> int:
        """Count indexed chunks belonging to a specific user and document."""
        where_filter = _build_user_where_filter(user_id, [document_id])
        result = self._collection.get(where=where_filter, include=[])
        return len(result.get("ids") or [])

    def delete_document_chunks(
        self, document_id: int | str, user_id: int | str
    ) -> int:
        """Delete all vectors belonging to (user_id, document_id) and return count removed."""
        where_filter = _build_user_where_filter(user_id, [document_id])
        existing = self._collection.get(where=where_filter, include=[])
        ids_to_delete = existing.get("ids") or []
        if not ids_to_delete:
            return 0

        self._collection.delete(where=where_filter)
        remaining = self._collection.get(where=where_filter, include=[])
        if remaining.get("ids"):
            raise RuntimeError(
                "Vector store cleanup incomplete; some document chunks remain."
            )

        logger.info(
            "Deleted %s chunks for document_id=%s user_id=%s",
            len(ids_to_delete),
            document_id,
            user_id,
        )
        return len(ids_to_delete)

    def similarity_search(
        self,
        *,
        query_embedding: list[float],
        user_id: int | str,
        document_ids: list[int | str] | None = None,
        top_k: int = 5,
    ) -> list[VectorSearchHit]:
        """Search ChromaDB for top-k similar chunks belonging exclusively to user_id."""
        if top_k <= 0:
            raise ValueError("top_k must be a positive integer.")
        if document_ids is not None and len(document_ids) == 0:
            return []

        where_filter = _build_user_where_filter(user_id, document_ids)
        matching = self._collection.get(where=where_filter, include=[])
        available_count = len(matching.get("ids") or [])
        if available_count == 0:
            return []

        effective_k = min(top_k, available_count)
        raw = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=effective_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        ids = (raw.get("ids") or [[]])[0]
        docs = (raw.get("documents") or [[]])[0]
        metas = (raw.get("metadatas") or [[]])[0]
        dists = (raw.get("distances") or [[]])[0]

        hits: list[VectorSearchHit] = []
        for chunk_id, text, meta, dist in zip(ids, docs, metas, dists):
            hits.append(
                VectorSearchHit(
                    chunk_id=str(chunk_id),
                    text=str(text),
                    metadata=dict(meta or {}),
                    distance=float(dist),
                )
            )
        return hits


vector_store = ChromaVectorStore()
