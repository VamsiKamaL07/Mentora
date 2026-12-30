"""Functional user settings page for Mentora."""

from __future__ import annotations

import streamlit as st

from auth.authentication import auth_service
from core.config import settings
from core.session import (
    SessionKeys,
    logout_user_session,
    require_authentication,
    set_current_page,
)
from utils.helpers import escape_html


def render() -> None:
    """Render the Settings page with profile editing, theme info, preferences, and logout."""
    if not require_authentication():
        return

    user_id = int(st.session_state[SessionKeys.USER_ID])
    user = auth_service.get_user_by_id(user_id)
    if user is None:
        logout_user_session()
        st.rerun()
        return

    st.markdown(
        """
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">Workspace Preferences</div>
    <h1 class="mentora-page-title">⚙️ Settings</h1>
    <p class="mentora-page-subtitle">
        Manage your display name, review your account details, and configure workspace preferences.
    </p>
</div>
""",
        unsafe_allow_html=True,
    )

    col_main, col_side = st.columns([1.35, 1.0], gap="large")

    with col_main:
        with st.container(border=True):
            st.markdown("### Account & Notifications")
            display_name = st.text_input(
                "Display name",
                value=user.full_name,
                key="settings_display_name",
            )
            st.text_input(
                "Email address",
                value=user.email,
                disabled=True,
                key="settings_email_readonly",
                help="Email addresses are fixed for local MVP accounts.",
            )

            st.write("")
            st.markdown("**Notification Preferences (Preview)**")
            notifications_enabled = st.checkbox(
                "Receive product milestone & study feature updates",
                value=user.notifications_enabled,
                key="settings_notifications_chk",
            )
            study_reminders_enabled = st.checkbox(
                "Enable daily study session reminder preference",
                value=user.study_reminders_enabled,
                key="settings_reminders_chk",
                help="Saved to your profile for upcoming scheduled study reminder support.",
            )

            st.write("")
            if st.button(
                "Save settings",
                key="settings_save_btn",
                type="primary",
            ):
                result = auth_service.update_user_profile(
                    user_id=user.id,
                    full_name=display_name,
                    notifications_enabled=notifications_enabled,
                    study_reminders_enabled=study_reminders_enabled,
                )
                if result.success and result.user is not None:
                    st.session_state[SessionKeys.USER_NAME] = result.user.full_name
                    st.session_state[SessionKeys.NOTIFICATIONS_ENABLED] = (
                        result.user.notifications_enabled
                    )
                    st.session_state[SessionKeys.STUDY_REMINDERS_ENABLED] = (
                        result.user.study_reminders_enabled
                    )
                    st.success(result.message)
                else:
                    st.error(result.message)

    with col_side:
        with st.container(border=True):
            st.markdown("### Appearance")
            st.markdown(
                "Mentora uses a calm, distraction-free **Warm Ivory & Mocha** light theme "
                "designed for extended reading."
            )
            swatches = [
                ("Ivory Canvas", settings.palette["background"]),
                ("Warm Sidebar", settings.palette["sidebar"]),
                ("Primary Mocha", settings.palette["primary_mocha"]),
                ("Dark Chocolate", settings.palette["dark_chocolate"]),
            ]
            swatch_html = "".join(
                f"""
<div style="display:flex; align-items:center; gap:0.55rem; margin-bottom:0.45rem;">
    <span style="width:18px; height:18px; border-radius:6px; background:{color}; border:1px solid #E5D8C7; display:inline-block;"></span>
    <span style="font-size:0.84rem; color:#38291F; font-weight:500;">{escape_html(label)}</span>
    <span style="font-size:0.78rem; color:#71533D; margin-left:auto;">{color}</span>
</div>
"""
                for label, color in swatches
            )
            st.markdown(swatch_html, unsafe_allow_html=True)

        st.write("")
        with st.container(border=True):
            st.markdown("### AI Service Configuration")
            st.caption(
                "Enter a Gemini API key for your current browser session (kept in memory only), "
                "or set GEMINI_API_KEY in your local .env file."
            )
            has_env_key = bool(settings.gemini_api_key) and not settings.gemini_api_key.lower().startswith("your_")
            has_session_key = bool(st.session_state.get(SessionKeys.SESSION_GEMINI_API_KEY, "").strip())
            if has_env_key or has_session_key:
                st.success("Gemini AI is configured and active.")
            else:
                st.info("No Gemini API key detected yet.")

            entered_key = st.text_input(
                "Gemini API Key (Session Only)",
                type="password",
                placeholder="Paste your Gemini API key...",
                key="settings_session_gemini_key_input",
            )
            k1, k2 = st.columns(2)
            with k1:
                if st.button(
                    "Activate Key",
                    key="settings_activate_gemini_key_btn",
                    type="primary",
                    use_container_width=True,
                ):
                    cleaned_key = entered_key.strip()
                    if not cleaned_key:
                        st.error("Please enter a valid Gemini API key.")
                    else:
                        st.session_state[SessionKeys.SESSION_GEMINI_API_KEY] = cleaned_key
                        st.rerun()
            with k2:
                if st.button(
                    "Clear Key",
                    key="settings_clear_gemini_key_btn",
                    use_container_width=True,
                    disabled=not has_session_key,
                ):
                    st.session_state.pop(SessionKeys.SESSION_GEMINI_API_KEY, None)
                    st.rerun()

        st.write("")
        with st.container(border=True):
            st.markdown("### Session & Security")
            st.caption(
                "Your credentials are stored in a local SQLite database using salted bcrypt hashing."
            )
            b1, b2 = st.columns(2)
            with b1:
                if st.button(
                    "View Profile",
                    key="settings_view_profile_btn",
                    use_container_width=True,
                ):
                    set_current_page("profile")
                    st.rerun()
            with b2:
                if st.button(
                    "Log out",
                    key="settings_logout_btn",
                    use_container_width=True,
                ):
                    logout_user_session()
                    st.rerun()
