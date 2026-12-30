"""Mentora — AI-Powered Personal Study Assistant."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import streamlit as st

from auth.database import init_db
from core.config import configure_logging, settings
from core.session import (
    SessionKeys,
    get_current_page,
    init_session_state,
    is_user_authenticated,
    logout_user_session,
    set_current_page,
)
from pages import (
    auth_pages,
    chat,
    dashboard,
    exam_preparation,
    flashcards,
    library,
    mcq_practice,
    profile,
    revision,
    settings as settings_page,
    summaries,
    topic_explorer,
    welcome,
)
from utils.helpers import escape_html, get_initials, get_svg_data_uri, inject_css

logger = configure_logging()

st.set_page_config(
    page_title=f"{settings.app_name} — {settings.app_tagline}",
    page_icon="📖",
    layout="wide",
    initial_sidebar_state="expanded",
)


@dataclass(frozen=True)
class NavItem:
    """Sidebar navigation item definition."""

    key: str
    label: str
    icon: str
    group: str
    renderer: Callable[[], None]


NAV_ITEMS: tuple[NavItem, ...] = (
    NavItem("home", "Home", "🏠", "Workspace", dashboard.render),
    NavItem("library", "My Library", "📚", "Workspace", library.render),
    NavItem("chat", "Ask Mentora", "💬", "Workspace", chat.render),
    NavItem("summaries", "Summaries", "📝", "Study Tools", summaries.render),
    NavItem("mcq_practice", "MCQ Practice", "🎯", "Study Tools", mcq_practice.render),
    NavItem(
        "exam_preparation",
        "Exam Preparation",
        "🎓",
        "Study Tools",
        exam_preparation.render,
    ),
    NavItem("revision", "Revision Notes", "✨", "Study Tools", revision.render),
    NavItem("flashcards", "Flashcards", "🗂️", "Study Tools", flashcards.render),
    NavItem("topic_explorer", "Topic Explorer", "🧭", "Study Tools", topic_explorer.render),
    NavItem("settings", "Settings", "⚙️", "Account", settings_page.render),
    NavItem("profile", "Profile", "👤", "Account", profile.render),
)

ROUTE_MAP: dict[str, Callable[[], None]] = {
    item.key: item.renderer for item in NAV_ITEMS
}


def _render_sidebar(active_page: str) -> None:
    """Render Mentora's collapsible sidebar navigation for authenticated users."""
    logo_uri = get_svg_data_uri(settings.assets_dir / "logo.svg")
    user_name = str(st.session_state.get(SessionKeys.USER_NAME) or "Student")
    user_email = str(st.session_state.get(SessionKeys.USER_EMAIL) or "")
    initials = escape_html(get_initials(user_name))

    with st.sidebar:
        logo_img = (
            f'<img src="{logo_uri}" alt="Mentora logo" />'
            if logo_uri
            else ""
        )
        st.markdown(
            f"""
<div class="mentora-sidebar-brand">
    {logo_img}
    <div>
        <div class="mentora-sidebar-title">Mentora</div>
        <div class="mentora-sidebar-tag">{escape_html(settings.app_tagline)}</div>
    </div>
</div>
<div class="mentora-sidebar-user">
    <div class="mentora-avatar-badge">{initials}</div>
    <div style="min-width:0;">
        <div class="mentora-user-meta-name">{escape_html(user_name)}</div>
        <div class="mentora-user-meta-email">{escape_html(user_email)}</div>
    </div>
</div>
""",
            unsafe_allow_html=True,
        )

        last_group = ""
        for item in NAV_ITEMS:
            if item.group != last_group:
                st.markdown(
                    f'<div class="mentora-nav-group-label">{escape_html(item.group)}</div>',
                    unsafe_allow_html=True,
                )
                last_group = item.group

            is_active = item.key == active_page
            if st.button(
                f"{item.icon}  {item.label}",
                key=f"sidebar_nav_{item.key}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                set_current_page(item.key)
                st.rerun()

        st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
        if st.button(
            "🚪  Logout",
            key="sidebar_nav_logout",
            type="secondary",
            use_container_width=True,
        ):
            logout_user_session()
            st.rerun()


def main() -> None:
    """Bootstrap database, session state, theme CSS, and route active view."""
    try:
        init_db()
    except Exception as exc:
        logger.exception("Failed to initialize database: %s", exc)
        st.error(
            "Unable to initialize local storage. Please check file permissions and restart."
        )
        return

    init_session_state()
    inject_css(settings.assets_dir / "styles.css")

    if not st.session_state.get(SessionKeys.SPLASH_COMPLETED, False):
        welcome.render_welcome_screen()
        return

    if not is_user_authenticated():
        auth_pages.render_auth_page()
        return

    active_page = get_current_page()
    _render_sidebar(active_page)
    page_renderer = ROUTE_MAP.get(active_page, dashboard.render)
    page_renderer()


if __name__ == "__main__":
    main()
