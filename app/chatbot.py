"""Optimized Brew Buddy chatbot workflow using targeted retrieval and safety guardrails."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import Settings, load_settings
from app.kb_loader import format_retrieved_kb_for_prompt, get_kb_entries
from app.llm import generate_response
from app.prompts import build_optimized_prompts
from app.retrieval import DEFAULT_TOP_K, KBRetriever
from app.safety import (
    apply_safety_guardrails,
    assess_query_safety,
    build_safety_guidance,
    select_safety_kb_entries,
)


def answer_question(
    question: str,
    *,
    settings: Settings | None = None,
    kb_path: Path | str | None = None,
    top_k: int = DEFAULT_TOP_K,
) -> dict[str, Any]:
    """Run the optimized Brew Buddy pipeline for a customer question.

    Workflow:
        1. Receive and validate customer question.
        2. Retrieve only the top 2-3 relevant KB entries (English & Hinglish).
        3. Assess safety/intent and prepare a concise grounded prompt.
        4. Send only the selected KB entries to the LLM.
        5. Apply post-generation safety guardrails.
        6. Return answer, actual token usage, latency, and retrieval/safety metadata.
    """
    clean_question = question.strip()
    if not clean_question:
        raise ValueError("Question must be a non-empty string.")

    active_settings = settings if settings is not None else load_settings()
    resolved_kb_path = Path(kb_path) if kb_path is not None else active_settings.kb_path

    all_entries = get_kb_entries(resolved_kb_path)
    retriever = KBRetriever(entries=all_entries)
    retrieval = retriever.search(clean_question, top_k=top_k)

    assessment = assess_query_safety(
        clean_question,
        has_relevant_kb=not retrieval.is_low_relevance,
    )
    retrieved_entries = [item.entry for item in retrieval.results]
    selected_entries = select_safety_kb_entries(
        retrieved_entries,
        all_entries,
        assessment,
        max_entries=top_k,
    )

    kb_context = format_retrieved_kb_for_prompt(selected_entries)
    safety_guidance = build_safety_guidance(assessment)
    system_prompt, user_prompt = build_optimized_prompts(
        clean_question,
        kb_context,
        safety_guidance=safety_guidance,
    )

    llm_result = generate_response(
        system_prompt,
        user_prompt,
        settings=active_settings,
    )
    safe_answer = apply_safety_guardrails(llm_result["answer"], assessment)

    return {
        "question": clean_question,
        "answer": safe_answer,
        "input_tokens": llm_result["input_tokens"],
        "output_tokens": llm_result["output_tokens"],
        "latency": round(float(llm_result["latency"]), 4),
        "provider": llm_result["provider"],
        "model": llm_result["model"],
        "kb_entries_sent": len(selected_entries),
        "retrieved_ids": [entry["id"] for entry in selected_entries],
        "safety_flags": assessment.active_flags(),
    }
