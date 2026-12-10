"""Optimized Brew Buddy implementation for Daily Brew (Part 2).

Uses BM25 + Hinglish-aware retrieval and safety guardrails (app/chatbot.py)
to send only the top 2-3 relevant knowledge base entries per LLM request,
reducing input tokens and cost compared to baseline.py.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.chatbot import answer_question
from app.config import ConfigurationError, Settings, load_settings
from app.retrieval import DEFAULT_TOP_K


def call_llm(
    question: str,
    *,
    settings: Settings | None = None,
    kb_path: Path | str | None = None,
    top_k: int = DEFAULT_TOP_K,
) -> dict[str, Any]:
    """Answer a customer question using retrieved KB context and safety guardrails."""
    return answer_question(
        question,
        settings=settings,
        kb_path=kb_path,
        top_k=top_k,
    )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the Brew Buddy optimized assistant (top-k KB retrieval per request)."
    )
    parser.add_argument(
        "question",
        nargs="?",
        help="Optional single question to ask. Omit to start interactive mode.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=DEFAULT_TOP_K,
        choices=(2, 3, 4, 5),
        help="Maximum number of KB entries to send per request (2-5).",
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
    flags = ",".join(result["safety_flags"]) if result["safety_flags"] else "none"
    retrieved = ",".join(result["retrieved_ids"]) if result["retrieved_ids"] else "none"
    print(
        f"[provider={result['provider']} | model={result['model']} | "
        f"kb_entries={result['kb_entries_sent']} ({retrieved}) | safety={flags} | "
        f"input_tokens={result['input_tokens']} | output_tokens={result['output_tokens']} | "
        f"latency={result['latency']:.4f}s]"
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for single-question or interactive optimized queries."""
    args = _parse_args(argv)

    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    if args.question:
        result = call_llm(args.question, settings=settings, top_k=args.top_k)
        _print_result(result, as_json=args.json)
        return 0

    print("Brew Buddy (Daily Brew) - Optimized Mode")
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
            result = call_llm(user_input, settings=settings, top_k=args.top_k)
            _print_result(result, as_json=args.json)
        except Exception as exc:
            print(f"Error calling LLM: {exc}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
