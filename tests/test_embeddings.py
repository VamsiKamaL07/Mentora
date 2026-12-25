"""Unit tests for Sentence Transformers embedding generation."""

from __future__ import annotations

import math

import pytest

from services.embedding_service import EmbeddingService


def test_embedding_model_loads_and_returns_valid_dimensions() -> None:
    service = EmbeddingService()
    vectors = service.embed_texts(
        [
            "Photosynthesis converts light energy into chemical energy in plants.",
            "Mitochondria generate ATP through oxidative phosphorylation.",
        ]
    )

    assert len(vectors) == 2
    assert len(vectors[0]) == service.embedding_dimension == 384
    assert len(vectors[1]) == 384
    assert all(math.isfinite(val) for val in vectors[0])

    query_vec = service.embed_query("How do plants convert sunlight?")
    assert len(query_vec) == 384


def test_embedding_rejects_empty_chunks_and_queries() -> None:
    service = EmbeddingService()

    with pytest.raises(ValueError):
        service.embed_texts([])

    with pytest.raises(ValueError):
        service.embed_texts(["Valid chunk text", "   "])

    with pytest.raises(ValueError):
        service.embed_query("   ")
