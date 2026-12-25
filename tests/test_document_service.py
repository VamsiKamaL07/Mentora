"""Integration tests for DocumentService ingestion, duplicates, deletion, and ownership."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from auth.authentication import LocalSQLiteAuthService
from auth.database import DatabaseManager
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.vector_store import ChromaVectorStore


def _build_pdf_bytes(pages: list[str], title: str = "") -> bytes:
    doc = fitz.open()
    if title:
        doc.set_metadata({"title": title})
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.fixture()
def isolated_doc_env(
    tmp_path: Path,
) -> tuple[DocumentService, LocalSQLiteAuthService, ChromaVectorStore]:
    db = DatabaseManager(f"sqlite:///{(tmp_path / 'docs.db').as_posix()}")
    db.init_db()
    auth = LocalSQLiteAuthService(database=db)
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="test_doc_service",
    )
    doc_service = DocumentService(
        database=db,
        store=store,
        embeddings=EmbeddingService(),
        uploads_dir=tmp_path / "uploads",
        max_upload_size_bytes=5 * 1024 * 1024,
        chunk_size=400,
        chunk_overlap=50,
    )
    return doc_service, auth, store


def _create_test_user(auth: LocalSQLiteAuthService, email: str, name: str) -> int:
    res = auth.register_user(
        full_name=name,
        email=email,
        password="StudyPass2026",
        confirm_password="StudyPass2026",
        accepted_terms=True,
    )
    assert res.success and res.user is not None
    return res.user.id


def test_ingest_duplicate_preview_search_and_delete(
    isolated_doc_env: tuple[DocumentService, LocalSQLiteAuthService, ChromaVectorStore],
) -> None:
    doc_service, auth, store = isolated_doc_env
    user_a = _create_test_user(auth, "alice@uni.edu", "Alice Scholar")
    user_b = _create_test_user(auth, "bob@uni.edu", "Bob Scholar")

    pdf_bytes = _build_pdf_bytes(
        [
            "Operating Systems manage CPU scheduling, memory paging, and file systems.",
            "Virtual memory maps virtual addresses to physical frames using page tables.",
        ],
        title="OS Fundamentals",
    )

    stages: list[str] = []
    result = doc_service.ingest_pdf(
        user_id=user_a,
        filename="Operating_Systems.pdf",
        file_bytes=pdf_bytes,
        progress_callback=lambda _pct, msg: stages.append(msg),
    )

    assert result.success is True
    assert result.document is not None
    assert result.document.page_count == 2
    assert result.document.chunk_count >= 2
    assert result.document.processing_status == "ready"
    assert "Reading PDF..." in stages
    assert "Processing complete." in stages

    # Duplicate upload for same user is prevented
    dup_res = doc_service.ingest_pdf(
        user_id=user_a,
        filename="Operating_Systems_Copy.pdf",
        file_bytes=pdf_bytes,
    )
    assert dup_res.success is False
    assert dup_res.error_code == "duplicate_document"

    # Different user can upload the same textbook independently
    user_b_res = doc_service.ingest_pdf(
        user_id=user_b,
        filename="Operating_Systems.pdf",
        file_bytes=pdf_bytes,
    )
    assert user_b_res.success is True

    # Library summary & search
    summary_a = doc_service.get_library_summary(user_a)
    assert summary_a.total_documents == 1
    assert summary_a.processed_documents == 1
    assert summary_a.total_pages == 2
    assert summary_a.total_chunks == result.document.chunk_count

    filtered = doc_service.list_user_documents(user_a, search_query="Operating")
    assert len(filtered) == 1
    assert doc_service.list_user_documents(user_a, search_query="Nonexistent") == []

    # Page previews preserve page numbers
    previews = doc_service.get_document_page_previews(user_a, result.document.id)
    assert [p.page_number for p in previews] == [1, 2]

    # User B cannot view or delete User A's document
    assert doc_service.get_document_details(user_b, result.document.id) is None
    denied_delete = doc_service.delete_document(user_b, result.document.id)
    assert denied_delete.success is False

    # Owner deletes document cleanly across ChromaDB, filesystem, and SQLite
    deleted = doc_service.delete_document(user_a, result.document.id)
    assert deleted.success is True
    assert deleted.deleted_chunks == result.document.chunk_count
    assert store.count_document_chunks(result.document.id, user_a) == 0
    assert doc_service.get_library_summary(user_a).total_documents == 0
    assert list((doc_service.uploads_dir / f"user_{user_a}").glob("*.pdf")) == []
