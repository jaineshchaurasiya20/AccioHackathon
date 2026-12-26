# Zippto Night Owl — Answers to All 12 Business Questions

All metrics computed dynamically via DuckDB SQL on cleaned data and cross-validated in Python.

| # | Business Question | Answer | Validation |
|---:|---|---|---|
| 1 | How many delivered orders are there after cleaning (all 16 weeks)? | 316,981 delivered orders | PASS |
| 2 | What is the net GMV (GMV minus refunds) by city since launch? Rank the cities. | #1 Bengaluru: ₹32,123,771.74 | #2 Mumbai: ₹29,164,027.49 | #3 Gurugram: ₹17,017,372.66 | #4 Hyderabad: ₹16,815,852.52 | PASS |
| 3 | What share of orders since launch are night orders (%)? | 16.89% (29,343 of 173,726) | PASS |
| 4 | What is the average order value (GMV) of night orders and of day orders since launch? | Night: ₹475.08 | Day: ₹575.30 | PASS |
| 5 | What is the on-time % (delivered within the promised minutes) for night and for day orders since launch? | Night: 80.31% | Day: 66.58% | PASS |
| 6 | What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)? | Night: ₹-21.52/order | Day: ₹97.17/order | PASS |
| 7 | Which city has the most negative contribution margin per night order? | Hyderabad: ₹-52.14/night order (Total: ₹-263,896.17) | PASS |
| 8 | What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more? | 85.72% (7,687 of 8,968 customers) | PASS |
| 9 | What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch? | Night: 2.72% | Day: 1.81% | PASS |
| 10 | How many duplicate order rows did you remove? | 3,702 duplicate rows removed | PASS |
| 11 | How many raw rows have timestamps stamped in UTC? | 102,224 raw rows in UTC (30.04%) | PASS |
| 12 | Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift? | Free delivery: 0.7467 | Control: 0.6501 | Lift: +14.86% | PASS |

---

## Q1: How many delivered orders are there after cleaning (all 16 weeks)?

- **Answer:** 316,981 delivered orders
- **Validation:** PASS (SQL == Python)
- **Filters:** Deduplicated on order_id; is_test = FALSE; refunds separated; status = 'DELIVERED'; all 16 weeks (2026-08-03 to 2026-11-22 IST).
- **Assumptions:** Excludes duplicate rows (3,702), QA/test orders (900 dedup), refund rows (10,005 dedup), and cancelled orders (8,661 dedup).

Starting from 340,249 raw rows, removing 3,702 duplicate order_id rows, 900 deduplicated test/QA rows, 10,005 deduplicated refund rows (linked back to parent orders), and 8,661 deduplicated cancelled rows leaves exactly 316,981 delivered orders across all 16 weeks.

```sql
SELECT COUNT(*) AS delivered_orders
FROM orders_delivered;
```

## Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

- **Answer:** #1 Bengaluru: ₹32,123,771.74 | #2 Mumbai: ₹29,164,027.49 | #3 Gurugram: ₹17,017,372.66 | #4 Hyderabad: ₹16,815,852.52
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered orders; since_launch = TRUE (>= 2026-09-28 00:00 IST); refunds linked by base order_id.
- **Assumptions:** Refunds are linked to the original order's timestamp and city (preventing 33 refunds from shifting across the launch boundary).

Net GMV (GMV minus refunds linked via parent order_id) across the 8 post-launch weeks. Top city is Bengaluru at ₹32,123,771.74 and #4 is Hyderabad at ₹16,815,852.52.

```sql
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunds_inr,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr,
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;
```

## Q3: What share of orders since launch are night orders (%)?

- **Answer:** 16.89% (29,343 of 173,726)
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered orders; since_launch = TRUE (>= 2026-09-28 00:00 IST).
- **Assumptions:** Night = 00:00 <= hour_ist < 04:00 (IST normalized from mixed UTC/IST sources).

Night orders (00:00–04:00 IST) account for 16.89% of all delivered orders since launch. Correcting UTC timestamps from legacy_pos is essential here to avoid misclassifying evening/morning orders.

