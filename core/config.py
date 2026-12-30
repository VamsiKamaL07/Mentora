"""Centralized configuration and logging setup for Mentora."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_project_path(raw_path: str) -> Path:
    """Resolve relative paths against the repository root directory."""
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = (BASE_DIR / candidate).resolve()
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def _resolve_database_url(raw_url: str) -> str:
    """Resolve relative SQLite paths against the repository root directory."""
    prefix = "sqlite:///"
    if raw_url.startswith(prefix):
        db_part = raw_url[len(prefix) :]
        db_path = Path(db_part)
        if not db_path.is_absolute():
            db_path = (BASE_DIR / db_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"{prefix}{db_path.as_posix()}"
    return raw_url


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables with safe defaults."""

    app_name: str = os.getenv("APP_NAME", "Mentora")
    app_tagline: str = os.getenv("APP_TAGLINE", "Learn smarter. Remember longer.")
    app_subtitle: str = "Your personal AI-powered study companion."
    app_env: str = os.getenv("APP_ENV", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    assets_dir: Path = BASE_DIR / "assets"
    uploads_dir: Path = _resolve_project_path(
        os.getenv("UPLOAD_DIR", "data/uploads")
    )
    vector_store_dir: Path = _resolve_project_path(
        os.getenv("VECTOR_STORE_DIR", "data/vector_store")
    )

    database_url: str = _resolve_database_url(
        os.getenv("DATABASE_URL", "sqlite:///data/mentora.db")
    )
    min_password_length: int = int(os.getenv("MIN_PASSWORD_LENGTH", "8"))
    bcrypt_rounds: int = int(os.getenv("BCRYPT_ROUNDS", "12"))

    # Day 2 — PDF Processing & RAG Infrastructure
    chroma_collection_name: str = os.getenv(
        "CHROMA_COLLECTION_NAME", "mentora_documents"
    )
    embedding_model_name: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "1000"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "150"))
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "25"))

    # Day 3 & Day 4 — Gemini AI & RAG Generation
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "5"))
    rag_min_similarity: float = float(os.getenv("RAG_MIN_SIMILARITY", "0.18"))
    chat_history_limit: int = int(os.getenv("CHAT_HISTORY_LIMIT", "8"))
    max_context_chars: int = int(os.getenv("MAX_CONTEXT_CHARS", "12000"))
    llm_timeout_ms: int = int(os.getenv("LLM_TIMEOUT_MS", "45000"))

    github_repo_url: str = "https://github.com/VamsiKamaL07/Mentora"

    palette: dict[str, str] = field(
        default_factory=lambda: {
            "background": "#FAF7F0",
            "sidebar": "#F0E8DA",
            "primary_mocha": "#8B654A",
            "dark_chocolate": "#38291F",
            "secondary_brown": "#71533D",
            "muted_caramel": "#B68B65",
            "card": "#FFFFFF",
            "border": "#E5D8C7",
            "highlight": "#EDE1D1",
        }
    )

    @property
    def max_upload_size_bytes(self) -> int:
        """Return maximum allowed PDF upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def gemini_api_key(self) -> str:
        """Read GEMINI_API_KEY dynamically from env or .env without caching secrets."""
        env_key = os.getenv("GEMINI_API_KEY", "").strip()
        if env_key:
            return env_key
        env_file = BASE_DIR / ".env"
        if env_file.is_file():
            from dotenv import dotenv_values

            return str(dotenv_values(env_file).get("GEMINI_API_KEY", "") or "").strip()
        return ""


settings = Settings()


def configure_logging() -> logging.Logger:
    """Configure root application logging once and return the Mentora logger."""
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    else:
        root_logger.setLevel(level)

    logger = logging.getLogger("mentora")
    logger.setLevel(level)
    return logger
