"""Unit tests for Mentora's page-aware LangChain text chunking service."""

from __future__ import annotations

from services.pdf_processor import PageExtraction
from services.text_splitter import split_pages_into_chunks


def test_chunk_creation_overlap_and_metadata_preservation() -> None:
    page1_sentences = " ".join(
        f"Sentence {i} explains binary search trees and balanced AVL rotations."
        for i in range(1, 20)
    )
    page2_sentences = " ".join(
        f"Graph traversal {i} uses breadth-first search and depth-first search."
        for i in range(1, 15)
    )

    pages = [
        PageExtraction(page_number=1, text=page1_sentences, char_count=len(page1_sentences)),
        PageExtraction(page_number=2, text=page2_sentences, char_count=len(page2_sentences)),
    ]

    chunks = split_pages_into_chunks(
        pages=pages,
        document_id=42,
        document_name="Algorithms.pdf",
        user_id=7,
        chunk_size=300,
        chunk_overlap=60,
    )

    assert len(chunks) >= 4
    page1_chunks = [c for c in chunks if c.metadata["page_number"] == 1]
    page2_chunks = [c for c in chunks if c.metadata["page_number"] == 2]
    assert len(page1_chunks) >= 2
    assert len(page2_chunks) >= 2

    # Verify consecutive chunks on page 1 share overlapping characters
    tail_of_first = page1_chunks[0].text[-25:]
    assert any(word in page1_chunks[1].text for word in tail_of_first.split() if len(word) > 3)

    # Verify chunk metadata structure and sequential chunk indices
    for expected_idx, chunk in enumerate(chunks):
        assert chunk.metadata["document_id"] == "42"
        assert chunk.metadata["user_id"] == "7"
        assert chunk.metadata["document_name"] == "Algorithms.pdf"
        assert chunk.metadata["source"] == "Algorithms.pdf"
        assert chunk.metadata["chunk_index"] == expected_idx
        assert chunk.chunk_id.startswith(f"doc_42_p{chunk.metadata['page_number']}_c{expected_idx}")


def test_empty_pages_produce_no_chunks() -> None:
    pages = [
        PageExtraction(page_number=1, text="", char_count=0),
        PageExtraction(page_number=2, text="   \n\n  ", char_count=0),
    ]
    chunks = split_pages_into_chunks(
        pages=pages,
        document_id=1,
        document_name="Empty.pdf",
        user_id=1,
    )
    assert chunks == []
