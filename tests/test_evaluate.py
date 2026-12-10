"""Tests for Part 3 evaluation dataset, cost math, and evaluate.py runner."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import baseline
import evaluate
import optimized
from app.config import DEFAULT_KB_PATH, Settings


def test_questions_file_has_exactly_15_questions() -> None:
    questions = evaluate.load_questions()
    assert len(questions) == 15
    assert questions[0] == "How do I make cold brew at home?"
    assert questions[8] == "cold brew kitne din chalega?"
    assert questions[10] == "Who won the IPL?"
    assert questions[14] == "Can I get a refund for my order?"


def test_expected_md_covers_all_15_questions() -> None:
    content = evaluate.DEFAULT_EXPECTED_PATH.read_text(encoding="utf-8")
    for idx in range(1, 16):
        assert f"### Q{idx}." in content


def test_cost_calculation_formula_matches_spec() -> None:
    # 1000 input tokens at $0.30/1M + 100 output tokens at $2.50/1M
    # = (300 + 250) / 1_000_000 = $0.00055 per question
    # For 1000 questions at 85 INR/USD = 0.00055 * 1000 * 85 = ₹46.75
    cost_usd = evaluate.compute_cost_usd(
        1000,
        100,
        input_price_per_million_usd=0.30,
        output_price_per_million_usd=2.50,
    )
    assert cost_usd == pytest.approx(0.00055)

    cost_1000_inr = evaluate.compute_cost_per_1000_inr(
        1000,
        100,
        input_price_per_million_usd=0.30,
        output_price_per_million_usd=2.50,
        usd_to_inr=85.0,
    )
    assert cost_1000_inr == pytest.approx(46.75)


def test_summarize_results_never_auto_marks_good() -> None:
    records = [
        {
            "question_id": 1,
            "question": "Q1",
            "answer": "A1",
            "input_tokens": 1000,
            "output_tokens": 50,
            "latency": 0.4,
            "quality_rating": None,
        },
        {
            "question_id": 2,
            "question": "Q2",
            "answer": "A2",
            "input_tokens": 800,
            "output_tokens": 30,
            "latency": 0.2,
            "quality_rating": None,
        },
    ]
    summary = evaluate.summarize_results(
        records,
        input_price_per_million_usd=0.30,
        output_price_per_million_usd=2.50,
        usd_to_inr=85.0,
    )
    assert summary["avg_input_tokens"] == 900.0
    assert summary["avg_output_tokens"] == 40.0
    assert summary["avg_latency_seconds"] == 0.3
    assert summary["reviewed_count"] == 0
    assert summary["good_answers"] is None


def test_evaluate_main_saves_results_and_report_with_mocked_llm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(
        provider="gemini",
        api_key="test-key-9999",
        model="gemini-2.5-flash",
        kb_path=DEFAULT_KB_PATH,
    )
    monkeypatch.setattr(evaluate, "load_settings", lambda: settings)

    def fake_baseline(question: str, *, settings: Settings):
        return {
            "question": question,
            "answer": f"Baseline answer for: {question}",
            "input_tokens": 1200,
            "output_tokens": 40,
            "latency": 0.5,
            "provider": settings.provider,
            "model": settings.model,
            "kb_entries_sent": 18,
        }

    def fake_optimized(question: str, *, settings: Settings):
        return {
            "question": question,
            "answer": f"Optimized answer for: {question}",
            "input_tokens": 240,
            "output_tokens": 35,
            "latency": 0.25,
            "provider": settings.provider,
            "model": settings.model,
            "kb_entries_sent": 2,
            "retrieved_ids": ["DB-001", "DB-002"],
            "safety_flags": [],
        }

    monkeypatch.setattr(baseline, "call_llm", fake_baseline)
    monkeypatch.setattr(optimized, "call_llm", fake_optimized)

    base_out = tmp_path / "results_baseline.json"
    opt_out = tmp_path / "results_optimized.json"
    report_out = tmp_path / "evaluation_report.md"

    rc = evaluate.main(
        [
            "--baseline-out",
            str(base_out),
            "--optimized-out",
            str(opt_out),
            "--report-out",
            str(report_out),
        ]
    )
    assert rc == 0
    assert base_out.exists()
    assert opt_out.exists()
    assert report_out.exists()

    b_json = json.loads(base_out.read_text(encoding="utf-8"))
    o_json = json.loads(opt_out.read_text(encoding="utf-8"))
    assert len(b_json["results"]) == 15
    assert len(o_json["results"]) == 15
    assert all(r["quality_rating"] is None for r in b_json["results"])
    assert all(r["quality_rating"] is None for r in o_json["results"])

    report_text = report_out.read_text(encoding="utf-8")
    assert "80.00%" in report_text  # (1200 - 240) / 1200 = 80% input token reduction
    assert "Pending manual review (0/15 reviewed)" in report_text


def test_evaluate_cli_exits_nonzero_when_api_key_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import app.config

    monkeypatch.setattr(app.config, "PROJECT_ROOT", tmp_path)
    for var in ("LLM_PROVIDER", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    base_out = tmp_path / "results_baseline.json"
    rc = evaluate.main(["--baseline-out", str(base_out)])
    captured = capsys.readouterr()

    assert rc == 1
    assert "Evaluation setup error" in captured.err
    assert not base_out.exists()
