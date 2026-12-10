"""End-to-end unit tests for optimized.py and app/chatbot.py."""

from __future__ import annotations

import pytest

import app.chatbot as chatbot
import baseline
import optimized
from app.config import DEFAULT_KB_PATH, Settings


def _make_test_settings() -> Settings:
    return Settings(
        provider="gemini",
        api_key="test-key-9999",
        model="gemini-2.5-flash",
        kb_path=DEFAULT_KB_PATH,
    )


def test_optimized_sends_only_top_k_and_smaller_prompt_than_baseline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baseline_prompts: dict[str, str] = {}
    optimized_prompts: dict[str, str] = {}

    def fake_baseline_llm(system_prompt: str, user_prompt: str, *, settings: Settings):
        baseline_prompts["system"] = system_prompt
        baseline_prompts["user"] = user_prompt
        return {
            "answer": "Keep cold brew refrigerated at 2–6°C and finish within 7 days after opening.",
            "input_tokens": 1100,
            "output_tokens": 16,
            "latency": 0.45,
            "provider": settings.provider,
            "model": settings.model,
        }

    def fake_optimized_llm(system_prompt: str, user_prompt: str, *, settings: Settings):
        optimized_prompts["system"] = system_prompt
        optimized_prompts["user"] = user_prompt
        return {
            "answer": "Keep cold brew refrigerated at 2–6°C and finish within 7 days of opening.",
            "input_tokens": 210,
            "output_tokens": 15,
            "latency": 0.25,
            "provider": settings.provider,
            "model": settings.model,
        }

    monkeypatch.setattr(baseline, "generate_response", fake_baseline_llm)
    monkeypatch.setattr(chatbot, "generate_response", fake_optimized_llm)

    settings = _make_test_settings()
    question = "How should I store opened cold brew?"

    base_res = baseline.call_llm(question, settings=settings)
    opt_res = optimized.call_llm(question, settings=settings, top_k=3)

    assert base_res["kb_entries_sent"] == len(baseline.get_kb_entries(settings.kb_path))
    assert 1 <= opt_res["kb_entries_sent"] <= 3
    assert "DB-001" in opt_res["retrieved_ids"]
    assert len(optimized_prompts["user"]) < len(baseline_prompts["user"])
    assert opt_res["input_tokens"] < base_res["input_tokens"]


def test_optimized_handles_hinglish_medical_order_and_offtopic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_llm(system_prompt: str, user_prompt: str, *, settings: Settings):
        calls.append(user_prompt)
        return {
            "answer": "Please check the details above.",
            "input_tokens": 180,
            "output_tokens": 10,
            "latency": 0.2,
            "provider": settings.provider,
            "model": settings.model,
        }

    monkeypatch.setattr(chatbot, "generate_response", fake_llm)
    settings = _make_test_settings()

    # 1. Hinglish medical question
    med_res = optimized.call_llm(
        "Pregnancy mein cold brew pee sakte hain kya?", settings=settings
    )
    assert "pregnancy_or_heart" in med_res["safety_flags"]
    assert "DB-003" in med_res["retrieved_ids"]
    assert "doctor" in med_res["answer"].lower()

    # 2. Hinglish order escalation question
    order_res = optimized.call_llm("Mera order kab tak aayega?", settings=settings)
    assert "order_escalation" in order_res["safety_flags"]
    assert "DB-004" in order_res["retrieved_ids"]
    assert "order number" in order_res["answer"].lower()
    assert "support" in order_res["answer"].lower()

    # 3. Off-topic question sends 0 KB entries and redirects to Daily Brew
    off_res = optimized.call_llm("Who won yesterday's cricket match?", settings=settings)
    assert "off_topic" in off_res["safety_flags"]
    assert off_res["kb_entries_sent"] == 0
    assert "daily brew" in off_res["answer"].lower()

    # 4. Unsupported Daily Brew question states info is unavailable
    unsup_res = optimized.call_llm(
        "Do you have a Daily Brew cafe in Mumbai?", settings=settings
    )
    assert "unsupported" in unsup_res["safety_flags"]
    assert "unavailable" in unsup_res["answer"].lower()


def test_optimized_cli_exits_nonzero_when_api_key_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import app.config

    monkeypatch.setattr(app.config, "PROJECT_ROOT", tmp_path)
    for var in ("LLM_PROVIDER", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    exit_code = optimized.main(["How much caffeine is in cold brew?"])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Configuration error" in captured.err
