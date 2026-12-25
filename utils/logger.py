"""Application logging helpers."""

from __future__ import annotations

import logging

from core.config import configure_logging


def get_logger(name: str = "mentora") -> logging.Logger:
    """Ensure Mentora logging is configured and return a named child logger."""
    configure_logging()
    return logging.getLogger(name)
