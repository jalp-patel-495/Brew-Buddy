"""Knowledge base loader, validator, and formatter for Daily Brew."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import DEFAULT_KB_PATH

REQUIRED_ENTRY_FIELDS = ("id", "topic", "text", "keywords")


class KnowledgeBaseError(ValueError):
    """Raised when the knowledge base JSON file is missing, invalid, or malformed."""


def _validate_entry(entry: Any, index: int, seen_ids: set[str]) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise KnowledgeBaseError(f"KB entry at index {index} must be a JSON object.")

    for field in REQUIRED_ENTRY_FIELDS:
        if field not in entry:
            raise KnowledgeBaseError(
                f"KB entry at index {index} is missing required field {field!r}."
            )

    entry_id = entry["id"]
    topic = entry["topic"]
    text = entry["text"]
    keywords = entry["keywords"]

    for field_name, val in (("id", entry_id), ("topic", topic), ("text", text)):
        if not isinstance(val, str) or not val.strip():
            raise KnowledgeBaseError(
                f"KB entry at index {index} field {field_name!r} must be a non-empty string."
            )

    if entry_id in seen_ids:
        raise KnowledgeBaseError(f"Duplicate KB entry ID detected: {entry_id!r}.")
    seen_ids.add(entry_id)

    if (
        not isinstance(keywords, list)
        or not keywords
        or not all(isinstance(kw, str) and kw.strip() for kw in keywords)
    ):
        raise KnowledgeBaseError(
            f"KB entry {entry_id!r} field 'keywords' must be a non-empty list of non-empty strings."
        )

    return entry


def load_knowledge_base(kb_path: Path | str | None = None) -> dict[str, Any]:
    """Load and validate the Daily Brew JSON knowledge base."""
    target = Path(kb_path) if kb_path is not None else DEFAULT_KB_PATH
    if not target.exists():
        raise KnowledgeBaseError(f"Knowledge base file not found: {target}")

    try:
        raw_text = target.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise KnowledgeBaseError(f"Invalid JSON in knowledge base {target}: {exc}") from exc
    except OSError as exc:
        raise KnowledgeBaseError(f"Failed to read knowledge base {target}: {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise KnowledgeBaseError(
            f"Knowledge base {target} must be a JSON object containing an 'entries' list."
        )

    entries = data["entries"]
    if not entries:
        raise KnowledgeBaseError(f"Knowledge base {target} contains zero entries.")

    seen_ids: set[str] = set()
    validated_entries = [
        _validate_entry(entry, idx, seen_ids) for idx, entry in enumerate(entries)
    ]

    return {
        **data,
        "entries": validated_entries,
    }


def get_kb_entries(kb_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Return the validated list of knowledge base entries."""
    return load_knowledge_base(kb_path)["entries"]


def format_full_kb_for_prompt(entries: list[dict[str, Any]]) -> str:
    """Serialize all knowledge base entries into a structured text block for LLM prompts."""
    sections: list[str] = []
    for entry in entries:
        keywords_str = ", ".join(entry["keywords"])
        policy_type = entry.get("policy_type", "unspecified")
        sections.append(
            f"[{entry['id']}] Topic: {entry['topic']} (Policy: {policy_type})\n"
            f"Keywords: {keywords_str}\n"
            f"Details: {entry['text']}"
        )
    return "\n\n".join(sections)


def format_retrieved_kb_for_prompt(entries: list[dict[str, Any]]) -> str:
    """Serialize selected KB entries concisely for token-efficient optimized prompts."""
    if not entries:
        return "(No relevant knowledge base entries found.)"
    return "\n\n".join(
        f"[{entry['id']}] {entry['topic']}: {entry['text']}" for entry in entries
    )
