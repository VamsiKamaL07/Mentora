"""Quick Revision Notes module (Day 5 foundation preview)."""

from __future__ import annotations

from core.session import require_authentication
from pages.components import render_coming_soon_page


def render() -> None:
    """Render the Revision Notes page."""
    if not require_authentication():
        return

    render_coming_soon_page(
        kicker="Rapid Review",
        title="Revision Notes",
        subtitle="Condense key concepts, formulas, and definitions into crisp last-minute revision sheets.",
        icon="✨",
        milestone_day="Scheduled for Day 5",
        capabilities=[
            "One-page high-yield cheat sheets tailored for pre-exam review.",
            "Highlighted core definitions, comparisons, and memory anchors.",
            "Clean formatting designed for rapid reading on desktop or export.",
        ],
        empty_title="Quick Revision Notes arrive in Day 5",
        empty_description=(
            "Revision Notes will synthesize your uploaded materials into compact, memorable "
            "study sheets built for fast recall right before an exam."
        ),
    )
