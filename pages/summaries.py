"""Smart Summaries page (Day 4)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.session import SessionKeys, require_authentication
from models.study_schemas import SummaryLength, SummaryResponse, SummaryStyle
from pages.components import (
    render_ai_study_header,
    render_copy_and_download_bar,
    render_document_scope_picker,
)
from services.llm_service import LLMServiceError
from services.study_context_helper import StudyContextError
from services.summary_service import (
    format_summary_markdown,
    format_summary_text,
    summary_service,
)


def _render_summary_result(summary: SummaryResponse) -> None:
    """Render formatted summary sections, export controls, and citations."""
    pages_label = ", ".join(str(p) for p in summary.source_pages) or "Document passages"
    st.caption(
        f"**Document:** {summary.document_name} • **Scope:** {summary.scope_label} • "
        f"**Style:** {summary.style.value} • **Source Pages:** {pages_label}"
    )

    with st.container(border=True):
        st.markdown("### Chapter / Document Overview")
        st.write(summary.chapter_overview)

        if summary.main_concepts:
            st.markdown("### Main Concepts")
            for concept in summary.main_concepts:
                st.markdown(f"- {concept}")

        if summary.important_definitions:
            st.markdown("### Important Definitions")
            for item in summary.important_definitions:
                st.markdown(f"- **{item.term}:** {item.definition}")

        if summary.key_points:
            st.markdown("### Key Points")
            for point in summary.key_points:
                st.markdown(f"- {point}")

        if summary.examples:
            st.markdown("### Examples")
            for example in summary.examples:
                st.markdown(f"- {example}")

        if summary.formulas:
            st.markdown("### Important Formulas")
            for formula in summary.formulas:
                st.code(formula, language="text")

        st.info(f"**Final Takeaway:** {summary.final_takeaway}")

    st.write("")
    md_text = format_summary_markdown(summary)
    plain_text = format_summary_text(summary)
    slug = Path(summary.document_name).stem.replace(" ", "_")
    render_copy_and_download_bar(
        key_prefix="summary_export",
        markdown_content=md_text,
        text_content=plain_text,
        base_filename=f"{slug}_summary",
    )


def render() -> None:
    """Render the Smart Summaries page."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    render_ai_study_header(
        kicker="Automated Synthesis",
        title="📝 Smart Summaries",
        subtitle="Convert dense academic PDFs into structured, readable chapter and topic summaries.",
    )

    with st.container(border=True):
        scope = render_document_scope_picker(
            user_id=user_id,
            key_prefix="summary",
            allow_section=True,
            allow_topic=True,
            topic_placeholder="Optional topic or chapter focus",
        )
        if scope is None:
            return

        c1, c2 = st.columns(2, gap="small")
        with c1:
            style_val = st.selectbox(
                "Summary Style",
                options=[s.value for s in SummaryStyle],
                key="summary_style_select",
            )
        with c2:
            length_val = st.selectbox(
                "Summary Length",
                options=[ln.value for ln in SummaryLength],
                index=1,
                key="summary_length_select",
            )

        b1, b2 = st.columns([1.4, 1.0], gap="small")
        generate_clicked = b1.button(
            "✨ Generate Summary",
            key="summary_generate_btn",
            type="primary",
            use_container_width=True,
        )
        regen_clicked = b2.button(
            "🔄 Regenerate",
            key="summary_regenerate_btn",
            use_container_width=True,
            disabled="active_summary_result" not in st.session_state,
        )

    if generate_clicked or regen_clicked:
        try:
            with st.spinner("Synthesizing structured summary from your PDF..."):
                result = summary_service.generate_summary(
                    user_id=user_id,
                    document_id=scope.document.id,
                    style=SummaryStyle(style_val),
                    length=SummaryLength(length_val),
                    topic_query=scope.topic_query,
                    start_page=scope.section.start_page if scope.section else None,
                    end_page=scope.section.end_page if scope.section else None,
                    scope_label=(
                        scope.section.label if scope.section else "Full Document"
                    ),
                )
            st.session_state["active_summary_result"] = result
            st.session_state["active_summary_user_id"] = user_id
        except (StudyContextError, LLMServiceError, ValueError) as exc:
            msg = getattr(exc, "user_message", str(exc))
            st.error(msg)

    active_summary = st.session_state.get("active_summary_result")
    owner_id = st.session_state.get("active_summary_user_id")
    if isinstance(active_summary, SummaryResponse) and owner_id == user_id:
        st.write("")
        _render_summary_result(active_summary)
