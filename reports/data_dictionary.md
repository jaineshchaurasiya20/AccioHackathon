# Zippto Night Owl — Data Dictionary & Schema Reference

## Source Files (`data/`)

| File | Rows | Primary Key | Description |
|---|---:|---|---|
| `orders.csv` | 340,249 | `order_id` (raw has 3,702 duplicates) | 16 weeks of raw orders (2026-08-03 to 2026-11-22 IST) with mixed UTC/IST timestamps, city spelling variants, QA test rows, and negative refund rows. |
| `customers.csv` | 42,000 | `customer_id` | Customer dimension (`city`, `signup_date`). |
| `stores.csv` | 28 | `store_id` | Dark-store dimension (`city`, `night_enabled`; 4 night-enabled + 3 day-only per city). |
| `riders.csv` | 240 | `rider_id` | Rider dimension (`city`). |
| `experiment_assignment.csv` | 42,000 | `customer_id` | Randomized free-delivery assignment (`free_delivery` vs `control`, `assigned_at = 2026-09-28`). |
| `cost_sheet.json` | — | — | `gross_margin_on_goods = 0.22`, `packaging_cost_per_order = 7.0`, `night_store_cost_per_store_per_night_inr = 2300.0`. |
| `cost_rider_by_hour.csv` | 24 | `hour` | Hourly rider cost: ₹58 (00–03), ₹42 (04–05, 22–23), ₹34 (06–21). |

## Processed Warehouse Tables (`data/processed/zippto.duckdb`)

| Table | Purpose |
|---|---|
| `raw_orders` | Unmodified raw CSV mirror for reproducible data-quality auditing (Q10, Q11). |
| `orders_clean_all` | Deduplicated, non-test, city/IST-normalized orders (DELIVERED + CANCELLED) with linked `refund_amount`. |
| `orders_delivered` | Core analytical fact table (316,981 delivered orders) with full unit-economics columns. |
| `refunds` | Separated negative refund rows (10,005 dedup) linked via `base_order_id`. |
| `store_nights` | Exhaustive 16 × 56 = 896 night-enabled store × calendar-night table (handles 0-order nights). |
| `customers_enriched` | All 42,000 assigned users with pre-launch (W1–W8) and post-launch (W9–W16) order/GMV/CM aggregates for ITT inference. |

## Key Derived Fields (`orders_delivered`)

- `created_at_ist`: Normalized `Asia/Kolkata` timestamp (converted from UTC where `source_system = 'legacy_pos'` or trailing `'Z'`).
- `is_night`: `TRUE` if `0 <= order_hour_ist < 4`, else `FALSE`.
- `since_launch`: `TRUE` if `created_at_ist >= 2026-09-28 00:00:00` IST.
- `refund_amount`: Positive magnitude of linked `REFUNDED` row matched on parent `order_id`.
- `net_gmv`: `gmv - refund_amount`.
- `net_revenue_gross`: `0.22 * (gmv - discount) + delivery_fee` (authoritative `cost_sheet.json` formula).
- `net_revenue_after_refunds`: `0.22 * (gmv - refund_amount - discount) + delivery_fee` (sensitivity check).
- `night_store_cost_alloc`: Fixed ₹2,300 store-night cost divided by that store-night's delivered night orders.
- `variable_cm`: `net_revenue_gross - rider_cost_per_order - packaging_cost`.
- `contribution_margin`: `variable_cm - night_store_cost_alloc`.
