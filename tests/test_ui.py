"""UI integration and API error handling tests for ChatGPT-style ui/streamlit_app.py."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

import optimized
from app.config import MissingAPIKeyError, Settings
from app.history import ChatHistoryStore
from app.llm import LLMAPIError, generate_response

UI_APP_PATH = str(Path(__file__).resolve().parent.parent / "ui" / "streamlit_app.py")


def _isolate_env_and_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, with_key: bool = True
) -> Path:
    import app.config

    monkeypatch.setattr(app.config, "PROJECT_ROOT", tmp_path)
    db_path = tmp_path / "test_brew_buddy.db"
    monkeypatch.setenv("BREW_BUDDY_DB_PATH", str(db_path))

    for var in ("LLM_PROVIDER", "GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    if with_key:
        monkeypatch.setenv("LLM_PROVIDER", "gemini")
        monkeypatch.setenv("GEMINI_API_KEY", "test-ui-key-1234")
    return db_path


def test_ui_welcome_screen_and_sidebar_without_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _isolate_env_and_db(tmp_path, monkeypatch, with_key=False)

    at = AppTest.from_file(UI_APP_PATH, default_timeout=10)
    at.run()

    assert not at.exception
    assert len(at.warning) >= 1
    assert "API key not configured" in at.warning[0].value
    assert at.session_state["active_conversation_id"] is None

    all_markdown = "\n".join(m.value for m in at.markdown)
    assert "Brew Buddy ☕" in all_markdown
    assert "Your Daily Brew Assistant" in all_markdown
    assert "Hello! How can I help you today?" in all_markdown
    assert at.chat_input(key="chat_question_input").placeholder == "Message Brew Buddy..."

    sidebar_labels = [btn.label for btn in at.sidebar.button]
    assert sidebar_labels == ["+ New Chat"]

    main_labels = [btn.label for btn in at.button]
    assert "⚙ Settings" not in main_labels
    assert "☕  How do I make cold brew at home?" in main_labels
    assert "🫘  How should I store coffee beans?" in main_labels
    assert "⚡  How much caffeine is in cold brew?" in main_labels
    assert "📦  Help me with my coffee order." in main_labels


def test_ui_new_chat_multiple_conversations_persistence_and_search(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = _isolate_env_and_db(tmp_path, monkeypatch, with_key=True)

    def fake_call_llm(question: str, **kwargs):
        return {
            "question": question,
            "answer": f"Answer for: {question}",
            "input_tokens": 200,
            "output_tokens": 20,
            "latency": 0.25,
            "provider": "gemini",
            "model": "gemini-3.5-flash-lite",
            "kb_entries_sent": 2,
            "retrieved_ids": ["DB-001", "DB-002"],
            "safety_flags": [],
        }

    monkeypatch.setattr(optimized, "call_llm", fake_call_llm)

    # 1. Start Conversation 1
    at = AppTest.from_file(UI_APP_PATH, default_timeout=10)
    at.run()
    at.chat_input(key="chat_question_input").set_value("How do I make cold brew at home?").run()
    assert not at.exception
    conv1_id = at.session_state["active_conversation_id"]
    assert conv1_id is not None

    # 2. Click + New Chat -> preserves Conversation 1 and opens Welcome Screen
    at.sidebar.button(key="new_chat_btn").click().run()
    assert not at.exception
    assert at.session_state["active_conversation_id"] is None
    assert "Hello! How can I help you today?" in "\n".join(m.value for m in at.markdown)

    # 3. Start Conversation 2 via welcome suggestion card
    sug_btn = next(
        btn for btn in at.button if btn.label == "⚡  How much caffeine is in cold brew?"
    )
    sug_btn.click().run()
    conv2_id = at.session_state["active_conversation_id"]
    assert conv2_id is not None and conv2_id != conv1_id

    # 4. Search history filters to Conversation 1 only
    at.sidebar.text_input(key="search_query").set_value("cold brew at home").run()
    conv_buttons = [b for b in at.sidebar.button if (b.key or "").startswith("conv_")]
    assert [b.key for b in conv_buttons] == [f"conv_{conv1_id}"]

    # 5. Clear search and reload Conversation 1
    at.sidebar.text_input(key="search_query").set_value("").run()
    at.sidebar.button(key=f"conv_{conv1_id}").click().run()
    assert at.session_state["active_conversation_id"] == conv1_id
    assert "How do I make cold brew at home?" in "\n".join(m.value for m in at.markdown)

    # 6. Simulate fresh app reload against the same SQLite DB
    at_reloaded = AppTest.from_file(UI_APP_PATH, default_timeout=10)
    at_reloaded.run()
    store = ChatHistoryStore(db_path)
    assert len(store.list_conversations()) == 2


def test_ui_rename_delete_clear_all_copy_feedback_and_regenerate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = _isolate_env_and_db(tmp_path, monkeypatch, with_key=True)
    call_count = {"n": 0}

    def fake_call_llm(question: str, **kwargs):
        call_count["n"] += 1
        return {
            "question": question,
            "answer": (
                f"### Response v{call_count['n']}\n\n"
                "1. **Step one**\n"
                "   - Keep refrigerated at 2–6°C.\n\n"
                "| Item | Days |\n| --- | --- |\n| Opened | 7 |\n"
            ),
            "input_tokens": 190,
            "output_tokens": 42,
            "latency": 0.21,
            "provider": "groq",
            "model": "openai/gpt-oss-20b",
            "kb_entries_sent": 1,
            "retrieved_ids": ["DB-001"],
            "safety_flags": [],
        }

    monkeypatch.setattr(optimized, "call_llm", fake_call_llm)

    at = AppTest.from_file(UI_APP_PATH, default_timeout=10)
    at.run()
    at.chat_input(key="chat_question_input").set_value("Storage tips for cold brew?").run()
    cid = at.session_state["active_conversation_id"]
    assert cid is not None

    store = ChatHistoryStore(db_path)
    msgs = store.get_messages(cid)
    msg_id = msgs[1]["id"]
    assert "Response v1" in msgs[1]["content"]

    # Copy toggle
    at.button(key=f"copy_{msg_id}").click().run()
    assert not at.exception
    assert at.session_state["copy_open_msg_id"] == msg_id

    # Helpful feedback
    at.button(key=f"up_{msg_id}").click().run()
    assert store.get_messages(cid)[1]["feedback"] == "helpful"

    # Regenerate response
    at.button(key=f"regen_{msg_id}").click().run()
    assert not at.exception
    regen_msgs = store.get_messages(cid)
    assert len(regen_msgs) == 2
    assert "Response v2" in regen_msgs[1]["content"]

    # Rename via sidebar three-dot menu
    at.sidebar.text_input(key=f"rename_input_{cid}").set_value("Renamed Storage Chat").run()
    at.sidebar.button(key=f"rename_save_{cid}").click().run()
    assert store.get_conversation(cid)["title"] == "Renamed Storage Chat"

    # Delete with confirmation
    at.sidebar.button(key=f"del_ask_{cid}").click().run()
    at.sidebar.button(key=f"del_confirm_{cid}").click().run()
    assert store.get_conversation(cid) is None
    assert at.session_state["active_conversation_id"] is None

    # Create another chat & test Clear All History with confirmation
    at.chat_input(key="chat_question_input").set_value("Caffeine content?").run()
    assert len(store.list_conversations()) == 1
    at.sidebar.button(key="clear_all_ask_btn").click().run()
    at.sidebar.button(key="confirm_clear_all_btn").click().run()
    assert store.list_conversations() == []


def test_ui_handles_errors_without_orphaned_bubbles_and_no_raw_html(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = _isolate_env_and_db(tmp_path, monkeypatch, with_key=True)

    monkeypatch.setattr(
        optimized,
        "call_llm",
        lambda q, **kw: (_ for _ in ()).throw(MissingAPIKeyError("missing")),
    )
    at = AppTest.from_file(UI_APP_PATH, default_timeout=10)
    at.run()
    at.chat_input(key="chat_question_input").set_value("How do I make cold brew?").run()
    assert not at.exception
    assert len(at.error) == 1
    assert "API key is missing" in at.error[0].value
    assert ChatHistoryStore(db_path).list_conversations() == []

    monkeypatch.setattr(
        optimized,
        "call_llm",
        lambda q, **kw: (_ for _ in ()).throw(ConnectionError("timeout")),
    )
    at.chat_input(key="chat_question_input").set_value("Caffeine?").run()
    assert len(at.error) == 1
    assert "contacting the AI provider" in at.error[0].value
    assert at.session_state["failed_question"] == "Caffeine?"

    # Retry failed message once provider recovers
    monkeypatch.setattr(
        optimized,
        "call_llm",
        lambda q, **kw: {
            "question": q,
            "answer": (
                "### Caffeine Guide\n\n> Quick tip\n\n"
                "```python\nratio = '1:8'\n```\n\n- **200 ml cold brew**: `150 mg`"
            ),
            "input_tokens": 120,
            "output_tokens": 35,
            "latency": 0.18,
            "provider": "gemini",
            "model": "gemini-3.5-flash-lite",
            "kb_entries_sent": 1,
            "retrieved_ids": ["DB-005"],
            "safety_flags": [],
        },
    )
    at.button(key="retry_failed_btn").click().run()
    assert not at.exception
    assert len(at.error) == 0
    cid = at.session_state["active_conversation_id"]
    store = ChatHistoryStore(db_path)
    msgs = store.get_messages(cid)
    assert len(msgs) == 2
    assert msgs[0]["content"] == "Caffeine?"
    assert "### Caffeine Guide" in msgs[1]["content"]

    # Edit user message & resend
    u_msg_id = msgs[0]["id"]
    at.button(key=f"edit_{u_msg_id}").click().run()
    assert at.session_state["editing_msg_id"] == u_msg_id
    at.text_area(key=f"edit_input_{u_msg_id}").set_value("Updated caffeine query?").run()
    at.button(key=f"edit_save_{u_msg_id}").click().run()
    assert not at.exception
    edited_msgs = store.get_messages(cid)
    assert len(edited_msgs) == 2
    assert edited_msgs[0]["content"] == "Updated caffeine query?"

    for md in at.markdown:
        for line in md.value.splitlines():
            assert not line.startswith("    <"), f"Indented HTML block found: {line!r}"


def test_ui_session_api_key_override_in_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = _isolate_env_and_db(tmp_path, monkeypatch, with_key=False)
    captured: dict[str, object] = {}

    def fake_call_llm(question: str, *, settings: Settings | None = None, **kwargs):
        captured["settings"] = settings
        return {
            "question": question,
            "answer": "Mix 1 part coarse-ground coffee with 8 parts cold water.",
            "input_tokens": 180,
            "output_tokens": 15,
            "latency": 0.22,
            "provider": settings.provider if settings else "gemini",
            "model": settings.model if settings else "gemini-3.5-flash-lite",
            "kb_entries_sent": 1,
            "retrieved_ids": ["DB-002"],
            "safety_flags": [],
        }

    monkeypatch.setattr(optimized, "call_llm", fake_call_llm)

    at = AppTest.from_file(UI_APP_PATH, default_timeout=10)
    at.run()
    at.session_state["applied_api_key"] = "gm-session-test-key-9999"
    at.session_state["applied_provider"] = "gemini"
    at.chat_input(key="chat_question_input").set_value("How do I make cold brew?").run()

    assert not at.exception
    assert isinstance(captured["settings"], Settings)
    assert captured["settings"].provider == "gemini"
    cid = at.session_state["active_conversation_id"]
    assert len(ChatHistoryStore(db_path).get_messages(cid)) == 2


def test_llm_sdk_api_error_and_multipart_extraction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.llm import _extract_gemini_text

    fake_resp = SimpleNamespace(
        text="partial",
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(text="thinking", thought=True),
                        SimpleNamespace(text="Mix 1 part coffee ", thought=False),
                        SimpleNamespace(text="with 8 parts cold water.", thought=False),
                    ]
                )
            )
        ],
    )
    assert _extract_gemini_text(fake_resp) == "Mix 1 part coffee with 8 parts cold water."

    class FailingModels:
        def generate_content(self, *, model, contents, config):
            raise RuntimeError("429 Quota exceeded")

    class FailingClient:
        def __init__(self, *, api_key: str, **kwargs):
            self.models = FailingModels()

    fake_genai = ModuleType("google.genai")
    fake_genai.Client = FailingClient  # type: ignore[attr-defined]
    fake_genai.types = SimpleNamespace(GenerateContentConfig=lambda **kw: kw)  # type: ignore[attr-defined]
    fake_google = ModuleType("google")
    fake_google.genai = fake_genai  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)

    settings = Settings(
        provider="gemini",
        api_key="gm-secret-1234",
        model="gemini-3.5-flash-lite",
    )
    with pytest.raises(LLMAPIError, match="429") as exc_info:
        generate_response("sys", "user", settings=settings)
    assert "gm-secret-1234" not in str(exc_info.value)


def test_ui_attachment_helper() -> None:
    from ui.streamlit_app import _extract_prompt_and_attachment

    query, display = _extract_prompt_and_attachment("  How much caffeine?  ")
    assert query == "How much caffeine?"
    assert display == ""

    fake_file = SimpleNamespace(name="order.txt", getvalue=lambda: b"Order #DB12345")
    q_att, d_att = _extract_prompt_and_attachment(
        SimpleNamespace(text="Track this", files=[fake_file])
    )
    assert "Track this" in q_att
    assert "Order #DB12345" in q_att
    assert "order.txt" in d_att
