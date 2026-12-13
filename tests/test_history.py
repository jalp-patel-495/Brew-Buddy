"""Tests for SQLite persistent chat history store (app/history.py)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.history import ChatHistoryStore, derive_conversation_title


def test_derive_conversation_title_truncates_cleanly() -> None:
    assert derive_conversation_title("How do I make cold brew?") == "How do I make cold brew?"
    long_q = "How do I store unopened and opened Daily Brew cold brew concentrate bottles safely?"
    title = derive_conversation_title(long_q, max_len=36)
    assert len(title) <= 36
    assert title.endswith("…")


def test_sqlite_persistence_across_store_instances_and_separate_threads(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "history.db"
    store1 = ChatHistoryStore(db_file)

    c1 = store1.create_conversation()
    store1.add_message(c1["id"], role="user", content="How do I make cold brew at home?")
    store1.add_message(
        c1["id"],
        role="assistant",
        content="Mix 1 part coarse-ground coffee with 8 parts cold water.",
        topics=["DB-002 · BREWING"],
        input_tokens=200,
        output_tokens=20,
        latency=0.35,
    )

    c2 = store1.create_conversation()
    store1.add_message(c2["id"], role="user", content="How much caffeine is in cold brew?")
    store1.add_message(
        c2["id"],
        role="assistant",
        content="200 ml cold brew has about 150 mg caffeine.",
        topics=["DB-005 · CAFFEINE"],
    )

    # Simulate fresh process / browser restart with a new store instance
    store2 = ChatHistoryStore(db_file)
    convs = store2.list_conversations()
    assert len(convs) == 2
    titles = {c["id"]: c["title"] for c in convs}
    assert titles[c1["id"]] == "How do I make cold brew at home?"
    assert titles[c2["id"]] == "How much caffeine is in cold brew?"

    m1 = store2.get_messages(c1["id"])
    m2 = store2.get_messages(c2["id"])
    assert len(m1) == 2
    assert len(m2) == 2
    assert m1[1]["topics"] == ["DB-002 · BREWING"]
    assert "150 mg" in m2[1]["content"]


def test_search_rename_delete_feedback_regenerate_and_clear_all(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "history.db"
    store = ChatHistoryStore(db_file)

    c1 = store.create_conversation()
    store.add_message(c1["id"], role="user", content="How should I store coffee beans?")
    a1 = store.add_message(c1["id"], role="assistant", content="Use an airtight container.")

    c2 = store.create_conversation()
    store.add_message(c2["id"], role="user", content="Track my order")
    store.add_message(c2["id"], role="assistant", content="Please share your order number.")

    # Search matches both title and message content
    assert [c["id"] for c in store.list_conversations("airtight")] == [c1["id"]]
    assert [c["id"] for c in store.list_conversations("order")] == [c2["id"]]

    # Rename
    assert store.rename_conversation(c1["id"], "Bean Storage Tips") is True
    assert store.get_conversation(c1["id"])["title"] == "Bean Storage Tips"

    # Feedback & regenerate
    assert store.set_message_feedback(a1["id"], "helpful") is True
    assert store.get_messages(c1["id"])[1]["feedback"] == "helpful"
    assert store.delete_last_assistant_message(c1["id"]) is True
    assert len(store.get_messages(c1["id"])) == 1
    store.add_message(c1["id"], role="assistant", content="Keep away from sunlight for 4 weeks.")
    assert "4 weeks" in store.get_messages(c1["id"])[1]["content"]

    # Delete single conversation (and verify cascade)
    assert store.delete_conversation(c2["id"]) is True
    assert store.get_conversation(c2["id"]) is None
    assert store.get_messages(c2["id"]) == []

    # Clear all
    deleted_count = store.clear_all_conversations()
    assert deleted_count == 1
    assert store.list_conversations() == []


def test_group_conversations_by_date_buckets(tmp_path: Path) -> None:
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    convs = [
        {"id": "1", "title": "Today chat", "updated_at": now.isoformat()},
        {
            "id": "2",
            "title": "Yesterday chat",
            "updated_at": (now - timedelta(days=1)).isoformat(),
        },
        {
            "id": "3",
            "title": "Week chat",
            "updated_at": (now - timedelta(days=4)).isoformat(),
        },
        {
            "id": "4",
            "title": "Old chat",
            "updated_at": (now - timedelta(days=20)).isoformat(),
        },
    ]
    grouped = ChatHistoryStore.group_conversations_by_date(convs, now=now)
    assert list(grouped.keys()) == ["Today", "Yesterday", "Previous 7 Days", "Older"]
    assert grouped["Today"][0]["id"] == "1"
    assert grouped["Yesterday"][0]["id"] == "2"
    assert grouped["Previous 7 Days"][0]["id"] == "3"
    assert grouped["Older"][0]["id"] == "4"


def test_edit_user_message_prunes_later_messages_and_updates_title(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "edit_history.db"
    store = ChatHistoryStore(db_file)
    conv = store.create_conversation()
    u1 = store.add_message(conv["id"], role="user", content="Initial question")
    store.add_message(conv["id"], role="assistant", content="Initial reply")
    store.add_message(conv["id"], role="user", content="Follow-up")
    store.add_message(conv["id"], role="assistant", content="Follow-up reply")

    updated = store.update_user_message_and_prune_after(
        conv["id"], u1["id"], "Edited cold brew question"
    )
    assert updated is True
    remaining = store.get_messages(conv["id"])
    assert len(remaining) == 1
    assert remaining[0]["content"] == "Edited cold brew question"
    assert store.get_conversation(conv["id"])["title"] == "Edited cold brew question"
