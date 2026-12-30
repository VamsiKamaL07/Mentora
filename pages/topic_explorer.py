"""Topic Explorer, Explain Like I'm a Beginner, and Study Recommendations (Day 4)."""

from __future__ import annotations

import streamlit as st

from core.session import SessionKeys, require_authentication
from models.study_schemas import (
    BeginnerExplanationResponse,
    StudyRecommendationsResponse,
    TopicExplorerResponse,
)
from pages.components import render_ai_study_header, render_document_scope_picker
from services.llm_service import LLMServiceError
from services.study_context_helper import StudyContextError
from services.topic_explorer_service import topic_explorer_service


def render() -> None:
    """Render Topic Explorer, Beginner Concept Simplifier, and Study Recommendations."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    render_ai_study_header(
        kicker="Concept Discovery & Guidance",
        title="🧭 Topic Explorer",
        subtitle="Discover key document topics, simplify tough concepts for beginners, and get study suggestions.",
    )

    with st.container(border=True):
        scope = render_document_scope_picker(
            user_id=user_id,
            key_prefix="explorer",
            allow_section=False,
            allow_topic=False,
        )
        if scope is None:
            return

    tab_topics, tab_beginner, tab_recs = st.tabs(
        [
            "🗺️ Topic Explorer",
            "🌱 Explain Like I'm a Beginner",
            "💡 Study Recommendations",
        ]
    )

    with tab_topics:
        if st.button(
            "🗺️ Identify Important Topics",
            key="explorer_topics_btn",
            type="primary",
        ):
            try:
                with st.spinner("Scanning document concepts and page references..."):
                    res = topic_explorer_service.explore_topics(
                        user_id=user_id,
                        document_id=scope.document.id,
                    )
                st.session_state["active_topic_map"] = res
                st.session_state["active_topic_owner"] = user_id
            except (StudyContextError, LLMServiceError, ValueError) as exc:
                st.error(getattr(exc, "user_message", str(exc)))

        topic_map = st.session_state.get("active_topic_map")
        if (
            isinstance(topic_map, TopicExplorerResponse)
            and st.session_state.get("active_topic_owner") == user_id
        ):
            st.caption(f"Topics found in **{topic_map.document_name}**")
            for idx in range(0, len(topic_map.topics), 2):
                cols = st.columns(2, gap="medium")
                for col, topic in zip(cols, topic_map.topics[idx : idx + 2]):
                    with col:
                        with st.container(border=True):
                            st.markdown(f"#### {topic.topic_name}")
                            st.write(topic.description)
                            pages = ", ".join(str(p) for p in topic.relevant_pages) or "N/A"
                            st.caption(f"Relevant pages: {pages}")
                            if topic.related_concepts:
                                st.markdown(
                                    "**Related:** " + ", ".join(topic.related_concepts)
                                )

    with tab_beginner:
        concept = st.text_input(
            "Concept to simplify",
            placeholder="e.g., Backpropagation, Normalization, Recursion",
            key="beginner_concept_input",
        )
        if st.button(
            "🌱 Explain Simply",
            key="beginner_explain_btn",
            type="primary",
        ):
            try:
                with st.spinner("Breaking concept down in plain everyday language..."):
                    res = topic_explorer_service.explain_like_beginner(
                        user_id=user_id,
                        document_id=scope.document.id,
                        concept=concept,
                    )
                st.session_state["active_beginner_exp"] = res
                st.session_state["active_beginner_owner"] = user_id
            except (StudyContextError, LLMServiceError, ValueError) as exc:
                st.error(getattr(exc, "user_message", str(exc)))

        exp = st.session_state.get("active_beginner_exp")
        if (
            isinstance(exp, BeginnerExplanationResponse)
            and st.session_state.get("active_beginner_owner") == user_id
        ):
            with st.container(border=True):
                st.markdown(f"### {exp.concept}")
                st.write(exp.simple_explanation)
                st.info(f"**Everyday Example:** {exp.everyday_example}")
                if exp.step_by_step:
                    st.markdown("**Step-by-Step Breakdown**")
                    for idx, step in enumerate(exp.step_by_step, start=1):
                        st.markdown(f"{idx}. {step}")
                if exp.technical_terms:
                    st.markdown("**Technical Terms Explained**")
                    for term in exp.technical_terms:
                        st.markdown(f"- **{term.term}:** {term.definition}")
                pages_str = ", ".join(str(p) for p in exp.source_pages) or "Document text"
                st.caption(f"Source pages: {pages_str}")

    with tab_recs:
        if st.button(
            "💡 Generate Study Recommendations",
            key="recs_generate_btn",
            type="primary",
        ):
            try:
                with st.spinner("Preparing AI-generated study suggestions..."):
                    res = topic_explorer_service.generate_study_recommendations(
                        user_id=user_id,
                        document_id=scope.document.id,
                    )
                st.session_state["active_study_recs"] = res
                st.session_state["active_study_recs_owner"] = user_id
            except (StudyContextError, LLMServiceError, ValueError) as exc:
                st.error(getattr(exc, "user_message", str(exc)))

        recs = st.session_state.get("active_study_recs")
        if (
            isinstance(recs, StudyRecommendationsResponse)
            and st.session_state.get("active_study_recs_owner") == user_id
        ):
            st.info(f"**Note:** {recs.disclaimer}")
            with st.container(border=True):
                if recs.topics_to_review:
                    st.markdown("### Topics Worth Reviewing")
                    for t in recs.topics_to_review:
                        st.markdown(f"- {t}")
                if recs.concepts_needing_attention:
                    st.markdown("### Concepts That Merit Extra Attention")
                    for c in recs.concepts_needing_attention:
                        st.markdown(f"- {c}")
                if recs.recommended_practice_questions:
                    st.markdown("### Suggested Self-Check Questions")
                    for q in recs.recommended_practice_questions:
                        st.markdown(f"- {q}")
