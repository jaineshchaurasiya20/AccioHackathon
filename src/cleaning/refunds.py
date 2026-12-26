"""Refund row separation and linkage to original orders."""

from typing import Tuple, Dict, Any
import pandas as pd


def separate_and_link_refunds(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Separate REFUNDED negative rows from order rows and link via `base_order_id`.

    Important forensic finding:
        In this dataset, refund rows carry `order_id` = `<orig_order_id>-R`,
        negative `gmv`, zero `discount`, zero `delivery_fee`, and timestamps
        exactly 360 minutes (6 hours) after the original order. Joining refunds
        to their original order prevents misattributing refunds across the
        night/day or launch-date boundary.
    """
    refund_mask = df["status"].eq("REFUNDED") | (df["gmv"] < 0)
    refunds = df.loc[refund_mask].copy().reset_index(drop=True)
    orders_non_refund = df.loc[~refund_mask].copy().reset_index(drop=True)

    refunds["base_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refunds["refund_amount"] = -refunds["gmv"]  # Positive refunded GMV magnitude

    # Aggregate in case an order ever had multiple refund rows
    ref_agg = (
        refunds.groupby("base_order_id", as_index=False)
        .agg(
            refund_amount=("refund_amount", "sum"),
            refund_row_count=("order_id", "count"),
            refund_created_at_ist=("created_at_ist", "max"),
        )
    )

    orders_linked = orders_non_refund.merge(
        ref_agg, left_on="order_id", right_on="base_order_id", how="left"
    ).drop(columns=["base_order_id"])

    orders_linked["refund_amount"] = orders_linked["refund_amount"].fillna(0.0)
    orders_linked["refund_row_count"] = orders_linked["refund_row_count"].fillna(0).astype(int)
    orders_linked["is_refunded"] = orders_linked["refund_amount"] > 0
    orders_linked["net_gmv"] = orders_linked["gmv"] - orders_linked["refund_amount"]

    # Audit checks
    matched_orders = set(refunds["base_order_id"]).intersection(set(orders_non_refund["order_id"]))
    unmatched_refunds = int((~refunds["base_order_id"].isin(orders_non_refund["order_id"])).sum())

    orig_lookup = orders_non_refund[["order_id", "created_at_ist", "is_night", "since_launch", "status"]].rename(
        columns={
            "order_id": "base_order_id",
            "created_at_ist": "orig_created_at_ist",
            "is_night": "orig_is_night",
            "since_launch": "orig_since_launch",
            "status": "orig_status",
        }
    )
    ref_check = refunds.merge(orig_lookup, on="base_order_id", how="left")
    delay_min = (ref_check["created_at_ist"] - ref_check["orig_created_at_ist"]).dt.total_seconds() / 60.0
    cross_night_day = int((ref_check["is_night"] != ref_check["orig_is_night"]).sum())
    cross_launch = int((ref_check["since_launch"] != ref_check["orig_since_launch"]).sum())

    # Validate total refund conservation
    raw_refund_total = float(refunds["refund_amount"].sum())
    linked_refund_total = float(orders_linked["refund_amount"].sum())
    if abs(raw_refund_total - linked_refund_total) > 0.01:
        raise ValueError(f"Refund conservation violated: raw={raw_refund_total}, linked={linked_refund_total}")

    audit = {
        "refund_rows_dedup": len(refunds),
        "unique_refunded_orders": len(matched_orders),
        "unmatched_refund_rows": unmatched_refunds,
        "total_refunded_gmv": round(raw_refund_total, 2),
        "avg_refund_delay_minutes": round(float(delay_min.mean()), 2) if len(delay_min) else 0.0,
        "refunds_crossing_night_day_boundary": cross_night_day,
        "refunds_crossing_launch_boundary": cross_launch,
        "linked_orig_status_breakdown": {str(k): int(v) for k, v in ref_check["orig_status"].value_counts(dropna=False).to_dict().items()},
        "negative_gmv_remaining_in_orders": int((orders_linked["gmv"] < 0).sum()),
    }
    return orders_linked, refunds, audit

