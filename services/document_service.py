"""Document ingestion, library querying, previewing, and consistent deletion."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from auth.database import DatabaseManager, db_manager
from auth.models import Document, utc_now
from core.config import settings
from services.embedding_service import EmbeddingService, embedding_service
from services.pdf_processor import (
    PDFProcessingError,
    PageExtraction,
    compute_sha256,
    extract_page_previews_from_file,
    extract_pdf_pages,
    sanitize_filename,
)
from services.text_splitter import split_pages_into_chunks
from services.vector_store import ChromaVectorStore, vector_store

logger = logging.getLogger("mentora.document_service")

ProgressCallback = Callable[[float, str], None]


@dataclass(frozen=True)
class DocumentRecordDTO:
    """Safe document metadata returned to UI pages (never leaks host paths)."""

    id: int
    user_id: int
    title: str
    original_filename: str
    file_size: int
    page_count: int
    extracted_character_count: int
    chunk_count: int
    processing_status: str
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime
    last_viewed_at: Optional[datetime]


@dataclass(frozen=True)
class LibrarySummaryDTO:
    """Aggregate statistics displayed on the My Library page."""

    total_documents: int
    processed_documents: int
    total_pages: int
    total_chunks: int


@dataclass(frozen=True)
class IngestionResult:
    """Outcome of a PDF upload and RAG indexing pipeline run."""

    success: bool
    message: str
    document: Optional[DocumentRecordDTO] = None
    error_code: Optional[str] = None


@dataclass(frozen=True)
class DeletionResult:
    """Outcome of a complete document deletion operation."""

    success: bool
    message: str
    deleted_chunks: int = 0


def _to_document_dto(doc: Document) -> DocumentRecordDTO:
    return DocumentRecordDTO(
        id=doc.id,
        user_id=doc.user_id,
        title=doc.title,
        original_filename=doc.original_filename,
        file_size=doc.file_size,
        page_count=doc.page_count,
        extracted_character_count=doc.extracted_character_count,
        chunk_count=doc.chunk_count,
        processing_status=doc.processing_status,
        error_message=doc.error_message,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        last_viewed_at=doc.last_viewed_at,
    )


class DocumentService:
    """Coordinates PDF validation, storage, chunking, embedding, and ChromaDB indexing."""

    def __init__(
        self,
        *,
        database: DatabaseManager | None = None,
        store: ChromaVectorStore | None = None,
        embeddings: EmbeddingService | None = None,
        uploads_dir: Path | str | None = None,
        max_upload_size_bytes: int | None = None,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> None:
        self.db = database or db_manager
        self.store = store or vector_store
        self.embeddings = embeddings or embedding_service
        self.uploads_dir = Path(uploads_dir or settings.uploads_dir).resolve()
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.max_upload_size_bytes = (
            max_upload_size_bytes
            if max_upload_size_bytes is not None
            else settings.max_upload_size_bytes
        )
        self.chunk_size = chunk_size if chunk_size is not None else settings.chunk_size
        self.chunk_overlap = (
            chunk_overlap if chunk_overlap is not None else settings.chunk_overlap
        )

    def _user_upload_dir(self, user_id: int) -> Path:
        user_dir = (self.uploads_dir / f"user_{int(user_id)}").resolve()
        if not user_dir.is_relative_to(self.uploads_dir):
            raise ValueError("Invalid user upload directory path.")
        user_dir.mkdir(parents=True, exist_ok=True)
        return user_dir

    def _resolve_stored_file_path(
        self, user_id: int, stored_filename: str
    ) -> Path:
        if not stored_filename:
            raise ValueError("Missing stored filename.")
        user_dir = self._user_upload_dir(user_id)
        safe_leaf = Path(stored_filename).name
        target = (user_dir / safe_leaf).resolve()
        if not target.is_relative_to(user_dir):
            raise ValueError("Invalid stored file path.")
        return target

    def ingest_pdf(
        self,
        *,
        user_id: int,
        filename: str,
        file_bytes: bytes,
        progress_callback: ProgressCallback | None = None,
    ) -> IngestionResult:
        """Execute the full PDF validation -> extraction -> chunking -> ChromaDB pipeline."""
        notify = progress_callback or (lambda _pct, _msg: None)
        safe_name = sanitize_filename(filename)
        notify(0.10, "Reading PDF...")

        # 1. Validate PDF signature, size, encryption, and extract page-level text
        try:
            notify(0.25, "Extracting text...")
            extraction = extract_pdf_pages(
                file_bytes,
                filename=safe_name,
                max_size_bytes=self.max_upload_size_bytes,
            )
        except PDFProcessingError as exc:
            logger.warning(
                "PDF rejected for user_id=%s file=%s code=%s",
                user_id,
                safe_name,
                exc.error_code,
            )
            return IngestionResult(
                success=False,
                message=exc.message,
                error_code=exc.error_code,
            )

        file_hash = compute_sha256(file_bytes)

        # 2. Prevent duplicate uploads per user using SHA-256 content hash
        try:
            with self.db.session_scope() as session:
                existing = session.scalar(
                    select(Document).where(
                        Document.user_id == user_id,
                        Document.file_hash == file_hash,
                    )
                )
                if existing is not None:
                    return IngestionResult(
                        success=False,
                        message=(
                            f"This document is already in your library as "
                            f"'{existing.original_filename}'."
                        ),
                        error_code="duplicate_document",
                    )
        except SQLAlchemyError as exc:
            logger.exception("Duplicate check failed: %s", exc)
            return IngestionResult(
                False,
                "Unable to check library records right now. Please try again.",
                error_code="database_error",
            )

        # 3. Create initial DB record & store validated PDF file safely
        stored_filename = f"{uuid4().hex}_{safe_name}"
        stored_path = self._resolve_stored_file_path(user_id, stored_filename)
        created_doc_id: Optional[int] = None

        try:
            stored_path.write_bytes(file_bytes)

            with self.db.session_scope() as session:
                doc = Document(
                    user_id=user_id,
                    title=extraction.title or Path(safe_name).stem,
                    original_filename=safe_name,
                    stored_filename=stored_filename,
                    file_hash=file_hash,
                    file_size=len(file_bytes),
                    page_count=extraction.page_count,
                    extracted_character_count=extraction.total_characters,
                    chunk_count=0,
                    processing_status="processing",
                    error_message=None,
                )
                session.add(doc)
                session.flush()
                created_doc_id = doc.id

            # 4. Intelligent page-aware chunking
            notify(0.48, "Creating text chunks...")
            chunks = split_pages_into_chunks(
                pages=extraction.pages,
                document_id=created_doc_id,
                document_name=safe_name,
                user_id=user_id,
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
            )
            if not chunks:
                raise PDFProcessingError(
                    "No usable text chunks could be created from this PDF.",
                    error_code="no_chunks_created",
                )

            # 5. Generate semantic embeddings in batches
            notify(0.70, "Generating embeddings...")
            vectors = self.embeddings.embed_texts([c.text for c in chunks])

            # 6. Persist chunks + vectors in ChromaDB
            notify(0.88, "Saving document knowledge...")
            self.store.add_chunks(chunks, vectors)

            # 7. Finalize metadata in SQLite
            with self.db.session_scope() as session:
                doc = session.get(Document, created_doc_id)
                if doc is None:
                    raise RuntimeError("Document record disappeared during indexing.")
                doc.chunk_count = len(chunks)
                doc.processing_status = "ready"
                doc.updated_at = utc_now()
                session.flush()
                dto = _to_document_dto(doc)

            notify(1.0, "Processing complete.")
            logger.info(
                "Ingested document id=%s user_id=%s pages=%s chunks=%s",
                dto.id,
                user_id,
                dto.page_count,
                dto.chunk_count,
            )
            return IngestionResult(
                success=True,
                message=(
                    f"'{dto.original_filename}' processed: {dto.page_count} pages, "
                    f"{dto.chunk_count} knowledge chunks indexed."
                ),
                document=dto,
            )
        except IntegrityError as exc:
            self._cleanup_failed_ingestion(user_id, created_doc_id, stored_path)
            err_detail = str(exc).lower()
            if "unique" in err_detail or "uq_user_document_hash" in err_detail or "file_hash" in err_detail:
                return IngestionResult(
                    False,
                    "This document already exists in your library.",
                    error_code="duplicate_document",
                )
            logger.exception("Unexpected IntegrityError during PDF ingestion: %s", exc)
            return IngestionResult(
                False,
                "Unable to save document metadata due to a database error. Please try again.",
                error_code="database_error",
            )
        except PDFProcessingError as exc:
            self._cleanup_failed_ingestion(user_id, created_doc_id, stored_path)
            return IngestionResult(False, exc.message, error_code=exc.error_code)
        except Exception as exc:
            logger.exception("Document ingestion failed: %s", exc)
            self._cleanup_failed_ingestion(user_id, created_doc_id, stored_path)
            return IngestionResult(
                False,
                "We encountered an error while indexing your PDF. No partial data was kept.",
                error_code="ingestion_failed",
            )

    def _cleanup_failed_ingestion(
        self,
        user_id: int,
        document_id: Optional[int],
        stored_path: Path,
    ) -> None:
        """Roll back vectors, uploaded file, and DB row after a failed ingestion."""
        if document_id is not None:
            try:
                self.store.delete_document_chunks(document_id, user_id)
            except Exception as exc:
                logger.warning("Failed vector rollback for doc %s: %s", document_id, exc)
            try:
                with self.db.session_scope() as session:
                    doc = session.get(Document, document_id)
                    if doc is not None:
                        session.delete(doc)
            except Exception as exc:
                logger.warning("Failed DB rollback for doc %s: %s", document_id, exc)

        try:
            if stored_path.is_file():
                stored_path.unlink()
        except OSError as exc:
            logger.warning("Failed file rollback for %s: %s", stored_path.name, exc)

    def get_library_summary(self, user_id: int) -> LibrarySummaryDTO:
        """Return real aggregate metrics for the authenticated student's library."""
        try:
            with self.db.session_scope() as session:
                total_docs = (
                    session.scalar(
                        select(func.count(Document.id)).where(
                            Document.user_id == user_id
                        )
                    )
                    or 0
                )
                ready_docs = (
                    session.scalar(
                        select(func.count(Document.id)).where(
                            Document.user_id == user_id,
                            Document.processing_status == "ready",
                        )
                    )
                    or 0
                )
                total_pages = (
                    session.scalar(
                        select(func.coalesce(func.sum(Document.page_count), 0)).where(
                            Document.user_id == user_id,
                            Document.processing_status == "ready",
                        )
                    )
                    or 0
                )
                total_chunks = (
                    session.scalar(
                        select(func.coalesce(func.sum(Document.chunk_count), 0)).where(
                            Document.user_id == user_id,
                            Document.processing_status == "ready",
                        )
                    )
                    or 0
                )
                return LibrarySummaryDTO(
                    total_documents=int(total_docs),
                    processed_documents=int(ready_docs),
                    total_pages=int(total_pages),
                    total_chunks=int(total_chunks),
                )
        except SQLAlchemyError as exc:
            logger.exception("Failed to query library summary: %s", exc)
            return LibrarySummaryDTO(0, 0, 0, 0)

    def list_user_documents(
        self,
        user_id: int,
        *,
        search_query: str = "",
        status_filter: str = "all",
        sort_by: str = "recent",
    ) -> list[DocumentRecordDTO]:
        """List a user's documents with filtering and sorting."""
        try:
            with self.db.session_scope() as session:
                stmt = select(Document).where(Document.user_id == user_id)

                cleaned_search = (search_query or "").strip()
                if cleaned_search:
                    like_expr = f"%{cleaned_search}%"
                    stmt = stmt.where(
                        Document.original_filename.ilike(like_expr)
                        | Document.title.ilike(like_expr)
                    )

                if status_filter and status_filter != "all":
                    stmt = stmt.where(Document.processing_status == status_filter)

                if sort_by == "alpha":
                    stmt = stmt.order_by(func.lower(Document.original_filename).asc())
                else:
                    stmt = stmt.order_by(Document.created_at.desc(), Document.id.desc())

                rows = session.scalars(stmt).all()
                return [_to_document_dto(doc) for doc in rows]
        except SQLAlchemyError as exc:
            logger.exception("Failed to list documents for user %s: %s", user_id, exc)
            return []

    def get_document_details(
        self,
        user_id: int,
        document_id: int,
        *,
        mark_viewed: bool = False,
    ) -> Optional[DocumentRecordDTO]:
        """Return document metadata strictly if owned by user_id."""
        try:
            with self.db.session_scope() as session:
                doc = session.scalar(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                if doc is None:
                    return None
                if mark_viewed:
                    doc.last_viewed_at = utc_now()
                    session.flush()
                return _to_document_dto(doc)
        except SQLAlchemyError as exc:
            logger.exception("Failed to fetch document %s: %s", document_id, exc)
            return None

    def get_document_page_previews(
        self,
        user_id: int,
        document_id: int,
        *,
        max_pages: int = 8,
    ) -> list[PageExtraction]:
        """Extract page-numbered previews for a document owned by user_id."""
        try:
            with self.db.session_scope() as session:
                doc = session.scalar(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                if doc is None or not doc.stored_filename:
                    return []
                stored_name = doc.stored_filename

            pdf_path = self._resolve_stored_file_path(user_id, stored_name)
            return extract_page_previews_from_file(pdf_path, max_pages=max_pages)
        except Exception as exc:
            logger.warning("Preview failed for doc %s: %s", document_id, exc)
            return []

    def delete_document(self, user_id: int, document_id: int) -> DeletionResult:
        """Verify ownership, remove ChromaDB vectors, delete PDF file, and drop DB row."""
        try:
            with self.db.session_scope() as session:
                doc = session.scalar(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                if doc is None:
                    return DeletionResult(
                        False,
                        "Document not found or you do not have permission to delete it.",
                    )
                stored_filename = doc.stored_filename
                original_filename = doc.original_filename
        except SQLAlchemyError as exc:
            logger.exception("Failed to verify ownership before deletion: %s", exc)
            return DeletionResult(
                False,
                "Could not verify document record right now. Please try again.",
            )

        # 1. Delete vectors from ChromaDB first to prevent orphaned embeddings
        try:
            deleted_chunks = self.store.delete_document_chunks(document_id, user_id)
        except Exception as exc:
            logger.exception("Vector deletion failed for doc %s: %s", document_id, exc)
            return DeletionResult(
                False,
                "Could not remove vector embeddings from knowledge store. Deletion aborted safely.",
            )

        # 2. Remove stored PDF file if present
        if stored_filename:
            try:
                pdf_path = self._resolve_stored_file_path(user_id, stored_filename)
                if pdf_path.is_file():
                    pdf_path.unlink()
            except Exception as exc:
                logger.exception("File removal failed for doc %s: %s", document_id, exc)
                return DeletionResult(
                    False,
                    "Vector chunks were cleared, but the stored PDF file could not be removed.",
                    deleted_chunks=deleted_chunks,
                )

        # 3. Delete SQLite metadata record
        try:
            with self.db.session_scope() as session:
                doc = session.scalar(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                if doc is not None:
                    session.delete(doc)
        except SQLAlchemyError as exc:
            logger.exception("DB deletion failed for doc %s: %s", document_id, exc)
            return DeletionResult(
                False,
                "Embeddings and file were removed, but metadata deletion failed. Please retry.",
                deleted_chunks=deleted_chunks,
            )

        logger.info(
            "Deleted document id=%s (%s) for user_id=%s (%s chunks)",
            document_id,
            original_filename,
            user_id,
            deleted_chunks,
        )
        return DeletionResult(
            True,
            f"Deleted '{original_filename}' and its {deleted_chunks} indexed knowledge chunks.",
            deleted_chunks=deleted_chunks,
        )


document_service = DocumentService()
