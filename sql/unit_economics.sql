-- =============================================================================
-- Zippto Night Owl Intelligence — Unit Economics Queries (DuckDB)
-- =============================================================================

-- Hourly unit economics since launch
SELECT
    order_hour_ist AS hour_ist,
    hour_band,
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(net_revenue_gross), 2) AS net_rev_per_order,
    ROUND(AVG(rider_cost_per_order), 2) AS rider_cost_per_order,
    ROUND(AVG(packaging_cost), 2) AS packaging_per_order,
    ROUND(AVG(night_store_cost_alloc), 2) AS store_cost_per_order,
    ROUND(AVG(variable_cm), 2) AS variable_cm_per_order,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2, 3
ORDER BY hour_ist;

-- City x Period unit economics matrix since launch
SELECT
    city,
    period_type,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(net_revenue_gross), 2) AS net_revenue_inr,
    ROUND(SUM(rider_cost_per_order), 2) AS rider_cost_inr,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost_inr,
    ROUND(SUM(night_store_cost_alloc), 2) AS night_store_cost_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2
ORDER BY city, period_type DESC;

