"""Quick Revision Notes AI generation and export service."""

from __future__ import annotations

from typing import Optional

from auth.database import DatabaseManager
from models.study_schemas import RevisionNotesResponse
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService, llm_service
from services.study_context_helper import (
    STUDY_GROUNDING_SYSTEM_RULE,
    gather_study_context,
)
from services.vector_store import ChromaVectorStore


class RevisionService:
    """Creates concise, scannable revision sheets grounded in student PDFs."""

    def __init__(
        self,
        *,
        ai_service: LLMService | None = None,
        database: DatabaseManager | None = None,
        store: ChromaVectorStore | None = None,
        embeddings: EmbeddingService | None = None,
        docs_service: DocumentService | None = None,
    ) -> None:
        self.ai = ai_service or llm_service
        self.db = database
        self.store = store
        self.embeddings = embeddings
        self.docs_service = docs_service

    def generate_revision_notes(
        self,
        *,
        user_id: int,
        document_id: int,
        topic_query: str = "",
        start_page: Optional[int] = None,
        end_page: Optional[int] = None,
        scope_label: str = "Full Document",
    ) -> RevisionNotesResponse:
        """Generate structured, concise revision notes for an owned document."""
        bundle = gather_study_context(
            user_id=user_id,
            document_id=document_id,
            topic_query=topic_query,
            start_page=start_page,
            end_page=end_page,
            scope_label=scope_label,
            top_k=10,
            database=self.db,
            store=self.store,
            embeddings=self.embeddings,
            docs_service=self.docs_service,
        )

        prompt = (
            f"Create concise Quick Revision Notes for last-minute study.\n"
            f"DOCUMENT: {bundle.document.original_filename}\n"
            f"SCOPE: {bundle.scope_label}\n\n"
            "RULES:\n"
            "- Keep explanations crisp and avoid long paragraphs.\n"
            "- Include `important_definitions`, `key_concepts`, `important_formulas` (ONLY if supported in text), "
            "`short_explanations`, `concept_differences` (comparisons between related terms), "
            "`key_points_to_remember`, `last_minute_checklist`, and `source_pages`.\n"
            "- Never fabricate formulas or technical claims not present in the source.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        notes = self.ai.generate_structured(
            prompt=prompt,
            response_schema=RevisionNotesResponse,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.2,
            validation_retries=2,
        )
        return notes.model_copy(
            update={
                "document_name": bundle.document.original_filename,
                "scope_label": bundle.scope_label,
                "source_pages": sorted(set(notes.source_pages or bundle.page_numbers)),
            }
        )


def format_revision_markdown(notes: RevisionNotesResponse) -> str:
    """Format RevisionNotesResponse into clean Markdown with tables and checklists."""
    pages_str = ", ".join(str(p) for p in notes.source_pages) or "N/A"
    lines = [
        f"# Quick Revision Notes — {notes.document_name}",
        f"**Scope:** {notes.scope_label} | **Source Pages:** {pages_str}",
        "",
    ]
    if notes.important_definitions:
        lines.append("## Important Definitions")
        lines.extend(
            f"- **{d.term}:** {d.definition}" for d in notes.important_definitions
        )
        lines.append("")
    if notes.key_concepts:
        lines.append("## Key Concepts")
        lines.extend(f"- {c}" for c in notes.key_concepts)
        lines.append("")
    if notes.important_formulas:
        lines.append("## Important Formulas")
        lines.extend(f"- `{f}`" for f in notes.important_formulas)
        lines.append("")
    if notes.short_explanations:
        lines.append("## Short Explanations")
        lines.extend(f"- {e}" for e in notes.short_explanations)
        lines.append("")
    if notes.concept_differences:
        lines.extend(
            [
                "## Concept Comparisons",
                "| Concept A | Concept B | Key Difference |",
                "| --- | --- | --- |",
            ]
        )
        for row in notes.concept_differences:
            lines.append(f"| {row.concept_a} | {row.concept_b} | {row.difference} |")
        lines.append("")
    if notes.key_points_to_remember:
        lines.append("## Key Points to Remember")
        lines.extend(f"- {k}" for k in notes.key_points_to_remember)
        lines.append("")
    if notes.last_minute_checklist:
        lines.append("## Last-Minute Revision Checklist")
        lines.extend(f"- [ ] {item}" for item in notes.last_minute_checklist)
    return "\n".join(lines).strip()


def format_revision_text(notes: RevisionNotesResponse) -> str:
    """Format RevisionNotesResponse into clean plain text."""
    return (
        format_revision_markdown(notes)
        .replace("**", "")
        .replace("## ", "")
        .replace("# ", "")
        .replace("`", "")
    )


revision_service = RevisionService()
