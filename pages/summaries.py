"""Smart Summaries module (Day 4 foundation preview)."""

from __future__ import annotations

from core.session import require_authentication
from pages.components import render_coming_soon_page


def render() -> None:
    """Render the Smart Summaries page."""
    if not require_authentication():
        return

    render_coming_soon_page(
        kicker="Automated Synthesis",
        title="Smart Summaries",
        subtitle="Transform lengthy chapters and dense lecture slides into clear, structured takeaways.",
        icon="📝",
        milestone_day="Scheduled for Day 4",
        capabilities=[
            "Executive overviews, section-by-section breakdowns, and key terminology lists.",
            "Adjustable summary depth: quick 1-minute brief or detailed chapter study guide.",
            "Exportable markdown notes linked directly to your source PDFs.",
        ],
        empty_title="Chapter & Document Summaries arrive in Day 4",
        empty_description=(
            "This workspace will let you select any PDF from your library and generate "
            "high-clarity summaries without losing critical definitions or formulas."
        ),
    )
