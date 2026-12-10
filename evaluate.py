"""Evaluation harness comparing baseline.py and optimized.py on 15 test questions.

Supports:
1. Running both systems against a live LLM API (`python evaluate.py`).
2. Interactive human quality grading against eval/expected.md (`python evaluate.py --review`).
3. Generating evaluation_report.md from real saved results (`python evaluate.py --report`).

Never fabricates responses, token counts, latencies, or automatic "Good" grades.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import baseline
import optimized
from app.config import PROJECT_ROOT, ConfigurationError, Settings, load_settings

DEFAULT_QUESTIONS_PATH = PROJECT_ROOT / "eval" / "questions.txt"
DEFAULT_EXPECTED_PATH = PROJECT_ROOT / "eval" / "expected.md"
DEFAULT_BASELINE_RESULTS = PROJECT_ROOT / "results_baseline.json"
DEFAULT_OPTIMIZED_RESULTS = PROJECT_ROOT / "results_optimized.json"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "evaluation_report.md"

DEFAULT_USD_TO_INR = 85.0

# Published standard pay-as-you-go pricing in USD per 1,000,000 tokens.
MODEL_PRICING_USD_PER_1M: dict[str, dict[str, float]] = {
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50},
    "gemini-2.5-flash": {"input": 0.30, "output": 2.50},
    "openai/gpt-oss-20b": {"input": 0.17, "output": 0.36},
    "llama-3.1-8b-instant": {"input": 0.05, "output": 0.08},
}


def load_questions(questions_path: Path | str = DEFAULT_QUESTIONS_PATH) -> list[str]:
    """Load the exact non-empty evaluation questions from eval/questions.txt."""
    path = Path(questions_path)
    if not path.exists():
        raise FileNotFoundError(f"Questions file not found: {path}")

    questions = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if len(questions) != 15:
        raise ValueError(
            f"Expected exactly 15 questions in {path}, found {len(questions)}."
        )
    return questions


def resolve_model_pricing(
    model: str,
    *,
    input_price_usd: float | None = None,
    output_price_usd: float | None = None,
) -> tuple[float, float]:
    """Resolve USD per 1M input/output token pricing for the configured model."""
    known = MODEL_PRICING_USD_PER_1M.get(model)
    resolved_in = (
        input_price_usd
        if input_price_usd is not None
        else (known["input"] if known else None)
    )
    resolved_out = (
        output_price_usd
        if output_price_usd is not None
        else (known["output"] if known else None)
    )

    if resolved_in is None or resolved_out is None:
        raise ConfigurationError(
            f"No built-in pricing table entry for model {model!r}. "
            "Pass --input-price-usd and --output-price-usd explicitly."
        )
    return float(resolved_in), float(resolved_out)


def compute_cost_usd(
    input_tokens: float,
    output_tokens: float,
    *,
    input_price_per_million_usd: float,
    output_price_per_million_usd: float,
) -> float:
    """Compute cost in USD using the assignment formula."""
    return (
        (input_tokens * input_price_per_million_usd)
        + (output_tokens * output_price_per_million_usd)
    ) / 1_000_000.0


def compute_cost_per_1000_inr(
    avg_input_tokens: float,
    avg_output_tokens: float,
    *,
    input_price_per_million_usd: float,
    output_price_per_million_usd: float,
    usd_to_inr: float = DEFAULT_USD_TO_INR,
) -> float:
    """Compute estimated cost per 1,000 questions in INR."""
    avg_cost_usd = compute_cost_usd(
        avg_input_tokens,
        avg_output_tokens,
        input_price_per_million_usd=input_price_per_million_usd,
        output_price_per_million_usd=output_price_per_million_usd,
    )
    return avg_cost_usd * 1000.0 * usd_to_inr


def summarize_results(
    records: list[dict[str, Any]],
    *,
    input_price_per_million_usd: float,
    output_price_per_million_usd: float,
    usd_to_inr: float = DEFAULT_USD_TO_INR,
) -> dict[str, Any]:
    """Compute aggregate token, cost, latency, and human-review quality metrics."""
    total = len(records)
    if total == 0:
        raise ValueError("Cannot summarize an empty result list.")

    input_counts = [r["input_tokens"] for r in records if r.get("input_tokens") is not None]
    output_counts = [r["output_tokens"] for r in records if r.get("output_tokens") is not None]
    latencies = [float(r["latency"]) for r in records if r.get("latency") is not None]

    avg_input = (sum(input_counts) / len(input_counts)) if input_counts else None
    avg_output = (sum(output_counts) / len(output_counts)) if output_counts else None
    avg_latency = (sum(latencies) / len(latencies)) if latencies else None

    if avg_input is not None and avg_output is not None:
        cost_per_1000_inr = round(
            compute_cost_per_1000_inr(
                avg_input,
                avg_output,
                input_price_per_million_usd=input_price_per_million_usd,
                output_price_per_million_usd=output_price_per_million_usd,
                usd_to_inr=usd_to_inr,
            ),
            4,
        )
    else:
        cost_per_1000_inr = None

    reviewed = [r for r in records if r.get("quality_rating") in {"Good", "Bad"}]
    good_count = sum(1 for r in reviewed if r.get("quality_rating") == "Good")
    bad_count = sum(1 for r in reviewed if r.get("quality_rating") == "Bad")

    return {
        "total_questions": total,
        "token_usage_samples": len(input_counts),
        "avg_input_tokens": round(avg_input, 2) if avg_input is not None else None,
        "avg_output_tokens": round(avg_output, 2) if avg_output is not None else None,
        "cost_per_1000_questions_inr": cost_per_1000_inr,
        "avg_latency_seconds": round(avg_latency, 4) if avg_latency is not None else None,
        "reviewed_count": len(reviewed),
        "good_answers": good_count if len(reviewed) == total else None,
        "bad_answers": bad_count if len(reviewed) == total else None,
    }


def _run_system(
    version_name: str,
    caller_fn: Any,
    questions: list[str],
    *,
    settings: Settings,
    input_price_usd: float,
    output_price_usd: float,
    usd_to_inr: float,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for idx, question in enumerate(questions, start=1):
        print(f"[{version_name}] ({idx}/{len(questions)}) {question}")
        response = caller_fn(question, settings=settings)

        in_tok = response.get("input_tokens")
        out_tok = response.get("output_tokens")
        item_cost_inr = (
            round(
                compute_cost_usd(
                    in_tok,
                    out_tok,
                    input_price_per_million_usd=input_price_usd,
                    output_price_per_million_usd=output_price_usd,
                )
                * usd_to_inr,
                6,
            )
            if in_tok is not None and out_tok is not None
            else None
        )

        record = {
            "question_id": idx,
            "question": response["question"],
            "answer": response["answer"],
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "latency": response["latency"],
            "kb_entries_sent": response.get("kb_entries_sent"),
            "retrieved_ids": response.get("retrieved_ids"),
            "safety_flags": response.get("safety_flags"),
            "cost_inr": item_cost_inr,
            # Task 5: Never mark answers Good automatically; requires review against eval/expected.md
            "quality_rating": None,
            "review_notes": "",
        }
        records.append(record)

    summary = summarize_results(
        records,
        input_price_per_million_usd=input_price_usd,
        output_price_per_million_usd=output_price_usd,
        usd_to_inr=usd_to_inr,
    )

    return {
        "version": version_name,
        "provider": settings.provider,
        "model": settings.model,
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "pricing_usd_per_1m": {
            "input": input_price_usd,
            "output": output_price_usd,
        },
        "usd_to_inr": usd_to_inr,
        "summary": summary,
        "results": records,
    }


def _pct_reduction(baseline_val: float | None, optimized_val: float | None) -> str:
    if baseline_val is None or optimized_val is None or baseline_val == 0:
        return "Pending"
    pct = ((baseline_val - optimized_val) / baseline_val) * 100.0
    return f"{pct:.2f}%"


def _fmt_metric(value: Any, suffix: str = "") -> str:
    if value is None:
        return "Pending review"
    return f"{value}{suffix}"


def render_evaluation_report(
    baseline_payload: dict[str, Any],
    optimized_payload: dict[str, Any],
) -> str:
    """Render evaluation_report.md from real saved baseline and optimized result payloads."""
    b_sum = baseline_payload["summary"]
    o_sum = optimized_payload["summary"]

    b_good = (
        f"{b_sum['good_answers']}/15"
        if b_sum["good_answers"] is not None
        else f"Pending manual review ({b_sum['reviewed_count']}/15 reviewed)"
    )
    o_good = (
        f"{o_sum['good_answers']}/15"
        if o_sum["good_answers"] is not None
        else f"Pending manual review ({o_sum['reviewed_count']}/15 reviewed)"
    )

    input_red = _pct_reduction(b_sum["avg_input_tokens"], o_sum["avg_input_tokens"])
    cost_red = _pct_reduction(
        b_sum["cost_per_1000_questions_inr"], o_sum["cost_per_1000_questions_inr"]
    )
    in_price = baseline_payload["pricing_usd_per_1m"]["input"]
    out_price = baseline_payload["pricing_usd_per_1m"]["output"]
    fx = baseline_payload["usd_to_inr"]

    lines = [
        "# Evaluation & Performance Report — Brew Buddy (Part 3)",
        "",
        f"- **Measurement Date (UTC)**: {optimized_payload['measured_at_utc']}",
        f"- **Provider / Model**: `{optimized_payload['provider']}` / `{optimized_payload['model']}`",
        f"- **Pricing Assumption**: Input `${in_price:.2f}` / 1M tokens, Output `${out_price:.2f}` / 1M tokens, Exchange Rate `1 USD = ₹{fx:.2f}`",
        f"- **Dataset**: 15 questions from [eval/questions.txt](file:///j:/Gutbasket/gutbasket-part-b/eval/questions.txt) evaluated against [eval/expected.md](file:///j:/Gutbasket/gutbasket-part-b/eval/expected.md)",
        "",
        "## Performance Comparison",
        "",
        "| Version | Avg input tokens | Avg output tokens | Cost/1000 questions | Avg latency | Good answers |",
        "| --- | --- | --- | --- | --- | --- |",
        (
            f"| Baseline | {_fmt_metric(b_sum['avg_input_tokens'])} | "
            f"{_fmt_metric(b_sum['avg_output_tokens'])} | "
            f"₹{_fmt_metric(b_sum['cost_per_1000_questions_inr'])} | "
            f"{_fmt_metric(b_sum['avg_latency_seconds'], 's')} | {b_good} |"
        ),
        (
            f"| Optimized | {_fmt_metric(o_sum['avg_input_tokens'])} | "
            f"{_fmt_metric(o_sum['avg_output_tokens'])} | "
            f"₹{_fmt_metric(o_sum['cost_per_1000_questions_inr'])} | "
            f"{_fmt_metric(o_sum['avg_latency_seconds'], 's')} | {o_good} |"
        ),
        "",
        "## Efficiency Gains",
        "",
        f"- **Input token reduction**: {input_red}",
        f"- **Cost reduction percentage**: {cost_red}",
        "",
        "## Answer Quality Evaluation (vs. `eval/expected.md`)",
        "",
        "| # | Question | Baseline Rating | Optimized Rating | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]

    for b_item, o_item in zip(baseline_payload["results"], optimized_payload["results"]):
        b_rate = b_item.get("quality_rating") or "Pending"
        o_rate = o_item.get("quality_rating") or "Pending"
        note_parts = []
        if b_item.get("review_notes"):
            note_parts.append(f"Baseline: {b_item['review_notes']}")
        if o_item.get("review_notes"):
            note_parts.append(f"Optimized: {o_item['review_notes']}")
        note_str = "; ".join(note_parts) if note_parts else "Awaiting review"
        q_clean = b_item["question"].replace("|", "\\|")
        lines.append(
            f"| {b_item['question_id']} | {q_clean} | {b_rate} | {o_rate} | {note_str} |"
        )

    lines.extend(
        [
            "",
            "## Limitations",
            "",
            "- Evaluation covers 15 representative queries (including Hinglish, safety, angry tone, off-topic, and unsupported cases); larger production traffic may introduce unseen Hinglish spellings.",
            "- BM25 lexical retrieval relies on normalized keywords and synonym expansion rather than semantic embeddings; multi-hop queries outside `top_k=3` could miss context if keywords do not overlap.",
            "- Cost estimates assume standard pay-as-you-go rates without context caching and use the documented USD-to-INR conversion rate.",
        ]
    )

    return "\n".join(lines) + "\n"


def _interactive_review(
    baseline_path: Path,
    optimized_path: Path,
    report_path: Path,
) -> int:
    if not baseline_path.exists() or not optimized_path.exists():
        print(
            "Both results_baseline.json and results_optimized.json must exist before reviewing. "
            "Run `python evaluate.py` with a configured API key first.",
            file=sys.stderr,
        )
        return 1

    b_data = json.loads(baseline_path.read_text(encoding="utf-8"))
    o_data = json.loads(optimized_path.read_text(encoding="utf-8"))

    print("Interactive Quality Review (compare each answer against eval/expected.md).")
    print("Enter 'g' for Good, 'b' for Bad, or press Enter to keep existing rating.")

    for b_item, o_item in zip(b_data["results"], o_data["results"]):
        print("\n" + "=" * 72)
        print(f"Q{b_item['question_id']}: {b_item['question']}")
        print(f"\n[Baseline]  {b_item['answer']}")
        print(f"[Optimized] {o_item['answer']}")

        for label, item in (("Baseline", b_item), ("Optimized", o_item)):
            choice = input(
                f"{label} rating [g=Good / b=Bad / Enter=skip ({item.get('quality_rating')})]: "
            ).strip().lower()
            if choice in {"g", "good"}:
                item["quality_rating"] = "Good"
            elif choice in {"b", "bad"}:
                item["quality_rating"] = "Bad"
            if item.get("quality_rating") == "Bad" or choice in {"g", "good", "b", "bad"}:
                note = input(f"{label} explanation/notes (Enter to keep): ").strip()
                if note:
                    item["review_notes"] = note

    for payload, target_path in ((b_data, baseline_path), (o_data, optimized_path)):
        payload["summary"] = summarize_results(
            payload["results"],
            input_price_per_million_usd=payload["pricing_usd_per_1m"]["input"],
            output_price_per_million_usd=payload["pricing_usd_per_1m"]["output"],
            usd_to_inr=payload["usd_to_inr"],
        )
        target_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    report_path.write_text(render_evaluation_report(b_data, o_data), encoding="utf-8")
    print(f"\nUpdated {baseline_path}, {optimized_path}, and {report_path}.")
    return 0


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run baseline vs. optimized Brew Buddy evaluation across 15 questions."
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_QUESTIONS_PATH,
        help="Path to evaluation questions file (default: eval/questions.txt).",
    )
    parser.add_argument(
        "--baseline-out",
        type=Path,
        default=DEFAULT_BASELINE_RESULTS,
        help="Output JSON path for baseline results.",
    )
    parser.add_argument(
        "--optimized-out",
        type=Path,
        default=DEFAULT_OPTIMIZED_RESULTS,
        help="Output JSON path for optimized results.",
    )
    parser.add_argument(
        "--report-out",
        type=Path,
        default=DEFAULT_REPORT_PATH,
        help="Output markdown path for evaluation_report.md.",
    )
    parser.add_argument(
        "--input-price-usd",
        type=float,
        default=None,
        help="Override model input price in USD per 1M tokens.",
    )
    parser.add_argument(
        "--output-price-usd",
        type=float,
        default=None,
        help="Override model output price in USD per 1M tokens.",
    )
    parser.add_argument(
        "--usd-to-inr",
        type=float,
        default=DEFAULT_USD_TO_INR,
        help=f"USD to INR conversion rate (default: {DEFAULT_USD_TO_INR}).",
    )
    parser.add_argument(
        "--review",
        action="store_true",
        help="Interactively grade saved answers as Good/Bad against eval/expected.md.",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Regenerate evaluation_report.md from existing results JSON files without calling the LLM.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for live evaluation, manual grading, and report generation."""
    args = _parse_args(argv)

    if args.review:
        return _interactive_review(args.baseline_out, args.optimized_out, args.report_out)

    if args.report:
        if not args.baseline_out.exists() or not args.optimized_out.exists():
            print(
                "Cannot generate report: results_baseline.json and results_optimized.json do not exist yet.",
                file=sys.stderr,
            )
            return 1
        b_data = json.loads(args.baseline_out.read_text(encoding="utf-8"))
        o_data = json.loads(args.optimized_out.read_text(encoding="utf-8"))
        args.report_out.write_text(
            render_evaluation_report(b_data, o_data), encoding="utf-8"
        )
        print(f"Generated {args.report_out}")
        return 0

    try:
        questions = load_questions(args.questions)
        settings = load_settings()
        in_price, out_price = resolve_model_pricing(
            settings.model,
            input_price_usd=args.input_price_usd,
            output_price_usd=args.output_price_usd,
        )
    except (ConfigurationError, FileNotFoundError, ValueError) as exc:
        print(f"Evaluation setup error: {exc}", file=sys.stderr)
        return 1

    try:
        baseline_payload = _run_system(
            "Baseline",
            baseline.call_llm,
            questions,
            settings=settings,
            input_price_usd=in_price,
            output_price_usd=out_price,
            usd_to_inr=args.usd_to_inr,
        )
        optimized_payload = _run_system(
            "Optimized",
            optimized.call_llm,
            questions,
            settings=settings,
            input_price_usd=in_price,
            output_price_usd=out_price,
            usd_to_inr=args.usd_to_inr,
        )
    except Exception as exc:
        print(f"Live evaluation failed: {exc}", file=sys.stderr)
        return 1

    args.baseline_out.write_text(
        json.dumps(baseline_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    args.optimized_out.write_text(
        json.dumps(optimized_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    args.report_out.write_text(
        render_evaluation_report(baseline_payload, optimized_payload), encoding="utf-8"
    )

    print(
        f"\nSaved {args.baseline_out}, {args.optimized_out}, and {args.report_out}.\n"
        "Next step: run `python evaluate.py --review` to grade each answer against eval/expected.md."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
