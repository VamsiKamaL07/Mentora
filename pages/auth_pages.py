"""Login and Signup authentication views for Mentora."""

from __future__ import annotations

import streamlit as st

from auth.authentication import auth_service
from core.session import SessionKeys, login_user_session
from pages.components import render_brand_logo_header


def _switch_auth_view(view: str) -> None:
    """Switch between login and signup screens cleanly."""
    st.session_state[SessionKeys.AUTH_VIEW] = view
    st.session_state[SessionKeys.FORGOT_PASSWORD_NOTICE] = False
    st.rerun()


def _render_login_view() -> None:
    """Render the Mentora Login experience."""
    render_brand_logo_header(
        heading="Welcome back.",
        subheading="Your next learning breakthrough starts here.",
    )

    with st.container(border=True):
        default_email = st.session_state.get(SessionKeys.REMEMBERED_EMAIL, "")
        email = st.text_input(
            "Email address",
            value=default_email,
            placeholder="you@university.edu",
            key="login_email_input",
        )

        show_password = st.checkbox(
            "Show password",
            value=False,
            key="login_show_password",
        )
        password = st.text_input(
            "Password",
            type="default" if show_password else "password",
            placeholder="Enter your password",
            key="login_password_input",
        )

        opt_col1, opt_col2 = st.columns([1.0, 1.2])
        with opt_col1:
            remember_me = st.checkbox(
                "Remember me",
                value=bool(st.session_state.get(SessionKeys.REMEMBER_ME, False)),
                key="login_remember_me",
            )
        with opt_col2:
            if st.button(
                "Forgot password?",
                key="login_forgot_password_btn",
                type="secondary",
                use_container_width=True,
            ):
                st.session_state[SessionKeys.FORGOT_PASSWORD_NOTICE] = True

        if st.session_state.get(SessionKeys.FORGOT_PASSWORD_NOTICE):
            st.info(
                "Automated email password resets are not active in this local Day 1 MVP. "
                "Please double-check your credentials, or create a new student account below."
            )

        st.write("")
        if st.button(
            "Log in to Mentora",
            key="login_submit_btn",
            type="primary",
            use_container_width=True,
        ):
            result = auth_service.authenticate_user(email=email, password=password)
            if result.success and result.user is not None:
                login_user_session(result.user, remember_me=remember_me)
                st.rerun()
            else:
                st.error(result.message)

    st.write("")
    switch_col1, switch_col2 = st.columns([1.05, 1.25])
    with switch_col1:
        st.markdown(
            "<p style='margin:0.55rem 0 0; color:#71533D; font-size:0.9rem;'>"
            "New to Mentora?</p>",
            unsafe_allow_html=True,
        )
    with switch_col2:
        if st.button(
            "Create an account",
            key="goto_signup_btn",
            type="secondary",
            use_container_width=True,
        ):
            _switch_auth_view("signup")


def _render_signup_view() -> None:
    """Render the Mentora Signup experience."""
    render_brand_logo_header(
        heading="Begin your study journey.",
        subheading="Create your personal Mentora account in seconds.",
    )

    with st.container(border=True):
        full_name = st.text_input(
            "Full name",
            placeholder="Aarav Sharma",
            key="signup_full_name_input",
        )
        email = st.text_input(
            "Email address",
            placeholder="you@university.edu",
            key="signup_email_input",
        )

        show_passwords = st.checkbox(
            "Show passwords",
            value=False,
            key="signup_show_passwords",
        )
        pw_type = "default" if show_passwords else "password"

        password = st.text_input(
            "Password",
            type=pw_type,
            placeholder="At least 8 characters with letters & numbers",
            key="signup_password_input",
        )
        confirm_password = st.text_input(
            "Confirm password",
            type=pw_type,
            placeholder="Re-enter your password",
            key="signup_confirm_password_input",
        )

        accepted_terms = st.checkbox(
            "I agree to the Mentora Terms of Service and Local Data Notice.",
            value=False,
            key="signup_terms_checkbox",
        )

        st.write("")
        if st.button(
            "Create account",
            key="signup_submit_btn",
            type="primary",
            use_container_width=True,
        ):
            result = auth_service.register_user(
                full_name=full_name,
                email=email,
                password=password,
                confirm_password=confirm_password,
                accepted_terms=accepted_terms,
            )
            if result.success and result.user is not None:
                login_user_session(result.user, remember_me=True)
                st.rerun()
            else:
                st.error(result.message)

    st.write("")
    switch_col1, switch_col2 = st.columns([1.3, 1.0])
    with switch_col1:
        st.markdown(
            "<p style='margin:0.55rem 0 0; color:#71533D; font-size:0.9rem;'>"
            "Already have an account?</p>",
            unsafe_allow_html=True,
        )
    with switch_col2:
        if st.button(
            "Log in instead",
            key="goto_login_btn",
            type="secondary",
            use_container_width=True,
        ):
            _switch_auth_view("login")


def render_auth_page() -> None:
    """Render centered authentication shell for login or signup."""
    st.markdown(
        """
<style>
[data-testid="stSidebar"],
[data-testid="collapsedControl"] {
    display: none !important;
}
.block-container {
    padding-top: 2rem !important;
    max-width: 960px !important;
}
</style>
""",
        unsafe_allow_html=True,
    )

    _, center_col, _ = st.columns([0.85, 2.1, 0.85])
    with center_col:
        active_view = st.session_state.get(SessionKeys.AUTH_VIEW, "login")
        if active_view == "signup":
            _render_signup_view()
        else:
            _render_login_view()

        st.markdown(
            """
<div class="mentora-mvp-note">
    Local MVP authentication powered by SQLite &amp; salted bcrypt hashing.
    Intended for single-user or local academic evaluation.
</div>
""",
            unsafe_allow_html=True,
        )
