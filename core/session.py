"""Streamlit session state management and authentication guard helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import streamlit as st

if TYPE_CHECKING:
    from auth.authentication import UserDTO


class SessionKeys:
    """Canonical keys stored inside Streamlit session_state."""

    SPLASH_COMPLETED = "splash_completed"
    AUTH_VIEW = "auth_view"
    IS_AUTHENTICATED = "is_authenticated"
    USER_ID = "user_id"
    USER_NAME = "user_name"
    USER_EMAIL = "user_email"
    NOTIFICATIONS_ENABLED = "notifications_enabled"
    STUDY_REMINDERS_ENABLED = "study_reminders_enabled"
    ONBOARDING_DISMISSED = "onboarding_dismissed"
    CURRENT_PAGE = "current_page"
    REMEMBER_ME = "remember_me"
    REMEMBERED_EMAIL = "remembered_email"
    FORGOT_PASSWORD_NOTICE = "forgot_password_notice"
    SELECTED_DOCUMENT_ID = "selected_document_id"
    CONFIRM_DELETE_DOC_ID = "confirm_delete_doc_id"
    CHAT_MODE = "chat_mode"
    CHAT_SELECTED_DOC_IDS = "chat_selected_doc_ids"
    CHAT_SCOPE_MODE = "chat_scope_mode"
    SESSION_GEMINI_API_KEY = "session_gemini_api_key"


VALID_PAGES = (
    "home",
    "library",
    "chat",
    "summaries",
    "mcq_practice",
    "exam_preparation",
    "revision",
    "flashcards",
    "topic_explorer",
    "settings",
    "profile",
)


def init_session_state() -> None:
    """Initialize all expected Mentora session keys with safe defaults."""
    defaults: dict[str, Any] = {
        SessionKeys.SPLASH_COMPLETED: False,
        SessionKeys.AUTH_VIEW: "login",
        SessionKeys.IS_AUTHENTICATED: False,
        SessionKeys.USER_ID: None,
        SessionKeys.USER_NAME: "",
        SessionKeys.USER_EMAIL: "",
        SessionKeys.NOTIFICATIONS_ENABLED: True,
        SessionKeys.STUDY_REMINDERS_ENABLED: True,
        SessionKeys.ONBOARDING_DISMISSED: False,
        SessionKeys.CURRENT_PAGE: "home",
        SessionKeys.REMEMBER_ME: False,
        SessionKeys.REMEMBERED_EMAIL: "",
        SessionKeys.FORGOT_PASSWORD_NOTICE: False,
        SessionKeys.SELECTED_DOCUMENT_ID: None,
        SessionKeys.CONFIRM_DELETE_DOC_ID: None,
        SessionKeys.CHAT_MODE: "Learn Mode",
        SessionKeys.CHAT_SELECTED_DOC_IDS: [],
        SessionKeys.CHAT_SCOPE_MODE: "all",
    }
    for key, default_value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_value


def login_user_session(user: UserDTO, remember_me: bool = False) -> None:
    """Populate authenticated user session state after login or signup."""
    st.session_state[SessionKeys.SPLASH_COMPLETED] = True
    st.session_state[SessionKeys.IS_AUTHENTICATED] = True
    st.session_state[SessionKeys.USER_ID] = user.id
    st.session_state[SessionKeys.USER_NAME] = user.full_name
    st.session_state[SessionKeys.USER_EMAIL] = user.email
    st.session_state[SessionKeys.NOTIFICATIONS_ENABLED] = user.notifications_enabled
    st.session_state[SessionKeys.STUDY_REMINDERS_ENABLED] = user.study_reminders_enabled
    st.session_state[SessionKeys.ONBOARDING_DISMISSED] = user.onboarding_dismissed
    st.session_state[SessionKeys.CURRENT_PAGE] = "home"
    st.session_state[SessionKeys.REMEMBER_ME] = remember_me
    st.session_state[SessionKeys.REMEMBERED_EMAIL] = user.email if remember_me else ""
    st.session_state[SessionKeys.FORGOT_PASSWORD_NOTICE] = False
    st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = None
    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
    st.session_state[SessionKeys.CHAT_MODE] = "Learn Mode"
    st.session_state[SessionKeys.CHAT_SELECTED_DOC_IDS] = []
    st.session_state[SessionKeys.CHAT_SCOPE_MODE] = "all"
    st.session_state.pop(SessionKeys.SESSION_GEMINI_API_KEY, None)


def logout_user_session() -> None:
    """Clear authenticated user state while preserving session-level splash completion."""
    remember_me = bool(st.session_state.get(SessionKeys.REMEMBER_ME, False))
    remembered_email = (
        st.session_state.get(SessionKeys.REMEMBERED_EMAIL, "") if remember_me else ""
    )

    st.session_state[SessionKeys.IS_AUTHENTICATED] = False
    st.session_state[SessionKeys.USER_ID] = None
    st.session_state[SessionKeys.USER_NAME] = ""
    st.session_state[SessionKeys.USER_EMAIL] = ""
    st.session_state[SessionKeys.CURRENT_PAGE] = "home"
    st.session_state[SessionKeys.AUTH_VIEW] = "login"
    st.session_state[SessionKeys.SPLASH_COMPLETED] = True
    st.session_state[SessionKeys.REMEMBER_ME] = remember_me
    st.session_state[SessionKeys.REMEMBERED_EMAIL] = remembered_email
    st.session_state[SessionKeys.FORGOT_PASSWORD_NOTICE] = False
    st.session_state[SessionKeys.SELECTED_DOCUMENT_ID] = None
    st.session_state[SessionKeys.CONFIRM_DELETE_DOC_ID] = None
    st.session_state[SessionKeys.CHAT_SELECTED_DOC_IDS] = []
    st.session_state[SessionKeys.CHAT_SCOPE_MODE] = "all"
    st.session_state.pop(SessionKeys.SESSION_GEMINI_API_KEY, None)


def is_user_authenticated() -> bool:
    """Return True only if both flag and user ID are present in session state."""
    return bool(
        st.session_state.get(SessionKeys.IS_AUTHENTICATED)
        and st.session_state.get(SessionKeys.USER_ID) is not None
    )


def set_current_page(page_key: str) -> None:
    """Set the active dashboard route if valid."""
    if page_key in VALID_PAGES:
        st.session_state[SessionKeys.CURRENT_PAGE] = page_key
    else:
        st.session_state[SessionKeys.CURRENT_PAGE] = "home"


def get_current_page() -> str:
    """Get the active dashboard route key."""
    page = str(st.session_state.get(SessionKeys.CURRENT_PAGE, "home"))
    return page if page in VALID_PAGES else "home"


def require_authentication() -> bool:
    """Guard dashboard modules from rendering when unauthenticated."""
    if not is_user_authenticated():
        st.session_state[SessionKeys.AUTH_VIEW] = "login"
        st.warning("Please sign in to access your Mentora study workspace.")
        return False
    return True
