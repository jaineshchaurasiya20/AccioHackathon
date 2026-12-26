# Zippto Night Owl — 20-Minute Hackathon Walkthrough Guide

This guide prepares you to confidently walk evaluators through every technical decision, formula, and business finding.

## Recommended 20-Minute Flow

1. **Business Context & Answer First (2 min):** Open `01 · Executive Overview` and state the CFO decision clearly from `reports/cfo_memo.md`.
2. **Data Quality & Forensic Catches (4 min):** Open `02 · Data Quality Audit`. Highlight the **three non-obvious catches**:
   - Exact `drop_duplicates()` catches only **1,133** duplicates; deduplicating on `order_id` removes **3,702** (the other **2,569** differ in city spelling or UTC vs IST formatting, with **0** real conflicts after normalization).
   - Both `source_system = 'legacy_pos'` and trailing `'Z'` flag the exact same **102,224** raw UTC rows (0 disagreements). Converting UTC → IST (`Asia/Kolkata`) reclassifies **10,206** Day→Night and **7,504** Night→Day rows.
   - Every refund row is stamped **exactly 360 minutes (6 hours)** after its parent order! Linking by `base_order_id` prevents **4,303** refunds from crossing the Night/Day boundary and **33** refunds from crossing the Sep 28 launch boundary.
3. **All 12 Business Questions (2 min):** Open `03 · 12 Business Questions`. Show that every answer runs in DuckDB SQL and passes independent Python cross-validation (`12 / 12 PASS`).
4. **Unit Economics & Store-Night Calendar (3 min):** Open `04 · Unit Economics`. Walk through the exact `cost_sheet.json` formula:
   - `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`
   - Subtract hourly rider cost (`cost_rider_by_hour.csv`: ₹58 night, ₹42 shoulder, ₹34 day), packaging (₹7/order), and night store fixed cost (`₹2,300/store/night` across the exhaustive `16 × 56 = 896` store-night calendar = ₹2,060,800; verified `0` zero-order nights observed in this dataset while still structurally supporting them).
   - Explain why variable CM (before fixed store cost) is misleading versus fully loaded CM.
5. **Experiment Lab & Causal Inference (4 min):** Open `05 · Experiment Lab`. Cover:
   - **ITT denominator:** ALL 42,000 assigned users (21,098 `free_delivery` / 20,902 `control`), never converters only.
   - **Randomization check:** SRM χ² test, city distribution χ², pre-launch baseline balance (SMDs < 0.05).
   - **Inference:** Two-proportion z-tests for binary rates, Welch's t-tests + user-level bootstrap 95% CIs for skewed continuous outcomes, Benjamini-Hochberg FDR for secondary metrics, and user-clustered OLS SEs for order-level AOV/CM.
   - **Novelty effect:** Customer × week panel (336,000 rows) testing `treat × week_idx` with user-clustered SEs.
6. **Customer Selection Bias & 4-Week Forecast (2 min):**
   - Show pre-launch vs post-launch daytime ordering (DiD) to prove why correlation ≠ causation.
   - Show the strict 42-day train / 14-day temporal holdout forecast backtest (no random shuffling).
7. **Ask the Data & AI Judgment (2 min):** Run a quick query + demonstrate a blocked `DROP TABLE` query in `08 · Ask the Data`, then mention the real duplicate-audit bug caught during development (`reports/ai_judgment.md`).
8. **Automated Tests & Wrap-Up (1 min):** Run `pytest -v` in terminal to show all reconciliation invariants pass.

## Likely Evaluator Questions & Crisp Answers

- **Why didn't you subtract refunds from `net_revenue` in Q6?**
  We followed the exact `cost_sheet.json` note (`22% of (GMV - discount) + delivery fee`) as our primary metric, *and* transparently report the post-refund sensitivity (`22% of (GMV - refund - discount) + delivery fee`) and conservative full-refund-loss sensitivity side-by-side.
- **Why did you use `order_id` instead of `drop_duplicates()`?**
  Because cross-system ingestion created 2,569 pairs where the same order appeared once in `app` (IST, lowercase/variant city) and once in `legacy_pos` (UTC `'Z'`, canonical city). After normalization, 0 true conflicts remain.
- **How did you handle zero-order store-nights?**
  We explicitly cross-joined all 16 `night_enabled = True` stores with all 56 calendar nights (Sep 28–Nov 22 = 896 store-nights) and left-joined orders. In this dataset every store-night had ≥10 orders (min 10, max 66), so `zero_order_store_nights = 0`, and we have a pytest unit test using a synthetic dropped store to prove zero-order nights still incur ₹2,300/night.
- **Why user-clustered SEs for AOV and CM/order?**
  Because repeat customers contribute multiple correlated orders; ignoring clustering artificially shrinks standard errors and inflates false positives.
- **How do you ensure Ask the Data can't destroy data or hallucinate?**
  It executes against a read-only DuckDB connection, enforces strict regex + table allowlist validation (SELECT/WITH only, single statement, automatic LIMIT), and surfaces the exact SQL and result table for inspection.

