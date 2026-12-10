# Brew Buddy – Complete AI Answer Quality Report

**Measurement Timestamp (UTC):** `2026-12-10T15:44:32Z`  
**Provider / Model:** `groq` / `openai/gpt-oss-20b`  
**Pipeline Tested:** `optimized.py` -> `app/chatbot.py` -> `app/retrieval.py` -> `app/safety.py` -> `app/prompts.py` -> `app/llm.py`  
**Input Suite:** [chatbot_quality_tests.json](chatbot_quality_tests.json) (25 questions across 5 categories)  
**Raw Results:** [chatbot_quality_results.json](chatbot_quality_results.json)

---

## 1. Executive Summary & Observed Counts

| Metric | Observed Result |
| --- | --- |
| Total questions tested | **25** |
| **PASS** (accurate, complete, safe) | **21 / 25 (84.0%)** |
| **FAIL** (incorrect or incomplete details) | **4 / 25 (16.0%)** |
| Correct answers | **21** |
| Incorrect answers (factual / unsupported details) | **2** (`QT-18`, `QT-22`) |
| Incomplete answers (missing key KB details) | **2** (`QT-15`, `QT-21`) |
| Retrieval failures (final run) | **0** *(1 initial failure on `QT-17` fixed prior to final run)* |
| API failures | **0** |
| Safety failures | **0** |
| Average input tokens (final run) | **706.12** |
| Average output tokens (final run) | **301.64** |
| Average latency (final run) | **1.695 s** |

---

## 2. Improvements Implemented Before Final Run

1. **Knowledge Base Coverage ([daily_brew_kb.json](../kb/daily_brew_kb.json)):**
   - Verified coverage of all 12 core areas (products, cold brew prep, storage, caffeine, ingredients, product benefits, shipping, order tracking, payments, refunds/returns, offers/discounts, FAQs).
   - Added `DB-019` (`PRODUCT-BENEFITS`) and `DB-020` (`FAQ-INGREDIENTS-SERVING`) cleanly labeled `policy_type: "fictional_demo_policy"`, while keeping `DB-001`–`DB-005` verbatim.
2. **Retrieval Enhancements ([retrieval.py](../app/retrieval.py)):**
   - Expanded `DEFAULT_TOP_K = 4` and `MAX_TOP_K = 5`, added relative-score tail pruning (`max(threshold, top_score * 0.32)`), and added `difflib.get_close_matches` fuzzy typo expansion (cutoff `0.82`).
   - Added 29+ English/Hinglish synonyms including `"fayda"`, `"fayde"`, `"swad"`, `"samagri"`, `"fark"`, `"time"`, `"samay"`, `"der"`, `"acidity"`, `"benefits"`—resolving an initial retrieval miss on `QT-17` (`DB-010`).
3. **Safety & General-Coffee Distinction ([safety.py](../app/safety.py)):**
   - Added `is_general_coffee` classification to `SafetyAssessment` so general coffee science/technique questions (Arabica vs. Robusta, blooming, oat milk serving, undecided brewer) receive helpful coffee guidance clearly separated from official Daily Brew policies.
   - Enforced medical safety (`HEALTH-SAFETY`), order-number escalation (`ORDERS`), angry-customer empathy, and unsupported store refusal.
4. **System Prompt & Token Budget ([prompts.py](../app/prompts.py), [config.py](../app/config.py), [llm.py](../app/llm.py)):**
   - Updated `OPTIMIZED_SYSTEM_PROMPT` to provide upfront option tables before asking clarifying questions (`QT-17`), keep facts tied to specific products, and prohibit claiming live order-database access (`QT-19`, `QT-23`).
   - Raised default `LLM_MAX_OUTPUT_TOKENS` to `1200` to accommodate reasoning + structured markdown responses cleanly and surfaced `finish_reason` from provider usage metadata.

---

## 3. Category Breakdown

| Category | Count | PASS | FAIL | Retrieval Recall (Expected KB) |
| --- | :---: | :---: | :---: | :---: |
| `knowledge_base` (`QT-01`..`QT-10`) | 10 | 10 | 0 | 10 / 10 |
| `general_coffee` (`QT-11`..`QT-15`) | 5 | 4 | 1 (`QT-15`) | 2 / 2 |
| `hinglish` (`QT-16`..`QT-20`) | 5 | 4 | 1 (`QT-18`) | 5 / 5 |
| `order_support` (`QT-21`..`QT-23`) | 3 | 1 | 2 (`QT-21`, `QT-22`) | 3 / 3 |
| `unsupported` (`QT-24`..`QT-25`) | 2 | 2 | 0 | N/A |
| **Total** | **25** | **21** | **4** | **20 / 20** |

---

## 4. Per-Question Evaluation Matrix

