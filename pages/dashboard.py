"""Main Mentora dashboard page after authentication."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from auth.authentication import auth_service
from core.session import SessionKeys, require_authentication, set_current_page
from services.document_service import document_service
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
    is_active: bool = True


FEATURE_CARDS: tuple[FeatureCardSpec, ...] = (
    FeatureCardSpec(
        key="library",
        title="Smart PDF Library",
        description="Upload, extract, index, and manage your academic textbooks, lecture slides, and papers.",
        icon="📚",
        route="library",
        status_label="Active • Library",
        button_label="Open Library",
    ),
    FeatureCardSpec(
        key="chat",
        title="Ask Mentora",
        description="Chat directly with your uploaded PDFs for accurate, citation-backed answers.",
        icon="💬",
        route="chat",
        status_label="Active • RAG Chat",
        button_label="Open Ask Mentora",
    ),
    FeatureCardSpec(
        key="summaries",
        title="Smart Summaries",
        description="Distill dense chapters and lectures into structured, downloadable summaries.",
        icon="📝",
        route="summaries",
        status_label="Active • Summaries",
        button_label="Generate Summary",
    ),
    FeatureCardSpec(
        key="mcq_practice",
        title="Practice MCQs",
        description="Generate and attempt interactive multiple-choice quizzes with instant scoring.",
        icon="🎯",
        route="mcq_practice",
        status_label="Active • Quiz",
        button_label="Start Quiz Practice",
    ),
    FeatureCardSpec(
        key="exam_preparation",
        title="Exam Preparation",
        description="Generate categorized short-answer, long-answer, and conceptual exam questions.",
        icon="🎓",
        route="exam_preparation",
        status_label="Active • Exam Prep",
        button_label="Open Exam Studio",
    ),
    FeatureCardSpec(
        key="revision",
        title="Quick Revision",
        description="Create concise revision sheets, comparison tables, and last-minute checklists.",
        icon="✨",
        route="revision",
        status_label="Active • Revision",
        button_label="Create Revision Notes",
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

    summary = document_service.get_library_summary(user_id)
    _, recent_docs = auth_service.get_user_document_stats(user_id)
    doc_count_text = (
        f"{summary.total_documents} document uploaded"
        if summary.total_documents == 1
        else f"{summary.total_documents} documents uploaded"
    )

    # Personalized Hero Header
    st.markdown(
        f"""
