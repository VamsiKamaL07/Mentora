"""Integration tests for Mentora's Day 2 semantic RAG retrieval foundation."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from auth.authentication import LocalSQLiteAuthService
from auth.database import DatabaseManager
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.retrieval_service import retrieve_relevant_chunks
from services.vector_store import ChromaVectorStore


def _pdf_from_pages(pages: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.fixture()
def retrieval_env(
    tmp_path: Path,
) -> tuple[DatabaseManager, ChromaVectorStore, EmbeddingService, DocumentService, int, int]:
    db = DatabaseManager(f"sqlite:///{(tmp_path / 'retrieval.db').as_posix()}")
    db.init_db()
    auth = LocalSQLiteAuthService(database=db)
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="test_retrieval",
    )
    embeddings = EmbeddingService()
    docs = DocumentService(
        database=db,
        store=store,
        embeddings=embeddings,
        uploads_dir=tmp_path / "uploads",
        chunk_size=500,
        chunk_overlap=50,
    )

    u1 = auth.register_user(
        "Student One", "s1@uni.edu", "PassWord123", "PassWord123", True
    ).user
    u2 = auth.register_user(
        "Student Two", "s2@uni.edu", "PassWord123", "PassWord123", True
    ).user
    assert u1 is not None and u2 is not None
    return db, store, embeddings, docs, u1.id, u2.id


def test_semantic_retrieval_with_page_citations_and_user_isolation(
    retrieval_env: tuple[
        DatabaseManager, ChromaVectorStore, EmbeddingService, DocumentService, int, int
    ],
) -> None:
    db, store, embeddings, docs, user_a, user_b = retrieval_env

    dbms_pdf = _pdf_from_pages(
        [
            "Chapter 1: Relational databases store structured data in tables with primary keys.",
            "Chapter 2: B+ Trees maintain balanced sorted indexes for fast range queries.",
            "Chapter 3: ACID properties ensure Atomicity, Consistency, Isolation, and Durability.",
        ]
    )
    ml_pdf = _pdf_from_pages(
        [
            "Gradient descent iteratively updates weights opposite to the loss gradient.",
        ]
    )

    ing_dbms = docs.ingest_pdf(user_id=user_a, filename="DBMS_Guide.pdf", file_bytes=dbms_pdf)
    ing_ml = docs.ingest_pdf(user_id=user_b, filename="ML_Notes.pdf", file_bytes=ml_pdf)
    assert ing_dbms.success and ing_dbms.document is not None
    assert ing_ml.success and ing_ml.document is not None

    # User A retrieves relevant chunk with exact page number and document name
    matches = retrieve_relevant_chunks(
        query="What are the ACID properties in database transactions?",
        user_id=user_a,
        top_k=2,
        database=db,
        store=store,
        embeddings=embeddings,
    )
    assert len(matches) >= 1
    top = matches[0]
    assert top.document_name == "DBMS_Guide.pdf"
    assert top.page_number == 3
    assert "Atomicity" in top.text
    assert 0.0 <= top.similarity_score <= 1.0

    # User B cannot retrieve User A's DBMS document even when requesting its ID explicitly
    blocked = retrieve_relevant_chunks(
        query="ACID properties",
        user_id=user_b,
        document_ids=[ing_dbms.document.id],
        top_k=5,
        database=db,
        store=store,
        embeddings=embeddings,
    )
    assert blocked == []

    # User B's unfiltered query only sees User B's own ML document
    b_matches = retrieve_relevant_chunks(
        query="ACID properties in databases",
        user_id=user_b,
        top_k=5,
        database=db,
        store=store,
        embeddings=embeddings,
    )
    assert all(m.document_name == "ML_Notes.pdf" for m in b_matches)
