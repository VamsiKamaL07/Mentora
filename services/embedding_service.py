"""Local Sentence Transformers embedding generation with safe caching."""

from __future__ import annotations

import logging
import math
import threading
from typing import TYPE_CHECKING, Any

import streamlit as st

from core.config import settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = logging.getLogger("mentora.embeddings")

_MODEL_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, Any] = {}


@st.cache_resource(show_spinner=False)
def _load_cached_st_model(model_name: str) -> Any:
    """Load and cache SentenceTransformer across Streamlit reruns."""
    from sentence_transformers import SentenceTransformer

    logger.info("Loading SentenceTransformer model: %s", model_name)
    return SentenceTransformer(model_name, device="cpu")


def get_embedding_model(model_name: str | None = None) -> Any:
    """Return a cached SentenceTransformer instance safely across UI and tests."""
    resolved_name = model_name or settings.embedding_model_name

    # Fast in-process cache works identically inside pytest and CLI scripts
    with _MODEL_LOCK:
        cached = _MODEL_CACHE.get(resolved_name)
        if cached is not None:
            return cached

    try:
        model = _load_cached_st_model(resolved_name)
    except Exception:
        from sentence_transformers import SentenceTransformer

        # Fallback if called outside active Streamlit runtime
        model = SentenceTransformer(resolved_name, device="cpu")

    with _MODEL_LOCK:
        _MODEL_CACHE[resolved_name] = model
    return model


def _validate_vectors(vectors: list[list[float]], expected_dim: int | None) -> None:
    """Ensure generated embeddings are non-empty, finite, and dimensionally consistent."""
    if not vectors:
        raise ValueError("Embedding generation returned an empty vector list.")

    target_dim = expected_dim or len(vectors[0])
    if target_dim <= 0:
        raise ValueError("Embedding dimension must be positive.")

    for idx, vec in enumerate(vectors):
        if len(vec) != target_dim:
            raise ValueError(
                f"Embedding dimension mismatch at index {idx}: expected {target_dim}, got {len(vec)}."
            )
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vec):
            raise ValueError(f"Non-finite value detected in embedding at index {idx}.")


class EmbeddingService:
    """Batch embedding generator using local Hugging Face Sentence Transformers."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or settings.embedding_model_name

    def _model(self) -> Any:
        return get_embedding_model(self.model_name)

    @property
    def embedding_dimension(self) -> int:
        """Return the model's output embedding dimension (384 for MiniLM-L6-v2)."""
        model = self._model()
        if hasattr(model, "get_embedding_dimension"):
            return int(model.get_embedding_dimension())
        return int(model.get_sentence_embedding_dimension())

    def embed_texts(
        self, texts: list[str], batch_size: int = 32
    ) -> list[list[float]]:
        """Generate normalized embeddings for a non-empty list of non-empty texts."""
        if not texts:
            raise ValueError("Cannot generate embeddings for an empty chunk list.")

        cleaned_texts: list[str] = []
        for idx, text in enumerate(texts):
            stripped = (text or "").strip()
            if not stripped:
                raise ValueError(
                    f"Empty text chunk at index {idx} cannot be embedded."
                )
            cleaned_texts.append(stripped)

        try:
            model = self._model()
            raw_vectors = model.encode(
                cleaned_texts,
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            vectors = [vec.tolist() for vec in raw_vectors]
            _validate_vectors(vectors, self.embedding_dimension)
            return vectors
        except ValueError:
            raise
        except Exception as exc:
            logger.exception("Embedding generation failed: %s", exc)
            raise RuntimeError(
                f"Failed to generate document embeddings: {exc}"
            ) from exc

    def embed_query(self, query: str) -> list[float]:
        """Generate a normalized embedding vector for a user search query."""
        cleaned = (query or "").strip()
        if not cleaned:
            raise ValueError("Search query cannot be empty.")
        return self.embed_texts([cleaned], batch_size=1)[0]


embedding_service = EmbeddingService()
