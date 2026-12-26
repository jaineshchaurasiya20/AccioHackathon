"""Unit economics and contribution margin engine with full store-night calendar."""

from typing import Dict, Any
import pandas as pd
import numpy as np

from config import settings


def summarize_unit_economics(df: pd.DataFrame, store_nights: pd.DataFrame = None) -> Dict[str, Any]:
    """Compute aggregate unit economics for a filtered delivered-orders DataFrame.

    Note:
        When `store_nights` is provided, fixed night store costs are drawn from the
        full calendar (including zero-order store-nights) so totals reconcile exactly.
    """
    n_orders = len(df)
    if n_orders == 0:
        return {"orders": 0}

    gmv = float(df["gmv"].sum())
    refunds = float(df["refund_amount"].sum())
    net_gmv = gmv - refunds
    discount = float(df["discount"].sum())
    delivery_fee = float(df["delivery_fee"].sum())
    net_rev_gross = float(df["net_revenue_gross"].sum())
    net_rev_post_refund = float(df["net_revenue_after_refunds"].sum())
    rider_cost = float(df["rider_cost_per_order"].sum())
    packaging_cost = float(df["packaging_cost"].sum())

    if store_nights is not None:
        night_store_cost = float(store_nights["night_store_cost"].sum())
    else:
        night_store_cost = float(df["night_store_cost_alloc"].sum())

    variable_cm = net_rev_gross - rider_cost - packaging_cost
    cm = variable_cm - night_store_cost
    cm_post_refund = net_rev_post_refund - rider_cost - packaging_cost - night_store_cost
    cm_full_refund = (net_rev_gross - refunds) - rider_cost - packaging_cost - night_store_cost

    return {
        "orders": n_orders,
        "gmv": gmv,
        "refunds": refunds,
        "net_gmv": net_gmv,
        "discount": discount,
        "delivery_fee": delivery_fee,
        "goods_margin_22pct": 0.22 * (gmv - discount),
        "net_revenue": net_rev_gross,
        "net_revenue_post_refund": net_rev_post_refund,
        "rider_cost": rider_cost,
        "packaging_cost": packaging_cost,
        "night_store_cost": night_store_cost,
        "total_cost": rider_cost + packaging_cost + night_store_cost,
        "variable_cm": variable_cm,
        "contribution_margin": cm,
        "contribution_margin_post_refund": cm_post_refund,
        "contribution_margin_full_refund": cm_full_refund,
        "aov": gmv / n_orders,
        "net_rev_per_order": net_rev_gross / n_orders,
        "rider_cost_per_order": rider_cost / n_orders,
        "packaging_per_order": packaging_cost / n_orders,
        "night_store_cost_per_order": night_store_cost / n_orders,
        "variable_cm_per_order": variable_cm / n_orders,
        "cm_per_order": cm / n_orders,
        "cm_per_order_post_refund": cm_post_refund / n_orders,
        "cm_margin_pct_of_net_rev": 100.0 * cm / net_rev_gross if net_rev_gross else 0.0,
        "cm_margin_pct_of_gmv": 100.0 * cm / gmv if gmv else 0.0,
        "refund_rate_pct": 100.0 * refunds / gmv if gmv else 0.0,
        "on_time_pct": 100.0 * float(df["is_on_time"].mean()),
    }


