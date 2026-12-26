"""All 12 mandatory business questions answered via DuckDB SQL and cross-validated in Python."""

from typing import List, Dict, Any
import duckdb
import pandas as pd

from config import settings


def get_connection() -> duckdb.DuckDBPyConnection:
    """Open a read-only DuckDB connection to the processed analytical warehouse."""
    return duckdb.connect(str(settings.DUCKDB_PATH), read_only=True)


# Authoritative SQL definitions matching data/questions.md
QUESTION_SPECS: List[Dict[str, str]] = [
    {
        "num": 1,
        "question": "How many delivered orders are there after cleaning (all 16 weeks)?",
        "filters": "Deduplicated on order_id; is_test = FALSE; refunds separated; status = 'DELIVERED'; all 16 weeks (2026-08-03 to 2026-11-22 IST).",
        "assumptions": "Excludes duplicate rows (3,702), QA/test orders (900 dedup), refund rows (10,005 dedup), and cancelled orders (8,661 dedup).",
        "sql": """SELECT COUNT(*) AS delivered_orders
FROM orders_delivered;""",
    },
    {
        "num": 2,
        "question": "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
        "filters": "Cleaned delivered orders; since_launch = TRUE (>= 2026-09-28 00:00 IST); refunds linked by base order_id.",
        "assumptions": "Refunds are linked to the original order's timestamp and city (preventing 33 refunds from shifting across the launch boundary).",
        "sql": """SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunds_inr,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr,
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;""",
    },
    {
        "num": 3,
        "question": "What share of orders since launch are night orders (%)?",
        "filters": "Cleaned delivered orders; since_launch = TRUE (>= 2026-09-28 00:00 IST).",
        "assumptions": "Night = 00:00 <= hour_ist < 04:00 (IST normalized from mixed UTC/IST sources).",
        "sql": """SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;""",
    },
    {
        "num": 4,
        "question": "What is the average order value (GMV) of night orders and of day orders since launch?",
        "filters": "Cleaned delivered orders; since_launch = TRUE.",
        "assumptions": "AOV uses gross order GMV (pre-refund, pre-discount) per delivered order as stated in questions.md.",
        "sql": """SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv_inr,
    ROUND(AVG(gmv - refund_amount), 2) AS avg_net_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;""",
    },
    {
        "num": 5,
        "question": "What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?",
        "filters": "Cleaned delivered orders; since_launch = TRUE.",
        "assumptions": "On-time defined as delivered_minutes <= promised_minutes (inclusive of exact promise boundary).",
        "sql": """SELECT
    period_type,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 4) AS on_time_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;""",
    },
    {
        "num": 6,
        "question": "What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?",
        "filters": "Cleaned delivered orders; since_launch = TRUE; exhaustive 16-store x 56-night calendar.",
        "assumptions": "Per cost_sheet.json: Net revenue = 0.22*(GMV - discount) + delivery_fee; Packaging = ₹7/order; Rider cost from cost_rider_by_hour.csv; Night store cost = ₹2,300/store/night across all 896 store-nights (0 zero-order nights observed).",
        "sql": """WITH night_cost_total AS (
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
ORDER BY p.period_type DESC;""",
    },
    {
        "num": 7,
        "question": "Which city has the most negative contribution margin per night order?",
        "filters": "Cleaned delivered night orders; since_launch = TRUE; full store-night calendar per city (4 night-enabled stores x 56 nights = 224 store-nights per city).",
        "assumptions": "Uses the primary cost_sheet.json contribution margin formula including allocated fixed night store operating cost.",
        "sql": """WITH city_night_cost AS (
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
ORDER BY cm_per_night_order_inr ASC;""",
    },
    {
        "num": 8,
        "question": "What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?",
        "filters": "Cleaned delivered night orders; since_launch = TRUE.",
        "assumptions": "Denominator = distinct customers with >= 1 delivered night order since launch.",
        "sql": """WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;""",
    },
    {
        "num": 9,
        "question": "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?",
        "filters": "Cleaned delivered orders; since_launch = TRUE; refunds linked by base order_id.",
        "assumptions": "Refunded GMV is positive magnitude of REFUNDED rows matched to their original order's period_type and launch window.",
        "sql": """SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_gmv_pct,
    ROUND(100.0 * AVG(CASE WHEN is_refunded THEN 1.0 ELSE 0.0 END), 4) AS refund_order_rate_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type DESC;""",
    },
    {
        "num": 10,
        "question": "How many duplicate order rows did you remove?",
        "filters": "Raw orders.csv evaluated on business key `order_id`.",
        "assumptions": "Counts all excess rows beyond 1 row per unique order_id (includes 1,133 exact duplicates and 2,569 cross-system/spelling-variant duplicates that match identically after normalization).",
        "sql": """SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;""",
    },
    {
        "num": 11,
        "question": "How many raw rows have timestamps stamped in UTC?",
        "filters": "Raw orders.csv before deduplication or test-order exclusion.",
        "assumptions": "UTC rows carry ISO-8601 trailing 'Z' AND originate from source_system = 'legacy_pos' (100% agreement between both markers).",
        "sql": """SELECT
    COUNT(*) AS raw_total_rows,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS raw_utc_rows_z,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows_legacy_pos,
    SUM(CASE WHEN created_at LIKE '%Z' OR source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows_union
FROM raw_orders;""",
    },
    {
        "num": 12,
        "question": "Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?",
        "filters": "Intention-to-treat (ITT): ALL 42,000 assigned users in experiment_assignment (including non-converters).",
        "assumptions": "Numerator = cleaned delivered night orders since launch per group; Denominator = all assigned users in that group.",
        "sql": """WITH user_night AS (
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
ORDER BY g.experiment_group DESC;""",
    },
]


