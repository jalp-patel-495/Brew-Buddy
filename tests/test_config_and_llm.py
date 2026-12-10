"""Tests for LLM configuration, missing API key handling, and provider adapters."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from app.config import (
    ConfigurationError,
    MissingAPIKeyError,
    Settings,
    load_settings,
)
from app.llm import generate_response


def _clear_provider_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "LLM_PROVIDER",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "GROQ_API_KEY",
        "GROQ_MODEL",
        "LLM_TEMPERATURE",
        "LLM_MAX_OUTPUT_TOKENS",
        "LLM_TIMEOUT_SECONDS",
        "KB_PATH",
    ):
        monkeypatch.delenv(var, raising=False)


def test_missing_gemini_api_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")

    with pytest.raises(MissingAPIKeyError, match="GEMINI_API_KEY"):
        load_settings(load_env=False)


def test_placeholder_api_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")

    with pytest.raises(MissingAPIKeyError, match="GEMINI_API_KEY"):
        load_settings(load_env=False)


def test_missing_groq_api_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "   ")

    with pytest.raises(MissingAPIKeyError, match="GROQ_API_KEY"):
        load_settings(load_env=False)


def test_invalid_provider_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "unknown_provider")

    with pytest.raises(ConfigurationError, match="Unsupported LLM_PROVIDER"):
        load_settings(load_env=False)


def test_invalid_numeric_settings_raise(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key-123456")
    monkeypatch.setenv("LLM_TEMPERATURE", "5.0")

    with pytest.raises(ConfigurationError, match="LLM_TEMPERATURE"):
        load_settings(load_env=False)


def test_load_settings_from_dotenv_and_mask_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_provider_env(monkeypatch)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LLM_PROVIDER=groq",
                "GROQ_API_KEY=gsk_super_secret_token_9876",
                "GROQ_MODEL=llama-3.1-8b-instant",
                "LLM_TEMPERATURE=0.1",
                "LLM_MAX_OUTPUT_TOKENS=256",
            ]
        ),
        encoding="utf-8",
    )

    settings = load_settings(env_file=env_file, load_env=True)
    assert settings.provider == "groq"
    assert settings.model == "llama-3.1-8b-instant"
    assert settings.temperature == 0.1
    assert settings.max_output_tokens == 256
    assert "gsk_super_secret_token_9876" not in repr(settings)
    assert "gsk_...9876" in repr(settings)


def test_generate_response_gemini_extracts_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured["model"] = model
            captured["contents"] = contents
            captured["config"] = config
            return SimpleNamespace(
                text="Keep cold brew refrigerated at 2–6°C.",
                usage_metadata=SimpleNamespace(
                    prompt_token_count=412,
                    candidates_token_count=19,
                ),
            )

    class FakeClient:
        def __init__(self, *, api_key: str):
            captured["api_key"] = api_key
            self.models = FakeModels()

    fake_types = SimpleNamespace(
        GenerateContentConfig=lambda **kwargs: SimpleNamespace(**kwargs)
    )
    fake_genai = ModuleType("google.genai")
    fake_genai.Client = FakeClient  # type: ignore[attr-defined]
    fake_genai.types = fake_types  # type: ignore[attr-defined]

    fake_google = ModuleType("google")
    fake_google.genai = fake_genai  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)

    settings = Settings(
        provider="gemini",
        api_key="gm-secret-1234",
        model="gemini-2.5-flash",
    )
    result = generate_response("sys", "user prompt", settings=settings)

    assert captured["api_key"] == "gm-secret-1234"
    assert captured["model"] == "gemini-2.5-flash"
    assert result["answer"] == "Keep cold brew refrigerated at 2–6°C."
    assert result["input_tokens"] == 412
    assert result["output_tokens"] == 19
    assert result["latency"] >= 0.0


def test_generate_response_groq_extracts_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeCompletions:
        def create(self, *, model, messages, temperature, max_tokens):
            captured["model"] = model
            captured["messages"] = messages
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="200 ml has about 150 mg caffeine.")
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=380, completion_tokens=14),
            )

    class FakeGroq:
        def __init__(self, *, api_key: str, timeout: float):
            captured["api_key"] = api_key
            captured["timeout"] = timeout
            self.chat = SimpleNamespace(completions=FakeCompletions())

    fake_groq_mod = ModuleType("groq")
    fake_groq_mod.Groq = FakeGroq  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "groq", fake_groq_mod)

    settings = Settings(
        provider="groq",
        api_key="gsk-secret-5678",
        model="llama-3.1-8b-instant",
    )
    result = generate_response("sys", "user prompt", settings=settings)

    assert captured["api_key"] == "gsk-secret-5678"
    assert captured["model"] == "llama-3.1-8b-instant"
    assert result["answer"] == "200 ml has about 150 mg caffeine."
    assert result["input_tokens"] == 380
    assert result["output_tokens"] == 14
    assert result["latency"] >= 0.0


def test_auto_selects_groq_when_only_groq_key_is_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", '"gsk-only-groq-key-1234"')

    settings = load_settings(load_env=False)
    assert settings.provider == "groq"
    assert settings.api_key == "gsk-only-groq-key-1234"


def test_test_llm_connection_and_sanitized_auth_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.llm import LLMAPIError, test_llm_connection

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            raise RuntimeError("API_KEY_INVALID for key gm-secret-leak-check")

    class FakeClient:
        def __init__(self, *, api_key: str, **kwargs):
            self.models = FakeModels()

    fake_genai = ModuleType("google.genai")
    fake_genai.Client = FakeClient  # type: ignore[attr-defined]
    fake_genai.types = SimpleNamespace(GenerateContentConfig=lambda **kw: kw)  # type: ignore[attr-defined]
    fake_google = ModuleType("google")
    fake_google.genai = fake_genai  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)

    settings = Settings(
        provider="gemini",
        api_key="gm-secret-leak-check",
        model="gemini-2.5-flash",
    )
    with pytest.raises(LLMAPIError, match="rejected the API key") as exc_info:
        test_llm_connection(settings=settings)
    assert "gm-secret-leak-check" not in str(exc_info.value)
