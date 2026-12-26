# Zippto Night Owl Intelligence — Independent Adversarial Audit Report

**Audit Role:** Independent Senior Data Auditor, Statistical Reviewer & Hackathon Evaluator  
**Audit Date:** 26 December 2026  
**Methodology:** Every metric, cleaning rule, accounting line, statistical test, security guard, and report figure was recomputed **independently from raw files in `data/`** without importing `src/cleaning` or reading `data/processed/*` for ground-truth values.

---

## Executive Audit Verdict

**Overall Analytical Integrity: PASS (0.000000 drift across all 316,981 rows and 6 financial columns).**  
Three genuine **HIGH** / **MEDIUM** implementation & framing flaws were discovered and **fixed during this audit**, making the final submission defensible under aggressive live evaluation.

---

## Finding Register (Classified by Severity)

| ID | Severity | Area | Finding | Resolution Status |
|---|---|---|---|---|
| **F-01** | **HIGH** | Security (`src/ai/query_validator.py`, `src/ai/assistant.py`) | SQL validator allowed DuckDB quoted file-path replacement scans (`FROM 'data/orders.csv'`, `FROM "data/orders.csv"`), comma-join bypasses (`FROM orders_delivered, read_csv_auto(...)`), secret-leaking functions (`getenv('PATH')`, `current_setting(...)`), CTE shadowing of approved tables, unclamped `LIMIT 999999`, and flagged safe string literals (`SELECT 'UPDATE'`). Missing DuckDB `enable_external_access = false`. | **FIXED** — Hardened validator + comma-join parser + function/CTE/limit guards + DuckDB `enable_external_access = false` + regression tests added. |
| **F-02** | **HIGH** | Unit Economics / CFO Recommendation (`src/statistics/experiment.py`, `reports/cfo_memo.*`) | **Fixed-cost cross-subsidy bias in control-arm city profitability:** Earlier report cited Mumbai control as `+₹2.80/user` profitable using proportional order-share allocation of ₹515,200 fixed store cost. Because `free_delivery` placed +18.1% more orders, it absorbed >50% of fixed costs. Under **standalone 50/50 user-share fixed-cost allocation** (true ₹25-fee steady state), **Mumbai control is `-₹0.48/user`** (near breakeven, not clearly profitable), while **Bengaluru control remains clearly profitable (`+₹5.25/user`)**. Gurugram is `-₹30.09/user` and Hyderabad is `-₹28.27/user`. | **FIXED** — Added `control_cm_user_standalone` and `treat_cm_user_standalone` to `experiment.py`, updated `dashboard/experimentation.py`, `cfo_memo.md`, and `cfo_memo.pdf`. |
| **F-03** | **MEDIUM** | Report Consistency (`cfo_memo.md`, `analysis_report.md`, `answers_to_12_questions.md`) | Q12 lift `14.8550%` printed as **`+14.86%`** in Q12 vs **`+14.85%`** in `cfo_memo.md` and `analysis_report.md` (floating-point half-to-even rounding of `14.8549...%`). | **FIXED** — Standardized to `+14.86%` (`14.8550%`) across all reports and PDFs. |
| **F-04** | **MEDIUM** | Forecasting (`src/analytics/forecasting.py`) | Sum of independent city-level 4W forecasts (`14,346`) differs by `1.2%` from the top-down aggregate 4W forecast (`14,174`). Low Lag-7 autocorrelation (`0.210`) explains why `SimpleExpSmoothing` beats seasonal models and outputs flat weekly expectations (`3,543.6/wk`). Also Weeks 9–10 contain the launch novelty spike (`3,946`, `3,766`), slightly above steady state Weeks 12–16 (`3,538–3,637`). | **DOCUMENTED** — Known limitation; bottom-up vs top-down reconciliation and novelty-adjusted steady-state sensitivity should be noted in walkthrough. |
| **F-05** | **MEDIUM** | Dashboard UX (`dashboard/`) | Sidebar global filters apply dynamically to `01 · Executive Overview` and `04 · Unit Economics`, while canonical analytical pages (`03`, `05`, `06`, `07`) intentionally lock to full ITT / full-history windows. | **FIXED** — Added explicit scope notices in page hero subtitles on `05`, `06`, and `07` (`03` already stated this). |
| **F-06** | **LOW** | Statistics (`randomization.py`, `experiment.py`) | `Account Tenure at Launch` shows *p* = `0.0088` (`2.95`-day difference across N = 42,000), flagged `balanced=False` strictly by *p* < 0.05 even though **`|SMD| = 0.0255 < 0.05`** (practically balanced; tiny *p* driven by huge sample size). Q12 confirmed by non-parametric Mann-Whitney U (`p = 0.0160`) alongside Welch's t-test (`p = 1.66e-10`). | **DOCUMENTED** — Discussed explicitly in `final_walkthrough_qa.md`. |
| **F-07** | **LOW** | Dashboard / Reports (`src/statistics/experiment.py`) | Relative % lift on negative control baselines (`Night CM / Assigned User`: control `-₹5.41` → treat `-₹24.58`) printed `+354.64%`, which visually looks positive even though margin worsened 4.5×. Same for `Night CM / Order` (`+295.84%`). | **FIXED** — Relative % lift suppressed (`NaN` / `N/A (neg base)`) whenever control baseline ≤ 0. |
| **F-08** | **PASS** | Data Cleaning, Q1–Q11, Unit Economics, Refunds, Secrets, Deps | **Exact zero-diff parity (`0.000000`)** on all 316,981 rows and all 6 financial totals (`gmv`, `refund_amount`, `discount`, `delivery_fee`, `rider_cost_per_order`, `night_store_cost_alloc`). 0 hardcoded secrets, 0 hardcoded Windows paths in repo code, 0 missing packages in `requirements.txt`. | **PASS** |

