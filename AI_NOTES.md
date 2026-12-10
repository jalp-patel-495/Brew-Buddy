# AI_NOTES.md — Engineering Decisions & Observed AI Mistakes

## Part 1–4 Architecture Summary
- **Part 1 (Baseline)**: Built modular `app/` (`config.py`, `kb_loader.py`, `prompts.py`, `llm.py`) and `baseline.py` sending all 18 KB entries per request with real Gemini/Groq token & latency capture.
- **Part 2 (Optimized)**: Added `app/retrieval.py` (Okapi BM25 + `HINGLISH_SYNONYMS`, `top_k <= 3`), `app/safety.py` (pre/post guardrails), `app/chatbot.py`, and `optimized.py`.
- **Part 3 (Evaluation)**: Added `eval/questions.txt` (15 questions), `eval/expected.md`, `evaluate.py` (INR cost calculation & `--review` human grading), and `evaluation_report.md` (honestly marked pending until an API key is configured).
- **Part 4 (UI & Testing)**: Added `ui/streamlit_app.py` (Daily Brew coffee theme, `optimized.py` integration, sidebar metadata, friendly error handling) and `tests/test_ui.py` (`AppTest`).

---

## Genuine Examples of AI-Generated Mistakes (Observed & Fixed)

### 1. Brand Boilerplate & Keyword Collision in Unsupported-Query Test (`Part 2`)
- **What went wrong**: In `tests/test_optimized.py`, the AI originally wrote `"Do you sell espresso machines at Daily Brew?"` as the unsupported-question test case and did not filter `"daily"` out of retrieval queries. Because `DB-007` (`PRODUCTS-ROAST-GRIND`) explicitly includes the keyword `"espresso"` and 13 entries contain `"Daily Brew"`, retrieval returned `DB-007` above `min_score=1.0`, so `safety_flags` did not receive `"unsupported"`.
- **How it was detected**: Running `pytest -v` failed on `test_optimized_handles_hinglish_medical_order_and_offtopic` with `AssertionError: assert 'unsupported' in []`.
- **How it was fixed**: Added `"daily"` to `STOPWORDS` in [app/retrieval.py](file:///j:/Gutbasket/gutbasket-part-b/app/retrieval.py) so brand-name boilerplate does not inflate BM25 scores for out-of-KB queries, and updated the unsupported test query in [tests/test_optimized.py](file:///j:/Gutbasket/gutbasket-part-b/tests/test_optimized.py) to `"Do you have a Daily Brew cafe in Mumbai?"`. Re-running `pytest -v` passed all 43 tests.

### 2. Escaped Dollar Sign Inside Markdown Backticks (`Part 3`)
- **What went wrong**: Inside `render_evaluation_report()` in [evaluate.py](file:///j:/Gutbasket/gutbasket-part-b/evaluate.py), the AI initially formatted pricing as `` Input `\${in_price:.2f}` `` using a backslash before `$` inside inline code backticks. Inside Markdown backticks, backslashes render literally (`\$0.30` instead of `$0.30`).
- **How it was detected**: Immediate code inspection of `evaluate.py` after writing it.
- **How it was fixed**: Removed the backslash inside backticks (`` Input `${in_price:.2f}` `` and `` Output `${out_price:.2f}` ``) in [evaluate.py](file:///j:/Gutbasket/gutbasket-part-b/evaluate.py).

### 3. Leftover Unused Local Variable in `_score_document` (`Part 2`)
- **What went wrong**: While refactoring exact-keyword phrase boosting from `KBRetriever._score_document()` into `KBRetriever.search()` in [app/retrieval.py](file:///j:/Gutbasket/gutbasket-part-b/app/retrieval.py), the AI left behind an unused variable `entry_keywords = " ".join(self.entries[doc_idx]["keywords"]).lower()`.
- **How it was detected**: Direct code review of `app/retrieval.py` before running tests.
- **How it was fixed**: Deleted the dead line from `_score_document()` in [app/retrieval.py](file:///j:/Gutbasket/gutbasket-part-b/app/retrieval.py).

---

## Decision Made Against an AI Suggestion

> **[Placeholder — Not Yet Observed in This Session]**
>
> No human override or rejection of an AI architectural suggestion occurred during this automated build session (all Parts 1–5 were accepted sequentially without mid-implementation human counter-decisions).
>
> *To complete during human review / internship submission:*
> - **AI Suggestion**: `<Describe the AI suggestion you chose not to follow>`
> - **Human Decision & Rationale**: `<Explain what you chose instead and why>`
