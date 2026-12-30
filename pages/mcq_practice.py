"""AI MCQ Generator & Interactive Quiz Practice page (Day 4)."""

from __future__ import annotations

import streamlit as st

from core.session import SessionKeys, require_authentication, set_current_page
from models.quiz_schemas import DifficultyLevel, MCQQuizSet, QuizResultSummary
from pages.components import render_ai_study_header, render_document_scope_picker
from services.llm_service import LLMServiceError
from services.mcq_service import evaluate_quiz, mcq_service
from services.study_context_helper import StudyContextError

QUIZ_STATE_KEY = "mentora_active_quiz"
QUIZ_OWNER_KEY = "mentora_active_quiz_user"
QUIZ_INDEX_KEY = "mentora_quiz_current_idx"
QUIZ_ANSWERS_KEY = "mentora_quiz_answers"
QUIZ_SUBMITTED_KEY = "mentora_quiz_submitted"


def _reset_quiz_progress(quiz: MCQQuizSet | None = None, user_id: int | None = None) -> None:
    """Initialize or reset interactive quiz state safely."""
    if quiz is not None:
        st.session_state[QUIZ_STATE_KEY] = quiz
        st.session_state[QUIZ_OWNER_KEY] = user_id
    st.session_state[QUIZ_INDEX_KEY] = 0
    st.session_state[QUIZ_ANSWERS_KEY] = {}
    st.session_state[QUIZ_SUBMITTED_KEY] = False


def _render_quiz_runner(quiz: MCQQuizSet) -> None:
    """Render one-question-at-a-time interactive quiz without revealing answers."""
    total = len(quiz.questions)
    current_idx = max(0, min(total - 1, int(st.session_state.get(QUIZ_INDEX_KEY, 0))))
    answers: dict[int, int] = st.session_state.setdefault(QUIZ_ANSWERS_KEY, {})

    answered_count = len(answers)
    st.progress(
        (current_idx + 1) / total,
        text=f"Question {current_idx + 1} of {total} • Answered: {answered_count}/{total}",
    )

    # Compact question number navigator
    nav_cols = st.columns(min(total, 15), gap="small")
    for idx in range(total):
        label = f"✓ {idx + 1}" if idx in answers else str(idx + 1)
        if nav_cols[idx % len(nav_cols)].button(
            label,
            key=f"quiz_jump_{idx}",
            type="primary" if idx == current_idx else "secondary",
            use_container_width=True,
        ):
            st.session_state[QUIZ_INDEX_KEY] = idx
            st.rerun()

    question = quiz.questions[current_idx]
    with st.container(border=True):
        st.markdown(f"**Question {current_idx + 1} of {total}**")
        st.markdown(f"#### {question.question}")

        saved_idx = answers.get(current_idx, None)
        selected_idx = st.radio(
            "Choose your answer:",
            options=[0, 1, 2, 3],
            index=saved_idx,
            format_func=lambda i: f"{chr(65 + i)}. {question.options[i]}",
            key=f"quiz_radio_q_{current_idx}_{hash(question.question)}",
        )
        if selected_idx is not None:
            answers[current_idx] = int(selected_idx)
            st.session_state[QUIZ_ANSWERS_KEY] = answers

    c_prev, c_next, c_submit = st.columns([1, 1, 1.3], gap="small")
    with c_prev:
        if st.button(
            "← Previous",
            key="quiz_prev_btn",
            disabled=current_idx == 0,
            use_container_width=True,
        ):
            st.session_state[QUIZ_INDEX_KEY] = current_idx - 1
            st.rerun()

    with c_next:
        if st.button(
            "Next →",
            key="quiz_next_btn",
            disabled=current_idx >= total - 1,
            use_container_width=True,
        ):
            st.session_state[QUIZ_INDEX_KEY] = current_idx + 1
            st.rerun()

    with c_submit:
        if st.button(
            "✅ Submit Quiz",
            key="quiz_submit_btn",
            type="primary",
            use_container_width=True,
        ):
            st.session_state[QUIZ_SUBMITTED_KEY] = True
            st.rerun()


