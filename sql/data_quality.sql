-- =============================================================================
-- Zippto Night Owl Intelligence — Data Quality Audit Queries (DuckDB)
-- =============================================================================

-- 1. Raw row count and exact vs order_id duplicates
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_id_rows
FROM raw_orders;

-- 2. UTC vs IST timestamp detection cross-check
SELECT
    source_system,
    (created_at LIKE '%Z') AS has_utc_z_suffix,
    COUNT(*) AS row_count
FROM raw_orders
GROUP BY 1, 2
ORDER BY 1, 2;

-- 3. City spelling inconsistency audit (raw vs canonical)
SELECT
    city_raw,
    city AS canonical_city,
    COUNT(*) AS row_count
FROM orders_clean_all
WHERE city_raw <> city
GROUP BY 1, 2
ORDER BY row_count DESC;

-- 4. Test / QA orders in raw dataset
SELECT
    is_test,
    status,
    COUNT(*) AS raw_rows
FROM raw_orders
GROUP BY 1, 2
ORDER BY 1, 2;

-- 5. Negative refund rows in raw dataset
SELECT
    COUNT(*) AS raw_refund_rows,
    SUM(CASE WHEN gmv < 0 THEN 1 ELSE 0 END) AS negative_gmv_rows,
    ROUND(-SUM(gmv), 2) AS total_raw_refund_magnitude_inr
FROM raw_orders
WHERE status = 'REFUNDED';

-- 6. Zero-order store-night calendar check
SELECT
    city,
    COUNT(*) AS store_nights,
    SUM(CASE WHEN is_zero_order_night THEN 1 ELSE 0 END) AS zero_order_nights,
    MIN(night_orders) AS min_orders_per_store_night,
    ROUND(AVG(night_orders), 2) AS avg_orders_per_store_night,
    MAX(night_orders) AS max_orders_per_store_night,
    ROUND(SUM(night_store_cost), 2) AS total_fixed_store_night_cost_inr
FROM store_nights
GROUP BY city
ORDER BY avg_orders_per_store_night DESC;