---

## 1. Independent Data Cleaning Audit (All PASS)

| Check | Independent Raw Audit Result | Project Output | Status |
|---|---|---|---|
| Raw rows | 340,249 | 340,249 | **PASS** |
| Unique `order_id` | 336,547 (max multiplicity = 2) | 336,547 | **PASS** |
| Duplicate `order_id` rows removed | 3,702 (1,133 exact raw + 2,569 variant) | 3,702 | **PASS** |
| Conflicting duplicates post-normalization | **0** | **0** | **PASS** |
| Near-duplicate pairs (same cust, GMV, ≤60s, diff `order_id`) | **0** | — | **PASS** |
| UTC rows (`Z`, `T`, and `legacy_pos`) | 102,224 (0 disagreements; 0 offsets; 0 malformed) | 102,224 | **PASS** |
| City normalization (`store.city` & `rider.city` mismatches) | **0** (non-test `customer.city` mismatches: **0**) | **0** | **PASS** |
| Test orders (`is_test=True`, `T` prefix, `GMV=1.0`, not in `customers.csv`) | 917 raw / 900 dedup (**0** non-test GMV ≤ ₹10; min = ₹53.51) | 917 / 900 | **PASS** |
| Refund mapping (`-R`, neg GMV, 0 disc/fee, unique parent, DELIVERED) | 10,005 dedup (0 unmatched, 0 dup parents, exact 360.0-min lag) | 10,005 | **PASS** |
| Refunds crossing Night/Day / Launch boundary | 4,303 / 33 (naive refund rate would be **3.71%**, wrong!) | 4,303 / 33 | **PASS** |
| Night boundary check (00:00:00 / 04:00:00 / hour 4 / hour 5) | 1 / 0 / 0 / 0 delivered orders; 0 pre-launch night orders | 0 misclassified | **PASS** |
| Night-only store enforcement | 0 post-launch night orders at `night_enabled=False` stores | 0 | **PASS** |
| Conservation: `340,249 - 3,702 - 900 - 10,005 - 8,661` | **316,981** delivered orders (`diff = 0`) | **316,981** | **PASS** |

---

## 2. Independent Verification of All 12 Business Questions

Every question matches to the exact integer or penny (`< 0.01`):

