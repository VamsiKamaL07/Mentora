"""Smart PDF Library & Document Details views for Mentora Day 2."""

from __future__ import annotations

import streamlit as st

from core.config import settings
from core.session import SessionKeys, require_authentication
from services.document_service import (
    DocumentRecordDTO,
    LibrarySummaryDTO,
    document_service,
)
from utils.helpers import escape_html, format_file_size, format_timestamp

UPLOADER_COUNTER_KEY = "library_uploader_counter"
LAST_UPLOAD_FEEDBACK_KEY = "library_last_upload_feedback"


def _status_badge_html(status: str) -> str:
    """Render an accessible status pill for a document's indexing state."""
    normalized = (status or "ready").lower()
    if normalized == "ready":
        return '<span class="mentora-status-pill mentora-badge-ready">Indexed &amp; Ready</span>'
    if normalized == "processing":
        return '<span class="mentora-status-pill">Processing</span>'
    return '<span class="mentora-status-pill mentora-badge-failed">Attention Needed</span>'


def _render_library_metrics(summary: LibrarySummaryDTO) -> None:
    """Display real SQLite aggregate counts across 4 balanced KPI cards."""
    metrics = [
        ("Total Documents", str(summary.total_documents)),
        ("Processed & Ready", str(summary.processed_documents)),
        ("Pages Indexed", str(summary.total_pages)),
        ("Knowledge Chunks", str(summary.total_chunks)),
    ]
    cols = st.columns(4, gap="medium")
    for col, (label, value) in zip(cols, metrics):
        with col:
            st.markdown(
                f"""
<div class="mentora-metric-card">
    <div class="mentora-metric-label">{escape_html(label)}</div>
    <div class="mentora-metric-value">{escape_html(value)}</div>
</div>
""",
                unsafe_allow_html=True,
            )


def _render_upload_section(user_id: int) -> None:
    """Render drag-and-drop PDF upload with multi-stage progress and validation."""
    if UPLOADER_COUNTER_KEY not in st.session_state:
        st.session_state[UPLOADER_COUNTER_KEY] = 0

    feedback = st.session_state.pop(LAST_UPLOAD_FEEDBACK_KEY, None)
    if isinstance(feedback, dict):
        if feedback.get("success"):
            st.success(feedback.get("message", "Document uploaded."))
        else:
            st.error(feedback.get("message", "Upload failed."))

    with st.container(border=True):
        st.markdown("### Upload Study PDF")
        st.caption(
            f"Supported format: PDF only • Maximum file size: {settings.max_upload_size_mb} MB • "
            "Text extraction, page-preserving chunking, and local embeddings run automatically."
        )

        uploader_key = f"library_pdf_uploader_{st.session_state[UPLOADER_COUNTER_KEY]}"
        uploaded_files = st.file_uploader(
            "Drag and drop academic PDFs here or browse files",
            type=["pdf"],
            accept_multiple_files=True,
            key=uploader_key,
            help=(
                "Only genuine PDF documents with extractable text are indexed. "
                "Duplicate uploads are automatically detected."
            ),
        )

        if uploaded_files:
            st.caption(
                f"{len(uploaded_files)} file(s) selected: "
                + ", ".join(f"{f.name} ({format_file_size(f.size)})" for f in uploaded_files)
            )
            if st.button(
                "Process & Index PDF",
                key="library_process_upload_btn",
                type="primary",
            ):
                progress_bar = st.progress(0.0, text="Starting document processing...")
                status_box = st.empty()
                results_messages: list[tuple[bool, str]] = []

                total_files = len(uploaded_files)
                for file_idx, uploaded_file in enumerate(uploaded_files):
                    file_bytes = uploaded_file.getvalue()

                    def _on_progress(
                        pct: float,
                        stage_msg: str,
                        idx: int = file_idx,
                        fname: str = uploaded_file.name,
                    ) -> None:
                        overall = (idx + pct) / total_files
                        clamped = max(0.0, min(1.0, overall))
                        label = (
                            f"[{idx + 1}/{total_files}] {fname}: {stage_msg}"
                            if total_files > 1
                            else stage_msg
                        )
                        progress_bar.progress(clamped, text=label)
                        status_box.caption(label)

                    res = document_service.ingest_pdf(
                        user_id=user_id,
                        filename=uploaded_file.name,
                        file_bytes=file_bytes,
                        progress_callback=_on_progress,
                    )
                    results_messages.append((res.success, res.message))

                progress_bar.empty()
                status_box.empty()

                all_ok = all(ok for ok, _ in results_messages)
                combined_msg = " | ".join(msg for _, msg in results_messages)
                st.session_state[LAST_UPLOAD_FEEDBACK_KEY] = {
                    "success": all_ok,
                    "message": combined_msg,
                }
                if any(ok for ok, _ in results_messages):
                    st.session_state[UPLOADER_COUNTER_KEY] += 1
                st.rerun()