def breakdown_by_dimension(
    df: pd.DataFrame,
    group_cols,
    sort_by: str = None,
    ascending: bool = True,
) -> pd.DataFrame:
    """Aggregate unit economics across one or more grouping columns."""
    if isinstance(group_cols, str):
        group_cols = [group_cols]
    if len(df) == 0:
        return pd.DataFrame()

    grp = (
        df.groupby(group_cols, as_index=False, observed=True)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            refunds=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue_gross", "sum"),
            net_revenue_post_refund=("net_revenue_after_refunds", "sum"),
            rider_cost=("rider_cost_per_order", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost_alloc", "sum"),
            variable_cm=("variable_cm", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            cm_post_refund=("contribution_margin_post_refund", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * float(s.mean())),
            refund_order_pct=("is_refunded", lambda s: 100.0 * float(s.mean())),
        )
    )
    grp["aov"] = grp["gmv"] / grp["orders"]
    grp["net_rev_per_order"] = grp["net_revenue"] / grp["orders"]
    grp["rider_cost_per_order"] = grp["rider_cost"] / grp["orders"]
    grp["packaging_per_order"] = grp["packaging_cost"] / grp["orders"]
    grp["night_store_cost_per_order"] = grp["night_store_cost"] / grp["orders"]
    grp["variable_cm_per_order"] = grp["variable_cm"] / grp["orders"]
    grp["cm_per_order"] = grp["contribution_margin"] / grp["orders"]
    grp["cm_per_order_post_refund"] = grp["cm_post_refund"] / grp["orders"]
    grp["cm_margin_pct_of_net_rev"] = np.where(
        grp["net_revenue"] != 0, 100.0 * grp["contribution_margin"] / grp["net_revenue"], 0.0
    )
    grp["refund_rate_pct"] = np.where(grp["gmv"] != 0, 100.0 * grp["refunds"] / grp["gmv"], 0.0)
    if sort_by and sort_by in grp.columns:
        grp = grp.sort_values(sort_by, ascending=ascending).reset_index(drop=True)
    return grp


def build_scenario_comparison(delivered_sl: pd.DataFrame) -> pd.DataFrame:
    """Compare strategic scenarios for Zippto Night Owl operations (8-week actuals & annualized)."""
    night = delivered_sl.loc[delivered_sl["is_night"]]
    day = delivered_sl.loc[~delivered_sl["is_night"]]
    day_cm = float(day["contribution_margin"].sum())
    night_cm = float(night["contribution_margin"].sum())

    city_night = breakdown_by_dimension(night, "city")
    profitable_cities = city_night.loc[city_night["contribution_margin"] > 0, "city"].tolist()
    prof_city_night_cm = float(city_night.loc[city_night["contribution_margin"] > 0, "contribution_margin"].sum())

    # Scenario: Remove free-delivery waiver (charge ₹25 delivery fee on all night orders)
    waived_fee_value = float((night.loc[night["experiment_group"] == "free_delivery", "order_id"].count()) * 25.0)
    # Conservative illustrative note: demand would drop slightly without free delivery
    fee_restored_cm_static = night_cm + waived_fee_value

    # Scale factor from 8 weeks (56 days) to 52 weeks
    ann = 52.0 / 8.0

    rows = [
        {
            "scenario": "Status Quo (All 4 Cities, Free-Delivery Test)",
            "night_cm_8w": night_cm,
            "total_cm_8w": day_cm + night_cm,
            "night_cm_annualized": night_cm * ann,
            "night_orders_8w": len(night),
            "note": "Baseline actual 8-week post-launch results",
        },
        {
            "scenario": "Discontinue Night Operations (All 4 Cities)",
            "night_cm_8w": 0.0,
            "total_cm_8w": day_cm,
            "night_cm_annualized": 0.0,
            "night_orders_8w": 0,
            "note": f"Eliminates ₹{abs(night_cm):,.0f} 8-week night loss (assuming no day spillover loss)",
        },
        {
            "scenario": f"Keep Profitable Cities Only ({', '.join(profitable_cities) if profitable_cities else 'None'})",
            "night_cm_8w": prof_city_night_cm,
            "total_cm_8w": day_cm + prof_city_night_cm,
            "night_cm_annualized": prof_city_night_cm * ann,
            "night_orders_8w": int(city_night.loc[city_night["contribution_margin"] > 0, "orders"].sum()),
            "note": "Direct savings vs status quo; assumes fixed cost exits in shut-down cities",
        },
        {
            "scenario": "Charge ₹25 Delivery Fee to All (Static upper-bound)",
            "night_cm_8w": fee_restored_cm_static,
            "total_cm_8w": day_cm + fee_restored_cm_static,
            "night_cm_annualized": fee_restored_cm_static * ann,
            "night_orders_8w": len(night),
            "note": "Static ceiling before accounting for demand drop from ending waiver",
        },
    ]
    return pd.DataFrame(rows)

