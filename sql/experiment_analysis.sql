-- =============================================================================
-- Zippto Night Owl Intelligence — Experiment Analysis Queries (DuckDB)
-- =============================================================================

-- ITT Experiment Summary across all 42,000 assigned users
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN is_night_customer THEN 1 ELSE 0 END) AS night_converters,
    ROUND(100.0 * AVG(CASE WHEN is_night_customer THEN 1.0 ELSE 0.0 END), 3) AS night_conversion_pct,
    SUM(post_night_orders) AS total_night_orders,
    ROUND(AVG(post_night_orders), 5) AS night_orders_per_user,
    ROUND(AVG(post_day_orders), 5) AS day_orders_per_user,
    ROUND(AVG(post_orders), 5) AS total_orders_per_user,
    ROUND(AVG(post_gmv), 2) AS gmv_per_user_inr,
    ROUND(AVG(post_net_revenue), 2) AS net_rev_per_user_inr,
    ROUND(AVG(post_night_cm), 2) AS night_cm_per_user_inr,
    ROUND(AVG(post_cm), 2) AS total_cm_per_user_inr
FROM customers_enriched
GROUP BY experiment_group
ORDER BY experiment_group DESC;

-- Weekly night orders per assigned user (novelty check)
WITH grp_sizes AS (
    SELECT experiment_group, COUNT(*) AS users
    FROM experiment_assignment
    GROUP BY experiment_group
)
SELECT
    o.week_num,
    o.experiment_group,
    COUNT(*) AS night_orders,
    g.users AS assigned_users,
    ROUND(COUNT(*) * 1.0 / g.users, 5) AS night_orders_per_user,
    ROUND(SUM(o.contribution_margin), 2) AS total_night_cm_inr
FROM orders_delivered o
JOIN grp_sizes g USING (experiment_group)
WHERE o.since_launch = TRUE AND o.is_night = TRUE
GROUP BY o.week_num, o.experiment_group, g.users
ORDER BY o.week_num, o.experiment_group DESC;

