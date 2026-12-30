"""Quick Revision Notes page (Day 4)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.session import SessionKeys, require_authentication
from models.study_schemas import RevisionNotesResponse
from pages.components import (
    render_ai_study_header,
    render_copy_and_download_bar,
    render_document_scope_picker,
)
from services.llm_service import LLMServiceError
from services.revision_service import (
    format_revision_markdown,
    format_revision_text,
    revision_service,
)
from services.study_context_helper import StudyContextError


def _render_revision_notes(notes: RevisionNotesResponse) -> None:
    """Display concise revision notes, comparison table, checklist, and exports."""
    pages_str = ", ".join(str(p) for p in notes.source_pages) or "Document passages"
    st.caption(
        f"**Document:** {notes.document_name} • **Scope:** {notes.scope_label} • "
        f"**Source Pages:** {pages_str}"
    )

    with st.container(border=True):
        if notes.important_definitions:
            st.markdown("### Important Definitions")
            for item in notes.important_definitions:
                st.markdown(f"- **{item.term}:** {item.definition}")

        if notes.key_concepts:
            st.markdown("### Key Concepts")
            for item in notes.key_concepts:
                st.markdown(f"- {item}")

        if notes.important_formulas:
            st.markdown("### Important Formulas")
            for formula in notes.important_formulas:
                st.code(formula, language="text")

        if notes.short_explanations:
            st.markdown("### Short Explanations")
            for exp in notes.short_explanations:
                st.markdown(f"- {exp}")

        if notes.concept_differences:
            st.markdown("### Differences Between Related Concepts")
            rows = [
                {
                    "Concept A": r.concept_a,
                    "Concept B": r.concept_b,
                    "Key Difference": r.difference,
                }
                for r in notes.concept_differences
            ]
            st.table(rows)

        if notes.key_points_to_remember:
            st.markdown("### Key Points to Remember")
            for pt in notes.key_points_to_remember:
                st.markdown(f"- {pt}")

        if notes.last_minute_checklist:
            st.markdown("### Last-Minute Revision Checklist")
            for idx, item in enumerate(notes.last_minute_checklist):
                st.checkbox(item, key=f"rev_chk_{idx}_{hash(item)}")

    st.write("")
    md_text = format_revision_markdown(notes)
    txt_text = format_revision_text(notes)
    slug = Path(notes.document_name).stem.replace(" ", "_")
    render_copy_and_download_bar(
        key_prefix="revision_export",
        markdown_content=md_text,
        text_content=txt_text,
        base_filename=f"{slug}_revision_notes",
    )


def render() -> None:
    """Render the Quick Revision Notes page."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    render_ai_study_header(
        kicker="Rapid Review",
        title="✨ Revision Notes",
        subtitle="Turn lengthy study PDFs into scannable definitions, formulas, comparison tables, and checklists.",
    )

    with st.container(border=True):
        scope = render_document_scope_picker(
            user_id=user_id,
            key_prefix="revision",
            allow_section=True,
            allow_topic=True,
            topic_placeholder="Optional topic or chapter focus",
        )
        if scope is None:
            return

        b1, b2 = st.columns([1.4, 1.0], gap="small")
        gen_clicked = b1.button(
            "✨ Generate Revision Notes",
            key="revision_generate_btn",
            type="primary",
            use_container_width=True,
        )
        regen_clicked = b2.button(
            "🔄 Regenerate",
            key="revision_regenerate_btn",
            use_container_width=True,
            disabled="active_revision_notes" not in st.session_state,
        )

    if gen_clicked or regen_clicked:
        try:
            with st.spinner("Distilling concise revision notes from your document..."):
                notes = revision_service.generate_revision_notes(
                    user_id=user_id,
                    document_id=scope.document.id,
                    topic_query=scope.topic_query,
                    start_page=scope.section.start_page if scope.section else None,
                    end_page=scope.section.end_page if scope.section else None,
                    scope_label=(
                        scope.section.label if scope.section else "Full Document"
                    ),
                )
            st.session_state["active_revision_notes"] = notes
            st.session_state["active_revision_owner"] = user_id
        except (StudyContextError, LLMServiceError, ValueError) as exc:
            st.error(getattr(exc, "user_message", str(exc)))

    active_notes = st.session_state.get("active_revision_notes")
    owner_id = st.session_state.get("active_revision_owner")
    if isinstance(active_notes, RevisionNotesResponse) and owner_id == user_id:
        st.write("")
        _render_revision_notes(active_notes)