```sql
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;
```

## Q4: What is the average order value (GMV) of night orders and of day orders since launch?

- **Answer:** Night: ₹475.08 | Day: ₹575.30
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered orders; since_launch = TRUE.
- **Assumptions:** AOV uses gross order GMV (pre-refund, pre-discount) per delivered order as stated in questions.md.

Night orders carry a -17.42% average basket size difference versus day orders since launch (Night net GMV/order: ₹462.16; Day net GMV/order: ₹564.89).

```sql
SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv_inr,
    ROUND(AVG(gmv - refund_amount), 2) AS avg_net_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;
```

## Q5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?

- **Answer:** Night: 80.31% | Day: 66.58%
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered orders; since_launch = TRUE.
- **Assumptions:** On-time defined as delivered_minutes <= promised_minutes (inclusive of exact promise boundary).

Night orders achieve markedly higher SLA compliance largely due to lower road congestion and a 15-minute promised window (vs. 10 minutes during daytime).

```sql
SELECT
    period_type,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 4) AS on_time_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;
```

## Q6: What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

- **Answer:** Night: ₹-21.52/order | Day: ₹97.17/order
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered orders; since_launch = TRUE; exhaustive 16-store x 56-night calendar.
- **Assumptions:** Per cost_sheet.json: Net revenue = 0.22*(GMV - discount) + delivery_fee; Packaging = ₹7/order; Rider cost from cost_rider_by_hour.csv; Night store cost = ₹2,300/store/night across all 896 store-nights (0 zero-order nights observed).

Per cost_sheet.json, net revenue = 22%*(GMV - discount) + delivery fee. Night incurs ₹58 rider cost, ₹7 packaging, and ₹70.23/order allocated from ₹2,060,800 total store-night fixed cost. Post-refund sensitivity (22% of GMV - refund - discount): Night ₹-24.36, Day ₹94.88.

```sql
WITH night_cost_total AS (
    SELECT SUM(night_store_cost) AS total_fixed_night_cost
    FROM store_nights
),
period_totals AS (
    SELECT
        period_type,
        COUNT(*) AS orders,
        SUM(net_revenue_gross) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(net_revenue_after_refunds) AS net_rev_post_refund
    FROM orders_delivered
    WHERE since_launch = TRUE
    GROUP BY period_type
)
SELECT
    p.period_type,
    p.orders,
    ROUND(p.net_revenue / p.orders, 2) AS net_rev_per_order,
    ROUND(p.rider_cost / p.orders, 2) AS rider_cost_per_order,
    ROUND(p.packaging_cost / p.orders, 2) AS packaging_per_order,
    ROUND(CASE WHEN p.period_type = 'Night' THEN n.total_fixed_night_cost ELSE 0 END / p.orders, 2) AS night_store_cost_per_order,
    ROUND((p.net_revenue - p.rider_cost - p.packaging_cost - CASE WHEN p.period_type = 'Night' THEN n.total_fixed_night_cost ELSE 0 END) / p.orders, 2) AS cm_per_order_inr,
    ROUND((p.net_rev_post_refund - p.rider_cost - p.packaging_cost - CASE WHEN p.period_type = 'Night' THEN n.total_fixed_night_cost ELSE 0 END) / p.orders, 2) AS cm_per_order_post_refund_inr
FROM period_totals p
CROSS JOIN night_cost_total n
ORDER BY p.period_type DESC;
```

## Q7: Which city has the most negative contribution margin per night order?

- **Answer:** Hyderabad: ₹-52.14/night order (Total: ₹-263,896.17)
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered night orders; since_launch = TRUE; full store-night calendar per city (4 night-enabled stores x 56 nights = 224 store-nights per city).
- **Assumptions:** Uses the primary cost_sheet.json contribution margin formula including allocated fixed night store operating cost.

Hyderabad has the most negative unit contribution at night because its lower order density (5,061 night orders across 224 store-nights) inflates fixed store-night cost to ₹101.80/order.

