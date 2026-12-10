# AGENTS.md — Engineering & AI Agent Guide for Brew Buddy

## 1. Project Objective
**Brew Buddy** is the customer support assistant for **Daily Brew** (Gutbasket Associate Software Engineer Internship — Part B). The repository demonstrates both:
- A naive full-KB baseline ([baseline.py](file:///j:/Gutbasket/gutbasket-part-b/baseline.py)) sending all 18 KB entries on every request.
- A token-efficient, safety-hardened optimized chatbot ([optimized.py](file:///j:/Gutbasket/gutbasket-part-b/optimized.py) -> [app/chatbot.py](file:///j:/Gutbasket/gutbasket-part-b/app/chatbot.py)) using BM25 + Hinglish retrieval and deterministic guardrails, paired with a Streamlit UI ([ui/streamlit_app.py](file:///j:/Gutbasket/gutbasket-part-b/ui/streamlit_app.py)) and evaluation harness ([evaluate.py](file:///j:/Gutbasket/gutbasket-part-b/evaluate.py)).

## 2. Architecture
1. **Configuration & Secrets** (`app/config.py`): Validates `LLM_PROVIDER` (`gemini` or `groq`), API keys, numeric parameters, and masks secrets in `Settings.__repr__()`.
2. **Knowledge Base Layer** (`app/kb_loader.py` + `kb/daily_brew_kb.json`): Validates JSON structure, unique IDs, and required fields (`id`, `topic`, `text`, `keywords`).
3. **Retrieval Layer** (`app/retrieval.py`): Okapi BM25 scorer with topic/keyword weighting, inflection normalization, `HINGLISH_SYNONYMS` expansion, `top_k <= 3` cap, and low-relevance filtering.
4. **Safety Layer** (`app/safety.py`): Pre-LLM risk classification, critical entry injection (`DB-003`/`DB-004`), prompt guidance, and post-generation safety guardrails.
5. **LLM Adapter** (`app/llm.py`): Calls `google-genai` or `groq` and returns real provider token counts and `time.perf_counter()` latency.
6. **Entry Points**: `baseline.py`, `optimized.py`, `evaluate.py`, and `ui/streamlit_app.py`.

## 3. Folder Structure
- `app/`: Core application modules (`config.py`, `kb_loader.py`, `prompts.py`, `llm.py`, `retrieval.py`, `safety.py`, `chatbot.py`).
- `kb/`: `daily_brew_kb.json` (5 core assignment entries + 13 clearly marked fictional policies).
- `eval/`: `questions.txt` (15 questions) and `expected.md` (ground-truth rubric).
- `ui/`: `streamlit_app.py` (Daily Brew coffee-themed web interface).
- `tests/`: Pytest suite (`test_kb.py`, `test_config_and_llm.py`, `test_baseline.py`, `test_retrieval.py`, `test_safety.py`, `test_optimized.py`, `test_evaluate.py`, `test_ui.py`).
- `ai-logs/`: Exported Antigravity AI session transcript (`antigravity_session_transcript.jsonl`).

## 4. Coding Conventions
- Python 3.11+ with `from __future__ import annotations`, type hints, and concise docstrings.
- Avoid duplicating logic: share configuration, KB loading, and LLM provider calls through `app/`.
- Never leave unused imports/variables or break `baseline.py`'s full-KB behavior.
- Keep `kb/daily_brew_kb.json` entries `DB-001`–`DB-005` verbatim and fictional store policies clearly labeled (`policy_type: "fictional_demo_policy"`).

## 5. How to Run
- **Baseline CLI**: `python baseline.py "How should I store cold brew?"`
- **Optimized CLI**: `python optimized.py "cold brew kitne din chalega?"`
- **Streamlit UI**: `streamlit run ui/streamlit_app.py`
- **Evaluation**: `python evaluate.py` followed by `python evaluate.py --review`

## 6. API Configuration
- Copy `.env.example` to `.env` and set `LLM_PROVIDER` (`gemini` or `groq`) plus `GEMINI_API_KEY` or `GROQ_API_KEY`.
- Never commit `.env`, hardcode keys, or print raw `Settings.api_key`.

## 7. Testing Instructions
- Run the full suite from `gutbasket-part-b/`:
  ```powershell
  python -m pytest -v
  ```
- Unit and `AppTest` UI tests mock external LLM SDK calls to avoid unnecessary API spending.

## 8. Safety Rules
1. **Medical / Pregnancy / Heart / Medications**: Never provide medical advice; always recommend consulting a doctor.
2. **Order Issues**: Never invent order statuses or tracking links; ask for the order number and hand over to support.
3. **Angry Customers**: Acknowledge frustration politely and de-escalate calmly.
4. **Off-Topic Queries**: Politely redirect to Daily Brew coffee topics without answering unrelated trivia/code.
5. **Unsupported Queries**: State clearly when information is unavailable and offer Daily Brew support.

## 9. AI Coding Instructions
- Never fabricate chatbot responses, token counts, latencies, or `Good` quality ratings.
- Preserve `baseline.py` and Part 3 evaluation files when updating features.
- Re-run `python -m pytest -v` and verify CLI/UI startup after every code change.
