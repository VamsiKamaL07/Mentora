"""Cinematic 3D book-opening welcome experience for Mentora."""

from __future__ import annotations

import streamlit as st

from core.config import settings
from core.session import SessionKeys
from utils.helpers import inject_css


def _complete_splash() -> None:
    """Mark the welcome animation as completed for the current browser session."""
    st.session_state[SessionKeys.SPLASH_COMPLETED] = True
    st.rerun()


def render_welcome_screen() -> None:
    """Render the animated 3D hardcover book welcome experience with accessible skip."""
    inject_css(settings.assets_dir / "animations.css")

    # Hide sidebar during full-screen splash without affecting authenticated layout
    st.markdown(
        """
<style>
[data-testid="stSidebar"],
[data-testid="collapsedControl"] {
    display: none !important;
}
.block-container {
    padding-top: 1.2rem !important;
    max-width: 880px !important;
}
</style>
""",
        unsafe_allow_html=True,
    )

    _, skip_col = st.columns([5.2, 1.2])
    with skip_col:
        if st.button(
            "Skip intro →",
            key="splash_skip_btn",
            type="secondary",
            use_container_width=True,
            help="Skip the opening animation and continue to sign in.",
        ):
            _complete_splash()

    splash_markup = """
<div class="mentora-splash-stage" role="region" aria-label="Mentora Welcome Experience">
    <div class="mentora-camera-rig">
        <div class="mentora-book-backdrop">
            <div class="mentora-ambient-halo" aria-hidden="true"></div>
            <div class="mentora-page-light" aria-hidden="true"></div>
            <div class="mentora-dust-field" aria-hidden="true">
                <span class="mentora-dust d1"></span>
                <span class="mentora-dust d2"></span>
                <span class="mentora-dust d3"></span>
                <span class="mentora-dust d4"></span>
                <span class="mentora-dust d5"></span>
                <span class="mentora-dust d6"></span>
            </div>
            <div class="mentora-book-shadow" aria-hidden="true"></div>
            <div class="mentora-book-3d" aria-hidden="true">
                <div class="mentora-book-back"></div>
                <div class="mentora-book-spine"></div>
                <div class="mentora-paper-block-right">
                    <div class="mentora-paper-lines"></div>
                </div>
                <div class="mentora-page-leaf mentora-page-leaf-3"></div>
                <div class="mentora-page-leaf mentora-page-leaf-2"></div>
                <div class="mentora-page-leaf mentora-page-leaf-1"></div>
                <div class="mentora-book-cover">
                    <div class="mentora-cover-front">
                        <div class="mentora-cover-frame">
                            <div class="mentora-cover-emblem">M</div>
                            <div class="mentora-cover-title">MENTORA</div>
                        </div>
                    </div>
                    <div class="mentora-cover-inner">
                        <div class="mentora-cover-inner-leaf"></div>
                    </div>
                </div>
            </div>
        </div>
        <div class="mentora-splash-copy">
            <h1 class="mentora-splash-wordmark">MENTORA</h1>
            <p class="mentora-splash-tagline">Learn smarter. Remember longer.</p>
            <p class="mentora-splash-subtitle">Your personal AI-powered study companion.</p>
        </div>
        <div class="mentora-progress-shell" aria-label="Preparing study workspace">
            <div class="mentora-progress-track">
                <div class="mentora-progress-fill"></div>
            </div>
            <div class="mentora-progress-caption">Preparing your study companion</div>
        </div>
    </div>
</div>
"""
    st.html(splash_markup)

    st.write("")
    _, cta_col, _ = st.columns([1.4, 1.2, 1.4])
    with cta_col:
        if st.button(
            "Start Learning",
            key="splash_start_learning_btn",
            type="primary",
            use_container_width=True,
        ):
            _complete_splash()
