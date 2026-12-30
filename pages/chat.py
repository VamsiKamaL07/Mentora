"""Ask Mentora — Grounded RAG Conversational Study Assistant (Day 3)."""

from __future__ import annotations

import streamlit as st

from core.session import SessionKeys, require_authentication, set_current_page
from models.ai_schemas import ChatMessageDTO, ChatMode
from services.conversation_service import conversation_service
from services.document_service import document_service
from services.llm_service import llm_service
from services.rag_service import rag_service
from utils.helpers import escape_html

SUGGESTED_QUESTIONS: tuple[str, ...] = (
    "Explain this chapter in simple words.",
    "What are the important concepts?",
    "Give me an example.",
    "Explain this topic step by step.",
    "What questions might appear in my examination?",
)

MODE_DESCRIPTIONS: dict[ChatMode, str] = {
    ChatMode.LEARN: "Beginner-friendly explanations with intuitive examples.",
    ChatMode.EXAM: "High-yield definitions and structured exam answer points.",
    ChatMode.QUICK: "Crisp, concise answers without extra filler.",
}


def _handle_question(
    *,
    user_id: int,
    question: str,
    chat_mode: ChatMode,
    selected_doc_ids: list[int] | None,
) -> None:
    """Invoke the RAG pipeline with a clean loading spinner and store feedback."""
    with st.spinner("Searching your study materials and crafting a grounded answer..."):
        result = rag_service.ask_question(
            user_id=user_id,
            question=question,
            chat_mode=chat_mode,
            selected_document_ids=selected_doc_ids,
        )
    if not result.success and result.error_message:
        st.session_state["chat_last_error"] = result.error_message
    else:
        st.session_state.pop("chat_last_error", None)
    st.rerun()


def _render_message(msg: ChatMessageDTO) -> None:
    """Render a styled user or assistant chat bubble with expandable citations."""
    is_user = msg.role == "user"
    bubble_cls = (
        "mentora-chat-bubble mentora-chat-bubble--user"
        if is_user
        else "mentora-chat-bubble mentora-chat-bubble--assistant"
    )
    speaker = "You" if is_user else "Mentora AI"
    badge = msg.chat_mode.value if not is_user else "Question"

    st.markdown(
        f"""
<div class="{bubble_cls}">
    <div class="mentora-chat-meta">
        <span>{"👤 " if is_user else "📖 "}{escape_html(speaker)}</span>
        <span>{escape_html(badge)}</span>
    </div>
    <div class="mentora-chat-body">{escape_html(msg.content).replace(chr(10), "<br/>")}</div>
</div>
""",
        unsafe_allow_html=True,
    )

    if not is_user:
        if msg.citations:
            with st.expander(
                f"📚 Sources used ({len(msg.citations)} citation"
                f"{'s' if len(msg.citations) != 1 else ''})",
                expanded=False,
            ):
                for cite in msg.citations:
                    st.markdown(
                        f"""
<div class="mentora-citation-card">
    <div class="mentora-citation-head">
        📄 {escape_html(cite.document_name)} — Page {cite.page_number}
        <span style="float:right; font-weight:500; color:#71533D;">
            Relevance {cite.similarity_score:.0%}
        </span>
    </div>
    <div class="mentora-citation-excerpt">"{escape_html(cite.excerpt)}"</div>
</div>
""",
                        unsafe_allow_html=True,
                    )
        elif not msg.is_grounded:
            st.caption(
                "Note: No matching passages were retrieved from the selected documents for this reply."
            )


def render() -> None:
    """Render the Ask Mentora RAG chatbot workspace."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])

    st.markdown(
        """
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">Context-Aware RAG Assistant</div>
    <h1 class="mentora-page-title">💬 Ask Mentora</h1>
    <p class="mentora-page-subtitle">Your study materials, understood.</p>
</div>
""",
        unsafe_allow_html=True,
    )

    if not llm_service.is_configured():
        st.warning(
            "AI services are not configured yet. Please contact the application "
            "administrator (or add `GEMINI_API_KEY` to your `.env` file to enable live AI responses)."
        )

    last_error = st.session_state.pop("chat_last_error", None)
    if last_error:
        st.error(last_error)

    ready_docs = document_service.list_user_documents(user_id, status_filter="ready")

    if not ready_docs:
        st.markdown(
            """
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">💬</div>
    <h3 class="mentora-empty-title">Hello! I'm Mentora.</h3>
    <p class="mentora-empty-copy">
        Upload your study materials in <strong>My Library</strong> and ask me anything about them.
        Every answer is grounded in your PDFs with exact page references.
    </p>
