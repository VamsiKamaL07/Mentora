"""AI Smart Summaries service grounded in uploaded student PDFs."""

from __future__ import annotations

from typing import Optional

from auth.database import DatabaseManager
from models.study_schemas import SummaryLength, SummaryResponse, SummaryStyle
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService, llm_service
from services.study_context_helper import (
    STUDY_GROUNDING_SYSTEM_RULE,
    gather_study_context,
)
from services.vector_store import ChromaVectorStore

STYLE_DIRECTIVES: dict[SummaryStyle, str] = {
    SummaryStyle.QUICK_OVERVIEW: "Provide a crisp high-level summary focusing on core takeaways.",
    SummaryStyle.DETAILED: "Provide a thorough, structured study summary covering concepts, definitions, examples, and formulas.",
    SummaryStyle.EXAM_ORIENTED: "Focus on exam-critical definitions, high-yield points, formulas, and concise recall cues.",
    SummaryStyle.BEGINNER_FRIENDLY: "Explain concepts in clear, approachable everyday language with simple examples.",
}

LENGTH_DIRECTIVES: dict[SummaryLength, str] = {
    SummaryLength.SHORT: "Keep each section brief (3-4 key bullets).",
    SummaryLength.MEDIUM: "Provide balanced depth (5-7 bullets and key definitions).",
    SummaryLength.COMPREHENSIVE: "Provide thorough coverage (7-10 bullets, rich examples, and all supported formulas).",
}


class SummaryService:
    """Generates structured document/chapter summaries and formatted exports."""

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

    def generate_summary(
        self,
        *,
        user_id: int,
        document_id: int,
        style: SummaryStyle = SummaryStyle.DETAILED,
        length: SummaryLength = SummaryLength.MEDIUM,
        topic_query: str = "",
        start_page: Optional[int] = None,
        end_page: Optional[int] = None,
        scope_label: str = "Full Document",
    ) -> SummaryResponse:
        """Generate a validated, grounded SummaryResponse for an owned PDF."""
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
            f"DOCUMENT: {bundle.document.original_filename}\n"
            f"SCOPE: {bundle.scope_label}\n"
            f"STYLE: {style.value} — {STYLE_DIRECTIVES[style]}\n"
            f"LENGTH: {length.value} — {LENGTH_DIRECTIVES[length]}\n\n"
            "Instructions:\n"
            "- Populate `chapter_overview`, `main_concepts`, `important_definitions`, "
            "`key_points`, `examples` (only when supported), `formulas` (only when present), "
            "`final_takeaway`, and `source_pages`.\n"
            "- Do NOT invent chapter names, examples, or formulas not supported by the text.\n"
            "- Set `document_name` to the exact document filename, `scope_label` to the scope, "
            "and `style` to the requested style.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        summary = self.ai.generate_structured(
            prompt=prompt,
            response_schema=SummaryResponse,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.25,
        )
        return summary.model_copy(
            update={
                "document_name": bundle.document.original_filename,
                "scope_label": bundle.scope_label,
                "style": style,
                "source_pages": sorted(set(summary.source_pages or bundle.page_numbers)),
            }
        )


def format_summary_markdown(summary: SummaryResponse) -> str:
    """Format a SummaryResponse into clean, downloadable Markdown."""
    pages_str = ", ".join(str(p) for p in summary.source_pages) or "N/A"
    lines = [
        f"# {summary.document_name} — {summary.style.value}",
        f"**Scope:** {summary.scope_label} | **Source Pages:** {pages_str}",
        "",
        "## Overview",
        summary.chapter_overview,
        "",
    ]
    if summary.main_concepts:
        lines.append("## Main Concepts")
        lines.extend(f"- {item}" for item in summary.main_concepts)
        lines.append("")
    if summary.important_definitions:
        lines.append("## Important Definitions")
        lines.extend(
            f"- **{item.term}:** {item.definition}"
            for item in summary.important_definitions
        )
        lines.append("")
    if summary.key_points:
        lines.append("## Key Points")
        lines.extend(f"- {pt}" for pt in summary.key_points)
        lines.append("")
    if summary.examples:
        lines.append("## Examples")
        lines.extend(f"- {ex}" for ex in summary.examples)
        lines.append("")
    if summary.formulas:
        lines.append("## Important Formulas")
        lines.extend(f"- `{formula}`" for formula in summary.formulas)
        lines.append("")
    lines.extend(["## Final Takeaway", summary.final_takeaway])
    return "\n".join(lines).strip()


def format_summary_text(summary: SummaryResponse) -> str:
    """Format a SummaryResponse into clean plain text (.txt export)."""
    md = format_summary_markdown(summary)
    return md.replace("**", "").replace("## ", "").replace("# ", "").replace("`", "")


summary_service = SummaryService()
