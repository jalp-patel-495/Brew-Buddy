"""Streamlit web interface for Brew Buddy — ChatGPT-style Daily Brew AI Assistant."""

from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import optimized
from app.config import (
    _PLACEHOLDER_KEYS,
    DEFAULT_MODELS,
    PROJECT_ROOT as CONFIG_ROOT,
    ConfigurationError,
    MissingAPIKeyError,
    Settings,
    load_settings,
)
from app.history import ChatHistoryStore, DEFAULT_DB_PATH
from app.kb_loader import KnowledgeBaseError, get_kb_entries
from app.llm import LLMAPIError

WELCOME_SUGGESTIONS: tuple[tuple[str, str], ...] = (
    ("☕", "How do I make cold brew at home?"),
    ("🫘", "How should I store coffee beans?"),
    ("⚡", "How much caffeine is in cold brew?"),
    ("📦", "My order hasn't arrived."),
)

_DAILY_BREW_LOGO_SVG = (
    '<svg width="36" height="36" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<path d="M25 18C25 14 29 12 29 8" stroke="#D99A5B" stroke-width="2.8" stroke-linecap="round"/>'
    '<path d="M32 17C32 13 36 11 36 6" stroke="#D99A5B" stroke-width="2.8" stroke-linecap="round"/>'
    '<path d="M39 18C39 14 42 12 42 9" stroke="#D99A5B" stroke-width="2.8" stroke-linecap="round"/>'
    '<path d="M16 26H46V36C46 44.28 39.28 51 31 51C22.72 51 16 44.28 16 36V26Z" fill="#F6DFC5"/>'
    '<ellipse cx="31" cy="26" rx="15" ry="4.5" fill="#FFF5E8"/>'
    '<ellipse cx="31" cy="26.2" rx="11.5" ry="3" fill="#542B16"/>'
    '<path d="M46 29.5H49.5C52.54 29.5 55 31.96 55 35C55 38.04 52.54 40.5 49.5 40.5H45.5" stroke="#F6DFC5" stroke-width="3.6" stroke-linecap="round"/>'
    "</svg>"
)

_BREW_BUDDY_AVATAR_SVG = (
    '<svg width="40" height="40" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<circle cx="24" cy="24" r="22" fill="#542B16" stroke="#D99A5B" stroke-width="2.5"/>'
    '<ellipse cx="24" cy="24" rx="13.5" ry="13.5" fill="#F6DFC5"/>'
    '<path d="M24 31.5C24 31.5 17 26.8 17 21.8C17 19.6 18.8 18 20.8 18C22.2 18 23.4 18.8 24 19.8C24.6 18.8 25.8 18 27.2 18C29.2 18 31 19.6 31 21.8C31 26.8 24 31.5 24 31.5Z" fill="#8B4A24"/>'
    '<circle cx="38" cy="38" r="5.5" fill="#22C55E" stroke="#FFF5E8" stroke-width="2"/>'
    "</svg>"
)

_WELCOME_CUP_SVG = (
    '<svg width="68" height="68" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<circle cx="32" cy="32" r="30" fill="#542B16" stroke="#D99A5B" stroke-width="2.5"/>'
    '<path d="M25 20C25 17 28 15 28 12" stroke="#D99A5B" stroke-width="2.4" stroke-linecap="round"/>'
    '<path d="M32 19C32 16 35 14 35 11" stroke="#D99A5B" stroke-width="2.4" stroke-linecap="round"/>'
    '<path d="M39 20C39 17 41 15 41 13" stroke="#D99A5B" stroke-width="2.4" stroke-linecap="round"/>'
    '<path d="M18 27H44V35C44 41.63 38.63 47 32 47H30C23.37 47 18 41.63 18 35V27Z" fill="#FFF5E8"/>'
    '<path d="M44 30H47C49.21 30 51 31.79 51 34C51 36.21 49.21 38 47 38H44" stroke="#FFF5E8" stroke-width="3" stroke-linecap="round"/>'
    "</svg>"
)

