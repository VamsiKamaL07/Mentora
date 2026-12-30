"""Reusable Google Gemini AI service built on the official google-genai SDK."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Callable, Optional, Type, TypeVar

from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, ValidationError

from core.config import settings

logger = logging.getLogger("mentora.llm_service")

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMServiceError(Exception):
    """Base user-safe error raised when Gemini AI generation fails."""

    def __init__(self, user_message: str, error_code: str = "llm_error") -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.error_code = error_code


class LLMConfigurationError(LLMServiceError):
    """Raised when GEMINI_API_KEY is missing or invalid."""


class LLMRateLimitError(LLMServiceError):
    """Raised when Gemini API quota or rate limits are temporarily exceeded."""


def _extract_json_payload(raw_text: str) -> str:
    """Strip optional markdown code fences before Pydantic JSON validation."""
    cleaned = (raw_text or "").strip()
    fence_match = re.search(
        r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, flags=re.IGNORECASE
    )
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


class LLMService:
    """Centralized Gemini API client with retries, structured output, and safe errors."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_name: str | None = None,
        client_factory: Callable[[str], Any] | None = None,
        retry_delays: tuple[float, ...] = (1.0, 2.0),
    ) -> None:
        self._explicit_api_key = api_key
        self._explicit_model = model_name
        self._client_factory = client_factory or (
            lambda key: genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=settings.llm_timeout_ms),
            )
        )
        self.retry_delays = retry_delays

    @property
    def model_name(self) -> str:
        """Return configured Gemini model identifier."""
        return (self._explicit_model or settings.gemini_model).strip()

    def is_configured(self) -> bool:
        """Return True if a non-placeholder Gemini API key is present."""
        key = self._resolve_api_key(raise_if_missing=False)
        return bool(key)

    def _resolve_api_key(self, *, raise_if_missing: bool = True) -> str:
        session_key = ""
        if self._explicit_api_key is None:
            try:
                import streamlit as st

                session_key = str(
                    st.session_state.get("session_gemini_api_key", "") or ""
                ).strip()
            except Exception:
                session_key = ""

        key = (
            self._explicit_api_key
            if self._explicit_api_key is not None
            else (session_key or settings.gemini_api_key)
        ).strip()
        if not key or key.lower().startswith("your_"):
            if raise_if_missing:
                raise LLMConfigurationError(
                    "AI services are not configured yet. Please contact the application "
                    "administrator (or set GEMINI_API_KEY in your .env file).",
                    error_code="missing_api_key",
                )
            return ""
        return key

    def _build_client(self) -> Any:
        key = self._resolve_api_key(raise_if_missing=True)
        return self._client_factory(key)

    def _classify_api_error(self, exc: APIError) -> tuple[bool, LLMServiceError]:
        """Classify Gemini APIError into retryable vs permanent user-safe error."""
        status_code = getattr(exc, "code", None)
        msg_upper = str(exc).upper()

        if status_code in (401, 403) or "API_KEY_INVALID" in msg_upper or "API KEY" in msg_upper:
            return False, LLMConfigurationError(
                "Your Gemini API key appears invalid or lacks permission. "
                "Please verify GEMINI_API_KEY in your .env file.",
                error_code="invalid_api_key",
            )

        if status_code == 429 or "RESOURCE_EXHAUSTED" in msg_upper or "RATE" in msg_upper:
            return True, LLMRateLimitError(
                "Mentora's AI service is receiving too many requests right now. "
                "Please wait a few seconds and try again.",
                error_code="rate_limit",
            )

        if status_code in (500, 502, 503, 504) or "UNAVAILABLE" in msg_upper:
            return True, LLMServiceError(
                "Gemini is temporarily unavailable. Please try again in a moment.",
                error_code="service_unavailable",
            )

        return False, LLMServiceError(
            "Unable to generate an AI response right now. Please try again.",
            error_code="api_error",
        )

    def _execute_with_retry(self, fn: Callable[[Any], Any]) -> Any:
        """Execute a Gemini API request with bounded retries on transient failures."""
        client = self._build_client()
        attempts = len(self.retry_delays) + 1

        for attempt in range(attempts):
            try:
                return fn(client)
            except LLMServiceError:
                raise
            except APIError as exc:
                retryable, mapped_error = self._classify_api_error(exc)
                logger.warning(
                    "Gemini API error on attempt %s/%s (code=%s)",
                    attempt + 1,
                    attempts,
                    getattr(exc, "code", "unknown"),
                )
                if retryable and attempt < len(self.retry_delays):
                    time.sleep(self.retry_delays[attempt])
                    continue
                raise mapped_error from exc
            except Exception as exc:
                logger.exception("Unexpected error communicating with Gemini: %s", exc)
                if attempt < len(self.retry_delays):
                    time.sleep(self.retry_delays[attempt])
                    continue
                raise LLMServiceError(
                    "Mentora is temporarily unable to connect to its AI service. Please try again.",
                    error_code="connection_error",
                ) from exc

    def generate_text(
        self,
        *,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.3,
        max_output_tokens: int = 2048,
    ) -> str:
        """Generate a clean text/markdown response from Gemini."""
        cleaned_prompt = (prompt or "").strip()
        if not cleaned_prompt:
            raise ValueError("Prompt cannot be empty.")

        config = types.GenerateContentConfig(
            system_instruction=system_instruction or None,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

        response = self._execute_with_retry(
            lambda client: client.models.generate_content(
                model=self.model_name,
                contents=cleaned_prompt,
                config=config,
            )
        )

        text = getattr(response, "text", None)
        if not text or not str(text).strip():
            raise LLMServiceError(
                "The AI returned an empty response. Please rephrase your question and try again.",
                error_code="empty_response",
            )
        return str(text).strip()

    def generate_structured(
        self,
        *,
        prompt: str,
        response_schema: Type[SchemaT],
        system_instruction: str = "",
        temperature: float = 0.2,
        max_output_tokens: int = 4096,
        validation_retries: int = 1,
    ) -> SchemaT:
        """Generate and validate structured JSON output against a Pydantic schema."""
        cleaned_prompt = (prompt or "").strip()
        if not cleaned_prompt:
            raise ValueError("Prompt cannot be empty.")

        config = types.GenerateContentConfig(
            system_instruction=system_instruction or None,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        last_error: Optional[Exception] = None
        for attempt in range(validation_retries + 1):
            active_prompt = cleaned_prompt
            if attempt > 0:
                active_prompt = (
                    f"{cleaned_prompt}\n\n"
                    "IMPORTANT: Return strictly valid JSON matching the exact schema. "
                    "Ensure all required fields are populated and constraints satisfied."
                )

            response = self._execute_with_retry(
                lambda client, p=active_prompt: client.models.generate_content(
                    model=self.model_name,
                    contents=p,
                    config=config,
                )
            )

            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, response_schema):
                return parsed

            raw_text = getattr(response, "text", None) or ""
            payload = _extract_json_payload(str(raw_text))
            if not payload:
                last_error = ValueError("Empty structured response.")
                continue

            try:
                return response_schema.model_validate_json(payload)
            except (ValidationError, json.JSONDecodeError) as exc:
                logger.warning(
                    "Structured output validation failed on attempt %s: %s",
                    attempt + 1,
                    exc,
                )
                last_error = exc

        raise LLMServiceError(
            "The AI response could not be formatted cleanly. Please try generating again.",
            error_code="invalid_structured_output",
        ) from last_error


llm_service = LLMService()
