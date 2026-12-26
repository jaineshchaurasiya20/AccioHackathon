-- =============================================================================
-- Zippto Night Owl Intelligence — All 12 Mandatory Business Questions (DuckDB)
-- Definitions:
--   Night = 00:00 <= hour_ist < 04:00 (Asia/Kolkata)
--   Since launch = created_at_ist >= '2026-09-28 00:00:00'
--   Cleaned delivered orders only; refunds linked via base order_id
-- =============================================================================

-- Q1: Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders
FROM orders_delivered;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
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

-- Q3: Share of orders since launch that are night orders (%)
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;

-- Q4: Average order value (GMV) of night and day orders since launch
SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv_inr,
    ROUND(AVG(gmv - refund_amount), 2) AS avg_net_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;

-- Q5: On-time % (delivered <= promised minutes) for night and day since launch
SELECT
    period_type,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 4) AS on_time_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;

-- Q6: Contribution margin per order for night and day since launch (incl. full store-night calendar)
WITH night_cost_total AS (
    SELECT SUM(night_store_cost) AS total_fixed_night_cost FROM store_nights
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

-- Q7: City with most negative contribution margin per night order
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

-- Q8: Night repeat rate since launch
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

-- Q9: Refund rate (refunded GMV % of GMV) for night and day since launch
SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_gmv_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;

-- Q10: Duplicate order rows removed
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- Q11: Raw rows with timestamps stamped in UTC
SELECT
    COUNT(*) AS raw_total_rows,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS raw_utc_rows_z,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows_legacy_pos
FROM raw_orders;

-- Q12: Free-delivery experiment — night orders per assigned user & % lift (ITT)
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