```sql
WITH city_night_cost AS (
    SELECT city, SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
    GROUP BY city
),
city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue_gross) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND(c.total_night_store_cost / o.night_orders, 2) AS store_cost_per_order,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - c.total_night_store_cost, 2) AS total_night_cm_inr,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - c.total_night_store_cost) / o.night_orders, 2) AS cm_per_night_order_inr
FROM city_orders o
JOIN city_night_cost c USING (city)
ORDER BY cm_per_night_order_inr ASC;
```

## Q8: What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?

- **Answer:** 85.72% (7,687 of 8,968 customers)
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered night orders; since_launch = TRUE.
- **Assumptions:** Denominator = distinct customers with >= 1 delivered night order since launch.

More than 85.7% of night customers ordered two or more times during the 8-week launch window, indicating repeat late-night demand among early adopters.

```sql
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;
```

## Q9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?

- **Answer:** Night: 2.72% | Day: 1.81%
- **Validation:** PASS (SQL == Python)
- **Filters:** Cleaned delivered orders; since_launch = TRUE; refunds linked by base order_id.
- **Assumptions:** Refunded GMV is positive magnitude of REFUNDED rows matched to their original order's period_type and launch window.

Refunded GMV as % of gross GMV with refunds linked to the parent order's timestamp. Order-level refund incidence: Night 4.62%, Day 2.99%.

```sql
SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_gmv_pct,
    ROUND(100.0 * AVG(CASE WHEN is_refunded THEN 1.0 ELSE 0.0 END), 4) AS refund_order_rate_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;
```

## Q10: How many duplicate order rows did you remove?

- **Answer:** 3,702 duplicate rows removed
- **Validation:** PASS (SQL == Python)
- **Filters:** Raw orders.csv evaluated on business key `order_id`.
- **Assumptions:** Counts all excess rows beyond 1 row per unique order_id (includes 1,133 exact duplicates and 2,569 cross-system/spelling-variant duplicates that match identically after normalization).

Out of 340,249 raw rows, there are 336,547 unique order_ids. Using exact full-row dedup alone would have caught only 1,133 rows and left 2,569 cross-system/spelling-variant duplicates.

```sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;
```

## Q11: How many raw rows have timestamps stamped in UTC?

- **Answer:** 102,224 raw rows in UTC (30.04%)
- **Validation:** PASS (SQL == Python)
- **Filters:** Raw orders.csv before deduplication or test-order exclusion.
- **Assumptions:** UTC rows carry ISO-8601 trailing 'Z' AND originate from source_system = 'legacy_pos' (100% agreement between both markers).

Both indicators (ISO-8601 trailing 'Z' and source_system = 'legacy_pos') agree 100% across all raw rows with zero disagreements.

```sql
SELECT
    COUNT(*) AS raw_total_rows,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS raw_utc_rows_z,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows_legacy_pos,
    SUM(CASE WHEN created_at LIKE '%Z' OR source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows_union
FROM raw_orders;
```

## Q12: Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?

- **Answer:** Free delivery: 0.7467 | Control: 0.6501 | Lift: +14.86%
- **Validation:** PASS (SQL == Python)
- **Filters:** Intention-to-treat (ITT): ALL 42,000 assigned users in experiment_assignment (including non-converters).
- **Assumptions:** Numerator = cleaned delivered night orders since launch per group; Denominator = all assigned users in that group.

ITT denominator includes all 42,000 assigned users (21,098 free_delivery, 20,902 control). Free delivery generated a modest volume lift, evaluated statistically on the Experiment Lab page.

```sql
WITH user_night AS (
    SELECT
        e.experiment_group,
        e.customer_id,
        COALESCE(o.night_orders, 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN (
        SELECT customer_id, COUNT(*) AS night_orders
        FROM orders_delivered
        WHERE since_launch = TRUE AND is_night = TRUE
        GROUP BY customer_id
    ) o USING (customer_id)
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders * 1.0) AS night_orders_per_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    ROUND(g.night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(100.0 * (g.night_orders_per_user / (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'control') - 1.0), 4) AS lift_vs_control_pct
FROM grp g
ORDER BY g.experiment_group DESC;
```