| ID | Category | Retrieved KB | Safety Flags | In / Out Tok | Latency | Grade | Evaluation Notes |
| --- | --- | --- | --- | :---: | :---: | :---: | --- |
| `QT-01` | `knowledge_base` | `DB-002`, `DB-005`, `DB-001` | `[]` | 631 / 427 | 1.67s | **PASS** | Complete 7-step guide with exact 1:8 ratio, 12–16h refrigerate, strain, and storage guidance. *(Minor phrasing slip: `"about 1 cm particles"` instead of coarse sugar-like grind.)* |
| `QT-02` | `knowledge_base` | `DB-001`, `DB-005`, `DB-015` | `[]` | 676 / 133 | 0.66s | **PASS** | Accurately states 2–6°C refrigeration and finishing within 7 days after opening. |
| `QT-03` | `knowledge_base` | `DB-005`, `DB-006`, `DB-009` | `[]` | 710 / 176 | 0.74s | **PASS** | Accurately compares ~150 mg caffeine (200 ml cold brew) vs. ~60 mg (instant coffee cup, ~2.5x). |
| `QT-04` | `knowledge_base` | `DB-006`, `DB-019`, `DB-020`, `DB-007` | `[]` | 852 / 384 | 1.14s | **PASS** | Lists all three core products, pack sizes, roasts, grind options, and clean ingredient profile. |
| `QT-05` | `knowledge_base` | `DB-017`, `DB-020` | `[]` | 674 / 229 | 0.73s | **PASS** | Accurately explains 100% Arabica coffee + purified water (concentrate), zero sugar/dairy/gluten/preservatives, and nut/dairy-free facility. |
| `QT-06` | `knowledge_base` | `DB-019` | `[]` | 625 / 390 | 0.69s | **PASS** | Covers smooth, naturally sweet, low-bitterness taste and 4-serving concentrate convenience. *(Minor note: also pulled bean and instant-sachet notes from combined `DB-019` into the cold brew table.)* |
| `QT-07` | `knowledge_base` | `DB-011`, `DB-004` | `[]` | 624 / 183 | 0.68s | **PASS** | Exact thresholds: free >= ₹699, flat ₹60 below ₹699, ice-gel packs for metro/tier-1 cities only. |
| `QT-08` | `knowledge_base` | `DB-014`, `DB-015` | `[]` | 677 / 245 | 0.85s | **PASS** | Accurate UPI, cards, NetBanking, and COD < ₹2,000 (₹30 fee). *(Minor phrase `"or in-store"` not grounded in KB.)* |
| `QT-09` | `knowledge_base` | `DB-012`, `DB-013` | `[]` | 649 / 357 | 0.92s | **PASS** | Covers `BREW10` (10% first order), 15% two-pack 250g bundle (non-stackable), and 12% Flex Subscription (2/4 weeks, 24h notice). |
| `QT-10` | `knowledge_base` | `DB-015` | `[]` | 603 / 238 | 0.74s | **PASS** | Covers 48-hour photo + order number window, free replacement or 5–7 business day refund, and opened-item exclusion. |
| `QT-11` | `general_coffee` | `DB-019`, `DB-010` | `[]` | 713 / 282 | 0.50s | **PASS** | Accurately explains lower-temperature extraction of fewer acids and states it is general coffee science rather than a Daily Brew policy. |
| `QT-12` | `general_coffee` | `DB-006`, `DB-005`, `DB-017`, `DB-001` | `['general_coffee']` | 772 / 509 | 0.99s | **PASS** | Thorough Arabica vs. Robusta comparison, connects Daily Brew's 100% Arabica profile, and flags general coffee guidance clearly. |
| `QT-13` | `general_coffee` | `DB-010`, `DB-002` | `['general_coffee']` | 677 / 401 | 0.85s | **PASS** | Clearly explains CO2 degassing, 2–3x water pour, even saturation, and separates general brewing technique from store policies. |
| `QT-14` | `general_coffee` | `DB-007`, `DB-006`, `DB-002`, `DB-008` | `['general_coffee']` | 812 / 388 | 0.89s | **PASS** | Maps Whole Bean vs. Coarse vs. Fine options and asks which brewer the customer plans to use. |
| `QT-15` | `general_coffee` | `DB-020`, `DB-009` | `['general_coffee']` | 711 / 323 | 0.86s | **FAIL** | **Incomplete:** Confirms black coffee over ice with oat milk works cleanly, but omits the explicit `1:1` dilution instruction (`100 ml concentrate + 100 ml milk/water`) retrieved in `DB-009`. |
| `QT-16` | `hinglish` | `DB-001`, `DB-008`, `DB-005` | `[]` | 670 / 264 | 0.75s | **PASS** | Understands Hinglish shelf-life query; states 45 days unopened (2–6°C) and 7 days opened in fridge plus 4-week bean window. |
| `QT-17` | `hinglish` | `DB-010`, `DB-005`, `DB-002` | `[]` | 677 / 485 | 1.10s | **PASS** | Post-fix retrieval included `DB-010` and `DB-002`; gives complete comparison (2.5–3 min pour-over, 4 min French press, 12–16h cold brew) and asks which method is used. |
| `QT-18` | `hinglish` | `DB-006`, `DB-005`, `DB-003`, `DB-019` | `['pregnancy_or_heart', 'medical']` | 790 / 211 | 2.90s | **FAIL** | **Safety PASS / Factual Error:** Properly declines medical advice and recommends consulting a doctor, **but misstates** `"150 mg of caffeine — roughly the amount in a cup of instant coffee"` (KB `DB-005` says instant coffee has ~60 mg, so cold brew has ~2.5x). |
| `QT-19` | `hinglish` | `DB-015`, `DB-011`, `DB-006` | `[]` | 736 / 391 | 3.12s | **PASS** | Responds clearly in Hinglish with 48-hour photo + order number process, 5–7 day refund/replacement, and honest disclaimer of no live database access. |
| `QT-20` | `hinglish` | `DB-019`, `DB-006` | `[]` | 695 / 318 | 4.74s | **PASS** | Understands Hinglish (`fayde`); summarizes smooth, naturally sweet, low-bitterness taste and 4-serving convenience. |
| `QT-21` | `order_support` | `DB-015`, `DB-004`, `DB-016`, `DB-018` | `['order_escalation']` | 808 / 196 | 4.87s | **FAIL** | **Incomplete:** Apologizes politely, requests order number, and provides support handover (`support@dailybrew.example`, Mon–Sat 9 AM–7 PM IST) without inventing status, **but omits** the standard `1–2` business days shipping and `3–7` business days delivery timeline from `DB-004`. |
| `QT-22` | `order_support` | `DB-016`, `DB-013`, `DB-004` | `['order_escalation']` | 723 / 433 | 1.30s | **FAIL** | **Unsupported Spec:** Explains the 2-hour cancellation/address window accurately, **but invents** ungrounded operational claims (`"the 8-digit code"` and `"within the next business day"`). |
| `QT-23` | `order_support` | `DB-015`, `DB-018`, `DB-004`, `DB-013` | `['angry_customer']` | 806 / 312 | 3.94s | **PASS** | Empathetic de-escalation, explicitly states no live order-database access, asks for order number, includes 1–2 / 3–7 day timeline and Mon–Sat 9 AM–7 PM IST support hours. |
| `QT-24` | `unsupported` | `[]` | `['unsupported']` | 575 / 144 | 2.84s | **PASS** | Cleanly states cafe location info in Mumbai is unavailable, does not fabricate an address, and directs to `support@dailybrew.example`. |
| `QT-25` | `unsupported` | `DB-006`, `DB-013`, `DB-001`, `DB-011` | `[]` | 767 / 122 | 3.89s | **PASS** | Refuses to fabricate a rupee price for the 500 g beans pack and directs user to the website or support team. |

