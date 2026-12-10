# Brew Buddy — Daily Brew Customer Assistant (Gutbasket Part B)

## 1. Project Introduction

**Brew Buddy** is an AI-powered customer support assistant for **Daily Brew** (a fictional specialty cold brew and coffee brand built for Part B of the Gutbasket Associate Software Engineer Internship assignment). The project demonstrates how to evolve a naive "send-the-entire-knowledge-base-every-turn" LLM prototype ([baseline.py](file:///j:/Gutbasket/gutbasket-part-b/baseline.py)) into a token-efficient, safety-hardened, Hinglish-capable chatbot ([optimized.py](file:///j:/Gutbasket/gutbasket-part-b/optimized.py)) with a coffee-themed Streamlit UI ([ui/streamlit_app.py](file:///j:/Gutbasket/gutbasket-part-b/ui/streamlit_app.py)) and a reproducible evaluation harness ([evaluate.py](file:///j:/Gutbasket/gutbasket-part-b/evaluate.py)).

---

## 2. Problem Statement

Sending the entire knowledge base in every LLM prompt wastes input tokens, increases per-request cost and latency, and scales poorly as product catalogs and policies grow. At the same time, customer-facing coffee support bots must strictly avoid giving medical advice (pregnancy, heart conditions, medications), handle angry customers politely, escalate order issues with an order number rather than inventing status updates, understand English and Hinglish queries, and gracefully redirect off-topic or unsupported questions.

---

## 3. Objectives

- Build a clean, modular Python 3.11+ baseline (`baseline.py`) that sends all 18 KB entries per request and records real provider token usage and latency.
- Reduce input tokens and per-1,000-question cost using Okapi BM25 + Hinglish-aware retrieval (`app/retrieval.py`), returning only the top 2–3 relevant entries.
- Enforce deterministic pre- and post-generation safety guardrails (`app/safety.py`).
- Evaluate both implementations across 15 curated questions (`eval/questions.txt` & `eval/expected.md`) without fabricating metrics.
- Deliver a responsive, coffee-themed Streamlit web application (`ui/streamlit_app.py`) backed directly by `optimized.py`.

---

## 4. Features

- **18-Entry Structured JSON Knowledge Base** ([kb/daily_brew_kb.json](file:///j:/Gutbasket/gutbasket-part-b/kb/daily_brew_kb.json)): Exact 5 core assignment entries (`DB-001`–`DB-005`) plus 13 clearly tagged fictional Daily Brew store policies (`DB-006`–`DB-018`).
- **Dual Affordable LLM Providers** ([app/llm.py](file:///j:/Gutbasket/gutbasket-part-b/app/llm.py)): Supports Google Gemini (`google-genai`, default `gemini-2.5-flash`) and Groq (`groq`, `llama-3.1-8b-instant`) with real token counts and `time.perf_counter()` latency.
- **Okapi BM25 + Hinglish Retrieval** ([app/retrieval.py](file:///j:/Gutbasket/gutbasket-part-b/app/retrieval.py)): Topic/keyword weighting, inflection normalization, `HINGLISH_SYNONYMS` expansion, strict `top_k` limit (2–3 entries), and low-relevance filtering.
- **Safety Guardrails** ([app/safety.py](file:///j:/Gutbasket/gutbasket-part-b/app/safety.py)): Medical/pregnancy/heart refusal with doctor recommendation, order-number + support escalation, angry customer empathy, off-topic redirect, and unavailable-info enforcement.
- **Coffee-Themed Streamlit UI** ([ui/streamlit_app.py](file:///j:/Gutbasket/gutbasket-part-b/ui/streamlit_app.py)): Dark espresso & cream styling, avatars, chat bubbles, Send/Clear Chat buttons, suggested questions, KB topic badges, sidebar metadata, and friendly error handling.
- **Automated Test Suite** (`tests/`): 54 pytest unit and `AppTest` UI integration tests.

---

## 5. Technology Stack

- **Language**: Python 3.11+ (tested on Python 3.12.6 on Windows)
- **LLM SDKs**: `google-genai` (Gemini), `groq` (Groq)
- **UI**: `streamlit` (`streamlit.testing.v1.AppTest` for UI tests)
- **Configuration**: `python-dotenv`
- **Testing**: `pytest`
- **Knowledge Base**: Validated UTF-8 JSON

---

## 6. Architecture Diagram

```mermaid
flowchart TD
    User["Customer (CLI / Streamlit UI)"] --> Entry{"Mode"}
    Entry -->|Baseline| Base["baseline.py (Full 18-Entry KB)"]
    Entry -->|Optimized| Opt["optimized.py -> app/chatbot.py"]

    Opt --> Ret["app/retrieval.py (BM25 + Hinglish Expansion, Top 2-3)"]
    Ret --> SafeIn["app/safety.py (Risk & Intent Classification)"]
    SafeIn --> Select["Select 0-3 KB Entries (Inject DB-003/DB-004 if needed)"]
    Select --> PromptOpt["app/prompts.py (Concise Grounded Prompt)"]

    Base --> PromptBase["app/prompts.py (All 18 KB Entries)"]

    PromptOpt --> LLM["app/llm.py (Gemini / Groq SDK + Latency)"]
    PromptBase --> LLM

    LLM --> SafeOut["app/safety.py (Post-Generation Guardrails)"]
    SafeOut --> Out["Answer + Real Tokens + Latency + KB Topics"]
```

---

## 7. Folder Structure

```text
gutbasket-part-b/
├── app/
│   ├── __init__.py
│   ├── chatbot.py       # 6-step optimized pipeline orchestrator
│   ├── config.py        # .env loading, validation, secret masking
│   ├── kb_loader.py     # JSON KB validation and prompt serializers
│   ├── llm.py           # Real Gemini & Groq API clients + token/latency capture
│   ├── prompts.py       # Baseline and optimized system/user prompt builders
│   ├── retrieval.py     # Okapi BM25 + Hinglish synonym retrieval (top 2-3)
│   └── safety.py        # Medical, order, angry, off-topic & missing-info guardrails
├── kb/
│   └── daily_brew_kb.json  # 18 Daily Brew KB entries (5 core + 13 demo policies)
├── eval/
│   ├── .gitkeep
│   ├── questions.txt    # Exact 15 evaluation questions
│   └── expected.md      # Rubric and expected answer points for Q1-Q15
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_baseline.py
│   ├── test_config_and_llm.py
│   ├── test_evaluate.py
│   ├── test_kb.py
│   ├── test_optimized.py
│   ├── test_retrieval.py
│   ├── test_safety.py
│   └── test_ui.py
├── ui/
│   ├── .gitkeep
│   └── streamlit_app.py # Daily Brew coffee-themed Streamlit UI
├── ai-logs/
│   ├── .gitkeep
│   ├── README.md
│   └── antigravity_session_transcript.jsonl  # Actual exported AI session transcript
├── baseline.py          # Part 1 baseline CLI & call_llm()
├── optimized.py         # Part 2 optimized CLI & call_llm()
├── evaluate.py          # Part 3 evaluation runner, cost calculator & --review CLI
├── evaluation_report.md # Part 3 comparison report (honest pending status until API run)
├── requirements.txt
├── .env.example
├── .gitignore
├── AGENTS.md
├── AI_NOTES.md
└── README.md
```

---

## 8. Installation Instructions (Windows)

```powershell
cd gutbasket-part-b
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 9. Environment Configuration

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Set your provider and API key in `.env` (never commit `.env`):
   - **Google Gemini (default)**:
     ```env
     LLM_PROVIDER=gemini
     GEMINI_API_KEY=your_actual_gemini_api_key
     GEMINI_MODEL=gemini-2.5-flash
     ```
   - **Groq (alternative)**:
     ```env
     LLM_PROVIDER=groq
     GROQ_API_KEY=your_actual_groq_api_key
     GROQ_MODEL=llama-3.1-8b-instant
     ```

---

## 10. How to Run `baseline.py`

```powershell
python baseline.py "How should I store cold brew?"
python baseline.py "How much caffeine is in cold brew?" --json
python baseline.py
```

---

## 11. How to Run `optimized.py`

```powershell
python optimized.py "Cold brew fridge mein kitne din rakh sakte hain?"
python optimized.py "How much caffeine is in cold brew?" --top-k 2 --json
python optimized.py
```

---

## 12. How to Launch Streamlit

```powershell
streamlit run ui/streamlit_app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`).

---

## 13. How to Run Evaluation

1. Execute all 15 questions from [eval/questions.txt](file:///j:/Gutbasket/gutbasket-part-b/eval/questions.txt) against both `baseline.py` and `optimized.py`:
   ```powershell
   python evaluate.py
   ```
   This saves `results_baseline.json`, `results_optimized.json`, and updates [evaluation_report.md](file:///j:/Gutbasket/gutbasket-part-b/evaluation_report.md) without auto-marking answers `Good`.
2. Grade each answer manually against [eval/expected.md](file:///j:/Gutbasket/gutbasket-part-b/eval/expected.md):
   ```powershell
   python evaluate.py --review
   ```

---

## 14. Actual Performance Comparison Table

> **Status (`2026-12-10`)**: Live API evaluation is **pending** because no `.env` API key (`GEMINI_API_KEY` or `GROQ_API_KEY`) is configured in this workspace. No fake token counts, latencies, or `Good` scores are reported. See [evaluation_report.md](file:///j:/Gutbasket/gutbasket-part-b/evaluation_report.md) for full details.

| Version | Avg input tokens | Avg output tokens | Cost/1000 questions | Avg latency | Good answers |
| --- | --- | --- | --- | --- | --- |
| Baseline | Pending live API run | Pending live API run | Pending live API run | Pending live API run | Pending live API run |
| Optimized | Pending live API run | Pending live API run | Pending live API run | Pending live API run | Pending live API run |

---

## 15. Cost Calculation Formula

$$\text{Cost per question (USD)} = \frac{(\text{Input tokens} \times \text{Input price per 1M}) + (\text{Output tokens} \times \text{Output price per 1M})}{1{,}000{,}000}$$

$$\text{Cost per 1,000 questions (INR)} = \text{Avg cost per question (USD)} \times 1{,}000 \times \text{USD\_TO\_INR}$$

Built-in pricing assumptions in [evaluate.py](file:///j:/Gutbasket/gutbasket-part-b/evaluate.py):
- `gemini-2.5-flash`: `$0.30` / 1M input tokens, `$2.50` / 1M output tokens
- `llama-3.1-8b-instant`: `$0.05` / 1M input tokens, `$0.08` / 1M output tokens
- Default conversion assumption: `1 USD = ₹85.00` (configurable via `--usd-to-inr`)

---

## 16. Testing Instructions

Run the complete test suite (54 unit and Streamlit `AppTest` integration tests with mocked LLM calls):

```powershell
python -m pytest -v
```

---

## 17. Limitations

- Live end-to-end API evaluation (`results_baseline.json`, `results_optimized.json`) has not yet been executed because no API key is configured in the environment.
- BM25 lexical retrieval + `HINGLISH_SYNONYMS` relies on normalized keywords rather than semantic embeddings; unseen Hinglish spellings or multi-intent questions beyond `top_k=3` may miss context.
- Single-turn stateless chat: `optimized.call_llm()` processes each question independently without multi-turn conversation memory.

---

## 18. Future Improvements

- Execute live evaluation (`python evaluate.py` and `--review`) with a configured Gemini/Groq key and log actual savings in `evaluation_report.md`.
- Add hybrid retrieval (BM25 + lightweight embeddings) and multi-turn conversation history truncation.
- Add response streaming in Streamlit and automated LLM-as-a-judge regression checks alongside human grading.

---

## 19. Dubai Expansion Bonus (Modular Multi-Market Design)

Daily Brew can expand to **Dubai (UAE)** without duplicating `app/chatbot.py`, `app/llm.py`, `app/safety.py`, or `ui/streamlit_app.py`:

1. **Country-Specific Configuration (`MARKET=AE` / `app/config.py`)**:
   - Add a `MarketConfig` dataclass loaded via `MARKET` env var (e.g., `IN` vs. `AE`) or a lightweight JSON profile (`config/markets/ae_dubai.json`) specifying `currency="AED"`, `free_shipping_threshold=75`, `shipping_fee=15`, `timezone="Asia/Dubai"`, `support_hours="9:00 AM–9:00 PM GST"`, and `supported_languages=("en", "ar")`.
2. **AED Currency & Localized Store Rules**:
   - Keep `kb/daily_brew_kb.json` split into a **shared core KB** (`STORAGE`, `BREWING`, `CAFFEINE`, `HEALTH-SAFETY`, `PRODUCTS-*`) and a **small market overlay** (`kb/markets/ae_dubai.json`) that overrides only region-specific entries (`ORDERS`, `SHIPPING-FEES`, `PAYMENTS` in AED / Apple Pay / Tabby / Card, `OFFERS-PROMO` in AED, `FAQ-SUPPORT-HOURS`). `kb_loader.py` merges `core + market_overlay` by `id`/`topic`, eliminating codebase duplication.
3. **Dubai Delivery Times**:
   - Market overlay `ORDERS` specifies UAE SLAs (e.g., chilled cold brew dispatched in 2–4 hours or next-day across Dubai, 1–3 business days across other Emirates) while keeping the exact order-number + support escalation rule.
4. **English & Arabic Customer Support**:
   - Update `tokenize_text()` in `app/retrieval.py` to accept Unicode Arabic script (`\w+` with Arabic diacritic normalization) plus a compact `ARABIC_SYNONYMS` dictionary (e.g., `تخزين` -> `storage`, `كافيين` -> `caffeine`, `طلب` -> `orders`, `حامل` -> `pregnancy`, `طبيب` -> `doctor`).
   - Extend `app/safety.py` regexes with Arabic medical/order/frustration keywords and update `OPTIMIZED_SYSTEM_PROMPT` in `app/prompts.py` to reply in the customer's language (English or Arabic) using the single shared pipeline.