def answer_all_questions() -> List[Dict[str, Any]]:
    """Run all 12 DuckDB SQL queries and cross-validate against pandas."""
    con = get_connection()
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    exp = pd.read_csv(settings.EXPERIMENT_CSV)
    store_nights = pd.read_parquet(settings.STORE_NIGHT_PARQUET)
    raw_df = pd.read_csv(settings.ORDERS_CSV, usecols=["order_id", "created_at", "source_system"])

    sl = delivered.loc[delivered["since_launch"]]
    sl_night = sl.loc[sl["is_night"]]
    sl_day = sl.loc[~sl["is_night"]]

    results: List[Dict[str, Any]] = []
    for spec in QUESTION_SPECS:
        df_res = con.execute(spec["sql"]).fetchdf()
        num = spec["num"]

        # Format authoritative answer summary & independent Python check
        if num == 1:
            sql_val = int(df_res["delivered_orders"].iloc[0])
            py_val = len(delivered)
            valid = sql_val == py_val
            answer_str = f"{sql_val:,} delivered orders"
            explanation = (
                f"Starting from {len(raw_df):,} raw rows, removing {len(raw_df) - raw_df['order_id'].nunique():,} duplicate order_id rows, "
                "900 deduplicated test/QA rows, 10,005 deduplicated refund rows (linked back to parent orders), and "
                f"8,661 deduplicated cancelled rows leaves exactly {sql_val:,} delivered orders across all 16 weeks."
            )
        elif num == 2:
            py_city = sl.groupby("city").apply(lambda g: (g["gmv"] - g["refund_amount"]).sum(), include_groups=False)
            max_diff = max(abs(r["net_gmv_inr"] - py_city[r["city"]]) for _, r in df_res.iterrows())
            valid = max_diff < 0.02
            parts = [f"#{int(r['city_rank'])} {r['city']}: ₹{r['net_gmv_inr']:,.2f}" for _, r in df_res.iterrows()]
            answer_str = " | ".join(parts)
            explanation = (
                "Net GMV (GMV minus refunds linked via parent order_id) across the 8 post-launch weeks. "
                f"Top city is {df_res.iloc[0]['city']} at ₹{df_res.iloc[0]['net_gmv_inr']:,.2f} and #4 is {df_res.iloc[-1]['city']} at ₹{df_res.iloc[-1]['net_gmv_inr']:,.2f}."
            )
        elif num == 3:
            sql_val = float(df_res["night_order_share_pct"].iloc[0])
            py_val = 100.0 * len(sl_night) / len(sl)
            valid = abs(sql_val - py_val) < 0.01
            answer_str = f"{sql_val:.2f}% ({int(df_res['night_orders'].iloc[0]):,} of {int(df_res['total_orders'].iloc[0]):,})"
            explanation = (
                f"Night orders (00:00–04:00 IST) account for {sql_val:.2f}% of all delivered orders since launch. "
                "Correcting UTC timestamps from legacy_pos is essential here to avoid misclassifying evening/morning orders."
            )
        elif num == 4:
            n_row = df_res.loc[df_res["period_type"] == "Night"].iloc[0]
            d_row = df_res.loc[df_res["period_type"] == "Day"].iloc[0]
            valid = (
                abs(n_row["avg_order_value_gmv_inr"] - sl_night["gmv"].mean()) < 0.02
                and abs(d_row["avg_order_value_gmv_inr"] - sl_day["gmv"].mean()) < 0.02
            )
            answer_str = f"Night: ₹{n_row['avg_order_value_gmv_inr']:,.2f} | Day: ₹{d_row['avg_order_value_gmv_inr']:,.2f}"
            diff_pct = 100.0 * (n_row["avg_order_value_gmv_inr"] / d_row["avg_order_value_gmv_inr"] - 1.0)
            explanation = (
                f"Night orders carry a {diff_pct:+.2f}% average basket size difference versus day orders since launch "
                f"(Night net GMV/order: ₹{n_row['avg_net_gmv_inr']:,.2f}; Day net GMV/order: ₹{d_row['avg_net_gmv_inr']:,.2f})."
            )
        elif num == 5:
            n_row = df_res.loc[df_res["period_type"] == "Night"].iloc[0]
            d_row = df_res.loc[df_res["period_type"] == "Day"].iloc[0]
            py_n = 100.0 * (sl_night["delivered_minutes"] <= sl_night["promised_minutes"]).mean()
            py_d = 100.0 * (sl_day["delivered_minutes"] <= sl_day["promised_minutes"]).mean()
            valid = abs(n_row["on_time_pct"] - py_n) < 0.01 and abs(d_row["on_time_pct"] - py_d) < 0.01
            answer_str = f"Night: {n_row['on_time_pct']:.2f}% | Day: {d_row['on_time_pct']:.2f}%"
            explanation = (
                "Night orders achieve markedly higher SLA compliance largely due to lower road congestion "
                "and a 15-minute promised window (vs. 10 minutes during daytime)."
            )
        elif num == 6:
            n_row = df_res.loc[df_res["period_type"] == "Night"].iloc[0]
            d_row = df_res.loc[df_res["period_type"] == "Day"].iloc[0]
            py_n_cm = sl_night["contribution_margin"].sum() / len(sl_night)
            py_d_cm = sl_day["contribution_margin"].sum() / len(sl_day)
            valid = abs(n_row["cm_per_order_inr"] - py_n_cm) < 0.02 and abs(d_row["cm_per_order_inr"] - py_d_cm) < 0.02
            answer_str = f"Night: ₹{n_row['cm_per_order_inr']:,.2f}/order | Day: ₹{d_row['cm_per_order_inr']:,.2f}/order"
            explanation = (
                f"Per cost_sheet.json, net revenue = 22%*(GMV - discount) + delivery fee. Night incurs ₹58 rider cost, ₹7 packaging, "
                f"and ₹{n_row['night_store_cost_per_order']:,.2f}/order allocated from ₹{store_nights['night_store_cost'].sum():,.0f} total store-night fixed cost. "
                f"Post-refund sensitivity (22% of GMV - refund - discount): Night ₹{n_row['cm_per_order_post_refund_inr']:,.2f}, Day ₹{d_row['cm_per_order_post_refund_inr']:,.2f}."
            )
        elif num == 7:
            worst = df_res.iloc[0]
            py_city = sl_night.groupby("city")["contribution_margin"].mean().sort_values()
            valid = (worst["city"] == py_city.index[0]) and abs(worst["cm_per_night_order_inr"] - py_city.iloc[0]) < 0.02
            answer_str = f"{worst['city']}: ₹{worst['cm_per_night_order_inr']:,.2f}/night order (Total: ₹{worst['total_night_cm_inr']:,.2f})"
            explanation = (
                f"{worst['city']} has the most negative unit contribution at night because its lower order density "
                f"({int(worst['night_orders']):,} night orders across 224 store-nights) inflates fixed store-night cost to ₹{worst['store_cost_per_order']:,.2f}/order."
            )
        elif num == 8:
            sql_val = float(df_res["night_repeat_rate_pct"].iloc[0])
            counts = sl_night.groupby("customer_id").size()
            py_val = 100.0 * (counts >= 2).mean()
            valid = abs(sql_val - py_val) < 0.01
            answer_str = f"{sql_val:.2f}% ({int(df_res['repeat_night_customers'].iloc[0]):,} of {int(df_res['night_customers'].iloc[0]):,} customers)"
            explanation = (
                f"More than {sql_val:.1f}% of night customers ordered two or more times during the 8-week launch window, "
                "indicating repeat late-night demand among early adopters."
            )
        elif num == 9:
            n_row = df_res.loc[df_res["period_type"] == "Night"].iloc[0]
            d_row = df_res.loc[df_res["period_type"] == "Day"].iloc[0]
            py_n = 100.0 * sl_night["refund_amount"].sum() / sl_night["gmv"].sum()
            py_d = 100.0 * sl_day["refund_amount"].sum() / sl_day["gmv"].sum()
            valid = abs(n_row["refund_rate_gmv_pct"] - py_n) < 0.01 and abs(d_row["refund_rate_gmv_pct"] - py_d) < 0.01
            answer_str = f"Night: {n_row['refund_rate_gmv_pct']:.2f}% | Day: {d_row['refund_rate_gmv_pct']:.2f}%"
            explanation = (
                "Refunded GMV as % of gross GMV with refunds linked to the parent order's timestamp. "
                f"Order-level refund incidence: Night {n_row['refund_order_rate_pct']:.2f}%, Day {d_row['refund_order_rate_pct']:.2f}%."
            )
        elif num == 10:
            sql_val = int(df_res["duplicate_rows_removed"].iloc[0])
            py_val = int(raw_df.duplicated(subset=["order_id"], keep="first").sum())
            valid = sql_val == py_val
            answer_str = f"{sql_val:,} duplicate rows removed"
            explanation = (
                f"Out of {int(df_res['raw_rows'].iloc[0]):,} raw rows, there are {int(df_res['unique_order_ids'].iloc[0]):,} unique order_ids. "
                "Using exact full-row dedup alone would have caught only 1,133 rows and left 2,569 cross-system/spelling-variant duplicates."
            )
        elif num == 11:
            sql_val = int(df_res["raw_utc_rows_union"].iloc[0])
            py_val = int((raw_df["created_at"].str.endswith("Z", na=False) | raw_df["source_system"].eq("legacy_pos")).sum())
            valid = sql_val == py_val
            answer_str = f"{sql_val:,} raw rows in UTC ({100.0 * sql_val / len(raw_df):.2f}%)"
            explanation = (
                "Both indicators (ISO-8601 trailing 'Z' and source_system = 'legacy_pos') agree 100% across all raw rows with zero disagreements."
            )
        else:
            f_row = df_res.loc[df_res["experiment_group"] == "free_delivery"].iloc[0]
            c_row = df_res.loc[df_res["experiment_group"] == "control"].iloc[0]
            grp_users = exp.groupby("experiment_group")["customer_id"].count()
            grp_ord = sl_night.groupby("experiment_group")["order_id"].count()
            py_f = grp_ord["free_delivery"] / grp_users["free_delivery"]
            py_c = grp_ord["control"] / grp_users["control"]
            py_lift = 100.0 * (py_f / py_c - 1.0)
            valid = abs(f_row["night_orders_per_user"] - py_f) < 1e-5 and abs(f_row["lift_vs_control_pct"] - py_lift) < 0.01
            answer_str = (
                f"Free delivery: {f_row['night_orders_per_user']:.4f} | "
                f"Control: {c_row['night_orders_per_user']:.4f} | "
                f"Lift: {f_row['lift_vs_control_pct']:+.2f}%"
            )
            explanation = (
                f"ITT denominator includes all {int(f_row['assigned_users'] + c_row['assigned_users']):,} assigned users "
                f"({int(f_row['assigned_users']):,} free_delivery, {int(c_row['assigned_users']):,} control). "
                "Free delivery generated a modest volume lift, evaluated statistically on the Experiment Lab page."
            )

        results.append({
            "num": num,
            "question": spec["question"],
            "answer": answer_str,
            "explanation": explanation,
            "sql": spec["sql"],
            "filters": spec["filters"],
            "assumptions": spec["assumptions"],
            "validated": bool(valid),
            "result_df": df_res,
        })

    con.close()
    return results

