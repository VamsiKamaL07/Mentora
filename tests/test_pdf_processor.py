"""Unit tests for Mentora's PyMuPDF validation and page-preserving extraction."""

from __future__ import annotations

import fitz
import pytest

from services.pdf_processor import (
    PDFProcessingError,
    clean_extracted_text,
    compute_sha256,
    extract_pdf_pages,
    sanitize_filename,
)


def _make_pdf_bytes(
    pages_text: list[str],
    *,
    title: str = "",
    password: str | None = None,
) -> bytes:
    """Create a real in-memory PDF using PyMuPDF for testing."""
    doc = fitz.open()
    if title:
        doc.set_metadata({"title": title, "author": "Mentora Test"})
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    if password:
        raw = doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password,
        )
    else:
        raw = doc.tobytes()
    doc.close()
    return raw


def test_valid_single_and_multipage_extraction_preserves_page_numbers() -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "Page one introduces Data Structures and Asymptotic Analysis.\n\nBig-O notation bounds growth.",
            "Page two covers Arrays and Linked Lists in memory.",
            "Page three explains Stacks, Queues, and Recursion.",
        ],
        title="Data Structures Handbook",
    )

    result = extract_pdf_pages(pdf_bytes, filename="Data Structures.pdf")
    assert result.title == "Data Structures Handbook"
    assert result.page_count == 3
    assert result.non_empty_pages == 3
    assert result.total_characters > 50

    assert [p.page_number for p in result.pages] == [1, 2, 3]
    assert "Data Structures" in result.pages[0].text
    assert "Arrays and Linked Lists" in result.pages[1].text
    assert "Stacks, Queues" in result.pages[2].text


def test_multipage_with_blank_page_and_math_preservation() -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "Quadratic formula: x = (-b +- sqrt(b^2 - 4ac)) / (2a)",
            "",
            "Mean squared error: MSE = (1/n) * sum((y_i - y_hat)^2) <= epsilon",
        ]
    )

    result = extract_pdf_pages(pdf_bytes, filename="math_notes.pdf")
    assert result.page_count == 3
    assert result.non_empty_pages == 2
    assert result.pages[1].text == ""
    assert result.pages[1].char_count == 0
    assert "b^2 - 4ac" in result.pages[0].text
    assert "<= epsilon" in result.pages[2].text


def test_clean_extracted_text_preserves_paragraphs_and_normalizes_whitespace() -> None:
    raw = "Line   one\t\twith spaces.\r\n\r\n\r\n\r\nParagraph two   here.\x00"
    cleaned = clean_extracted_text(raw)
    assert cleaned == "Line one with spaces.\n\nParagraph two here."


def test_reject_empty_and_invalid_and_oversized_files() -> None:
    with pytest.raises(PDFProcessingError) as empty_exc:
        extract_pdf_pages(b"", filename="empty.pdf")
    assert empty_exc.value.error_code == "empty_file"

    with pytest.raises(PDFProcessingError) as sig_exc:
        extract_pdf_pages(b"Not a real PDF file", filename="fake.pdf")
    assert sig_exc.value.error_code == "invalid_pdf_signature"

    sample_pdf = _make_pdf_bytes(["Some study content here."])
    with pytest.raises(PDFProcessingError) as size_exc:
        extract_pdf_pages(sample_pdf, filename="big.pdf", max_size_bytes=50)
    assert size_exc.value.error_code == "file_too_large"


def test_reject_corrupted_encrypted_and_scanned_pdfs() -> None:
    with pytest.raises(PDFProcessingError) as corrupt_exc:
        extract_pdf_pages(b"%PDF-1.4\n%%corrupted-binary-payload", filename="bad.pdf")
    assert corrupt_exc.value.error_code == "corrupted_pdf"

    locked_pdf = _make_pdf_bytes(["Confidential notes."], password="secret")
    with pytest.raises(PDFProcessingError) as enc_exc:
        extract_pdf_pages(locked_pdf, filename="locked.pdf")
    assert enc_exc.value.error_code == "encrypted_pdf"

    scanned_pdf = _make_pdf_bytes(["", "   "])
    with pytest.raises(PDFProcessingError) as scan_exc:
        extract_pdf_pages(scanned_pdf, filename="scanned.pdf")
    assert scan_exc.value.error_code == "no_extractable_text"
    assert "OCR" in scan_exc.value.message


def test_filename_sanitization_and_sha256() -> None:
    assert sanitize_filename("../../secret/notes?.txt") == "notes_.txt.pdf"
    assert sanitize_filename("Lecture 01.pdf") == "Lecture 01.pdf"
    assert compute_sha256(b"abc") == compute_sha256(b"abc")
    assert compute_sha256(b"abc") != compute_sha256(b"abd")
