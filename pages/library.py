"""Smart PDF Library module (Day 2 foundation preview)."""

from __future__ import annotations

import streamlit as st

from auth.authentication import auth_service
from core.session import SessionKeys, require_authentication
from pages.components import render_coming_soon_page


def render() -> None:
    """Render the Smart PDF Library page."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    total_docs, _ = auth_service.get_user_document_stats(user_id)

    render_coming_soon_page(
        kicker="Smart PDF Library",
        title="My Library",
        subtitle=f"Centralized storage and indexing for your study PDFs ({total_docs} uploaded).",
        icon="📚",
        milestone_day="Scheduled for Day 2",
        capabilities=[
            "Drag-and-drop academic PDF uploads with automatic text extraction via PyMuPDF.",
            "Smart chunking and semantic vector indexing stored locally in ChromaDB.",
            "Document metadata, page counts, search filtering, and quick deletion controls.",
        ],
        empty_title="Your PDF Library is ready for Day 2",
        empty_description=(
            "PDF upload, text extraction, and semantic indexing will be enabled in Day 2. "
            "Your SQLite document schema is already initialized and linked to your account."
        ),
    )
