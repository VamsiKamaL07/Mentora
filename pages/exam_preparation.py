"""Exam Preparation module (Day 5 foundation preview)."""

from __future__ import annotations

from core.session import require_authentication
from pages.components import render_coming_soon_page


def render() -> None:
    """Render the Exam Preparation page."""
    if not require_authentication():
        return

    render_coming_soon_page(
        kicker="Assessment Readiness",
        title="Exam Preparation",
        subtitle="Practice likely short-answer, long-form, and analytical exam questions from your syllabus.",
        icon="🎓",
        milestone_day="Scheduled for Day 5",
        capabilities=[
            "Curated short-answer and essay-style examination prompts grounded in your notes.",
            "Structured model answers highlighting key marking points and terminology.",
            "Topic-wise readiness checklists to focus your final study hours.",
        ],
        empty_title="Exam Preparation Studio arrives in Day 5",
        empty_description=(
            "Prepare confidently for midterms and finals with structured exam questions "
            "synthesized directly from your uploaded lectures and textbooks."
        ),
    )
