"""PDF validation, metadata extraction, and page-preserving text extraction via PyMuPDF."""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import fitz

from core.config import settings

logger = logging.getLogger("mentora.pdf_processor")

PDF_MAGIC = b"%PDF-"


class PDFProcessingError(Exception):
    """Domain error raised when a PDF cannot be validated or extracted."""

    def __init__(self, message: str, error_code: str = "pdf_error") -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code


@dataclass(frozen=True)
class PageExtraction:
    """Cleaned text and character statistics for a single PDF page (1-indexed)."""

    page_number: int
    text: str
    char_count: int


@dataclass(frozen=True)
class PDFExtractionResult:
    """Structured extraction output retaining page-level provenance."""

    title: str
    author: str
    page_count: int
    total_characters: int
    non_empty_pages: int
    pages: list[PageExtraction]


def compute_sha256(data: bytes) -> str:
    """Return lowercase SHA-256 hex digest of raw file bytes."""
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Strip directory paths and unsafe characters to prevent path traversal."""
    base_name = Path(filename or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base_name).strip(" .")
    if not cleaned:
        cleaned = "document.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:200]


def clean_extracted_text(raw_text: str) -> str:
    """Normalize whitespace and line breaks while preserving paragraphs and math symbols."""
    if not raw_text:
        return ""

    text = raw_text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    cleaned_lines: list[str] = []
    for line in text.split("\n"):
        # Collapse excessive horizontal spaces/tabs while keeping math operators intact
        normalized_line = re.sub(r"[ \t\f\v]+", " ", line).strip()
        cleaned_lines.append(normalized_line)

    joined = "\n".join(cleaned_lines)
    # Collapse 3+ consecutive newlines to paragraph break while keeping meaningful paragraphs
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def validate_pdf_bytes(
    file_bytes: bytes,
    filename: str = "document.pdf",
    max_size_bytes: int | None = None,
) -> None:
    """Validate raw PDF content (size, non-empty, magic header) before extraction."""
    limit = max_size_bytes if max_size_bytes is not None else settings.max_upload_size_bytes

    if not file_bytes:
        raise PDFProcessingError(
            "The uploaded file is empty. Please choose a valid PDF document.",
            error_code="empty_file",
        )

    if len(file_bytes) > limit:
        max_mb = round(limit / (1024 * 1024), 1)
        raise PDFProcessingError(
            f"'{sanitize_filename(filename)}' exceeds the {max_mb:g} MB upload limit.",
            error_code="file_too_large",
        )

    header_window = file_bytes[:1024].lstrip()
    if PDF_MAGIC not in header_window:
        raise PDFProcessingError(
            "Invalid file format. Only genuine PDF documents are accepted.",
            error_code="invalid_pdf_signature",
        )


def extract_pdf_pages(
    file_bytes: bytes,
    filename: str = "document.pdf",
    max_size_bytes: int | None = None,
) -> PDFExtractionResult:
    """Validate and extract cleaned page-by-page text from a PDF byte payload."""
    validate_pdf_bytes(file_bytes, filename=filename, max_size_bytes=max_size_bytes)
    safe_name = sanitize_filename(filename)

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        logger.warning("Failed to open PDF %s: %s", safe_name, exc)
        raise PDFProcessingError(
            "This PDF appears corrupted or unreadable. Please try exporting or repairing it.",
            error_code="corrupted_pdf",
        ) from exc

    try:
        if doc.needs_pass:
            # Try empty owner password first; reject if user password is required
            if not doc.authenticate(""):
                raise PDFProcessingError(
                    "This PDF is password-protected. Please upload an unlocked copy.",
                    error_code="encrypted_pdf",
                )

        if doc.page_count <= 0:
            raise PDFProcessingError(
                "This PDF contains zero pages and cannot be indexed.",
                error_code="empty_pdf",
            )

        metadata = doc.metadata or {}
        raw_title = (metadata.get("title") or "").strip()
        title = raw_title if raw_title else Path(safe_name).stem
        author = (metadata.get("author") or "").strip()

        pages: list[PageExtraction] = []
        total_chars = 0
        non_empty_pages = 0

        for idx in range(doc.page_count):
            page_num = idx + 1
            try:
                page = doc.load_page(idx)
                raw_page_text = page.get_text("text") or ""
            except Exception as exc:
                logger.warning(
                    "Error extracting page %s of %s: %s", page_num, safe_name, exc
                )
                raw_page_text = ""

            cleaned = clean_extracted_text(raw_page_text)
            char_count = len(cleaned)
            if char_count > 0:
                non_empty_pages += 1
                total_chars += char_count

            pages.append(
                PageExtraction(
                    page_number=page_num,
                    text=cleaned,
                    char_count=char_count,
                )
            )

        non_whitespace_chars = sum(
            len(re.sub(r"\s+", "", p.text)) for p in pages
        )
        if non_whitespace_chars < 10:
            raise PDFProcessingError(
                "No extractable text was found in this PDF. It appears to be a scanned "
                "or image-only document, and OCR support is not yet available in Mentora.",
                error_code="no_extractable_text",
            )

        return PDFExtractionResult(
            title=title[:250],
            author=author[:120],
            page_count=doc.page_count,
            total_characters=total_chars,
            non_empty_pages=non_empty_pages,
            pages=pages,
        )
    finally:
        doc.close()


def extract_page_previews_from_file(
    pdf_path: Path,
    max_pages: int = 8,
    max_chars_per_page: int = 1200,
) -> list[PageExtraction]:
    """Read cleaned text previews with page numbers directly from a stored PDF."""
    if not pdf_path.is_file():
        return []

    previews: list[PageExtraction] = []
    try:
        with fitz.open(str(pdf_path)) as doc:
            limit = min(doc.page_count, max_pages)
            for idx in range(limit):
                raw_text = doc.load_page(idx).get_text("text") or ""
                cleaned = clean_extracted_text(raw_text)
                if not cleaned:
                    continue
                snippet = (
                    cleaned[:max_chars_per_page].rstrip() + "..."
                    if len(cleaned) > max_chars_per_page
                    else cleaned
                )
                previews.append(
                    PageExtraction(
                        page_number=idx + 1,
                        text=snippet,
                        char_count=len(cleaned),
                    )
                )
    except Exception as exc:
        logger.warning("Failed to generate page previews from %s: %s", pdf_path.name, exc)
    return previews