</div>
""",
            unsafe_allow_html=True,
        )
        st.write("")
        if st.button(
            "📚 Go to My Library to Upload PDFs",
            key="chat_empty_goto_library",
            type="primary",
        ):
            set_current_page("library")
            st.rerun()
        return

    # Controls Panel: Document Selection + Chat Mode + Clear
    with st.container(border=True):
        ctrl_left, ctrl_right = st.columns([1.45, 1.15], gap="large")

        doc_map = {doc.id: doc for doc in ready_docs}
        with ctrl_left:
            scope_choice = st.radio(
                "Document Scope",
                options=["all", "selected"],
                format_func=lambda v: (
                    f"All Uploaded Documents ({len(ready_docs)})"
                    if v == "all"
                    else "Select Specific Documents"
                ),
                horizontal=True,
                key="chat_scope_radio",
            )

            selected_doc_ids: list[int] | None = None
            if scope_choice == "selected":
                chosen_ids = st.multiselect(
                    "Choose documents for retrieval",
                    options=list(doc_map.keys()),
                    default=list(doc_map.keys())[:1],
                    format_func=lambda did: f"{doc_map[did].original_filename} ({doc_map[did].page_count}p)",
                    key="chat_doc_multiselect",
                )
                selected_doc_ids = list(chosen_ids)
                active_names = [doc_map[did].original_filename for did in chosen_ids]
            else:
                active_names = [doc.original_filename for doc in ready_docs]

            pills = "".join(
                f'<span class="mentora-scope-pill">📄 {escape_html(name)}</span>'
                for name in active_names
            )
            if pills:
                st.markdown(
                    f'<div style="margin-top:0.25rem;">{pills}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.warning("Select at least one document to ask a question.")

        with ctrl_right:
            mode_str = st.radio(
                "Chat Mode",
                options=[m.value for m in ChatMode],
                index=0,
                horizontal=True,
                key="chat_mode_radio",
            )
            active_mode = ChatMode(mode_str)
            st.caption(MODE_DESCRIPTIONS[active_mode])

            if st.button(
                "🗑️ Clear Conversation",
                key="chat_clear_btn",
                use_container_width=True,
            ):
                conversation_service.clear_history(user_id)
                st.session_state.pop("chat_last_error", None)
                st.rerun()

    st.write("")

    history = conversation_service.get_history(user_id)

    if not history:
        st.markdown(
            """
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">📖</div>
    <h3 class="mentora-empty-title">Hello! I'm Mentora.</h3>
    <p class="mentora-empty-copy">
        Upload your study materials and ask me anything about them.
        Pick a suggested prompt below or ask your own question.
    </p>
</div>
""",
            unsafe_allow_html=True,
        )
        st.write("")
        st.markdown("**Try a suggested question:**")
        s_cols = st.columns(2, gap="small")
        for idx, suggestion in enumerate(SUGGESTED_QUESTIONS):
            with s_cols[idx % 2]:
                if st.button(
                    f"✨ {suggestion}",
                    key=f"chat_suggest_{idx}",
                    use_container_width=True,
                    disabled=(scope_choice == "selected" and not selected_doc_ids),
                ):
                    _handle_question(
                        user_id=user_id,
                        question=suggestion,
                        chat_mode=active_mode,
                        selected_doc_ids=selected_doc_ids,
                    )
    else:
        for msg in history:
            _render_message(msg)

        st.write("")
        with st.expander("✨ Quick follow-up prompts", expanded=False):
            q_cols = st.columns(3, gap="small")
            for idx, suggestion in enumerate(SUGGESTED_QUESTIONS[:3]):
                with q_cols[idx]:
                    if st.button(
                        suggestion,
                        key=f"chat_followup_suggest_{idx}",
                        use_container_width=True,
                        disabled=(scope_choice == "selected" and not selected_doc_ids),
                    ):
                        _handle_question(
                            user_id=user_id,
                            question=suggestion,
                            chat_mode=active_mode,
                            selected_doc_ids=selected_doc_ids,
                        )

    prompt = st.chat_input(
        "Ask Mentora a question about your selected PDFs...",
        key="ask_mentora_chat_input",
    )
    if prompt:
        if scope_choice == "selected" and not selected_doc_ids:
            st.error("Please select at least one document before sending a question.")
        else:
            _handle_question(
                user_id=user_id,
                question=prompt,
                chat_mode=active_mode,
                selected_doc_ids=selected_doc_ids,
            )
