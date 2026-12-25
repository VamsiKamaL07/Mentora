"""Shared UI and formatting helpers for Mentora."""

from __future__ import annotations

import base64
import html
from datetime import datetime
from pathlib import Path

import streamlit as st


def get_time_greeting(now: datetime | None = None) -> str:
    """Return a natural time-of-day greeting."""
    current = now or datetime.now()
    hour = current.hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def format_display_date(now: datetime | None = None) -> str:
    """Format the current date for the dashboard header."""
    current = now or datetime.now()
    return current.strftime("%A, %B %d, %Y")


def get_first_name(full_name: str) -> str:
    """Extract the student's first name safely for warm greetings."""
    cleaned = (full_name or "").strip()
    if not cleaned:
        return "Scholar"
    return cleaned.split()[0]


def get_initials(full_name: str) -> str:
    """Return up to two initials from the user's full name."""
    parts = [part for part in (full_name or "").strip().split() if part]
    if not parts:
        return "M"
    if len(parts) == 1:
        return parts[0][0].upper()
    return f"{parts[0][0]}{parts[-1][0]}".upper()


def escape_html(text: str) -> str:
    """Escape dynamic text before interpolating into HTML blocks."""
    return html.escape(text or "", quote=True)


def load_text_asset(path: Path) -> str:
    """Read a UTF-8 asset file safely, returning an empty string if missing."""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def get_svg_data_uri(svg_path: Path) -> str:
    """Return an embedded base64 data URI for an SVG asset."""
    content = load_text_asset(svg_path)
    if not content:
        return ""
    encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def inject_css(css_path: Path) -> None:
    """Inject a local CSS file into the Streamlit document."""
    css = load_text_asset(css_path)
    if css:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def format_file_size(num_bytes: int) -> str:
    """Format byte counts into human-readable file sizes."""
    size = max(0, int(num_bytes or 0))
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


def format_timestamp(dt: datetime | None) -> str:
    """Format UTC or local datetime concisely for library cards."""
    if dt is None:
        return "Just now"
    return dt.strftime("%b %d, %Y • %I:%M %p")
