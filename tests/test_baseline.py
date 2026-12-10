"""Tests for baseline.py full-KB prompting and CLI behavior."""

from __future__ import annotations

import pytest

import baseline
from app.config import DEFAULT_KB_PATH, Settings
from app.kb_loader import get_kb_entries


def test_baseline_sends_complete_kb_and_returns_expected_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str] = {}
    entries = get_kb_entries()

    def fake_generate_response(system_prompt: str, user_prompt: str, *, settings: Settings):
        captured["system_prompt"] = system_prompt
        captured["user_prompt"] = user_prompt
        return {
            "answer": "Finish opened cold brew within 7 days.",
            "input_tokens": 950,
            "output_tokens": 12,
            "latency": 0.4321,
            "provider": settings.provider,
            "model": settings.model,
        }

    monkeypatch.setattr(baseline, "generate_response", fake_generate_response)

    settings = Settings(
        provider="gemini",
        api_key="test-key-9999",
        model="gemini-2.5-flash",
        kb_path=DEFAULT_KB_PATH,
    )
    result = baseline.call_llm("How long does opened cold brew last?", settings=settings)

    # Verify every KB entry was included in the prompt sent to the LLM
    for entry in entries:
        assert entry["id"] in captured["user_prompt"]
        assert entry["text"] in captured["user_prompt"]

    assert result["question"] == "How long does opened cold brew last?"
    assert result["answer"] == "Finish opened cold brew within 7 days."
    assert result["input_tokens"] == 950
    assert result["output_tokens"] == 12
    assert result["latency"] == 0.4321
    assert result["provider"] == "gemini"
    assert result["model"] == "gemini-2.5-flash"
    assert result["kb_entries_sent"] == len(entries)


def test_baseline_rejects_empty_question() -> None:
    settings = Settings(
        provider="gemini",
        api_key="test-key-9999",
        model="gemini-2.5-flash",
    )
    with pytest.raises(ValueError, match="non-empty"):
        baseline.call_llm("   ", settings=settings)


def test_baseline_cli_exits_nonzero_when_api_key_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import app.config

    monkeypatch.setattr(app.config, "PROJECT_ROOT", tmp_path)
    for var in ("LLM_PROVIDER", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    exit_code = baseline.main(["How much caffeine is in cold brew?"])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Configuration error" in captured.err
