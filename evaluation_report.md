# Evaluation & Performance Report — Brew Buddy (Part 3)

- **Status**: **Pending live API execution** (no fake metrics or fabricated responses generated)
- **Verification Date**: `2026-12-10`
- **Target Models & Published Pricing Assumptions (USD per 1M tokens)**:
  - **Default (`gemini`)**: `gemini-2.5-flash` — Input `$0.30` / 1M tokens, Output `$2.50` / 1M tokens
  - **Alternative (`groq`)**: `llama-3.1-8b-instant` — Input `$0.05` / 1M tokens, Output `$0.08` / 1M tokens
  - **Currency Conversion Assumption**: `1 USD = ₹85.00 INR` (configurable via `--usd-to-inr` in [evaluate.py](file:///j:/Gutbasket/gutbasket-part-b/evaluate.py))
- **Cost Formula**:
  $$\text{Cost per question (USD)} = \frac{(\text{Input tokens} \times \text{Input price per 1M}) + (\text{Output tokens} \times \text{Output price per 1M})}{1{,}000{,}000}$$
  $$\text{Cost per 1,000 questions (INR)} = \text{Avg cost per question (USD)} \times 1{,}000 \times \text{USD\_TO\_INR}$$
- **Dataset**: 15 questions in [eval/questions.txt](file:///j:/Gutbasket/gutbasket-part-b/eval/questions.txt) paired with rubric [eval/expected.md](file:///j:/Gutbasket/gutbasket-part-b/eval/expected.md).

---

## Performance Comparison

| Version | Avg input tokens | Avg output tokens | Cost/1000 questions | Avg latency | Good answers |
| --- | --- | --- | --- | --- | --- |
| Baseline | Pending live API run | Pending live API run | Pending live API run | Pending live API run | Pending live API run |
| Optimized | Pending live API run | Pending live API run | Pending live API run | Pending live API run | Pending live API run |

- **Cost reduction percentage**: Pending live API run
- **Input token reduction**: Pending live API run

---

## Why Live Results Are Pending

During verification on `2026-12-10`:
1. No `.env` file, `GEMINI_API_KEY`, or `GROQ_API_KEY` was configured in the workspace environment.
2. Provider SDK packages (`google-genai`, `groq`) are not yet installed in the active Python environment.
3. Running `python evaluate.py` exited safely with status code `1` (`GEMINI_API_KEY is not set or still contains a placeholder value`) without generating fake `results_baseline.json` or `results_optimized.json`.

### Steps to Populate Actual Metrics
1. Install dependencies: `pip install -r requirements.txt`
2. Configure `.env` from `.env.example` with a valid `GEMINI_API_KEY` or `GROQ_API_KEY`.
3. Run both systems across all 15 questions:
   ```powershell
   python evaluate.py
   ```
4. Grade every answer manually against [eval/expected.md](file:///j:/Gutbasket/gutbasket-part-b/eval/expected.md) (answers are never auto-marked `Good`):
   ```powershell
   python evaluate.py --review
   ```
   This regenerates `results_baseline.json`, `results_optimized.json`, and this `evaluation_report.md` with measured averages, INR costs, reductions, and human-reviewed quality ratings.

---

## Answer Quality Comparison (Design & Expected Behavior)

- **Baseline ([baseline.py](file:///j:/Gutbasket/gutbasket-part-b/baseline.py))**: Sends all 18 KB entries (`DB-001`–`DB-018`) in every LLM call. Grounded answers rely solely on prompt instructions without deterministic pre-filtering or post-generation safety guardrails.
- **Optimized ([optimized.py](file:///j:/Gutbasket/gutbasket-part-b/optimized.py))**:
  - Uses BM25 + Hinglish synonym retrieval ([app/retrieval.py](file:///j:/Gutbasket/gutbasket-part-b/app/retrieval.py)) to send only the top 2–3 relevant KB entries (or 0 entries for off-topic queries like Q11 `"Who won the IPL?"`).
  - Uses [app/safety.py](file:///j:/Gutbasket/gutbasket-part-b/app/safety.py) to inject critical policy entries (`DB-003` for Q4/Q5 medical queries; `DB-004` for Q6/Q7/Q12 order escalation) within the 3-entry cap and enforces post-generation guardrails (doctor recommendation, order number + support escalation, polite empathy for angry tone, unavailable-info handling for Q13, off-topic redirection for Q11).

---

## Limitations

- Live token counts, latencies, INR costs, and `Good`/15 human grades cannot be reported until `evaluate.py` runs with an active API key.
- The evaluation suite covers 15 curated questions; unseen Hinglish spellings or multi-topic queries outside the top-3 BM25 results could require expanding `HINGLISH_SYNONYMS` or increasing `top_k`.
- Pricing calculations assume standard pay-as-you-go rates without context caching and depend on the configured USD-to-INR exchange rate (`85.00` default).