CUSTOM_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
:root {
--coffee-main: #FFF5E8;
--coffee-sidebar: #351C10;
--coffee-primary: #542B16;
--coffee-ai: #F6DFC5;
--coffee-accent: #D99A5B;
--coffee-text: #321C12;
--coffee-muted: #8B6B55;
}
html, body, .stApp {
background-color: #FFF5E8;
color: #321C12;
font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
overflow-x: hidden;
}
header[data-testid="stHeader"],
div[data-testid="stToolbar"] {
background-color: transparent !important;
border: none !important;
box-shadow: none !important;
}
div[data-testid="stToolbarActions"],
div[data-testid="stAppDeployButton"],
div[data-testid="stMainMenu"],
#MainMenu {
display: none !important;
}
button[data-testid="stExpandSidebarButton"] {
display: inline-flex !important;
visibility: visible !important;
opacity: 1 !important;
color: #542B16 !important;
background-color: #F6DFC5 !important;
border: 1px solid #D99A5B !important;
border-radius: 10px !important;
padding: 0.25rem 0.45rem !important;
box-shadow: 0 2px 8px rgba(43, 22, 13, 0.12) !important;
}
button[data-testid="stExpandSidebarButton"] span,
button[data-testid="stExpandSidebarButton"] svg {
color: #542B16 !important;
fill: #542B16 !important;
}
button[data-testid="stExpandSidebarButton"]:hover {
background-color: #542B16 !important;
color: #FFF5E8 !important;
}
button[data-testid="stExpandSidebarButton"]:hover span,
button[data-testid="stExpandSidebarButton"]:hover svg {
color: #FFF5E8 !important;
fill: #FFF5E8 !important;
}
.block-container {
padding-top: 0.75rem;
padding-bottom: 5.5rem;
max-width: 880px;
}
section[data-testid="stSidebar"] {
background: linear-gradient(180deg, #351C10 0%, #2B160D 100%);
color: #FFF5E8;
border-right: 1px solid rgba(217, 154, 91, 0.28);
transition: width 0.2s ease, transform 0.2s ease;
}
section[data-testid="stSidebar"] > div:first-child {
padding-top: 0.85rem;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] li,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] summary {
color: #FFF5E8 !important;
}
.sidebar-top-brand {
display: flex;
align-items: center;
gap: 0.65rem;
padding: 0.2rem 0.15rem 0.7rem 0.15rem;
border-bottom: 1px solid rgba(217, 154, 91, 0.3);
margin-bottom: 0.7rem;
}
.sidebar-brand-name {
font-family: 'Playfair Display', Georgia, serif;
font-size: 1.25rem;
font-weight: 700;
color: #FFF5E8;
line-height: 1.1;
}
.sidebar-brand-sub {
font-size: 0.75rem;
color: #D99A5B;
font-weight: 500;
}
.history-group-label {
font-size: 0.72rem;
font-weight: 700;
text-transform: uppercase;
letter-spacing: 0.06em;
color: #D99A5B !important;
margin: 0.65rem 0 0.28rem 0.25rem;
}
.sidebar-section-divider {
border-top: 1px solid rgba(217, 154, 91, 0.26);
margin: 0.75rem 0 0.5rem 0;
}
section[data-testid="stSidebar"] div[data-testid="stTextInput"] input {
background-color: rgba(43, 22, 13, 0.75) !important;
color: #FFF5E8 !important;
border: 1px solid rgba(217, 154, 91, 0.4) !important;
border-radius: 10px !important;
font-size: 0.85rem !important;
}
section[data-testid="stSidebar"] div[data-testid="stTextInput"] input::placeholder {
color: rgba(255, 245, 232, 0.6) !important;
}
section[data-testid="stSidebar"] button[kind="primary"] {
background-color: #D99A5B !important;
color: #2B160D !important;
border: none !important;
border-radius: 12px !important;
font-weight: 700 !important;
font-size: 0.88rem !important;
padding: 0.48rem 0.8rem !important;
text-align: left !important;
}
section[data-testid="stSidebar"] button[kind="primary"] p {
color: #2B160D !important;
}
section[data-testid="stSidebar"] button[kind="secondary"] {
background-color: transparent !important;
color: #FFF5E8 !important;
border: 1px solid transparent !important;
border-radius: 10px !important;
font-weight: 500 !important;
font-size: 0.84rem !important;
padding: 0.38rem 0.6rem !important;
text-align: left !important;
transition: background-color 0.15s ease;
}
section[data-testid="stSidebar"] button[kind="secondary"]:hover {
background-color: rgba(217, 154, 91, 0.18) !important;
}
section[data-testid="stSidebar"] button div[data-testid="stMarkdownContainer"] {
width: 100%;
text-align: left;
overflow: hidden;
text-overflow: ellipsis;
white-space: nowrap;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button {
background-color: transparent !important;
color: #D99A5B !important;
border: none !important;
padding: 0.25rem 0.35rem !important;
min-height: 2rem !important;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button:hover {
background-color: rgba(217, 154, 91, 0.2) !important;
border-radius: 8px !important;
}
.compact-header {
display: flex;
align-items: center;
justify-content: space-between;
padding: 0.45rem 0.2rem 0.65rem 0.2rem;
border-bottom: 1px solid #EBD7C1;
margin-bottom: 0.65rem;
}
.compact-header-left {
display: flex;
align-items: center;
gap: 0.7rem;
}
.compact-title {
font-family: 'Playfair Display', Georgia, serif;
font-size: 1.22rem;
font-weight: 700;
color: #321C12;
margin: 0;
line-height: 1.1;
}
.compact-subtitle {
font-size: 0.8rem;
color: #8B6B55;
}
.status-pill {
display: inline-flex;
align-items: center;
gap: 0.35rem;
background-color: #EDF9F0;
color: #166534;
border: 1px solid #BBF7D0;
border-radius: 999px;
padding: 0.18rem 0.6rem;
font-size: 0.74rem;
font-weight: 600;
}
.status-dot {
width: 7px;
height: 7px;
border-radius: 50%;
background-color: #22C55E;
display: inline-block;
}
.welcome-hero {
display: flex;
flex-direction: column;
align-items: center;
text-align: center;
padding: 2rem 1rem 1.4rem 1rem;
animation: brewFadeIn 0.3s ease-out;
}
.welcome-title {
font-family: 'Playfair Display', Georgia, serif;
font-size: 2rem;
font-weight: 700;
color: #321C12;
margin: 0.75rem 0 0.2rem 0;
}
.welcome-sub {
font-size: 0.95rem;
color: #8B6B55;
font-weight: 600;
margin: 0;
}
.welcome-prompt {
font-size: 1.15rem;
color: #321C12;
margin-top: 0.7rem;
font-weight: 500;
}
@keyframes brewFadeIn {
from { opacity: 0; transform: translateY(6px); }
to { opacity: 1; transform: translateY(0); }
}
.role-flag-user,
.role-flag-ai {
display: none;
}
div[data-testid="stChatMessage"] {
animation: brewFadeIn 0.25s ease-out;
border-radius: 16px;
padding: 0.85rem 1.05rem;
margin-bottom: 0.65rem;
overflow: visible !important;
height: auto !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user) {
margin-left: auto;
margin-right: 0;
max-width: 76%;
flex-direction: row-reverse;
background: linear-gradient(135deg, #542B16 0%, #351C10 100%);
color: #FFFFFF;
border: 1px solid #542B16;
border-radius: 18px 18px 4px 18px;
box-shadow: 0 4px 12px rgba(43, 22, 13, 0.14);
}
div[data-testid="stChatMessage"]:has(.role-flag-user) p,
div[data-testid="stChatMessage"]:has(.role-flag-user) li,
div[data-testid="stChatMessage"]:has(.role-flag-user) strong,
div[data-testid="stChatMessage"]:has(.role-flag-user) span {
color: #FFFFFF !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user) .msg-time {
color: rgba(255, 245, 232, 0.8) !important;
text-align: right;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) {
margin-right: auto;
margin-left: 0;
max-width: 90%;
background-color: #F6DFC5;
color: #321C12;
border: 1px solid #E5C6A4;
border-radius: 18px 18px 18px 4px;
box-shadow: 0 3px 10px rgba(43, 22, 13, 0.06);
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) div[data-testid="stMarkdownContainer"] {
color: #321C12;
line-height: 1.6;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) table {
width: 100%;
border-collapse: collapse;
margin: 0.5rem 0;
background-color: #FFFDF9;
border-radius: 8px;
overflow: hidden;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) th,
div[data-testid="stChatMessage"]:has(.role-flag-ai) td {
border: 1px solid #E5C6A4;
padding: 0.4rem 0.6rem;
text-align: left;
font-size: 0.88rem;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) th {
background-color: #EFE1CE;
font-weight: 700;
}
.msg-time {
font-size: 0.72rem;
color: #8B6B55;
margin-top: 0.28rem;
}
.topic-chip-row {
display: flex;
flex-wrap: wrap;
gap: 0.35rem;
margin-top: 0.45rem;
}
.topic-chip {
display: inline-block;
background-color: #FFF5E8;
color: #542B16;
border: 1px solid #D99A5B;
border-radius: 999px;
padding: 0.14rem 0.6rem;
font-size: 0.72rem;
font-weight: 600;
}
.meta-caption {
font-size: 0.72rem;
color: #8B6B55;
margin-top: 0.22rem;
}
.info-panel-card {
background-color: #FFFFFF;
border: 1px solid #EBD7C1;
border-radius: 16px;
padding: 1.25rem 1.4rem;
box-shadow: 0 4px 14px rgba(43, 22, 13, 0.05);
margin-bottom: 0.9rem;
}
.info-panel-title {
font-family: 'Playfair Display', Georgia, serif;
font-size: 1.3rem;
font-weight: 700;
color: #321C12;
margin: 0 0 0.5rem 0;
}
.stButton > button {
background-color: #FFFFFF;
color: #321C12;
border: 1px solid #D99A5B;
border-radius: 14px;
font-weight: 600;
font-size: 0.84rem;
padding: 0.5rem 0.85rem;
transition: all 0.15s ease;
}
.stButton > button:hover {
background-color: #542B16;
color: #FFF5E8;
border-color: #542B16;
}
div[data-testid="stBottom"] {
background-color: rgba(255, 245, 232, 0.96);
border-top: 1px solid #EBD7C1;
padding-top: 0.45rem;
padding-bottom: 0.65rem;
}
div[data-testid="stBottom"] > div {
background-color: transparent !important;
}
div[data-testid="stChatInput"] {
background-color: #FFFFFF;
border: 1.5px solid #D99A5B;
border-radius: 16px;
box-shadow: 0 6px 20px rgba(43, 22, 13, 0.08);
transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
div[data-testid="stChatInput"]:focus-within {
border-color: #542B16;
box-shadow: 0 0 0 3px rgba(217, 154, 91, 0.25);
}
div[data-testid="stChatInputTextArea"] textarea {
color: #321C12 !important;
background-color: transparent !important;
}
div[data-testid="stChatInputTextArea"] textarea::placeholder {
color: #8B6B55 !important;
opacity: 1 !important;
}
button[data-testid="stChatInputSubmitButton"] {
background-color: #542B16 !important;
color: #FFF5E8 !important;
border-radius: 12px !important;
}
button[data-testid="stChatInputSubmitButton"]:hover {
background-color: #351C10 !important;
}
button[data-testid="stChatInputSubmitButton"] svg {
fill: #FFF5E8 !important;
color: #FFF5E8 !important;
}
@media (max-width: 900px) {
section[data-testid="stSidebar"] {
min-width: 245px !important;
max-width: 265px !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user),
div[data-testid="stChatMessage"]:has(.role-flag-ai) {
max-width: 92%;
}
}
@media (max-width: 768px) {
.block-container {
padding-top: 0.65rem;
padding-left: 0.7rem;
padding-right: 0.7rem;
}
div[data-testid="stHorizontalBlock"] {
flex-wrap: wrap !important;
gap: 0.4rem !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user),
div[data-testid="stChatMessage"]:has(.role-flag-ai) {
max-width: 96%;
}
}
</style>"""


def _render_html(markup: str) -> None:
    """Render HTML cleanly without 4-space indented Markdown code blocks."""
    cleaned = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def get_history_store() -> ChatHistoryStore:
    """Return a ChatHistoryStore backed by configured SQLite path or default DB."""
    custom_path = (
        st.session_state.get("history_db_path")
        or os.getenv("BREW_BUDDY_DB_PATH")
        or DEFAULT_DB_PATH
    )
    return ChatHistoryStore(custom_path)


def _clean_session_key(raw: str | None) -> str:
    if not raw:
        return ""
    return raw.strip().strip('"').strip("'")


def _resolve_active_session_credentials() -> tuple[str, str]:
    applied_key = _clean_session_key(st.session_state.get("applied_api_key"))
    typed_key = _clean_session_key(st.session_state.get("session_api_key"))
    if typed_key and typed_key.lower() not in _PLACEHOLDER_KEYS:
        return st.session_state.get("session_provider", "gemini"), typed_key
    if applied_key and applied_key.lower() not in _PLACEHOLDER_KEYS:
        return st.session_state.get("applied_provider", "gemini"), applied_key
    return st.session_state.get("session_provider", "gemini"), ""


def get_sidebar_context() -> dict[str, Any]:
    """Gather safe, non-secret model and knowledge base metadata."""
    dotenv_path = CONFIG_ROOT / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path, override=True)

    try:
        entries = get_kb_entries()
        kb_error: str | None = None
    except KnowledgeBaseError as exc:
        entries = []
        kb_error = str(exc)

    id_to_topic = {entry["id"]: entry["topic"] for entry in entries}
    core_count = sum(1 for e in entries if e.get("policy_type") == "assignment_core")
    fictional_count = sum(
        1 for e in entries if e.get("policy_type") == "fictional_demo_policy"
    )

    session_provider, session_key = _resolve_active_session_credentials()
    if session_key:
        masked = f"{session_key[:4]}...{session_key[-4:]}" if len(session_key) > 8 else "***"
        model_info = {
            "provider": session_provider,
            "model": DEFAULT_MODELS[session_provider],
            "api_key_status": f"Configured (session {masked})",
            "config_error": None,
        }
    else:
        try:
            settings = load_settings(load_env=False)
            model_info = {
                "provider": settings.provider,
                "model": settings.model,
                "api_key_status": f"Configured (.env {settings.masked_api_key()})",
                "config_error": None,
            }
        except (MissingAPIKeyError, ConfigurationError) as exc:
            raw_provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
            provider = raw_provider if raw_provider in DEFAULT_MODELS else "gemini"
            model_env = "GEMINI_MODEL" if provider == "gemini" else "GROQ_MODEL"
            model_name = (
                os.getenv(model_env, DEFAULT_MODELS[provider]).strip()
                or DEFAULT_MODELS[provider]
            )
            model_info = {
                "provider": provider,
                "model": model_name,
                "api_key_status": "Not configured",
                "config_error": str(exc),
            }

    return {
        "kb_total": len(entries),
        "kb_core_count": core_count,
        "kb_fictional_count": fictional_count,
        "id_to_topic": id_to_topic,
        "kb_error": kb_error,
        "model_info": model_info,
    }


def format_friendly_error(exc: Exception) -> str:
    """Translate backend exceptions into clear user-facing errors without secrets."""
    if isinstance(exc, MissingAPIKeyError):
        return (
            "Brew Buddy cannot reach the AI model yet because the API key is missing or still a placeholder. "
            "Open **Settings** in the sidebar or add a valid `GEMINI_API_KEY` / `GROQ_API_KEY` in `.env`."
        )
    if isinstance(exc, ConfigurationError):
        return (
            f"Brew Buddy configuration needs attention: {exc} "
            "Please verify `.env` or sidebar Settings and retry."
        )
    if isinstance(exc, KnowledgeBaseError):
        return f"Daily Brew's knowledge base could not be loaded: {exc}"
    if isinstance(exc, LLMAPIError):
        return str(exc)
    if isinstance(exc, ValueError):
        return f"Please check your question: {exc}"
    if isinstance(exc, RuntimeError):
        return f"Model dependency issue: {exc}"
    return (
        "Sorry, Brew Buddy ran into an issue contacting the AI provider. "
        "Please check your network or API quota and try again."
    )


def query_brew_buddy(
    question: str, id_to_topic: dict[str, str]
) -> tuple[dict[str, Any] | None, str | None]:
    """Call optimized.py backend and return (assistant_payload, friendly_error)."""
    session_provider, session_key = _resolve_active_session_credentials()

    try:
        if session_key:
            session_settings = Settings(
                provider=session_provider,
                api_key=session_key,
                model=DEFAULT_MODELS[session_provider],
            )
            result = optimized.call_llm(question, settings=session_settings)
        else:
            result = optimized.call_llm(question)
    except Exception as exc:
        return None, format_friendly_error(exc)

    retrieved_ids = list(result.get("retrieved_ids") or [])
    topics = [
        f"{entry_id} · {id_to_topic.get(entry_id, 'KB')}"
        for entry_id in retrieved_ids
    ]

    return {
        "content": result["answer"],
        "timestamp": datetime.now().strftime("%I:%M %p"),
        "topics": topics,
        "safety_flags": list(result.get("safety_flags") or []),
        "input_tokens": result.get("input_tokens"),
        "output_tokens": result.get("output_tokens"),
        "latency": result.get("latency"),
    }, None


def _init_session_state() -> None:
    defaults: dict[str, Any] = {
        "active_conversation_id": None,
        "active_view": "chat",
        "last_error": None,
        "search_query": "",
        "confirm_clear_all": False,
        "confirm_delete_id": None,
        "confirm_clear_current": False,
        "copy_open_msg_id": None,
        "copied_msg_id": None,
        "session_provider": "gemini",
        "session_api_key": "",
        "applied_provider": "gemini",
        "applied_api_key": "",
        "connection_status": None,
        "is_processing": False,
        "scroll_nonce": 0,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _submit_question(question: str, id_to_topic: dict[str, str], store: ChatHistoryStore) -> None:
    clean = question.strip()
    if not clean:
        st.session_state["last_error"] = "Please enter a question before sending."
        return
    if st.session_state.get("is_processing"):
        return

    st.session_state["is_processing"] = True
    st.session_state["last_error"] = None
    st.session_state["active_view"] = "chat"

    try:
        with st.spinner("☕ Brew Buddy is brewing your answer..."):
            assistant_payload, error_msg = query_brew_buddy(clean, id_to_topic)
    finally:
        st.session_state["is_processing"] = False

    if error_msg or assistant_payload is None:
        st.session_state["last_error"] = error_msg or "Failed to generate a response."
        return

    conv_id = st.session_state.get("active_conversation_id")
    if not conv_id or store.get_conversation(conv_id) is None:
        conv = store.create_conversation()
        conv_id = conv["id"]
        st.session_state["active_conversation_id"] = conv_id

    user_time = datetime.now().strftime("%I:%M %p")
    store.add_message(conv_id, role="user", content=clean, display_time=user_time)
    store.add_message(
        conv_id,
        role="assistant",
        content=assistant_payload["content"],
        display_time=assistant_payload["timestamp"],
        topics=assistant_payload["topics"],
        safety_flags=assistant_payload["safety_flags"],
        input_tokens=assistant_payload["input_tokens"],
        output_tokens=assistant_payload["output_tokens"],
        latency=assistant_payload["latency"],
    )
    st.session_state["scroll_nonce"] = st.session_state.get("scroll_nonce", 0) + 1


def _regenerate_last_response(
    conv_id: str, id_to_topic: dict[str, str], store: ChatHistoryStore
) -> None:
    if st.session_state.get("is_processing"):
        return
    messages = store.get_messages(conv_id)
    user_msgs = [m for m in messages if m["role"] == "user"]
    if not user_msgs:
        return

    last_question = user_msgs[-1]["content"]
    st.session_state["is_processing"] = True
    st.session_state["last_error"] = None

    try:
        with st.spinner("☕ Regenerating response..."):
            assistant_payload, error_msg = query_brew_buddy(last_question, id_to_topic)
    finally:
        st.session_state["is_processing"] = False

    if error_msg or assistant_payload is None:
        st.session_state["last_error"] = error_msg or "Failed to regenerate response."
        return

    store.delete_last_assistant_message(conv_id)
    store.add_message(
        conv_id,
        role="assistant",
        content=assistant_payload["content"],
        display_time=assistant_payload["timestamp"],
        topics=assistant_payload["topics"],
        safety_flags=assistant_payload["safety_flags"],
        input_tokens=assistant_payload["input_tokens"],
        output_tokens=assistant_payload["output_tokens"],
        latency=assistant_payload["latency"],
    )
    st.session_state["scroll_nonce"] = st.session_state.get("scroll_nonce", 0) + 1


def _on_delete_conversation(store: ChatHistoryStore, cid: str) -> None:
    store.delete_conversation(cid)
    if st.session_state.get("active_conversation_id") == cid:
        st.session_state["active_conversation_id"] = None
    st.session_state["confirm_delete_id"] = None


def _on_cancel_delete() -> None:
    st.session_state["confirm_delete_id"] = None


def _on_clear_all_conversations(store: ChatHistoryStore) -> None:
    store.clear_all_conversations()
    st.session_state["active_conversation_id"] = None
    st.session_state["confirm_clear_all"] = False


def _on_cancel_clear_all() -> None:
    st.session_state["confirm_clear_all"] = False


def _render_sidebar(store: ChatHistoryStore) -> None:
    with st.sidebar:
        _render_html(
            f"""
            <div class="sidebar-top-brand">
            {_DAILY_BREW_LOGO_SVG}
            <div>
            <div class="sidebar-brand-name">Daily Brew</div>
            <div class="sidebar-brand-sub">Brew Buddy AI</div>
            </div>
            </div>
            """
        )

        if st.button("+ New Chat", key="new_chat_btn", type="primary", use_container_width=True):
            st.session_state["active_conversation_id"] = None
            st.session_state["active_view"] = "chat"
            st.session_state["last_error"] = None
            st.session_state["confirm_delete_id"] = None
            st.session_state["confirm_clear_current"] = False
            st.rerun()

        search_val = st.text_input(
            "Search history",
            key="search_query",
            placeholder="Search history...",
            label_visibility="collapsed",
        )

        conversations = store.list_conversations(search=search_val)
        grouped = store.group_conversations_by_date(conversations)
        active_id = st.session_state.get("active_conversation_id")

        if not conversations:
            st.caption("No conversations yet. Start chatting!")
        else:
            for group_label, items in grouped.items():
                _render_html(f'<div class="history-group-label">{html.escape(group_label)}</div>')
                for conv in items:
                    cid = conv["id"]
                    is_active = cid == active_id and st.session_state.get("active_view") == "chat"
                    row_col, menu_col = st.columns([5.0, 1.15], vertical_alignment="center")

                    with row_col:
                        btn_type = "primary" if is_active else "secondary"
                        if st.button(
                            conv["title"],
                            key=f"conv_{cid}",
                            type=btn_type,
                            use_container_width=True,
                        ):
                            st.session_state["active_conversation_id"] = cid
                            st.session_state["active_view"] = "chat"
                            st.session_state["last_error"] = None
                            st.session_state["confirm_delete_id"] = None
                            st.rerun()

                    with menu_col:
                        with st.popover("⋯", use_container_width=True):
                            new_title = st.text_input(
                                "Rename chat",
                                value=conv["title"],
                                key=f"rename_input_{cid}",
                            )
                            if st.button("Save Name", key=f"rename_save_{cid}", use_container_width=True):
                                if new_title.strip():
                                    store.rename_conversation(cid, new_title)
                                    st.rerun()

                            if st.session_state.get("confirm_delete_id") == cid:
                                st.warning("Delete this conversation?")
                                c1, c2 = st.columns(2)
                                with c1:
                                    st.button(
                                        "Confirm",
                                        key=f"del_confirm_{cid}",
                                        use_container_width=True,
                                        on_click=_on_delete_conversation,
                                        args=(store, cid),
                                    )
                                with c2:
                                    st.button(
                                        "Cancel",
                                        key=f"del_cancel_{cid}",
                                        use_container_width=True,
                                        on_click=_on_cancel_delete,
                                    )
                            else:
                                if st.button("Delete", key=f"del_ask_{cid}", use_container_width=True):
                                    st.session_state["confirm_delete_id"] = cid
                                    st.rerun()

            if st.session_state.get("confirm_clear_all"):
                st.warning("Clear all saved conversations?")
                ca, cb = st.columns(2)
                with ca:
                    st.button(
                        "Confirm Clear",
                        key="confirm_clear_all_btn",
                        use_container_width=True,
                        on_click=_on_clear_all_conversations,
                        args=(store,),
                    )
                with cb:
                    st.button(
                        "Cancel",
                        key="cancel_clear_all_btn",
                        use_container_width=True,
                        on_click=_on_cancel_clear_all,
                    )
            else:
                if st.button("🗑 Clear All History", key="clear_all_ask_btn", use_container_width=True):
                    st.session_state["confirm_clear_all"] = True
                    st.rerun()


def _render_compact_header() -> None:
    _render_html(
        f"""
        <div class="compact-header">
        <div class="compact-header-left">
        {_BREW_BUDDY_AVATAR_SVG}
        <div>
        <div class="compact-title">Brew Buddy</div>
        <div class="compact-subtitle">Daily Brew AI Assistant</div>
        </div>
        </div>
        <span class="status-pill"><span class="status-dot"></span> Online</span>
        </div>
        """
    )


def _render_welcome_screen(id_to_topic: dict[str, str], store: ChatHistoryStore) -> None:
    _render_html(
        f"""
        <div class="welcome-hero">
        {_WELCOME_CUP_SVG}
        <h1 class="welcome-title">Brew Buddy ☕</h1>
        <p class="welcome-sub">Your Daily Brew Assistant</p>
        <p class="welcome-prompt">Hello! How can I help you today?</p>
        </div>
        """
    )

    c1, c2 = st.columns(2)
    for idx, (icon, question) in enumerate(WELCOME_SUGGESTIONS):
        col = c1 if idx % 2 == 0 else c2
        with col:
            if st.button(
                f"{icon}  {question}",
                key=f"welcome_sug_{idx}",
                use_container_width=True,
            ):
                _submit_question(question, id_to_topic, store)
                st.rerun()


def _render_conversation_messages(
    conv_id: str,
    messages: list[dict[str, Any]],
    id_to_topic: dict[str, str],
    store: ChatHistoryStore,
) -> None:
    last_assistant_idx = max(
        (i for i, m in enumerate(messages) if m["role"] == "assistant"),
        default=-1,
    )

    for idx, msg in enumerate(messages):
        msg_id = msg["id"]
        role = msg["role"]
        ts = html.escape(msg.get("timestamp") or "")

        if role == "user":
            with st.chat_message("user", avatar="🧑"):
                _render_html('<div class="role-flag-user"></div>')
                st.markdown(msg["content"])
                _render_html(f'<div class="msg-time">You · {ts}</div>')
            continue

        with st.chat_message("assistant", avatar="☕"):
            _render_html('<div class="role-flag-ai"></div>')
            st.markdown(msg["content"])

            topics = msg.get("topics") or []
            if topics:
                chips = "".join(
                    f'<span class="topic-chip">{html.escape(t)}</span>'
                    for t in topics
                )
                _render_html(f'<div class="topic-chip-row">{chips}</div>')

            meta_parts: list[str] = []
            if msg.get("input_tokens") is not None and msg.get("output_tokens") is not None:
                meta_parts.append(f"Tokens: {msg['input_tokens']} in / {msg['output_tokens']} out")
            if msg.get("latency") is not None:
                meta_parts.append(f"Latency: {msg['latency']:.2f}s")
            if msg.get("safety_flags"):
                meta_parts.append(f"Safety: {', '.join(msg['safety_flags'])}")
            if meta_parts:
                _render_html(
                    f'<div class="meta-caption">{" · ".join(html.escape(p) for p in meta_parts)}</div>'
                )
            _render_html(f'<div class="msg-time">Brew Buddy · {ts}</div>')

            # Response action bar: Copy, Helpful/Not helpful, Regenerate
            act_cols = st.columns([1.2, 1.1, 1.1, 1.6, 4.0])
            feedback = msg.get("feedback")

            with act_cols[0]:
                if st.button("📋 Copy", key=f"copy_{msg_id}", use_container_width=True):
                    is_open = st.session_state.get("copy_open_msg_id") == msg_id
                    st.session_state["copy_open_msg_id"] = None if is_open else msg_id
                    st.session_state["copied_msg_id"] = None if is_open else msg_id
                    st.rerun()

            with act_cols[1]:
                up_label = "👍 ✓" if feedback == "helpful" else "👍"
                if st.button(up_label, key=f"up_{msg_id}", use_container_width=True):
                    new_fb = None if feedback == "helpful" else "helpful"
                    store.set_message_feedback(msg_id, new_fb)
                    st.rerun()

            with act_cols[2]:
                down_label = "👎 ✓" if feedback == "not_helpful" else "👎"
                if st.button(down_label, key=f"down_{msg_id}", use_container_width=True):
                    new_fb = None if feedback == "not_helpful" else "not_helpful"
                    store.set_message_feedback(msg_id, new_fb)
                    st.rerun()

            with act_cols[3]:
                if idx == last_assistant_idx:
                    if st.button("↻ Regen", key=f"regen_{msg_id}", use_container_width=True):
                        _regenerate_last_response(conv_id, id_to_topic, store)
                        st.rerun()

            if st.session_state.get("copy_open_msg_id") == msg_id:
                st.code(msg["content"], language=None)
                if st.session_state.get("copied_msg_id") == msg_id:
                    st.session_state["copied_msg_id"] = None
                    encoded = json.dumps(msg["content"])
                    components.html(
                        f"<script>navigator.clipboard && navigator.clipboard.writeText({encoded}).catch(()=>{{}});</script>",
                        height=0,
                    )


def _scroll_to_latest() -> None:
    nonce = st.session_state.get("scroll_nonce", 0)
    if nonce <= 0:
        return
    components.html(
        f"""
        <script data-nonce="{nonce}">
        const doc = window.parent.document;
        const container = doc.querySelector('[data-testid="stAppViewContainer"]');
        if (container) {{
            container.scrollTo({{ top: container.scrollHeight, behavior: 'smooth' }});
        }}
        </script>
        """,
        height=0,
    )


def main() -> None:
    """Render the Daily Brew - Brew Buddy ChatGPT-style Streamlit app."""
    st.set_page_config(
        page_title="Brew Buddy | Daily Brew",
        page_icon="☕",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _render_html(CUSTOM_CSS)

    _init_session_state()
    store = get_history_store()
    ctx = get_sidebar_context()
    _render_sidebar(store)

    active_conv_id = st.session_state.get("active_conversation_id")
    active_conv = store.get_conversation(active_conv_id) if active_conv_id else None
    if active_conv_id and active_conv is None:
        st.session_state["active_conversation_id"] = None
        active_conv_id = None

    _render_compact_header()

    if ctx["model_info"]["config_error"]:
        st.warning(
            "API key not configured yet. Add `GEMINI_API_KEY` or `GROQ_API_KEY` to `.env` to enable live AI responses."
        )

    messages = store.get_messages(active_conv_id) if active_conv_id else []
    if not messages:
        _render_welcome_screen(ctx["id_to_topic"], store)
    else:
        _render_conversation_messages(active_conv_id, messages, ctx["id_to_topic"], store)

    if st.session_state.get("last_error"):
        st.error(st.session_state["last_error"])

    _scroll_to_latest()

    prompt = st.chat_input(
        "Message Brew Buddy...",
        key="chat_question_input",
        disabled=bool(st.session_state.get("is_processing")),
    )
    if prompt is not None:
        _submit_question(prompt, ctx["id_to_topic"], store)
        st.rerun()


if __name__ == "__main__":
    main()
