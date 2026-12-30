"""Interactive Flashcards page (Day 4)."""

from __future__ import annotations

import streamlit as st

from core.session import SessionKeys, require_authentication
from models.study_schemas import FlashcardDeckResponse
from pages.components import render_ai_study_header, render_document_scope_picker
from services.flashcard_service import flashcard_service
from services.llm_service import LLMServiceError
from services.study_context_helper import StudyContextError
from utils.helpers import escape_html


def render() -> None:
    """Render the interactive Flashcard Generator & study deck."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    render_ai_study_header(
        kicker="Memory Retention",
        title="🗂️ Flashcards",
        subtitle="Flip through AI-generated question-and-answer cards grounded in your uploaded PDFs.",
    )

    with st.container(border=True):
        scope = render_document_scope_picker(
            user_id=user_id,
            key_prefix="flashcards",
            allow_section=True,
            allow_topic=True,
            topic_placeholder="Optional topic focus",
        )
        if scope is None:
            return

        num_cards = st.selectbox(
            "Number of Flashcards",
            options=[5, 8, 12],
            index=1,
            key="flashcards_count_select",
        )
        if st.button(
            "🗂️ Generate Flashcard Deck",
            key="flashcards_generate_btn",
            type="primary",
        ):
            try:
                with st.spinner("Generating flashcards from your study material..."):
                    deck = flashcard_service.generate_flashcards(
                        user_id=user_id,
                        document_id=scope.document.id,
                        num_cards=int(num_cards),
                        topic_query=scope.topic_query,
                        start_page=scope.section.start_page if scope.section else None,
                        end_page=scope.section.end_page if scope.section else None,
                        scope_label=(
                            scope.section.label if scope.section else "Full Document"
                        ),
                    )
                st.session_state["active_flashcard_deck"] = deck
                st.session_state["active_flashcard_owner"] = user_id
                st.session_state["flashcard_idx"] = 0
                st.session_state["flashcard_flipped"] = False
                st.rerun()
            except (StudyContextError, LLMServiceError, ValueError) as exc:
                st.error(getattr(exc, "user_message", str(exc)))

    deck = st.session_state.get("active_flashcard_deck")
    owner = st.session_state.get("active_flashcard_owner")
    if isinstance(deck, FlashcardDeckResponse) and owner == user_id and deck.cards:
        st.write("")
        total = len(deck.cards)
        idx = max(0, min(total - 1, int(st.session_state.get("flashcard_idx", 0))))
        flipped = bool(st.session_state.get("flashcard_flipped", False))
        card = deck.cards[idx]

        st.progress(
            (idx + 1) / total,
            text=f"Card {idx + 1} of {total} • {deck.document_name}",
        )

        side_label = "Answer / Explanation" if flipped else "Question / Concept"
        card_text = card.back if flipped else card.front
        page_note = f"Source: {deck.document_name}, Page {card.page_number}" if card.page_number else f"Source: {deck.document_name}"

        st.markdown(
            f"""
<div class="mentora-flashcard">
    <div class="mentora-flashcard-side">{escape_html(side_label)}</div>
    <div class="mentora-flashcard-text">{escape_html(card_text)}</div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.caption(page_note)

        c1, c2, c3 = st.columns([1, 1.3, 1], gap="small")
        with c1:
            if st.button(
                "← Previous",
                key="fc_prev_btn",
                disabled=idx == 0,
                use_container_width=True,
            ):
                st.session_state["flashcard_idx"] = idx - 1
                st.session_state["flashcard_flipped"] = False
                st.rerun()
        with c2:
            if st.button(
                "🔄 Flip Card",
                key="fc_flip_btn",
                type="primary",
                use_container_width=True,
            ):
                st.session_state["flashcard_flipped"] = not flipped
                st.rerun()
        with c3:
            if st.button(
                "Next →",
                key="fc_next_btn",
                disabled=idx >= total - 1,
                use_container_width=True,
            ):
                st.session_state["flashcard_idx"] = idx + 1
                st.session_state["flashcard_flipped"] = False
                st.rerun()
