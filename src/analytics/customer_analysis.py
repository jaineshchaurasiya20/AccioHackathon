"""Customer behavior, cohorts, repeat rate, and night-vs-day selection bias analysis."""

from typing import Dict, Any
import pandas as pd
import numpy as np
from scipy import stats


def analyze_night_vs_non_night_customers(
    customers_enriched: pd.DataFrame,
    delivered: pd.DataFrame,
) -> Dict[str, Any]:
    """Compare daytime ordering behavior of night customers vs non-night customers.

    CRITICAL: Night ordering is self-selected post-launch. We explicitly compare
    both post-launch AND pre-launch baseline daytime frequency (Difference-in-Differences)
    to separate correlation/selection bias from any genuine behavioral shift.
    """
    c = customers_enriched.copy()
    c["pre_day_orders"] = c["pre_orders"] - c["pre_night_orders"]
    c["day_orders_delta"] = c["post_day_orders"] - c["pre_day_orders"]

    summary = (
        c.groupby("is_night_customer", as_index=False)
        .agg(
            users=("customer_id", "count"),
            pre_day_orders_per_user=("pre_day_orders", "mean"),
            post_day_orders_per_user=("post_day_orders", "mean"),
            day_orders_delta=("day_orders_delta", "mean"),
            post_night_orders_per_user=("post_night_orders", "mean"),
            post_total_orders_per_user=("post_orders", "mean"),
            post_gmv_per_user=("post_gmv", "mean"),
            post_day_gmv_per_user=("post_day_gmv", "mean"),
            post_cm_per_user=("post_cm", "mean"),
            pre_gmv_per_user=("pre_gmv", "mean"),
            avg_tenure_days=("tenure_days_at_launch", "mean"),
        )
    )
    summary["segment"] = summary["is_night_customer"].map({True: "Night Customers (≥1)", False: "Non-Night Customers (0)"})

    night_u = c.loc[c["is_night_customer"]]
    non_u = c.loc[~c["is_night_customer"]]

    # Test raw post-launch day order difference
    t_post, p_post = stats.ttest_ind(night_u["post_day_orders"], non_u["post_day_orders"], equal_var=False)
    # Test pre-launch baseline difference (selection bias check!)
    t_pre, p_pre = stats.ttest_ind(night_u["pre_day_orders"], non_u["pre_day_orders"], equal_var=False)
    # Test DiD (change from pre to post)
    t_did, p_did = stats.ttest_ind(night_u["day_orders_delta"], non_u["day_orders_delta"], equal_var=False)

    # Weekly daytime orders per user by segment
    sl_day = delivered.loc[delivered["since_launch"] & ~delivered["is_night"]].copy()
    user_flag = c[["customer_id", "is_night_customer"]]
    sl_day = sl_day.merge(user_flag, on="customer_id", how="left")
    n_night_users = int(c["is_night_customer"].sum())
    n_non_users = int((~c["is_night_customer"]).sum())
    weekly_day = (
        sl_day.groupby(["week_num", "is_night_customer"], as_index=False)
        .agg(day_orders=("order_id", "count"), day_gmv=("gmv", "sum"))
    )
    weekly_day["segment_users"] = weekly_day["is_night_customer"].map({True: n_night_users, False: n_non_users})
    weekly_day["day_orders_per_user"] = weekly_day["day_orders"] / weekly_day["segment_users"]
    weekly_day["segment"] = weekly_day["is_night_customer"].map({True: "Night Customers", False: "Non-Night Customers"})

    # Night repeat frequency distribution
    freq_dist = (
        night_u["post_night_orders"]
        .clip(upper=6)
        .value_counts()
        .sort_index()
        .rename_axis("night_orders_bucket")
        .reset_index(name="customers")
    )
    freq_dist["label"] = freq_dist["night_orders_bucket"].apply(lambda x: "6+" if x == 6 else str(int(x)))
    freq_dist["share_pct"] = 100.0 * freq_dist["customers"] / len(night_u) if len(night_u) else 0.0

    # First-night-order weekly cohort retention
    night_ord = delivered.loc[delivered["since_launch"] & delivered["is_night"]].copy()
    first_wk = night_ord.groupby("customer_id")["week_num"].min().rename("cohort_week")
    night_ord = night_ord.merge(first_wk, on="customer_id", how="left")
    night_ord["weeks_since_first"] = night_ord["week_num"] - night_ord["cohort_week"]
    cohort_counts = (
        night_ord.groupby(["cohort_week", "weeks_since_first"])["customer_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    cohort_sizes = cohort_counts[0] if 0 in cohort_counts.columns else pd.Series(dtype=int)
    cohort_pct = cohort_counts.div(cohort_sizes, axis=0) * 100.0 if len(cohort_sizes) else pd.DataFrame()

    # City-level customer segmentation
    city_seg = (
        c.groupby("city", as_index=False)
        .agg(
            total_users=("customer_id", "count"),
            night_customers=("is_night_customer", "sum"),
            repeat_night_customers=("is_night_repeat", "sum"),
            night_orders=("post_night_orders", "sum"),
            avg_post_day_orders_night=("post_day_orders", lambda s: float(s[c.loc[s.index, "is_night_customer"]].mean()) if (c.loc[s.index, "is_night_customer"]).any() else 0.0),
            avg_post_day_orders_non=("post_day_orders", lambda s: float(s[~c.loc[s.index, "is_night_customer"]].mean()) if (~c.loc[s.index, "is_night_customer"]).any() else 0.0),
        )
    )
    city_seg["night_penetration_pct"] = 100.0 * city_seg["night_customers"] / city_seg["total_users"]
    city_seg["night_repeat_rate_pct"] = 100.0 * city_seg["repeat_night_customers"] / city_seg["night_customers"].replace(0, np.nan)

    return {
        "summary": summary,
        "tests": {
            "post_day_diff": float(night_u["post_day_orders"].mean() - non_u["post_day_orders"].mean()),
            "post_day_p": float(p_post),
            "pre_day_diff": float(night_u["pre_day_orders"].mean() - non_u["pre_day_orders"].mean()),
            "pre_day_p": float(p_pre),
            "did_diff": float(night_u["day_orders_delta"].mean() - non_u["day_orders_delta"].mean()),
            "did_p": float(p_did),
        },
        "weekly_day": weekly_day,
        "freq_dist": freq_dist,
        "cohort_counts": cohort_counts,
        "cohort_pct": cohort_pct,
        "city_seg": city_seg,
        "night_repeat_rate_pct": 100.0 * float(night_u["is_night_repeat"].mean()) if len(night_u) else 0.0,
    }

