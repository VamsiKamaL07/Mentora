"""Intelligent page-aware text chunking service using LangChain text splitters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from core.config import settings
from services.pdf_processor import PageExtraction


@dataclass(frozen=True)
class DocumentChunk:
    """A semantically coherent text chunk with page and ownership metadata."""

    chunk_id: str
    text: str
    metadata: dict[str, Any]


def build_text_splitter(
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> RecursiveCharacterTextSplitter:
    """Create a configured RecursiveCharacterTextSplitter preserving paragraph boundaries."""
    resolved_size = chunk_size if chunk_size is not None else settings.chunk_size
    resolved_overlap = (
        chunk_overlap if chunk_overlap is not None else settings.chunk_overlap
    )
    if resolved_size <= 0:
        raise ValueError("chunk_size must be a positive integer.")
    if resolved_overlap < 0 or resolved_overlap >= resolved_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size.")

    return RecursiveCharacterTextSplitter(
        chunk_size=resolved_size,
        chunk_overlap=resolved_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=len,
        is_separator_regex=False,
    )


def split_pages_into_chunks(
    *,
    pages: list[PageExtraction],
    document_id: str | int,
    document_name: str,
    user_id: str | int,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[DocumentChunk]:
    """Split extracted PDF pages into chunks while retaining exact page numbers."""
    if not pages:
        return []

    splitter = build_text_splitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    doc_id_str = str(document_id)
    user_id_str = str(user_id)

    chunks: list[DocumentChunk] = []
    chunk_index = 0

    for page in pages:
        cleaned_page = (page.text or "").strip()
        if not cleaned_page:
            continue

        page_pieces = splitter.split_text(cleaned_page)
        for piece in page_pieces:
            normalized_piece = piece.strip()
            if not normalized_piece:
                continue

            chunk_id = f"doc_{doc_id_str}_p{page.page_number}_c{chunk_index}"
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    text=normalized_piece,
                    metadata={
                        "document_id": doc_id_str,
                        "user_id": user_id_str,
                        "document_name": document_name,
                        "page_number": int(page.page_number),
                        "chunk_index": int(chunk_index),
                        "source": document_name,
                    },
                )
            )
            chunk_index += 1

    return chunks