def _render_document_details(user_id: int, document_id: int) -> None:
    """Render detailed metadata, extracted page previews, and delete action."""
    doc = document_service.get_document_details(
        user_id, document_id, mark_viewed=True
    )
    if doc is None:
        st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = None
        st.warning("That document is no longer available in your library.")
        st.rerun()
        return

    nav_col1, nav_col2 = st.columns([1.2, 4.0])
    with nav_col1:
        if st.button("← Back to My Library", key="doc_detail_back_btn", use_container_width=True):
            st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = None
            st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
            st.rerun()

    st.markdown(
        f"""
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">Document Intelligence Details</div>
    <h1 class="mentora-page-title">📄 {escape_html(doc.original_filename)}</h1>
    <p class="mentora-page-subtitle">Title: {escape_html(doc.title)}</p>
</div>
""",
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1.0, 1.55], gap="large")

    with left_col:
        with st.container(border=True):
            st.markdown("### Document Metadata")
            st.markdown(_status_badge_html(doc.processing_status), unsafe_allow_html=True)
            st.write("")
            avg_chars = (
                round(doc.extracted_character_count / doc.page_count)
                if doc.page_count > 0
                else 0
            )
            st.markdown(
                f"""
<div class="mentora-info-row">
    <span class="mentora-info-label">File Size</span>
    <span class="mentora-info-value">{escape_html(format_file_size(doc.file_size))}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Pages</span>
    <span class="mentora-info-value">{doc.page_count}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Indexed Chunks</span>
    <span class="mentora-info-value">{doc.chunk_count}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Extracted Characters</span>
    <span class="mentora-info-value">{doc.extracted_character_count:,}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Avg. Chars / Page</span>
    <span class="mentora-info-value">{avg_chars:,}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Uploaded</span>
    <span class="mentora-info-value">{escape_html(format_timestamp(doc.created_at))}</span>
</div>
""",
                unsafe_allow_html=True,
            )

            st.write("")
            confirm_id = st.session_state.get(SessionKeys.CONFIRM_DELETE_DOC_ID)
            if confirm_id == doc.id:
                st.warning(
                    "Deleting this document permanently removes the PDF, metadata, and all indexed knowledge chunks."
                )
                c1, c2 = st.columns(2)
                with c1:
                    if st.button(
                        "Confirm Delete",
                        key=f"detail_confirm_del_{doc.id}",
                        type="primary",
                        use_container_width=True,
                    ):
                        del_res = document_service.delete_document(user_id, doc.id)
                        st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
                        if del_res.success:
                            st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = None
                            st.session_state[LAST_UPLOAD_FEEDBACK_KEY] = {
                                "success": True,
                                "message": del_res.message,
                            }
                            st.rerun()
                        else:
                            st.error(del_res.message)
                with c2:
                    if st.button(
                        "Cancel",
                        key=f"detail_cancel_del_{doc.id}",
                        use_container_width=True,
                    ):
                        st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
                        st.rerun()
            else:
                if st.button(
                    "🗑️ Delete Document",
                    key=f"detail_delete_btn_{doc.id}",
                    use_container_width=True,
                ):
                    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = doc.id
                    st.rerun()

    with right_col:
        with st.container(border=True):
            st.markdown("### Extracted Text Preview (Page-Preserving)")
            st.caption(
                "Showing cleaned page excerpts retained for Day 3 citation-grounded Q&A."
            )
            previews = document_service.get_document_page_previews(
                user_id, doc.id, max_pages=8
            )
            if not previews:
                st.info("No readable page excerpts available to preview for this file.")
            else:
                for page in previews:
                    st.markdown(
                        f"""
<div class="mentora-page-preview">
    <div class="mentora-page-preview-head">
        <span>Page {page.page_number}</span>
        <span>{page.char_count:,} chars</span>
    </div>
    <div class="mentora-page-preview-body">{escape_html(page.text)}</div>
</div>
""",
                        unsafe_allow_html=True,
                    )
                if doc.page_count > len(previews):
                    st.caption(
                        f"Previewing first {len(previews)} readable pages out of {doc.page_count} total pages."
                    )


