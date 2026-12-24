"""Practice MCQs module (Day 4 foundation preview)."""

from __future__ import annotations

from core.session import require_authentication
from pages.components import render_coming_soon_page


def render() -> None:
    """Render the MCQ Practice page."""
    if not require_authentication():
        return

    render_coming_soon_page(
        kicker="Active Recall",
        title="MCQ Practice",
        subtitle="Test your mastery with document-grounded multiple-choice quizzes and instant explanations.",
        icon="🎯",
        milestone_day="Scheduled for Day 4",
        capabilities=[
            "Generate custom quizzes by topic, chapter, or difficulty level from your PDFs.",
            "Interactive quiz runner with immediate answer feedback and rationale.",
            "Review missed concepts alongside relevant passages from your source documents.",
        ],
        empty_title="Interactive MCQ Generation arrives in Day 4",
        empty_description=(
            "Practice MCQs will automatically turn your study documents into active-recall quizzes "
            "so you remember longer instead of passively re-reading."
        ),
    )
