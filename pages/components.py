"""Reusable UI components for Mentora's authenticated workspace."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import streamlit as st

from core.config import settings
from core.session import SessionKeys, set_current_page
from services.document_service import DocumentRecordDTO, document_service
from services.llm_service import llm_service
from services.study_context_helper import (
    DocumentSectionOption,
    detect_document_sections,
)
from utils.helpers import escape_html, get_svg_data_uri


@dataclass(frozen=True)
class SelectedStudyScope:
    """Normalized document, section, and optional topic selection for study pages."""

    document: DocumentRecordDTO
    section: Optional[DocumentSectionOption]
    topic_query: str


def render_coming_soon_page(
    *,
    kicker: str,
    title: str,
    subtitle: str,
    icon: str,
    milestone_day: str,
    capabilities: list[str],
    empty_title: str,
    empty_description: str,
) -> None:
    """Render a polished coming-soon workspace page for upcoming development days."""
    safe_kicker = escape_html(kicker)
    safe_title = escape_html(title)
    safe_subtitle = escape_html(subtitle)
    safe_empty_title = escape_html(empty_title)
    safe_empty_desc = escape_html(empty_description)
    safe_milestone = escape_html(milestone_day)

    st.markdown(
        f"""
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">{safe_kicker}</div>
    <h1 class="mentora-page-title">{icon} {safe_title}</h1>
    <p class="mentora-page-subtitle">{safe_subtitle}</p>
</div>
""",
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.45, 1.0], gap="large")

    with col_left:
        st.markdown(
            f"""
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">{icon}</div>
    <h3 class="mentora-empty-title">{safe_empty_title}</h3>
    <p class="mentora-empty-copy">{safe_empty_desc}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        st.write("")
        action_col1, action_col2 = st.columns(2)
        with action_col1:
            if st.button(
                "← Back to Dashboard",
                key=f"back_home_{title}",
                use_container_width=True,
            ):
                set_current_page("home")
                st.rerun()
        with action_col2:
            if st.button(
                "Open Settings",
                key=f"goto_settings_{title}",
                use_container_width=True,
            ):
                set_current_page("settings")
                st.rerun()

    with col_right:
        with st.container(border=True):
            st.markdown(
                f'<span class="mentora-status-pill mentora-status-pill--active">{safe_milestone}</span>',
                unsafe_allow_html=True,
            )
            st.markdown("### Planned Capabilities")
            for idx, item in enumerate(capabilities, start=1):
                safe_item = escape_html(item)
                st.markdown(
                    f"""
<div class="mentora-step-item" style="margin-bottom: 0.45rem;">
    <span class="mentora-step-num">{idx}</span>
    <span class="mentora-step-text">{safe_item}</span>
</div>
""",
                    unsafe_allow_html=True,
                )


def render_brand_logo_header(heading: str, subheading: str) -> None:
    """Render the centered Mentora logo and title block for auth screens."""
    logo_uri = get_svg_data_uri(settings.assets_dir / "logo.svg")
    logo_html = (
        f'<img src="{logo_uri}" alt="Mentora logo" />'
        if logo_uri
        else '<div class="mentora-icon-badge">M</div>'
    )
    st.markdown(
        f"""
<div class="mentora-auth-header">
    {logo_html}
    <div class="mentora-auth-brand">MENTORA</div>
    <h1 class="mentora-auth-heading">{escape_html(heading)}</h1>
    <p class="mentora-auth-sub">{escape_html(subheading)}</p>
</div>
""",
        unsafe_allow_html=True,
    )


def render_ai_study_header(kicker: str, title: str, subtitle: str) -> bool:
    """Render a consistent study-tool banner and check Gemini API configuration."""
    st.markdown(
        f"""
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">{escape_html(kicker)}</div>
    <h1 class="mentora-page-title">{escape_html(title)}</h1>
    <p class="mentora-page-subtitle">{escape_html(subtitle)}</p>
</div>
""",
        unsafe_allow_html=True,
    )
    configured = llm_service.is_configured()
    if not configured:
        st.warning(
            "AI services are not configured yet. Please contact the application "
            "administrator (or add `GEMINI_API_KEY` to your `.env` file to generate AI study content)."
        )
    return configured


