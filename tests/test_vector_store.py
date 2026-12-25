"""Unit tests for persistent ChromaDB storage, retrieval, deletion, and user isolation."""

from __future__ import annotations

from pathlib import Path

from services.embedding_service import EmbeddingService
from services.text_splitter import DocumentChunk
from services.vector_store import ChromaVectorStore


def test_vector_store_persistence_filtering_isolation_and_deletion(
    tmp_path: Path,
) -> None:
    store_dir = tmp_path / "vector_store"
    embeddings = EmbeddingService()
    store = ChromaVectorStore(
        persist_directory=store_dir,
        collection_name="test_mentora_docs",
    )

    chunks_u1_doc1 = [
        DocumentChunk(
            chunk_id="doc_10_p1_c0",
            text="Newton's second law states that force equals mass times acceleration (F = ma).",
            metadata={
                "document_id": "10",
                "user_id": "1",
                "document_name": "Physics.pdf",
                "page_number": 1,
                "chunk_index": 0,
                "source": "Physics.pdf",
            },
        ),
        DocumentChunk(
            chunk_id="doc_10_p2_c1",
            text="Kinetic energy is proportional to mass and velocity squared.",
            metadata={
                "document_id": "10",
                "user_id": "1",
                "document_name": "Physics.pdf",
                "page_number": 2,
                "chunk_index": 1,
                "source": "Physics.pdf",
            },
        ),
    ]
    chunks_u1_doc2 = [
        DocumentChunk(
            chunk_id="doc_11_p1_c0",
            text="DNA replication relies on DNA polymerase and helicase enzymes.",
            metadata={
                "document_id": "11",
                "user_id": "1",
                "document_name": "Biology.pdf",
                "page_number": 1,
                "chunk_index": 0,
                "source": "Biology.pdf",
            },
        )
    ]
    chunks_u2_doc3 = [
        DocumentChunk(
            chunk_id="doc_20_p1_c0",
            text="Private study notes of user 2 on organic chemistry synthesis.",
            metadata={
                "document_id": "20",
                "user_id": "2",
                "document_name": "Chem_Private.pdf",
                "page_number": 1,
                "chunk_index": 0,
                "source": "Chem_Private.pdf",
            },
        )
    ]

    all_chunks = chunks_u1_doc1 + chunks_u1_doc2 + chunks_u2_doc3
    vecs = embeddings.embed_texts([c.text for c in all_chunks])
    assert store.add_chunks(all_chunks, vecs) == 4

    # Re-instantiate store against same directory to prove persistence
    reloaded_store = ChromaVectorStore(
        persist_directory=store_dir,
        collection_name="test_mentora_docs",
    )

    q_physics = embeddings.embed_query("What is Newton's second law F = ma?")
    hits_u1 = reloaded_store.similarity_search(
        query_embedding=q_physics,
        user_id=1,
        top_k=3,
    )
    assert len(hits_u1) == 3
    assert hits_u1[0].metadata["document_name"] == "Physics.pdf"
    assert hits_u1[0].metadata["page_number"] == 1
    assert all(h.metadata["user_id"] == "1" for h in hits_u1)

    # Document-specific filter returns only Biology.pdf
    hits_bio_only = reloaded_store.similarity_search(
        query_embedding=embeddings.embed_query("DNA replication enzymes"),
        user_id=1,
        document_ids=[11],
        top_k=5,
    )
    assert len(hits_bio_only) == 1
    assert hits_bio_only[0].metadata["document_id"] == "11"

    # User B cannot retrieve User A's documents even when asking a physics question
    hits_u2 = reloaded_store.similarity_search(
        query_embedding=q_physics,
        user_id=2,
        top_k=5,
    )
    assert all(h.metadata["user_id"] == "2" for h in hits_u2)
    assert all(h.metadata["document_id"] != "10" for h in hits_u2)

    # User B cannot delete User A's document chunks
    deleted_by_other = reloaded_store.delete_document_chunks(document_id=10, user_id=2)
    assert deleted_by_other == 0
    assert reloaded_store.count_document_chunks(document_id=10, user_id=1) == 2

    # Owner User A can delete document 10 completely
    deleted_by_owner = reloaded_store.delete_document_chunks(document_id=10, user_id=1)
    assert deleted_by_owner == 2
    assert reloaded_store.count_document_chunks(document_id=10, user_id=1) == 0
