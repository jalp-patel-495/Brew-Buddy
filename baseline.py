"""Baseline Brew Buddy implementation for Daily Brew (Part 1).

Preserves the assignment baseline strategy: loads the complete JSON knowledge base
and sends every entry in every LLM request, recording actual provider token usage
and end-to-end request latency.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.config import ConfigurationError, Settings, load_settings
from app.kb_loader import format_full_kb_for_prompt, get_kb_entries
from app.llm import generate_response
from app.prompts import build_baseline_prompts


def call_llm(
    question: str,
    *,
    settings: Settings | None = None,
    kb_path: Path | str | None = None,
) -> dict[str, Any]:
    """Answer a customer question by sending the complete knowledge base to the LLM.

    Args:
        question: Customer question string.
        settings: Optional pre-loaded Settings instance. Loaded from environment if omitted.
        kb_path: Optional override path to the knowledge base JSON file.

    Returns:
        Dictionary containing question, answer, input_tokens, output_tokens,
        latency (seconds), provider, and model.
    """
    clean_question = question.strip()
    if not clean_question:
        raise ValueError("Question must be a non-empty string.")

    active_settings = settings if settings is not None else load_settings()
    resolved_kb_path = Path(kb_path) if kb_path is not None else active_settings.kb_path

    entries = get_kb_entries(resolved_kb_path)
    full_kb_text = format_full_kb_for_prompt(entries)
    system_prompt, user_prompt = build_baseline_prompts(clean_question, full_kb_text)

    llm_result = generate_response(
        system_prompt,
        user_prompt,
        settings=active_settings,
    )

    return {
        "question": clean_question,
        "answer": llm_result["answer"],
        "input_tokens": llm_result["input_tokens"],
        "output_tokens": llm_result["output_tokens"],
        "latency": round(float(llm_result["latency"]), 4),
        "provider": llm_result["provider"],
        "model": llm_result["model"],
        "kb_entries_sent": len(entries),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the Brew Buddy baseline assistant (full-KB prompt per request)."
    )
    parser.add_argument(
        "question",
        nargs="?",
        help="Optional single question to ask. Omit to start interactive mode.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the response payload as formatted JSON.",
    )
    return parser.parse_args(argv)


def _print_result(result: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    print(f"\nAnswer:\n{result['answer']}\n")
    print(
        f"[provider={result['provider']} | model={result['model']} | "
        f"kb_entries={result['kb_entries_sent']} | "
        f"input_tokens={result['input_tokens']} | output_tokens={result['output_tokens']} | "
        f"latency={result['latency']:.4f}s]"
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for single-question or interactive baseline queries."""
    args = _parse_args(argv)

    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    if args.question:
        result = call_llm(args.question, settings=settings)
        _print_result(result, as_json=args.json)
        return 0

    print("Brew Buddy (Daily Brew) - Baseline Mode")
    print("Type a question and press Enter, or type 'exit' to quit.")
    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return 0

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "q"}:
            print("Goodbye!")
            return 0

        try:
            result = call_llm(user_input, settings=settings)
            _print_result(result, as_json=args.json)
        except Exception as exc:
            print(f"Error calling LLM: {exc}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
