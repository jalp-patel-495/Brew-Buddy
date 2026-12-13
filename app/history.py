"""SQLite persistent conversation and message history store for Brew Buddy."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import PROJECT_ROOT

DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "brew_buddy_history.db"

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    display_time TEXT NOT NULL,
    topics_json TEXT NOT NULL DEFAULT '[]',
    safety_flags_json TEXT NOT NULL DEFAULT '[]',
    input_tokens INTEGER,
    output_tokens INTEGER,
    latency REAL,
    feedback TEXT CHECK(feedback IN ('helpful', 'not_helpful') OR feedback IS NULL),
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conversations_updated
    ON conversations(updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages(conversation_id, id ASC);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def derive_conversation_title(first_message: str, max_len: int = 44) -> str:
    """Create a concise readable title from the first customer question."""
    clean = " ".join(first_message.strip().split())
    if not clean:
        return "New Chat"
    if len(clean) <= max_len:
        return clean
    truncated = clean[: max_len - 1].rstrip()
    if " " in truncated:
        truncated = truncated.rsplit(" ", 1)[0]
    return f"{truncated}…"


class ChatHistoryStore:
    """Thread-safe SQLite repository for Brew Buddy chat conversations and messages."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA_SQL)

    def create_conversation(self, title: str = "New Chat") -> dict[str, Any]:
        """Insert a new empty conversation and return its metadata."""
        conv_id = uuid.uuid4().hex
        now = _utc_now_iso()
        clean_title = title.strip() or "New Chat"
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, clean_title, now, now),
            )
        return {
            "id": conv_id,
            "title": clean_title,
            "created_at": now,
            "updated_at": now,
        }

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        """Fetch a single conversation record by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def list_conversations(self, search: str = "") -> list[dict[str, Any]]:
        """List conversations ordered newest-first, optionally filtered by title or message content."""
        query = search.strip().lower()
        with self._connect() as conn:
            if not query:
                rows = conn.execute(
                    """
                    SELECT id, title, created_at, updated_at
                    FROM conversations
                    ORDER BY updated_at DESC, rowid DESC
                    """
                ).fetchall()
            else:
                pattern = f"%{query}%"
                rows = conn.execute(
                    """
                    SELECT DISTINCT c.id, c.title, c.created_at, c.updated_at, c.rowid
                    FROM conversations c
                    LEFT JOIN messages m ON m.conversation_id = c.id
                    WHERE LOWER(c.title) LIKE ? OR LOWER(COALESCE(m.content, '')) LIKE ?
                    ORDER BY c.updated_at DESC, c.rowid DESC
                    """,
                    (pattern, pattern),
                ).fetchall()
        return [
            {
                "id": row["id"],
                "title": row["title"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    @staticmethod
    def group_conversations_by_date(
        conversations: list[dict[str, Any]],
        *,
        now: datetime | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Group conversations into Today, Yesterday, Previous 7 Days, and Older."""
        ref = now if now is not None else datetime.now(timezone.utc)
        ref_date = ref.astimezone(timezone.utc).date()
        yesterday_date = ref_date - timedelta(days=1)
        week_cutoff = ref_date - timedelta(days=7)

        groups: dict[str, list[dict[str, Any]]] = {
            "Today": [],
            "Yesterday": [],
            "Previous 7 Days": [],
            "Older": [],
        }

        for conv in conversations:
            raw_ts = conv["updated_at"]
            try:
                parsed = datetime.fromisoformat(raw_ts)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                conv_date = parsed.astimezone(timezone.utc).date()
            except ValueError:
                conv_date = ref_date

            if conv_date >= ref_date:
                groups["Today"].append(conv)
            elif conv_date == yesterday_date:
                groups["Yesterday"].append(conv)
            elif conv_date >= week_cutoff:
                groups["Previous 7 Days"].append(conv)
            else:
                groups["Older"].append(conv)

        return {label: items for label, items in groups.items() if items}

    def rename_conversation(self, conversation_id: str, new_title: str) -> bool:
        """Update a conversation's title."""
        clean_title = " ".join(new_title.strip().split())
        if not clean_title:
            raise ValueError("Conversation title cannot be empty.")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE conversations SET title = ? WHERE id = ?",
                (clean_title, conversation_id),
            )
        return cur.rowcount > 0

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a single conversation and all its messages."""
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM conversations WHERE id = ?",
                (conversation_id,),
            )
        return cur.rowcount > 0

    def clear_all_conversations(self) -> int:
        """Delete every saved conversation and message from SQLite."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM conversations")
        return cur.rowcount

    def clear_conversation_messages(self, conversation_id: str) -> bool:
        """Remove all messages inside one conversation while keeping the conversation record."""
        now = _utc_now_iso()
        with self._connect() as conn:
            conv = conn.execute(
                "SELECT id FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if conv is None:
                return False
            conn.execute(
                "DELETE FROM messages WHERE conversation_id = ?",
                (conversation_id,),
            )
            conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                ("New Chat", now, conversation_id),
            )
        return True

    def add_message(
        self,
        conversation_id: str,
        *,
        role: str,
        content: str,
        display_time: str | None = None,
        topics: list[str] | None = None,
        safety_flags: list[str] | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        latency: float | None = None,
    ) -> dict[str, Any]:
        """Persist a chat message and update its parent conversation's timestamp/title."""
        if role not in {"user", "assistant"}:
            raise ValueError(f"Invalid role {role!r}; expected 'user' or 'assistant'.")
        if not content.strip():
            raise ValueError("Message content cannot be empty.")

        now = _utc_now_iso()
        shown_time = display_time or datetime.now().strftime("%I:%M %p")
        topics_list = list(topics or [])
        flags_list = list(safety_flags or [])

        with self._connect() as conn:
            conv_row = conn.execute(
                "SELECT id, title FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if conv_row is None:
                raise KeyError(f"Conversation {conversation_id!r} does not exist.")

            cur = conn.execute(
                """
                INSERT INTO messages (
                    conversation_id, role, content, created_at, display_time,
                    topics_json, safety_flags_json, input_tokens, output_tokens, latency
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    content,
                    now,
                    shown_time,
                    json.dumps(topics_list),
                    json.dumps(flags_list),
                    input_tokens,
                    output_tokens,
                    latency,
                ),
            )
            msg_id = int(cur.lastrowid)

            new_title = conv_row["title"]
            if role == "user" and conv_row["title"] == "New Chat":
                new_title = derive_conversation_title(content)

            conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (new_title, now, conversation_id),
            )

        return {
            "id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "created_at": now,
            "timestamp": shown_time,
            "topics": topics_list,
            "safety_flags": flags_list,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "latency": latency,
            "feedback": None,
        }

    def get_messages(self, conversation_id: str) -> list[dict[str, Any]]:
        """Load all persisted messages for a conversation in chronological order."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, conversation_id, role, content, created_at, display_time,
                       topics_json, safety_flags_json, input_tokens, output_tokens,
                       latency, feedback
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id ASC
                """,
                (conversation_id,),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "conversation_id": row["conversation_id"],
                "role": row["role"],
                "content": row["content"],
                "created_at": row["created_at"],
                "timestamp": row["display_time"],
                "topics": json.loads(row["topics_json"] or "[]"),
                "safety_flags": json.loads(row["safety_flags_json"] or "[]"),
                "input_tokens": row["input_tokens"],
                "output_tokens": row["output_tokens"],
                "latency": row["latency"],
                "feedback": row["feedback"],
            }
            for row in rows
        ]

    def delete_last_assistant_message(self, conversation_id: str) -> bool:
        """Delete the most recent assistant message in a conversation (for Regenerate)."""
        with self._connect() as conn:
            last_row = conn.execute(
                """
                SELECT id, role FROM messages
                WHERE conversation_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (conversation_id,),
            ).fetchone()
            if last_row is None or last_row["role"] != "assistant":
                return False
            conn.execute("DELETE FROM messages WHERE id = ?", (last_row["id"],))
        return True

    def set_message_feedback(self, message_id: int, feedback: str | None) -> bool:
        """Persist helpful / not_helpful feedback for an assistant message."""
        if feedback not in {None, "helpful", "not_helpful"}:
            raise ValueError(f"Unsupported feedback value: {feedback!r}")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE messages SET feedback = ? WHERE id = ? AND role = 'assistant'",
                (feedback, message_id),
            )
        return cur.rowcount > 0

    def update_user_message_and_prune_after(
        self,
        conversation_id: str,
        message_id: int,
        new_content: str,
        display_time: str | None = None,
    ) -> bool:
        """Edit an existing user message and prune subsequent messages to re-branch cleanly."""
        clean = new_content.strip()
        if not clean:
            raise ValueError("Message content cannot be empty.")

        now = _utc_now_iso()
        shown_time = display_time or datetime.now().strftime("%I:%M %p")

        with self._connect() as conn:
            target = conn.execute(
                "SELECT id, role FROM messages WHERE id = ? AND conversation_id = ?",
                (message_id, conversation_id),
            ).fetchone()
            if target is None or target["role"] != "user":
                return False

            first_user = conn.execute(
                "SELECT id FROM messages WHERE conversation_id = ? AND role = 'user' ORDER BY id ASC LIMIT 1",
                (conversation_id,),
            ).fetchone()

            conn.execute(
                "UPDATE messages SET content = ?, display_time = ? WHERE id = ?",
                (clean, shown_time, message_id),
            )
            conn.execute(
                "DELETE FROM messages WHERE conversation_id = ? AND id > ?",
                (conversation_id, message_id),
            )

            if first_user is not None and int(first_user["id"]) == int(message_id):
                conn.execute(
                    "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                    (derive_conversation_title(clean), now, conversation_id),
                )
            else:
                conn.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (now, conversation_id),
                )
        return True
