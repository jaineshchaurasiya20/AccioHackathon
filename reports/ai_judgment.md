# AI Judgment Report — Verification & Real Observed Errors

## Where AI Assisted
1. Drafting initial DuckDB SQL queries for all 12 business questions and window-function rankings.
2. Designing the modular architecture separating ingestion, cleaning, analytics, statistical inference, and UI.
3. Implementing the Streamlit dark-theme dashboard layout and Plotly visualizations.
4. Scaffolding unit tests and PDF report generation via ReportLab.

## How Every Output Was Verified
- **SQL vs Python cross-checks:** All 12 business questions run in DuckDB and are independently recomputed in pandas inside `src/analytics/questions.py` and verified by `pytest`.
- **Conservation & accounting invariants:** Automated tests assert `raw - dup - test - refund - cancelled = delivered`, `refund_raw == refund_linked`, `store_nights_cost == allocated_store_cost`, and `sum(city CM) == total CM`.
- **Raw-data forensic checks:** Every assumption (UTC marker agreement, duplicate conflict status, refund lag, experiment compliance) was verified directly against `data/orders.csv`.

## Genuine Errors Caught & Corrected During Development

### Error 1: Duplicate Classification Bug in `src/cleaning/duplicates.py`
- **What happened:** In the first version of `deduplicate_orders()`, the code computed `exact_raw_duplicate_rows` by excluding newly created columns *and also accidentally excluding `city_raw` and `created_at_raw`*. This ran `duplicated()` on the *normalized* `city` and `created_at` columns rather than the original raw columns.
- **What was wrong:** The audit JSON reported `exact_raw_duplicate_rows = 2,155` and `format_variant_duplicate_rows = 1,547` instead of the true raw values (`1,133` exact full-row duplicates and `2,569` cross-system/spelling-variant duplicates).
- **How it was discovered:** Cross-checking the pipeline's `cleaning_audit.json` output against the earlier raw forensic script output (`orders.duplicated().sum() == 1133`).
- **Fix applied:** Explicitly specified all 15 original raw columns (using `city_raw` and `created_at_raw`) in `duplicates.py`, rebuilt the warehouse, and added a pytest assertion checking `exact_raw_duplicate_rows + format_variant_duplicate_rows == duplicate_rows_removed`.

### Error 2: Slow Python Lambda inside Pandas `groupby().agg()`
- **What happened:** Initial `src/cleaning/validation.py` used Python lambda callbacks referencing `delivered.loc[s.index, "is_night"]` inside `groupby("customer_id").agg()` across 42,000 customers.
- **Impact:** Caused the cleaning pipeline to stall for minutes on a task that takes <1 second vectorized.
- **How it was discovered:** Profiling step timings during execution.
- **Fix applied:** Replaced lambdas with vectorized conditional columns (`.where()`) summed in C-level pandas aggregations. Total pipeline runtime dropped to ~35s including Parquet and DuckDB writes.

### Error 3: DuckDB `read_csv_auto()` Stripped Raw UTC `'Z'` Format
- **What happened:** When mirroring `data/orders.csv` into DuckDB table `raw_orders`, `read_csv_auto()` automatically inferred `created_at` as `TIMESTAMP WITH TIME ZONE`.
- **Impact:** Running Q11 (`WHERE created_at LIKE '%Z'`) raised a `BinderException` and would have masked the original raw string markers (`'Z'` vs naive IST).
- **How it was discovered:** Running `src/analytics/questions.py` against DuckDB during end-to-end validation.
- **Fix applied:** Explicitly passed `types={'created_at': 'VARCHAR', 'city': 'VARCHAR', 'order_id': 'VARCHAR'}` to `read_csv_auto()` in `src/cleaning/validation.py` so `raw_orders` faithfully preserves exact unmodified strings (`102,224` rows ending in `'Z'`, matching `102,224` `legacy_pos` rows).

### Analytical Guardrail: Avoiding the Refund Timestamp Trap
- Early naive analysis would filter `orders.csv` by `created_at` before handling `REFUNDED` rows. Our forensic check proved every single refund row is stamped **exactly 360 minutes (6 hours) after its parent order**, which would misattribute **4,303 refunds** between Night/Day and **33 refunds** across the launch boundary. Joining refunds strictly on `base_order_id` eliminated this error.
