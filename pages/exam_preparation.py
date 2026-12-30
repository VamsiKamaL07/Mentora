"""Exam Preparation page (Day 4)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.session import SessionKeys, require_authentication
from models.quiz_schemas import (
    ExamDifficulty,
    ExamQuestionCategory,
    ExamQuestionSet,
)
from pages.components import (
    render_ai_study_header,
    render_copy_and_download_bar,
    render_document_scope_picker,
)
from services.exam_question_service import (
    exam_question_service,
    format_exam_questions_markdown,
)
from services.llm_service import LLMServiceError
from services.study_context_helper import StudyContextError
from utils.helpers import escape_html


def _render_exam_results(exam_set: ExamQuestionSet) -> None:
    """Display categorized exam preparation questions with honest disclaimer."""
    st.info(f"**Note:** {exam_set.disclaimer}")

    for idx, item in enumerate(exam_set.questions, start=1):
        page_ref = f" — Page {item.page_number}" if item.page_number else ""
        with st.container(border=True):
            st.markdown(
                f"""
<div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:0.5rem; margin-bottom:0.45rem;">
    <span class="mentora-status-pill mentora-status-pill--active">{escape_html(item.question_type.value)}</span>
    <span class="mentora-status-pill">Difficulty: {escape_html(item.difficulty)}</span>
    <span class="mentora-status-pill">Topic: {escape_html(item.topic)}</span>
</div>
""",
                unsafe_allow_html=True,
            )
            st.markdown(f"#### Q{idx}. {item.question}")
            with st.expander("View Answer Outline & Key Points", expanded=False):
                for point in item.answer_outline:
                    st.markdown(f"- {point}")
            st.caption(f"Source: {item.document_name}{page_ref}")

    st.write("")
    md_text = format_exam_questions_markdown(exam_set)
    slug = Path(exam_set.document_name).stem.replace(" ", "_")
    render_copy_and_download_bar(
        key_prefix="exam_export",
        markdown_content=md_text,
        base_filename=f"{slug}_exam_prep",
    )


def render() -> None:
    """Render the Exam Preparation question generator page."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    render_ai_study_header(
        kicker="Assessment Readiness",
        title="🎓 Exam Preparation",
        subtitle="Generate AI practice examination questions with structured answer outlines and source citations.",
    )

    with st.container(border=True):
        scope = render_document_scope_picker(
            user_id=user_id,
            key_prefix="exam",
            allow_section=True,
            allow_topic=True,
            topic_placeholder="Optional topic focus",
        )
        if scope is None:
            return

        c1, c2, c3 = st.columns([2.0, 1.0, 0.9], gap="small")
        with c1:
            selected_cat_names = st.multiselect(
                "Question Categories",
                options=[c.value for c in ExamQuestionCategory],
                default=[
                    ExamQuestionCategory.SHORT_ANSWER.value,
                    ExamQuestionCategory.LONG_ANSWER.value,
                    ExamQuestionCategory.CONCEPTUAL.value,
                ],
                key="exam_categories_select",
            )
        with c2:
            difficulty_val = st.selectbox(
                "Difficulty",
                options=[d.value for d in ExamDifficulty],
                index=3,
                key="exam_difficulty_select",
            )
        with c3:
            num_questions = st.selectbox(
                "Count",
                options=[5, 8, 10, 12],
                index=1,
                key="exam_count_select",
            )

        if st.button(
            "🎓 Generate Practice Questions",
            key="exam_generate_btn",
            type="primary",
            disabled=not selected_cat_names,
        ):
            try:
                cats = [ExamQuestionCategory(name) for name in selected_cat_names]
                with st.spinner("Drafting grounded practice examination questions..."):
                    result = exam_question_service.generate_exam_questions(
                        user_id=user_id,
                        document_id=scope.document.id,
                        categories=cats,
                        difficulty=ExamDifficulty(difficulty_val),
                        num_questions=int(num_questions),
                        topic_query=scope.topic_query,
                        start_page=scope.section.start_page if scope.section else None,
                        end_page=scope.section.end_page if scope.section else None,
                        scope_label=(
                            scope.section.label if scope.section else "Full Document"
                        ),
                    )
                st.session_state["active_exam_set"] = result
                st.session_state["active_exam_owner"] = user_id
            except (StudyContextError, LLMServiceError, ValueError) as exc:
                st.error(getattr(exc, "user_message", str(exc)))

    active_set = st.session_state.get("active_exam_set")
    owner_id = st.session_state.get("active_exam_owner")
    if isinstance(active_set, ExamQuestionSet) and owner_id == user_id:
        st.write("")
        _render_exam_results(active_set)