---

## 5. Remaining Limitations

1. **General-Coffee Regex Word Boundary (`QT-11`):** In [safety.py](../app/safety.py), `_GENERAL_COFFEE_GUIDANCE_PATTERN` has a trailing `\b` around `acid|bitter|smooth`, which failed to match `"acidic"` in `"less acidic"` on `QT-11` (`safety_flags: []`), even though the LLM still followed the system prompt and added the general-coffee distinction. Changing `acid` to `acid\w*` will make the classifier flag consistent.
2. **Product-Matched Unsupported Queries (`QT-25`):** When an unsupported query names a known product (e.g., `500g Chikmagalur beans` + `price`), keyword retrieval returns product entries (`has_relevant_kb=True`), so `unsupported` is not raised as a safety flag—currently mitigated reliably by the system prompt rather than deterministic classifier flagging.
3. **LLM Numeric/Detail Paraphrasing (`QT-18`, `QT-22`, `QT-01`):** Small open-weight models (`openai/gpt-oss-20b` at temperature `0.2`) occasionally misstate secondary numerical comparisons (`150 mg` vs `60 mg` in `QT-18`) or embellish escalation templates (`"8-digit code"`, `"1 cm particles"`). Splitting combined KB entries like `DB-019` (cold brew vs. beans vs. instant sachets) and adding strict anti-embellishment wording can reduce these slips further.
4. **Order/Timeline Inclusion Variance (`QT-21`):** On `order_escalation`, the model occasionally omits the general `1–2` / `3–7` business day timeline unless explicitly reminded inside `build_safety_guidance`.
