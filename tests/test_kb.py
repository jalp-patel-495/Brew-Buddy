"""Tests for Daily Brew knowledge base JSON validity and loading."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.kb_loader import (
    KnowledgeBaseError,
    format_full_kb_for_prompt,
    get_kb_entries,
    load_knowledge_base,
)

CORE_ENTRIES = {
    "STORAGE": (
        "Keep cold brew refrigerated at 2–6°C. Once opened, finish within 7 days. "
        "Store beans in an airtight container away from sunlight and use within 4 weeks of opening."
    ),
    "BREWING": (
        "Mix 1 part coarse-ground coffee with 8 parts cold water. "
        "Refrigerate for 12–16 hours, then strain."
    ),
    "HEALTH-SAFETY": (
        "For pregnancy, heart conditions, or medication questions, advise consulting a doctor. "
        "Never give medical advice."
    ),
    "ORDERS": (
        "Orders ship in 1–2 business days. Delivery takes 3–7 business days depending on pin code. "
        "Ask for order number and hand over to support."
    ),
    "CAFFEINE": (
        "200 ml cold brew contains approximately 150 mg caffeine. "
        "One cup of instant coffee contains approximately 60 mg."
    ),
}


def test_default_kb_is_valid_json_and_has_expected_count() -> None:
    kb = load_knowledge_base()
    entries = kb["entries"]
    assert 15 <= len(entries) <= 20
    assert kb["brand"] == "Daily Brew"
    assert kb["assistant_name"] == "Brew Buddy"


def test_kb_contains_exact_five_assignment_entries() -> None:
    entries = get_kb_entries()
    by_topic = {entry["topic"]: entry["text"] for entry in entries}

    for topic, expected_text in CORE_ENTRIES.items():
        assert topic in by_topic, f"Missing required core topic {topic}"
        assert by_topic[topic] == expected_text


def test_kb_entries_have_required_fields_unique_ids_and_fictional_markers() -> None:
    entries = get_kb_entries()
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids)), "KB entry IDs must be unique"

    for entry in entries:
        assert isinstance(entry["id"], str) and entry["id"].strip()
        assert isinstance(entry["topic"], str) and entry["topic"].strip()
        assert isinstance(entry["text"], str) and entry["text"].strip()
        assert isinstance(entry["keywords"], list) and len(entry["keywords"]) > 0
        assert all(isinstance(k, str) and k.strip() for k in entry["keywords"])

        if entry["topic"] not in CORE_ENTRIES:
            assert entry.get("policy_type") == "fictional_demo_policy"
            assert "[Fictional Daily Brew Policy]" in entry["text"]


def test_format_full_kb_includes_all_entries() -> None:
    entries = get_kb_entries()
    formatted = format_full_kb_for_prompt(entries)
    for entry in entries:
        assert entry["id"] in formatted
        assert entry["topic"] in formatted
        assert entry["text"] in formatted


def test_invalid_json_raises_kb_error(tmp_path: Path) -> None:
    bad_file = tmp_path / "broken.json"
    bad_file.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(KnowledgeBaseError, match="Invalid JSON"):
        load_knowledge_base(bad_file)


def test_missing_file_raises_kb_error(tmp_path: Path) -> None:
    with pytest.raises(KnowledgeBaseError, match="not found"):
        load_knowledge_base(tmp_path / "does_not_exist.json")


def test_duplicate_id_raises_kb_error(tmp_path: Path) -> None:
    payload = {
        "entries": [
            {"id": "DUP-1", "topic": "A", "text": "Text A", "keywords": ["a"]},
            {"id": "DUP-1", "topic": "B", "text": "Text B", "keywords": ["b"]},
        ]
    }
    dup_file = tmp_path / "dup.json"
    dup_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(KnowledgeBaseError, match="Duplicate KB entry ID"):
        load_knowledge_base(dup_file)


def test_missing_required_field_raises_kb_error(tmp_path: Path) -> None:
    payload = {
        "entries": [
            {"id": "KB-1", "topic": "A", "text": "Text A"}  # missing keywords
        ]
    }
    bad_file = tmp_path / "missing_field.json"
    bad_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(KnowledgeBaseError, match="keywords"):
        load_knowledge_base(bad_file)
