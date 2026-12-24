"""Ask Mentora RAG chat module (Day 3 foundation preview)."""

from __future__ import annotations

from core.session import require_authentication
from pages.components import render_coming_soon_page


def render() -> None:
    """Render the Ask Mentora conversational study assistant page."""
    if not require_authentication():
        return

    render_coming_soon_page(
        kicker="Context-Aware AI Tutor",
        title="Ask Mentora",
        subtitle="Ask questions across your study materials and receive grounded, citation-backed answers.",
        icon="💬",
        milestone_day="Scheduled for Day 3",
        capabilities=[
            "Retrieval-Augmented Generation (RAG) grounded directly in your uploaded PDFs.",
            "Page-level source citations so you can verify every explanation in seconds.",
            "Step-by-step concept breakdowns tailored for university and exam preparation.",
        ],
        empty_title="Conversational PDF Q&A arrives in Day 3",
        empty_description=(
            "Once your documents are indexed in Day 2, Ask Mentora will pair ChromaDB retrieval "
            "with Google Gemini to answer questions with exact context from your textbooks and notes."
        ),
    )