def render_document_scope_picker(
    *,
    user_id: int,
    key_prefix: str,
    allow_section: bool = True,
    allow_topic: bool = True,
    topic_placeholder: str = "Optional topic focus (e.g., Binary Trees, Recursion)",
) -> Optional[SelectedStudyScope]:
    """Render a shared document + chapter/page-range + topic selector for study tools."""
    ready_docs = document_service.list_user_documents(user_id, status_filter="ready")
    if not ready_docs:
        st.markdown(
            """
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">📚</div>
    <h3 class="mentora-empty-title">Upload a PDF to get started</h3>
    <p class="mentora-empty-copy">
        Your study tools generate grounded materials directly from your uploaded documents.
        Head over to <strong>My Library</strong> to upload and index your first PDF.
    </p>
</div>
""",
            unsafe_allow_html=True,
        )
        st.write("")
        if st.button(
            "📚 Open My Library",
            key=f"{key_prefix}_empty_goto_lib",
            type="primary",
        ):
            set_current_page("library")
            st.rerun()
        return None

    doc_map = {doc.id: doc for doc in ready_docs}
    selected_doc_id = st.selectbox(
        "Select Study Document",
        options=list(doc_map.keys()),
        format_func=lambda did: (
            f"📄 {doc_map[did].original_filename} "
            f"({doc_map[did].page_count} pages • {doc_map[did].chunk_count} chunks)"
        ),
        key=f"{key_prefix}_doc_select",
    )
    selected_doc = doc_map[selected_doc_id]

    selected_section: Optional[DocumentSectionOption] = None
    topic_query = ""

    if allow_section or allow_topic:
        c1, c2 = st.columns(2 if (allow_section and allow_topic) else 1, gap="small")
        if allow_section:
            sections = detect_document_sections(
                user_id=user_id,
                document_id=selected_doc.id,
                docs_service=document_service,
            )
            with c1:
                if sections:
                    sec_idx = st.selectbox(
                        "Chapter or Page Range",
                        options=list(range(len(sections))),
                        format_func=lambda i: sections[i].label,
                        key=f"{key_prefix}_section_select_{selected_doc.id}",
                    )
                    selected_section = sections[sec_idx]
        if allow_topic:
            target_col = c2 if allow_section else c1
            with target_col:
                topic_query = st.text_input(
                    "Topic / Chapter Filter (Optional)",
                    placeholder=topic_placeholder,
                    key=f"{key_prefix}_topic_input",
                )

    return SelectedStudyScope(
        document=selected_doc,
        section=selected_section,
        topic_query=topic_query.strip(),
    )


def render_copy_and_download_bar(
    *,
    key_prefix: str,
    markdown_content: str,
    text_content: str | None = None,
    base_filename: str = "mentora_notes",
) -> None:
    """Render copy-friendly view toggle and .md / .txt download buttons."""
    col1, col2, col3 = st.columns(3, gap="small")
    with col1:
        st.download_button(
            "⬇️ Download Markdown (.md)",
            data=markdown_content,
            file_name=f"{base_filename}.md",
            mime="text/markdown",
            key=f"{key_prefix}_dl_md",
            use_container_width=True,
        )
    if text_content is not None:
        with col2:
            st.download_button(
                "⬇️ Download Text (.txt)",
                data=text_content,
                file_name=f"{base_filename}.txt",
                mime="text/plain",
                key=f"{key_prefix}_dl_txt",
                use_container_width=True,
            )
    copy_col = col3 if text_content is not None else col2
    with copy_col:
        show_copy = st.checkbox(
            "📋 Show Copyable Text",
            value=False,
            key=f"{key_prefix}_copy_toggle",
        )
    if show_copy:
        st.caption("Use the copy icon at the top-right corner of the box below:")
        st.code(markdown_content, language="markdown")


def get_session_user_name() -> str:
    """Return the authenticated student's display name from session state."""
    return str(st.session_state.get(SessionKeys.USER_NAME) or "Student")
