"""Student profile page for viewing and updating personal account info."""

from __future__ import annotations

import streamlit as st

from auth.authentication import auth_service
from core.session import (
    SessionKeys,
    logout_user_session,
    require_authentication,
    set_current_page,
)
from utils.helpers import escape_html, get_initials


def render() -> None:
    """Render the authenticated student's Profile page."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    user = auth_service.get_user_by_id(user_id)
    if user is None:
        logout_user_session()
        st.rerun()
        return

    total_docs, _ = auth_service.get_user_document_stats(user_id)
    initials = escape_html(get_initials(user.full_name))
    created_str = user.created_at.strftime("%B %d, %Y")
    last_login_str = (
        user.last_login_at.strftime("%B %d, %Y at %I:%M %p UTC")
        if user.last_login_at
        else "Current session"
    )

    st.markdown(
        """
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">Student Identity</div>
    <h1 class="mentora-page-title">👤 Profile</h1>
    <p class="mentora-page-subtitle">
        View your Mentora account details and update your display name.
    </p>
</div>
""",
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.15, 1.25], gap="large")

    with col_left:
        with st.container(border=True):
            st.markdown(
                f"""
<div style="display:flex; align-items:center; gap:0.95rem; margin-bottom:1rem;">
    <div class="mentora-avatar-badge" style="width:52px; height:52px; font-size:1.1rem;">{initials}</div>
    <div>
        <div style="font-family:'Cormorant Garamond', Georgia, serif; font-size:1.5rem; font-weight:700; color:#38291F; line-height:1.1;">
            {escape_html(user.full_name)}
        </div>
        <div style="font-size:0.86rem; color:#71533D;">{escape_html(user.email)}</div>
    </div>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Member Since</span>
    <span class="mentora-info-value">{escape_html(created_str)}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Last Sign-In</span>
    <span class="mentora-info-value">{escape_html(last_login_str)}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Uploaded PDFs</span>
    <span class="mentora-info-value">{total_docs}</span>
</div>
<div class="mentora-info-row">
    <span class="mentora-info-label">Study Reminders</span>
    <span class="mentora-info-value">{"Enabled" if user.study_reminders_enabled else "Paused"}</span>
</div>
""",
                unsafe_allow_html=True,
            )

    with col_right:
        with st.container(border=True):
            st.markdown("### Edit Display Name")
            st.caption("Personalize how Mentora greets you across your dashboard.")
            new_name = st.text_input(
                "Full name",
                value=user.full_name,
                key="profile_edit_name_input",
            )
            st.write("")
            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                if st.button(
                    "Update name",
                    key="profile_save_name_btn",
                    type="primary",
                    use_container_width=True,
                ):
                    result = auth_service.update_user_profile(
                        user_id=user.id,
                        full_name=new_name,
                    )
                    if result.success and result.user is not None:
                        st.session_state[SessionKeys.USER_NAME] = result.user.full_name
                        st.success("Display name updated successfully.")
                        st.rerun()
                    else:
                        st.error(result.message)
            with btn_col2:
                if st.button(
                    "Open Settings",
                    key="profile_goto_settings_btn",
                    use_container_width=True,
                ):
                    set_current_page("settings")
                    st.rerun()
