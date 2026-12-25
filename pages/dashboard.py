"""Main Mentora dashboard page after authentication."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from auth.authentication import auth_service
from core.session import SessionKeys, require_authentication, set_current_page
from utils.helpers import (
    escape_html,
    format_display_date,
    get_first_name,
    get_time_greeting,
)


@dataclass(frozen=True)
class FeatureCardSpec:
    """Definition for a feature card on the Mentora dashboard."""

    key: str
    title: str
    description: str
    icon: str
    route: str
    status_label: str
    button_label: str
    is_active_day1: bool = False


FEATURE_CARDS: tuple[FeatureCardSpec, ...] = (
    FeatureCardSpec(
        key="library",
        title="Smart PDF Library",
        description="Upload, organize, and manage your academic textbooks, lecture slides, and research papers.",
        icon="📚",
        route="library",
        status_label="Active • Day 2",
        button_label="Open Library",
        is_active_day1=True,
    ),
    FeatureCardSpec(
        key="chat",
        title="Ask Mentora",
        description="Chat directly with your uploaded PDFs for accurate, context-aware academic answers.",
        icon="💬",
        route="chat",
        status_label="Coming Day 3",
        button_label="Explore Chat",
    ),
    FeatureCardSpec(
        key="summaries",
        title="Smart Summaries",
        description="Distill dense chapters and lectures into structured, easy-to-digest summaries.",
        icon="📝",
        route="summaries",
        status_label="Coming Day 4",
        button_label="View Summaries",
    ),
    FeatureCardSpec(
        key="mcq_practice",
        title="Practice MCQs",
        description="Generate and attempt targeted multiple-choice quizzes to test concept retention.",
        icon="🎯",
        route="mcq_practice",
        status_label="Coming Day 4",
        button_label="Open Practice",
    ),
    FeatureCardSpec(
        key="exam_preparation",
        title="Exam Preparation",
        description="Identify high-yield examination questions and structured model answers from your notes.",
        icon="🎓",
        route="exam_preparation",
        status_label="Coming Day 5",
        button_label="Exam Studio",
    ),
    FeatureCardSpec(
        key="revision",
        title="Quick Revision",
        description="Create concise last-minute revision sheets, definitions, and key formula cards.",
        icon="✨",
        route="revision",
        status_label="Coming Day 5",
        button_label="Revision Notes",
    ),
)


def render() -> None:
    """Render the authenticated Mentora student dashboard."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    full_name = str(st.session_state.get(SessionKeys.USER_NAME) or "Student")
    first_name = escape_html(get_first_name(full_name))
    greeting = get_time_greeting()
    today_label = escape_html(format_display_date())

    total_docs, recent_docs = auth_service.get_user_document_stats(user_id)
    doc_count_text = (
        f"{total_docs} document uploaded"
        if total_docs == 1
        else f"{total_docs} documents uploaded"
    )

    # Personalized Hero Header
    st.markdown(
        f"""
<div class="mentora-hero">
    <div>
        <div class="mentora-date-pill">{today_label}</div>
        <h1 class="mentora-hero-title">{greeting}, {first_name}</h1>
        <p class="mentora-hero-subtitle">
            Ready to make today's learning count? Your personal study workspace is set up and ready.
        </p>
    </div>
    <div class="mentora-hero-meta">
        <div class="mentora-hero-meta-label">PDF Library</div>
        <div class="mentora-hero-meta-value">{escape_html(doc_count_text)}</div>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )

    # Quick Action Strip
    qa1, qa2, qa3, qa4 = st.columns(4, gap="small")
    with qa1:
        if st.button("📚 My PDF Library", key="qa_library", type="primary", use_container_width=True):
            set_current_page("library")
            st.rerun()
    with qa2:
        if st.button("💬 Ask Mentora", key="qa_chat", use_container_width=True):
            set_current_page("chat")
            st.rerun()
    with qa3:
        if st.button("👤 My Profile", key="qa_profile", use_container_width=True):
            set_current_page("profile")
            st.rerun()
    with qa4:
        if st.button("⚙️ Workspace Settings", key="qa_settings", use_container_width=True):
            set_current_page("settings")
            st.rerun()

    st.markdown('<h2 class="mentora-section-title">Your Learning Suite</h2>', unsafe_allow_html=True)

    # Six Feature Cards in a balanced 3x2 grid
    for row_start in range(0, len(FEATURE_CARDS), 3):
        cols = st.columns(3, gap="medium")
        for col, card in zip(cols, FEATURE_CARDS[row_start : row_start + 3]):
            with col:
                with st.container(border=True):
                    pill_cls = (
                        "mentora-status-pill mentora-status-pill--active"
                        if card.is_active_day1
                        else "mentora-status-pill"
                    )
                    extra_stat = (
                        f'<div class="mentora-card-stat">{escape_html(doc_count_text)}</div>'
                        if card.key == "library"
                        else '<div class="mentora-card-stat" style="opacity:0.75;">RAG-powered workflow</div>'
                    )
                    st.markdown(
                        f"""
<div class="mentora-card-top">
    <div class="mentora-icon-badge">{card.icon}</div>
    <span class="{pill_cls}">{escape_html(card.status_label)}</span>
</div>
<h3 class="mentora-card-title">{escape_html(card.title)}</h3>
<p class="mentora-card-desc">{escape_html(card.description)}</p>
{extra_stat}
""",
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        card.button_label,
                        key=f"dash_card_{card.key}",
                        use_container_width=True,
                    ):
                        set_current_page(card.route)
                        st.rerun()

    st.write("")
    left_col, right_col = st.columns([1.3, 1.0], gap="large")

    # Recently Viewed Documents (honest empty state when 0 documents exist)
    with left_col:
        st.markdown(
            '<h2 class="mentora-section-title">Recently Viewed Documents</h2>',
            unsafe_allow_html=True,
        )
        if not recent_docs:
            st.markdown(
                """
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">📄</div>
    <h3 class="mentora-empty-title">No study documents yet</h3>
    <p class="mentora-empty-copy">
        Your library is ready! Upload your first PDF textbook, lecture slide deck, or paper
        in <strong>My Library</strong> to extract and index its knowledge.
    </p>
</div>
""",
                unsafe_allow_html=True,
            )
            st.write("")
            if st.button(
                "Upload Your First PDF →",
                key="dash_empty_goto_library",
                type="primary",
            ):
                set_current_page("library")
                st.rerun()
        else:
            for doc in recent_docs:
                with st.container(border=True):
                    c1, c2 = st.columns([3.2, 1.1])
                    with c1:
                        st.markdown(f"**📄 {doc.filename}**")
                        st.caption(
                            f"{doc.page_count} pages • {doc.chunk_count} chunks • {doc.processing_status.title()}"
                        )
                    with c2:
                        if st.button(
                            "Open",
                            key=f"dash_open_doc_{doc.id}",
                            use_container_width=True,
                        ):
                            st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = doc.id
                            set_current_page("library")
                            st.rerun()

    # Study Activity Overview & Getting Started Guidance
    with right_col:
        st.markdown(
            '<h2 class="mentora-section-title">Study Activity &amp; Getting Started</h2>',
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.markdown("**Workspace Overview**")
            st.markdown(
                f"""
<div class="mentora-info-row">
    <span class="mentora-info-label">Account Status</span>
    <span class="mentora-info-value">Active Student Workspace</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Documents Indexed</span>
    <span class="mentora-info-value">{total_docs}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Current Release</span>
    <span class="mentora-info-value">Day 2 • PDF &amp; RAG</span>
</div>
""",
                unsafe_allow_html=True,
            )
            st.write("")
            st.markdown("**Getting Started Checklist**")
            st.markdown(
                """
<div class="mentora-step-list">
    <div class="mentora-step-item">
        <span class="mentora-step-num">1</span>
        <span class="mentora-step-text">Verify your display name and study notification preferences in <strong>Settings</strong>.</span>
    </div>
    <div class="mentora-step-item">
        <span class="mentora-step-num">2</span>
        <span class="mentora-step-text">Upload your course PDFs in <strong>My Library</strong> to extract text and index semantic chunks.</span>
    </div>
    <div class="mentora-step-item">
        <span class="mentora-step-num">3</span>
        <span class="mentora-step-text">Preview <strong>Ask Mentora</strong> (Day 3) where indexed documents power citation-backed Q&amp;A.</span>
    </div>
</div>
""",
                unsafe_allow_html=True,
            )