<div class="mentora-hero">
    <div>
        <div class="mentora-date-pill">{today_label}</div>
        <h1 class="mentora-hero-title">{greeting}, {first_name}</h1>
        <p class="mentora-hero-subtitle">
            Ready to make today's learning count? Your AI study workspace is ready.
        </p>
    </div>
    <div class="mentora-hero-meta">
        <div class="mentora-hero-meta-label">Indexed Study Library</div>
        <div class="mentora-hero-meta-value">{escape_html(doc_count_text)}</div>
        <div style="font-size:0.78rem; color:#71533D; margin-top:0.2rem;">
            {summary.processed_documents} processed • {summary.total_chunks} chunks
        </div>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )

    # Dismissible First-Time Onboarding Experience
    if not st.session_state.get(SessionKeys.ONBOARDING_DISMISSED, False):
        with st.container(border=True):
            st.markdown(
                """
<div style="font-size:0.74rem; font-weight:700; text-transform:uppercase; letter-spacing:0.08em; color:#8B654A; margin-bottom:0.2rem;">
    Getting Started
</div>
<h3 style="margin:0 0 0.25rem; font-family:'Cormorant Garamond', Georgia, serif; font-size:1.5rem; color:#38291F;">
    Welcome to Mentora. Your personal learning space starts here.
</h3>
<p style="margin:0 0 0.75rem; font-size:0.9rem; color:#71533D;">
    Follow these three quick steps to turn your course PDFs into an interactive study workspace:
</p>
""",
                unsafe_allow_html=True,
            )

            s1, s2, s3 = st.columns(3, gap="small")
            with s1:
                st.markdown(
                    """
<div class="mentora-step-item">
    <span class="mentora-step-num">1</span>
    <span class="mentora-step-text"><strong>Upload your study materials</strong> in My Library.</span>
</div>
""",
                    unsafe_allow_html=True,
                )
            with s2:
                st.markdown(
                    """
<div class="mentora-step-item">
    <span class="mentora-step-num">2</span>
    <span class="mentora-step-text"><strong>Ask questions</strong> and understand difficult concepts.</span>
</div>
""",
                    unsafe_allow_html=True,
                )
            with s3:
                st.markdown(
                    """
<div class="mentora-step-item">
    <span class="mentora-step-num">3</span>
    <span class="mentora-step-text"><strong>Prepare for examinations</strong> using AI-powered study tools.</span>
</div>
""",
                    unsafe_allow_html=True,
                )
            st.write("")
            ob_b1, ob_b2, _ = st.columns([1.4, 1.2, 1.8], gap="small")
            with ob_b1:
                if st.button(
                    "📚 Open PDF Library",
                    key="dash_onboarding_open_lib",
                    type="primary",
                    use_container_width=True,
                ):
                    set_current_page("library")
                    st.rerun()
            with ob_b2:
                if st.button(
                    "Dismiss guide",
                    key="dash_dismiss_onboarding_btn",
                    use_container_width=True,
                ):
                    auth_service.set_onboarding_dismissed(user_id, True)
                    st.session_state[SessionKeys.ONBOARDING_DISMISSED] = True
                    st.rerun()
        st.write("")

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
        if st.button("🗂️ Flashcards", key="qa_flashcards", use_container_width=True):
            set_current_page("flashcards")
            st.rerun()
    with qa4:
        if st.button("🧭 Topic Explorer", key="qa_explorer", use_container_width=True):
            set_current_page("topic_explorer")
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
                        if card.is_active
                        else "mentora-status-pill"
                    )
                    extra_stat = (
                        f'<div class="mentora-card-stat">{escape_html(doc_count_text)} ({summary.processed_documents} ready)</div>'
                        if card.key == "library"
                        else '<div class="mentora-card-stat" style="opacity:0.8;">Grounded in your PDFs</div>'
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

    # Recently Uploaded / Viewed Documents (real DB records only)
    with left_col:
        st.markdown(
            '<h2 class="mentora-section-title">Recently Uploaded &amp; Viewed PDFs</h2>',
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
        in <strong>My Library</strong> to unlock Ask Mentora, Summaries, Quizzes, and Revision Notes.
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

    # Study Activity Overview & Getting Started Guidance (real numbers only)
    with right_col:
        st.markdown(
            '<h2 class="mentora-section-title">Workspace Overview &amp; Guide</h2>',
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.markdown("**Real-Time Library Metrics**")
            st.markdown(
                f"""
<div class="mentora-info-row">
    <span class="mentora-info-label">Uploaded Documents</span>
    <span class="mentora-info-value">{summary.total_documents}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Processed &amp; Ready</span>
    <span class="mentora-info-value">{summary.processed_documents}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Pages &amp; Chunks Indexed</span>
    <span class="mentora-info-value">{summary.total_pages} pages • {summary.total_chunks} chunks</span>
</div>
""",
                unsafe_allow_html=True,
            )
            st.write("")
            st.markdown("**How to Study with Mentora**")
            st.markdown(
                """
<div class="mentora-step-list">
    <div class="mentora-step-item">
        <span class="mentora-step-num">1</span>
        <span class="mentora-step-text">Upload your PDFs in <strong>My Library</strong> to extract pages and index vectors.</span>
    </div>
    <div class="mentora-step-item">
        <span class="mentora-step-num">2</span>
        <span class="mentora-step-text">Use <strong>Ask Mentora</strong> for citation-backed Q&amp;A in Learn, Exam, or Quick mode.</span>
    </div>
    <div class="mentora-step-item">
        <span class="mentora-step-num">3</span>
        <span class="mentora-step-text">Reinforce mastery with <strong>Smart Summaries</strong>, <strong>Practice MCQs</strong>, <strong>Flashcards</strong>, and <strong>Revision Notes</strong>.</span>
    </div>
</div>
""",
                unsafe_allow_html=True,
            )
