"""End-to-end reproducible data cleaning and DuckDB/Parquet build pipeline."""

import gc
import json
from typing import Dict, Any
import pandas as pd
import duckdb

from config import settings
from src.ingestion.loader import load_raw_orders, load_dimensions
from src.cleaning.cities import normalize_cities
from src.cleaning.timezone import normalize_timestamps
from src.cleaning.duplicates import deduplicate_orders
from src.cleaning.refunds import separate_and_link_refunds


def build_store_night_calendar(
    delivered: pd.DataFrame,
    stores: pd.DataFrame,
    cost_sheet: Dict[str, Any],
) -> pd.DataFrame:
    """Create the exhaustive night-enabled store × night-date calendar since launch.

    Ensures even zero-order store-nights incur the fixed night store operating cost.
    """
    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()
    night_dates = pd.date_range(
        start=pd.Timestamp(settings.LAUNCH_TIMESTAMP_IST).date(),
        end=pd.Timestamp(settings.DATASET_END_DATE).date(),
        freq="D",
    ).date

    calendar = (
        night_stores.assign(_key=1)
        .merge(pd.DataFrame({"order_date_ist": night_dates, "_key": 1}), on="_key")
        .drop(columns=["_key"])
    )

    night_orders = delivered.loc[delivered["since_launch"] & delivered["is_night"]]
    agg = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_refunds=("refund_amount", "sum"),
            night_discount=("discount", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
        )
    )

    cal = calendar.merge(agg, on=["store_id", "order_date_ist"], how="left")
    for col in ["night_orders", "night_gmv", "night_refunds", "night_discount", "night_delivery_fee"]:
        cal[col] = cal[col].fillna(0)
    cal["night_orders"] = cal["night_orders"].astype(int)

    fixed_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    cal["night_store_cost"] = fixed_cost
    cal["is_zero_order_night"] = cal["night_orders"] == 0
    cal["store_cost_per_order"] = cal["night_store_cost"] / cal["night_orders"].replace(0, float("nan"))
    cal["store_cost_per_order"] = cal["store_cost_per_order"].astype(float)

    # Week metadata
    start_date = pd.Timestamp(settings.DATASET_START_DATE).date()
    cal["week_num"] = cal["order_date_ist"].apply(lambda d: ((d - start_date).days // 7) + 1)

    return cal.sort_values(["order_date_ist", "store_id"]).reset_index(drop=True)


def run_cleaning_pipeline(save: bool = True) -> Dict[str, Any]:
    """Execute the full data cleaning, enrichment, reconciliation, and storage pipeline."""
    raw_orders = load_raw_orders()
    dims = load_dimensions()
    cost_sheet = settings.load_cost_sheet()

    raw_row_count = len(raw_orders)
    raw_nulls = {col: int(v) for col, v in raw_orders.isna().sum().items() if v > 0}
    raw_status_counts = {str(k): int(v) for k, v in raw_orders["status"].value_counts().items()}
    raw_test_rows = int((raw_orders["is_test"] == True).sum())
    raw_refund_rows = int((raw_orders["status"] == "REFUNDED").sum())

    # Step 1: Normalize city spellings (preserving city_raw)
    df, city_audit = normalize_cities(raw_orders, col="city")

    # Step 2: Normalize mixed UTC & IST timestamps into Asia/Kolkata
    df, tz_audit = normalize_timestamps(df)

    # Step 3: Deduplicate on business key `order_id`
    df, dup_audit = deduplicate_orders(df)
    del raw_orders
    gc.collect()

    # Step 4: Flag and exclude test / QA orders (keeping counts for audit)
    test_mask = df["is_test"].fillna(False) | df["customer_id"].astype("string").str.contains("TEST", case=False, na=False)
    test_audit = {
        "raw_test_rows": raw_test_rows,
        "dedup_test_rows_excluded": int(test_mask.sum()),
        "test_rows_by_status": {str(k): int(v) for k, v in df.loc[test_mask, "status"].value_counts().items()},
        "test_customer_ids": sorted(df.loc[test_mask, "customer_id"].dropna().unique().tolist()),
    }
    df_non_test = df.loc[~test_mask].copy().reset_index(drop=True)

    # Step 5: Separate refund rows and link back to original orders
    orders_all, refunds_df, refund_audit = separate_and_link_refunds(df_non_test)

    # Step 6: Enrich with dimensions (stores, experiment_assignment, customers, rider cost)
    stores = dims["stores"]
    exp = dims["experiment"]
    customers = dims["customers"]
    rider_cost = dims["rider_cost"].rename(columns={"hour": "order_hour_ist"})

    orders_all = (
        orders_all.merge(stores[["store_id", "city", "night_enabled"]].rename(columns={"city": "store_city"}), on="store_id", how="left")
        .merge(exp[["customer_id", "experiment_group", "assigned_at"]], on="customer_id", how="left")
        .merge(customers[["customer_id", "signup_date"]], on="customer_id", how="left")
        .merge(rider_cost, on="order_hour_ist", how="left")
    )

    city_store_mismatches = int((orders_all["city"] != orders_all["store_city"]).sum())
    orders_all = orders_all.drop(columns=["store_city"])

    # Operational metrics
    orders_all["promo_code"] = orders_all["promo_code"].fillna("NONE")
    orders_all["is_on_time"] = (
        orders_all["delivered_minutes"].notna()
        & (orders_all["delivered_minutes"] <= orders_all["promised_minutes"])
    )

    # Filter delivered orders for core analytics
    delivered = orders_all.loc[orders_all["status"] == "DELIVERED"].copy().reset_index(drop=True)
    cancelled_count = int((orders_all["status"] == "CANCELLED").sum())

    # Unit economics per delivered order
    gross_margin_rate = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])

    # Store-night calendar (exhaustive for all 16 night-enabled stores × 56 nights)
    store_nights = build_store_night_calendar(delivered, stores, cost_sheet)

    # Allocate store-night cost across that store-night's delivered night orders
    delivered = delivered.merge(
        store_nights[["store_id", "order_date_ist", "store_cost_per_order"]],
        on=["store_id", "order_date_ist"],
        how="left",
    )
    # Only night orders since launch incur the night store operating cost
    is_night_since_launch = delivered["is_night"] & delivered["since_launch"]
    delivered["night_store_cost_alloc"] = 0.0
    delivered.loc[is_night_since_launch, "night_store_cost_alloc"] = (
        delivered.loc[is_night_since_launch, "store_cost_per_order"].fillna(0.0)
    )
    delivered = delivered.drop(columns=["store_cost_per_order"])

    delivered["packaging_cost"] = packaging_cost
    # Authoritative cost_sheet.json definition:
    # Net revenue = 22% of (GMV - discount) + delivery fee
    delivered["net_revenue_gross"] = (
        gross_margin_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    )
    # Refund-adjusted sensitivity (22% of net GMV after refunds and discounts + delivery fee)
    delivered["net_revenue_after_refunds"] = (
        gross_margin_rate * (delivered["gmv"] - delivered["refund_amount"] - delivered["discount"])
        + delivered["delivery_fee"]
    )
    # Full-refund-loss sensitivity (subtracting full refunded GMV from gross net revenue)
    delivered["net_revenue_full_refund_loss"] = (
        delivered["net_revenue_gross"] - delivered["refund_amount"]
    )

    delivered["total_cost"] = (
        delivered["rider_cost_per_order"]
        + delivered["packaging_cost"]
        + delivered["night_store_cost_alloc"]
    )

    # Contribution margins (primary per cost_sheet.json + two transparent refund sensitivities)
    delivered["contribution_margin"] = delivered["net_revenue_gross"] - delivered["total_cost"]
    delivered["contribution_margin_post_refund"] = (
        delivered["net_revenue_after_refunds"] - delivered["total_cost"]
    )
    delivered["contribution_margin_full_refund_loss"] = (
        delivered["net_revenue_full_refund_loss"] - delivered["total_cost"]
    )
    # Also store order-level variable CM (before fixed night store cost) for CFO decomposition
    delivered["variable_cm"] = (
        delivered["net_revenue_gross"]
        - delivered["rider_cost_per_order"]
        - delivered["packaging_cost"]
    )

    # Build customer-level enriched table (all 42,000 customers for ITT experiment analysis)
    cust_base = customers.merge(exp[["customer_id", "experiment_group", "assigned_at"]], on="customer_id", how="left")
    cust_pre = (
        delivered.loc[~delivered["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
            pre_net_gmv=("net_gmv", "sum"),
            pre_cm=("contribution_margin", "sum"),
            pre_night_orders=("is_night", "sum"),
        )
    )
    deliv_post = delivered.loc[delivered["since_launch"]].copy()
    deliv_post["_is_day"] = ~deliv_post["is_night"]
    deliv_post["_night_gmv"] = deliv_post["gmv"].where(deliv_post["is_night"], 0.0)
    deliv_post["_day_gmv"] = deliv_post["gmv"].where(deliv_post["_is_day"], 0.0)
    deliv_post["_night_cm"] = deliv_post["contribution_margin"].where(deliv_post["is_night"], 0.0)
    deliv_post["_day_cm"] = deliv_post["contribution_margin"].where(deliv_post["_is_day"], 0.0)

    cust_post_all = (
        deliv_post.groupby("customer_id", as_index=False)
        .agg(
            post_orders=("order_id", "count"),
            post_night_orders=("is_night", "sum"),
            post_day_orders=("_is_day", "sum"),
            post_gmv=("gmv", "sum"),
            post_refunds=("refund_amount", "sum"),
            post_net_gmv=("net_gmv", "sum"),
            post_net_revenue=("net_revenue_gross", "sum"),
            post_cm=("contribution_margin", "sum"),
            post_cm_post_refund=("contribution_margin_post_refund", "sum"),
            post_night_gmv=("_night_gmv", "sum"),
            post_day_gmv=("_day_gmv", "sum"),
            post_night_cm=("_night_cm", "sum"),
            post_day_cm=("_day_cm", "sum"),
        )
    )
    cust_night_days = (
        deliv_post.loc[deliv_post["is_night"]]
        .groupby("customer_id", as_index=False)["order_date_ist"]
        .nunique()
        .rename(columns={"order_date_ist": "post_night_days"})
    )
    cust_post_all = cust_post_all.merge(cust_night_days, on="customer_id", how="left")
    customers_enriched = cust_base.merge(cust_pre, on="customer_id", how="left").merge(
        cust_post_all, on="customer_id", how="left"
    )
    num_cols = [c for c in customers_enriched.columns if c.startswith(("pre_", "post_"))]
    customers_enriched[num_cols] = customers_enriched[num_cols].fillna(0)
    for int_col in ["pre_orders", "pre_night_orders", "post_orders", "post_night_orders", "post_day_orders", "post_night_days"]:
        customers_enriched[int_col] = customers_enriched[int_col].astype(int)
    customers_enriched["is_night_customer"] = customers_enriched["post_night_orders"] >= 1
    customers_enriched["is_night_repeat"] = customers_enriched["post_night_orders"] >= 2
    customers_enriched["signup_date"] = pd.to_datetime(customers_enriched["signup_date"]).dt.date
    customers_enriched["tenure_days_at_launch"] = (
        pd.Timestamp(settings.LAUNCH_TIMESTAMP_IST).date() - customers_enriched["signup_date"]
    ).apply(lambda d: d.days)

    # Validate key accounting reconciliations
    expected_store_night_cost = float(len(store_nights) * cost_sheet["night_store_cost_per_store_per_night_inr"])
    allocated_store_night_cost = float(delivered["night_store_cost_alloc"].sum())
    if abs(expected_store_night_cost - allocated_store_night_cost) > 0.01:
        raise ValueError(
            f"Store-night cost reconciliation failed: expected={expected_store_night_cost}, allocated={allocated_store_night_cost}"
        )

    audit: Dict[str, Any] = {
        "raw_row_count": raw_row_count,
        "raw_status_counts": raw_status_counts,
        "raw_nulls": raw_nulls,
        "raw_refund_rows": raw_refund_rows,
        "raw_test_rows": raw_test_rows,
        "city_audit": city_audit,
        "timezone_audit": tz_audit,
        "duplicate_audit": dup_audit,
        "test_audit": test_audit,
        "refund_audit": refund_audit,
        "city_store_mismatches_after_clean": city_store_mismatches,
        "cancelled_non_test_dedup": cancelled_count,
        "final_delivered_orders": len(delivered),
        "final_delivered_since_launch": int(delivered["since_launch"].sum()),
        "final_delivered_night_since_launch": int((delivered["since_launch"] & delivered["is_night"]).sum()),
        "final_delivered_day_since_launch": int((delivered["since_launch"] & ~delivered["is_night"]).sum()),
        "cleaning_success_rate_pct": round(100.0 * (1.0 - (tz_audit["invalid_timestamps"] + city_audit["unmapped_city_rows"] + refund_audit["unmatched_refund_rows"]) / raw_row_count), 4),
        "store_night_audit": {
            "night_enabled_stores": int(stores["night_enabled"].sum()),
            "total_calendar_nights": int(store_nights["order_date_ist"].nunique()),
            "total_store_nights": len(store_nights),
            "zero_order_store_nights": int(store_nights["is_zero_order_night"].sum()),
            "total_store_night_cost_inr": round(expected_store_night_cost, 2),
            "allocated_store_night_cost_inr": round(allocated_store_night_cost, 2),
            "min_orders_per_store_night": int(store_nights["night_orders"].min()),
            "max_orders_per_store_night": int(store_nights["night_orders"].max()),
        },
        "reconciliation": {
            "equation": "raw_rows - dup_removed - test_dedup - refunds_dedup - cancelled_dedup = delivered_clean",
            "lhs": raw_row_count - dup_audit["duplicate_rows_removed"] - test_audit["dedup_test_rows_excluded"] - refund_audit["refund_rows_dedup"] - cancelled_count,
            "rhs": len(delivered),
            "balanced": (raw_row_count - dup_audit["duplicate_rows_removed"] - test_audit["dedup_test_rows_excluded"] - refund_audit["refund_rows_dedup"] - cancelled_count) == len(delivered),
        },
    }

    if save:
        # Drop tz-aware helper column before saving clean Parquet for DuckDB compatibility
        orders_all_save = orders_all.drop(columns=["created_at_ist_tz"], errors="ignore")
        delivered_save = delivered.drop(columns=["created_at_ist_tz"], errors="ignore")
        refunds_save = refunds_df.drop(columns=["created_at_ist_tz"], errors="ignore")

        orders_all_save.to_parquet(settings.CLEAN_ALL_PARQUET, index=False)
        delivered_save.to_parquet(settings.DELIVERED_PARQUET, index=False)
        refunds_save.to_parquet(settings.REFUNDS_PARQUET, index=False)
        store_nights.to_parquet(settings.STORE_NIGHT_PARQUET, index=False)
        customers_enriched.to_parquet(settings.CUSTOMERS_ENRICHED_PARQUET, index=False)

        with open(settings.AUDIT_JSON, "w", encoding="utf-8") as f:
            json.dump(audit, f, indent=2, default=str)

        # Build DuckDB analytical warehouse with clean read-only tables
        con = duckdb.connect(str(settings.DUCKDB_PATH))
        con.execute("SET memory_limit='512MB';")
        con.execute(
            "CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv_auto(?, sample_size=-1, types={'created_at': 'VARCHAR', 'city': 'VARCHAR', 'order_id': 'VARCHAR'})",
            [str(settings.ORDERS_CSV)],
        )
        con.execute("CREATE OR REPLACE TABLE orders_clean_all AS SELECT * FROM read_parquet(?)", [str(settings.CLEAN_ALL_PARQUET)])
        con.execute("CREATE OR REPLACE TABLE orders_delivered AS SELECT * FROM read_parquet(?)", [str(settings.DELIVERED_PARQUET)])
        con.execute("CREATE OR REPLACE TABLE refunds AS SELECT * FROM read_parquet(?)", [str(settings.REFUNDS_PARQUET)])
        con.execute("CREATE OR REPLACE TABLE store_nights AS SELECT * FROM read_parquet(?)", [str(settings.STORE_NIGHT_PARQUET)])
        con.execute("CREATE OR REPLACE TABLE customers_enriched AS SELECT * FROM read_parquet(?)", [str(settings.CUSTOMERS_ENRICHED_PARQUET)])
        con.execute("CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto(?)", [str(settings.STORES_CSV)])
        con.execute("CREATE OR REPLACE TABLE riders AS SELECT * FROM read_csv_auto(?)", [str(settings.RIDERS_CSV)])
        con.execute("CREATE OR REPLACE TABLE experiment_assignment AS SELECT * FROM read_csv_auto(?)", [str(settings.EXPERIMENT_CSV)])
        con.execute("CREATE OR REPLACE TABLE cost_rider_by_hour AS SELECT * FROM read_csv_auto(?)", [str(settings.RIDER_COST_CSV)])
        con.close()

    return {
        "audit": audit,
        "delivered": delivered,
        "orders_all": orders_all,
        "refunds": refunds_df,
        "store_nights": store_nights,
        "customers_enriched": customers_enriched,
    }


if __name__ == "__main__":
    result = run_cleaning_pipeline(save=True)
    print(json.dumps(result["audit"], indent=2, default=str))
