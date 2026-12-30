"""Unit tests for Mentora's Gemini LLMService wrapper."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from google.genai.errors import APIError
from pydantic import BaseModel

from services.llm_service import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMService,
    LLMServiceError,
)


class _DummySchema(BaseModel):
    topic: str
    score: int


def test_missing_api_key_raises_friendly_configuration_error() -> None:
    service = LLMService(api_key="")
    assert service.is_configured() is False

    with pytest.raises(LLMConfigurationError) as exc:
        service.generate_text(prompt="Explain stacks.")
    assert "GEMINI_API_KEY" in exc.value.user_message


def test_generate_text_and_structured_output_with_mock_client() -> None:
    calls: list[dict] = []

    class _FakeModels:
        def generate_content(self, **kwargs):
            calls.append(kwargs)
            cfg = kwargs["config"]
            if getattr(cfg, "response_mime_type", None) == "application/json":
                return SimpleNamespace(text='```json\n{"topic": "Graphs", "score": 9}\n```')
            return SimpleNamespace(text="  A stack follows LIFO ordering.  ")

    fake_client = SimpleNamespace(models=_FakeModels())
    service = LLMService(
        api_key="test-key-value",
        model_name="gemini-2.5-flash",
        client_factory=lambda _k: fake_client,
        retry_delays=(),
    )

    assert service.is_configured() is True
    out = service.generate_text(prompt="What is a stack?", system_instruction="Be accurate.")
    assert out == "A stack follows LIFO ordering."

    parsed = service.generate_structured(
        prompt="Return topic JSON.",
        response_schema=_DummySchema,
    )
    assert parsed.topic == "Graphs"
    assert parsed.score == 9
    assert len(calls) == 2


def test_rate_limit_retries_and_maps_gracefully() -> None:
    attempts = {"count": 0}

    class _RateLimitedModels:
        def generate_content(self, **_kwargs):
            attempts["count"] += 1
            raise APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}}, None)

    service = LLMService(
        api_key="test-key-value",
        client_factory=lambda _k: SimpleNamespace(models=_RateLimitedModels()),
        retry_delays=(0.0, 0.0),
    )

    with pytest.raises(LLMRateLimitError) as exc:
        service.generate_text(prompt="Hello")
    assert attempts["count"] == 3
    assert "too many requests" in exc.value.user_message.lower()


def test_empty_response_raises_llm_service_error() -> None:
    class _EmptyModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(text="   ")

    service = LLMService(
        api_key="test-key-value",
        client_factory=lambda _k: SimpleNamespace(models=_EmptyModels()),
        retry_delays=(),
    )

    with pytest.raises(LLMServiceError):
        service.generate_text(prompt="Test empty output")
