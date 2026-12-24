"""Reusable UI components for Mentora's authenticated workspace."""

from __future__ import annotations

import streamlit as st

from core.config import settings
from core.session import SessionKeys, set_current_page
from utils.helpers import escape_html, get_svg_data_uri


def render_coming_soon_page(
    *,
    kicker: str,
    title: str,
    subtitle: str,
    icon: str,
    milestone_day: str,
    capabilities: list[str],
    empty_title: str,
    empty_description: str,
) -> None:
    """Render a polished coming-soon workspace page for upcoming development days."""
    safe_kicker = escape_html(kicker)
    safe_title = escape_html(title)
    safe_subtitle = escape_html(subtitle)
    safe_empty_title = escape_html(empty_title)
    safe_empty_desc = escape_html(empty_description)
    safe_milestone = escape_html(milestone_day)

    st.markdown(
        f"""
<div class="mentora-page-banner">
    <div class="mentora-page-kicker">{safe_kicker}</div>
    <h1 class="mentora-page-title">{icon} {safe_title}</h1>
    <p class="mentora-page-subtitle">{safe_subtitle}</p>
</div>
""",
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.45, 1.0], gap="large")

    with col_left:
        st.markdown(
            f"""
<div class="mentora-empty-state">
    <div class="mentora-empty-icon">{icon}</div>
    <h3 class="mentora-empty-title">{safe_empty_title}</h3>
    <p class="mentora-empty-copy">{safe_empty_desc}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        st.write("")
        action_col1, action_col2 = st.columns(2)
        with action_col1:
            if st.button(
                "← Back to Dashboard",
                key=f"back_home_{title}",
                use_container_width=True,
            ):
                set_current_page("home")
                st.rerun()
        with action_col2:
            if st.button(
                "Open Settings",
                key=f"goto_settings_{title}",
                use_container_width=True,
            ):
                set_current_page("settings")
                st.rerun()

    with col_right:
        with st.container(border=True):
            st.markdown(
                f'<span class="mentora-status-pill mentora-status-pill--active">{safe_milestone}</span>',
                unsafe_allow_html=True,
            )
            st.markdown("### Planned Capabilities")
            for idx, item in enumerate(capabilities, start=1):
                safe_item = escape_html(item)
                st.markdown(
                    f"""
<div class="mentora-step-item" style="margin-bottom: 0.45rem;">
    <span class="mentora-step-num">{idx}</span>
    <span class="mentora-step-text">{safe_item}</span>
</div>
""",
                    unsafe_allow_html=True,
                )


def render_brand_logo_header(heading: str, subheading: str) -> None:
    """Render the centered Mentora logo and title block for auth screens."""
    logo_uri = get_svg_data_uri(settings.assets_dir / "logo.svg")
    logo_html = (
        f'<img src="{logo_uri}" alt="Mentora logo" />'
        if logo_uri
        else '<div class="mentora-icon-badge">M</div>'
    )
    st.markdown(
        f"""
<div class="mentora-auth-header">
    {logo_html}
    <div class="mentora-auth-brand">MENTORA</div>
    <h1 class="mentora-auth-heading">{escape_html(heading)}</h1>
    <p class="mentora-auth-sub">{escape_html(subheading)}</p>
</div>
""",
        unsafe_allow_html=True,
    )


def get_session_user_name() -> str:
    """Return the authenticated student's display name from session state."""
    return str(st.session_state.get(SessionKeys.USER_NAME) or "Student")