def _render_document_card(user_id: int, doc: DocumentRecordDTO) -> None:
    """Render a single document card with metadata, view details, and delete confirmation."""
    with st.container(border=True):
        st.markdown(
            f"""
<div class="mentora-doc-header">
    <div class="mentora-doc-title-wrap">
        <div class="mentora-icon-badge">📄</div>
        <div style="min-width:0;">
            <div class="mentora-doc-name">{escape_html(doc.original_filename)}</div>
            <div class="mentora-doc-sub">{escape_html(doc.title)}</div>
        </div>
    </div>
    {_status_badge_html(doc.processing_status)}
</div>
<div class="mentora-doc-meta-strip">
    <span><strong>Size:</strong> {escape_html(format_file_size(doc.file_size))}</span>
    <span><strong>Pages:</strong> {doc.page_count}</span>
    <span><strong>Chunks:</strong> {doc.chunk_count}</span>
    <span><strong>Uploaded:</strong> {escape_html(format_timestamp(doc.created_at))}</span>
</div>
""",
            unsafe_allow_html=True,
        )

        confirm_id = st.session_state.get(SessionKeys.CONFIRM_DELETE_DOC_ID)
        if confirm_id == doc.id:
            st.warning(
                f"Delete '{doc.original_filename}' and its {doc.chunk_count} indexed chunks?"
            )
            c1, c2 = st.columns(2)
            with c1:
                if st.button(
                    "Confirm Delete",
                    key=f"lib_confirm_del_{doc.id}",
                    type="primary",
                    use_container_width=True,
                ):
                    res = document_service.delete_document(user_id, doc.id)
                    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
                    st.session_state[LAST_UPLOAD_FEEDBACK_KEY] = {
                        "success": res.success,
                        "message": res.message,
                    }
                    st.rerun()
            with c2:
                if st.button(
                    "Cancel",
                    key=f"lib_cancel_del_{doc.id}",
                    use_container_width=True,
                ):
                    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
                    st.rerun()
        else:
            b1, b2 = st.columns(2)
            with b1:
                if st.button(
                    "View Details",
                    key=f"lib_view_doc_{doc.id}",
                    use_container_width=True,
                ):
                    st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = doc.id
                    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
                    st.rerun()
            with b2:
                if st.button(
                    "Delete",
                    key=f"lib_del_doc_{doc.id}",
                    use_container_width=True,
                ):
                    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = doc.id
                    st.rerun()


def render() -> None:
    """Render the upgraded functional Smart PDF Library page."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    selected_doc_id = st.session_state.get(SessionKeys.SELECTED_DOCUMENT_ID)

    if selected_doc_id is not None:
        _render_document_details(user_id, int(selected_doc_id))
        return

    st.markdown(
        """
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">Smart PDF Library</div>
    <h1 class="mentora-page-title">📚 Build your personal knowledge library.</h1>
    <p class="mentora-page-subtitle">
        Upload your study materials and let Mentora turn them into knowledge you can explore.
    </p>
</div>
""",
        unsafe_allow_html=True,
    )

    summary = document_service.get_library_summary(user_id)
    _render_library_metrics(summary)
    st.write("")

    _render_upload_section(user_id)
    st.write("")

    header_col1, header_col2 = st.columns([4.0, 1.0])
    with header_col1:
        st.markdown(
            '<h2 class="mentora-section-title">Your Uploaded Materials</h2>',
            unsafe_allow_html=True,
        )
    with header_col2:
        if st.button("🔄 Refresh", key="lib_refresh_btn", use_container_width=True):
            st.rerun()

    if summary.total_documents == 0:
        st.markdown(
            """
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">📚</div>
    <h3 class="mentora-empty-title">Your library is empty. Upload your first study material to get started.</h3>
    <p class="mentora-empty-copy">
        Your learning library is waiting. Drop a PDF textbook, lecture slide deck, or study notes above
        and let Mentora extract, chunk, and index it for intelligent study assistance.
    </p>
</div>
""",
            unsafe_allow_html=True,
        )
        return

    # Search, filter, and sort bar
    f_col1, f_col2, f_col3 = st.columns([2.1, 1.1, 1.2], gap="small")
    with f_col1:
        search_query = st.text_input(
            "Search documents",
            placeholder="Search by filename or title...",
            key="lib_search_input",
            label_visibility="collapsed",
        )
    with f_col2:
        status_choice = st.selectbox(
            "Filter status",
            options=["all", "ready", "processing", "failed"],
            format_func=lambda val: {
                "all": "Status: All",
                "ready": "Status: Ready",
                "processing": "Status: Processing",
                "failed": "Status: Failed",
            }[val],
            key="lib_status_filter",
            label_visibility="collapsed",
        )
    with f_col3:
        sort_choice = st.selectbox(
            "Sort documents",
            options=["recent", "alpha"],
            format_func=lambda val: {
                "recent": "Sort: Recently uploaded",
                "alpha": "Sort: Alphabetical (A–Z)",
            }[val],
            key="lib_sort_select",
            label_visibility="collapsed",
        )

    docs = document_service.list_user_documents(
        user_id,
        search_query=search_query,
        status_filter=status_choice,
        sort_by=sort_choice,
    )

    if not docs:
        st.info("No documents match your current search or filter criteria.")
        return

    for idx in range(0, len(docs), 2):
        row_cols = st.columns(2, gap="medium")
        for col, doc in zip(row_cols, docs[idx : idx + 2]):
            with col:
                _render_document_card(user_id, doc)
