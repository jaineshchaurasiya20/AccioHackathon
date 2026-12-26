"""Deterministic intent-to-SQL router covering core business, experiment, and unit-economics questions."""

from typing import Dict, Any, Optional, List

INTENT_LIBRARY: List[Dict[str, Any]] = [
    {
        "id": "night_profitability",
        "title": "Are night orders profitable?",
        "keywords": ["profitable", "making money", "losing money", "profit", "burn", "night contribution", "cm per order", "margin"],
        "exclude_keywords": ["city", "hour", "worst", "most negative", "experiment", "free delivery"],
        "sql": """WITH night_cost AS (
    SELECT SUM(night_store_cost) AS total_fixed_night_cost FROM store_nights
),
agg AS (
    SELECT
        period_type,
        COUNT(*) AS orders,
        ROUND(SUM(gmv), 2) AS gross_gmv,
        ROUND(SUM(net_revenue_gross), 2) AS net_revenue,
        ROUND(SUM(rider_cost_per_order), 2) AS rider_cost,
        ROUND(SUM(packaging_cost), 2) AS packaging_cost
    FROM orders_delivered
    WHERE since_launch = TRUE
    GROUP BY period_type
)
SELECT
    a.period_type,
    a.orders,
    a.net_revenue,
    a.rider_cost,
    a.packaging_cost,
    CASE WHEN a.period_type = 'Night' THEN n.total_fixed_night_cost ELSE 0 END AS night_store_cost,
    ROUND(a.net_revenue - a.rider_cost - a.packaging_cost - CASE WHEN a.period_type = 'Night' THEN n.total_fixed_night_cost ELSE 0 END, 2) AS total_cm_inr,
    ROUND((a.net_revenue - a.rider_cost - a.packaging_cost - CASE WHEN a.period_type = 'Night' THEN n.total_fixed_night_cost ELSE 0 END) / a.orders, 2) AS cm_per_order_inr
FROM agg a CROSS JOIN night_cost n
ORDER BY a.period_type DESC;""",
    },
    {
        "id": "city_night_loss",
        "title": "Which city loses the most money at night?",
        "keywords": ["city", "loses", "worst", "most negative", "burn", "loss", "bengaluru", "mumbai", "gurugram", "hyderabad"],
        "exclude_keywords": ["forecast", "next month", "experiment"],
        "sql": """WITH city_fixed AS (
    SELECT city, SUM(night_store_cost) AS night_store_cost
    FROM store_nights
    GROUP BY city
),
city_ord AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
        ROUND(SUM(net_revenue_gross), 2) AS net_revenue,
        ROUND(SUM(rider_cost_per_order), 2) AS rider_cost,
        ROUND(SUM(packaging_cost), 2) AS packaging_cost
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    o.net_gmv,
    ROUND(f.night_store_cost / o.night_orders, 2) AS store_cost_per_order,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - f.night_store_cost, 2) AS total_night_cm_inr,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - f.night_store_cost) / o.night_orders, 2) AS cm_per_night_order_inr
FROM city_ord o JOIN city_fixed f USING (city)
ORDER BY cm_per_night_order_inr ASC;""",
    },
    {
        "id": "free_delivery_impact",
        "title": "What is the impact of free delivery?",
        "keywords": ["free delivery", "experiment", "lift", "control", "waiver", "a/b", "treatment"],
        "exclude_keywords": ["week"],
        "sql": """WITH user_stats AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(post_night_orders) AS night_orders,
        ROUND(AVG(post_night_orders), 4) AS night_orders_per_user,
        ROUND(AVG(CASE WHEN is_night_customer THEN 100.0 ELSE 0.0 END), 2) AS night_conversion_pct,
        ROUND(AVG(post_day_orders), 4) AS day_orders_per_user,
        ROUND(AVG(post_cm), 2) AS total_cm_per_user,
        ROUND(AVG(post_night_cm), 2) AS night_cm_per_user
    FROM customers_enriched
    GROUP BY experiment_group
)
SELECT * FROM user_stats ORDER BY experiment_group DESC;""",
    },
    {
        "id": "daytime_behavior",
        "title": "Did night customers also increase their daytime purchases?",
        "keywords": ["daytime", "day order", "both", "habit", "spillover", "night customer", "cross-over"],
        "exclude_keywords": [],
        "sql": """SELECT
    CASE WHEN is_night_customer THEN 'Night Customers (>=1 night order)' ELSE 'Non-Night Customers (0 night orders)' END AS segment,
    COUNT(*) AS users,
    ROUND(AVG(pre_orders - pre_night_orders), 3) AS pre_day_orders_per_user,
    ROUND(AVG(post_day_orders), 3) AS post_day_orders_per_user,
    ROUND(AVG(post_day_orders - (pre_orders - pre_night_orders)), 3) AS change_in_day_orders,
    ROUND(AVG(post_gmv), 2) AS post_total_gmv_per_user
FROM customers_enriched
GROUP BY is_night_customer
ORDER BY is_night_customer DESC;""",
    },
    {
        "id": "best_hour_margin",
        "title": "Which hour has the highest contribution margin?",
        "keywords": ["hour", "highest", "best hour", "peak", "time of day", "hourly"],
        "exclude_keywords": [],
        "sql": """SELECT
    order_hour_ist AS hour_ist,
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_inr,
    ROUND(AVG(net_revenue_gross), 2) AS net_rev_per_order,
    ROUND(AVG(rider_cost_per_order), 2) AS rider_cost_per_order,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY order_hour_ist, period_type
ORDER BY cm_per_order_inr DESC
LIMIT 24;""",
    },
    {
        "id": "refund_analysis",
        "title": "How do refund rates compare between night and day?",
        "keywords": ["refund", "return", "negative", "refunded"],
        "exclude_keywords": [],
        "sql": """SELECT
    period_type,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_refunded THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_gmv_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;""",
    },
    {
        "id": "ontime_sla",
        "title": "How does on-time delivery SLA compare night vs day?",
        "keywords": ["on-time", "on time", "sla", "late", "delivery time", "minutes", "fast"],
        "exclude_keywords": [],
        "sql": """SELECT
    city,
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY city, period_type
ORDER BY city, period_type DESC;""",
    },
    {
        "id": "repeat_rate",
        "title": "What is the night repeat rate by city?",
        "keywords": ["repeat", "retention", "loyalty", "2 or more", "coming back"],
        "exclude_keywords": [],
        "sql": """SELECT
    city,
    COUNT(*) AS night_customers,
    SUM(CASE WHEN is_night_repeat THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN is_night_repeat THEN 1.0 ELSE 0.0 END) / COUNT(*), 2) AS night_repeat_rate_pct,
    ROUND(AVG(post_night_orders), 2) AS avg_night_orders_per_converter
FROM customers_enriched
WHERE is_night_customer = TRUE
GROUP BY city
ORDER BY night_repeat_rate_pct DESC;""",
    },
    {
        "id": "weekly_trend",
        "title": "How did weekly night orders and free-delivery lift trend?",
        "keywords": ["week", "trend", "novelty", "over time", "weekly"],
        "exclude_keywords": ["forecast", "next month"],
        "sql": """SELECT
    week_num,
    MIN(order_date_ist) AS week_start,
    COUNT(*) AS night_orders,
    SUM(CASE WHEN experiment_group = 'free_delivery' THEN 1 ELSE 0 END) AS free_del_orders,
    SUM(CASE WHEN experiment_group = 'control' THEN 1 ELSE 0 END) AS control_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(contribution_margin), 2) AS night_cm_inr,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order_inr
FROM orders_delivered
WHERE since_launch = TRUE AND is_night = TRUE
GROUP BY week_num
ORDER BY week_num;""",
    },
    {
        "id": "forecast_question",
        "title": "What is the expected night demand next month?",
        "keywords": ["forecast", "next month", "next 4 weeks", "predict", "expected night demand", "future"],
        "exclude_keywords": [],
        "sql": """SELECT
    week_num,
    MIN(order_date_ist) AS week_start,
    COUNT(*) AS actual_night_orders,
    ROUND(AVG(SUM(1)) OVER (ORDER BY week_num ROWS BETWEEN 3 PRECEDING AND CURRENT ROW), 1) AS trailing_4w_avg_placeholder
FROM orders_delivered
WHERE since_launch = TRUE AND is_night = TRUE
GROUP BY week_num
ORDER BY week_num;""",
        "is_forecast_redirect": True,
    },
    {
        "id": "data_quality_summary",
        "title": "What data quality issues were cleaned?",
        "keywords": ["duplicate", "utc", "timezone", "clean", "test order", "city spelling", "data quality"],
        "exclude_keywords": [],
        "sql": """SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows,
    SUM(CASE WHEN is_test = TRUE THEN 1 ELSE 0 END) AS raw_test_rows,
    SUM(CASE WHEN status = 'REFUNDED' THEN 1 ELSE 0 END) AS raw_refund_rows
FROM raw_orders;""",
    },
]


def match_intent(question: str) -> Optional[Dict[str, Any]]:
    """Find the best matching analytical SQL template for a natural-language question."""
    q = question.lower().strip()
    if not q:
        return None
    best = None
    best_score = 0
    for item in INTENT_LIBRARY:
        if any(ex in q for ex in item.get("exclude_keywords", [])):
            continue
        score = sum(2 if " " in kw else 1 for kw in item["keywords"] if kw in q)
        if score > best_score:
            best_score = score
            best = item
    return best if best_score > 0 else None