- **Q1:** `316,981` delivered orders (**PASS**)
- **Q2:** #1 Bengaluru `₹32,123,771.74` · #2 Mumbai `₹29,164,027.49` · #3 Gurugram `₹17,017,372.66` · #4 Hyderabad `₹16,815,852.52` (**PASS**)
- **Q3:** `16.89%` (`16.8904%`, `29,343 / 173,726`) (**PASS**)
- **Q4:** Night `₹475.08` (`475.0760`) · Day `₹575.30` (`575.3008`) (**PASS**)
- **Q5:** Night `80.31%` (`80.3122%`) · Day `66.58%` (`66.5840%`) — *note: `< promised` strict alternative would be 71.66% / 55.63%* (**PASS**)
- **Q6:** Night `-₹21.52/order` (`-₹631,513.43`) · Day `₹97.17/order` (`₹14,030,313.76`) (**PASS** — fixed cost `₹2,060,800` counted strictly **once**)
- **Q7:** **Hyderabad** `-₹52.14/night order` (`-₹52.1431`, total `-₹263,896.17`); Gurugram close 2nd (`-₹50.65/order`, total `-₹265,379.95`) (**PASS**)
- **Q8:** `85.72%` (`7,687 / 8,968` night customers) (**PASS**)
- **Q9:** Night `2.72%` (`2.7188%`) · Day `1.81%` (`1.8104%`) *(naive unlinked refund rate would be 3.71% — avoided!)* (**PASS**)
- **Q10:** `3,702` duplicate rows removed (**PASS**)
- **Q11:** `102,224` raw UTC rows (`30.04%`) (**PASS**)
- **Q12:** Free delivery `0.746706` (`15,754 / 21,098`) · Control `0.650129` (`13,589 / 20,902`) · Lift **`+14.86%`** (`14.8550%`, Welch *t* = `6.3914`, *p* = `1.66e-10`; Mann-Whitney *p* = `0.0160`) (**PASS**)

---

## 3. Unit Economics & Fixed-Cost Allocation Audit

- Total night-enabled stores × calendar nights: `16 × 56 = 896` unique `(store_id, order_date_ist)` pairs (0 duplicates, 0 zero-order nights observed; min 10 orders, max 66).
- Fixed store cost reconciliation: `896 × ₹2,300 = ₹2,060,800.00` == `SUM(store_nights.night_store_cost)` == `SUM(orders_delivered.night_store_cost_alloc)` (`diff = 0.000000`).
- **Control vs. Treatment standalone profitability (F-02 audit table — ₹515,200 fixed cost split by assigned-user share):**

| City | Control Night Ord | Control Var CM/Ord | Control CM/User (Prop — biased) | **Control CM/User (Standalone User-Share)** | Treat CM/User (Standalone) |
|---|---:|---:|---:|---:|---:|
| **Bengaluru** | 4,731 | ₹61.83 | +₹7.09 | **+₹5.25** | -₹7.60 |
| **Mumbai** | 4,067 | ₹61.93 | +₹2.94 | **-₹0.48** | -₹12.75 |
| **Gurugram** | 2,385 | ₹61.08 | -₹23.40 | **-₹30.09** | -₹40.52 |
| **Hyderabad** | 2,406 | ₹63.28 | -₹24.84 | **-₹28.27** | -₹42.50 |

---

## 4. Experiment & Confounder Audit (All PASS)

- Population completeness: 42,000 assigned users, 0 unassigned orders, 1,666 zero-order users (16W), 4,420 zero-order users (post-launch) — all retained in ITT denominators.
- Pre-launch promo balance: Control `0.6176` vs Treatment `0.6129` promo orders/user (*p* = `0.5944`).
- `NIGHT15` promo usage across Weeks 9–16 stays steady at ~17–20% in **both** arms — ruling out promo confounding as the cause of the novelty decay!
- Novelty decay verified independently: W9 `+36.57%` → W10 `+27.19%` → W11 `+12.05%` → W12 `+14.42%` → W13 `+10.19%` → W14 `+12.51%` → W15 `+7.47%` → W16 **`-0.03%`** (`treat × week` slope `-0.003375`, *p* = `5.37e-14`).

---

## 5. Deployment & GitHub Readiness Status

- **Secrets & paths:** 0 API keys, tokens, or hardcoded Windows paths detected across source code.
- **Dependencies:** All 8 third-party imports covered in `requirements.txt`.
- **Large files:** `data/processed/zippto.duckdb` is `130.8 MB` (> GitHub's 100 MB limit) and is properly excluded by `.gitignore`. `data/orders.csv` is `35.2 MB` (verify redistribution terms before publishing).
- **External status:** Not yet pushed to GitHub or deployed to Streamlit Community Cloud (no remote URL/credentials supplied). Do not claim live deployment until verified in a browser.

---

## 6. Remaining Limitations

1. Only 8 weeks (56 days) of post-launch night history exist; monthly/annual seasonality cannot be estimated.
2. Fixed store-night shutdown savings assume dark-store staffing/utility costs can actually be exited in consolidated/paused stores.
3. Top-down forecast (`14,174`) vs bottom-up city sum (`14,346`) has a 1.2% reconciliation gap.
4. `Account Tenure` differs by 2.95 days (*p* = `0.0088`, `|SMD| = 0.0255`).
5. Static DuckDB warehouse (`130.8 MB`) builds on first cold start (~35–50s on Streamlit Cloud if not committed).

