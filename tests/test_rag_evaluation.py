"""Tests verifying Mentora's RAG evaluation benchmark passes all checks."""

from __future__ import annotations

from pathlib import Path

from tests.evaluate_rag import run_evaluation


def test_rag_evaluation_benchmark(tmp_path: Path) -> None:
    results = run_evaluation(work_dir=tmp_path)
    assert results["answerable_cases"] == 8
    assert results["document_hit_count"] == 8
    assert results["page_citation_hit_count"] == 8
    assert results["unsupported_cases"] == 2
    assert results["unsupported_rejected_count"] == 2