def _render_quiz_results(quiz: MCQQuizSet) -> None:
    """Render score summary, explanations, source citations, and retake actions."""
    answers: dict[int, int] = st.session_state.get(QUIZ_ANSWERS_KEY, {})
    summary: QuizResultSummary = evaluate_quiz(quiz, answers)

    with st.container(border=True):
        st.markdown("## Quiz Results")
        st.caption(
            f"Document: {quiz.document_name} • Scope: {quiz.topic_or_scope} • "
            f"Difficulty: {quiz.difficulty.value}"
        )
        m1, m2, m3, m4 = st.columns(4, gap="medium")
        m1.metric("Score", f"{summary.score_percentage:.0f}%")
        m2.metric("Total Questions", summary.total_questions)
        m3.metric("Correct", summary.correct_answers)
        m4.metric("Incorrect", summary.incorrect_answers)

        a1, a2, a3 = st.columns(3, gap="small")
        with a1:
            if st.button("🔄 Retake Quiz", key="quiz_retake_btn", type="primary", use_container_width=True):
                _reset_quiz_progress()
                st.rerun()
        with a2:
            show_only_missed = st.checkbox(
                "Show incorrect only",
                value=False,
                key="quiz_filter_missed",
            )
        with a3:
            if st.button("🏠 Return to Dashboard", key="quiz_back_dash_btn", use_container_width=True):
                set_current_page("home")
                st.rerun()

    st.write("")
    st.markdown("### Answer Review & Explanations")
    for item in summary.reviews:
        if show_only_missed and item.is_correct:
            continue

        status_icon = "✅ Correct" if item.is_correct else "❌ Incorrect"
        page_label = f", Page {item.page_number}" if item.page_number else ""
        with st.container(border=True):
            st.markdown(f"**Q{item.index}. {item.question}** — *{status_icon}*")
            your_ans = (
                f"{chr(65 + item.selected_index)}. {item.options[item.selected_index]}"
                if item.selected_index is not None
                else "No answer selected"
            )
            correct_ans = f"{chr(65 + item.correct_index)}. {item.options[item.correct_index]}"
            st.markdown(f"- **Your answer:** {your_ans}")
            st.markdown(f"- **Correct answer:** {correct_ans}")
            st.info(f"**Explanation:** {item.explanation}")
            st.caption(f"Source: {item.document_name}{page_label}")


def render() -> None:
    """Render the MCQ Practice generator and interactive quiz runner."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    render_ai_study_header(
        kicker="Active Recall Quiz Engine",
        title="🎯 Practice MCQs",
        subtitle="Generate document-grounded multiple-choice quizzes with instant scoring and explanations.",
    )

    with st.container(border=True):
        scope = render_document_scope_picker(
            user_id=user_id,
            key_prefix="mcq",
            allow_section=True,
            allow_topic=True,
            topic_placeholder="Optional topic focus (e.g., ACID properties)",
        )
        if scope is None:
            return

        c1, c2 = st.columns(2, gap="small")
        with c1:
            num_questions = st.selectbox(
                "Number of Questions",
                options=[5, 10, 15],
                index=0,
                key="mcq_num_questions",
            )
        with c2:
            difficulty_str = st.selectbox(
                "Difficulty",
                options=[d.value for d in DifficultyLevel],
                index=1,
                key="mcq_difficulty",
            )

        if st.button(
            "🎯 Generate Interactive Quiz",
            key="mcq_generate_btn",
            type="primary",
        ):
            try:
                with st.spinner("Creating validated MCQs from your study material..."):
                    quiz = mcq_service.generate_mcqs(
                        user_id=user_id,
                        document_id=scope.document.id,
                        num_questions=int(num_questions),
                        difficulty=DifficultyLevel(difficulty_str),
                        topic_query=scope.topic_query,
                        start_page=scope.section.start_page if scope.section else None,
                        end_page=scope.section.end_page if scope.section else None,
                        scope_label=(
                            scope.section.label if scope.section else "Full Document"
                        ),
                    )
                _reset_quiz_progress(quiz, user_id=user_id)
                st.rerun()
            except (StudyContextError, LLMServiceError, ValueError) as exc:
                st.error(getattr(exc, "user_message", str(exc)))

    active_quiz = st.session_state.get(QUIZ_STATE_KEY)
    quiz_owner = st.session_state.get(QUIZ_OWNER_KEY)
    if isinstance(active_quiz, MCQQuizSet) and quiz_owner == user_id:
        st.write("")
        if st.session_state.get(QUIZ_SUBMITTED_KEY, False):
            _render_quiz_results(active_quiz)
        else:
            _render_quiz_runner(active_quiz)
