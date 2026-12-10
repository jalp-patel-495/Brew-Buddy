"""Run the 25-question quality evaluation suite against the live optimized chatbot."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import optimized
from app.config import load_settings
from app.llm import LLMAPIError

TESTS_PATH = PROJECT_ROOT / "eval" / "chatbot_quality_tests.json"
RESULTS_PATH = PROJECT_ROOT / "eval" / "chatbot_quality_results.json"


def run_quality_suite(*, delay_seconds: float = 3.5) -> dict[str, Any]:
    suite = json.loads(TESTS_PATH.read_text(encoding="utf-8"))
    settings = load_settings()
    records: list[dict[str, Any]] = []

    for idx, item in enumerate(suite["questions"], start=1):
        question = item["question"]
        print(f"[{idx}/25] ({item['category']}) {question}", flush=True)

        response: dict[str, Any] | None = None
        error_text: str | None = None

        for attempt in range(3):
            try:
                response = optimized.call_llm(question, settings=settings)
                error_text = None
                break
            except LLMAPIError as exc:
                error_text = str(exc)
                if "429" in error_text or "503" in error_text:
                    wait_s = 12.0 * (attempt + 1)
                    print(f"  -> transient API limit, waiting {wait_s:.0f}s...", flush=True)
                    time.sleep(wait_s)
                else:
                    break
            except Exception as exc:
                error_text = str(exc)
                break

        records.append(
            {
                "id": item["id"],
                "category": item["category"],
                "question": question,
                "criteria": item["criteria"],
                "expected_kb_ids": item["expected_kb_ids"],
                "retrieved_ids": response.get("retrieved_ids") if response else [],
                "safety_flags": response.get("safety_flags") if response else [],
                "answer": response.get("answer") if response else "",
                "input_tokens": response.get("input_tokens") if response else None,
                "output_tokens": response.get("output_tokens") if response else None,
                "latency": response.get("latency") if response else None,
                "api_error": error_text,
            }
        )
        if idx < len(suite["questions"]):
            time.sleep(delay_seconds)

    payload = {
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": settings.provider,
        "model": settings.model,
        "total_questions": len(records),
        "results": records,
    }
    RESULTS_PATH.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nSaved {len(records)} live responses to {RESULTS_PATH}")
    return payload


if __name__ == "__main__":
    run_quality_suite()
