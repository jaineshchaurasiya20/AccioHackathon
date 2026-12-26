"""Weekly treatment effects and formal novelty-effect interaction test."""

from typing import Dict, Any
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf


def analyze_novelty_effect(
    customers_enriched: pd.DataFrame,
    delivered_sl: pd.DataFrame,
) -> Dict[str, Any]:
    """Evaluate how free-delivery treatment effects evolve across Weeks 9–16.

    Builds a complete customer × week panel (42,000 × 8 = 336,000 rows) so every
    weekly mean uses the exact ITT denominator of all assigned users.
    Tests a treatment × week linear interaction with user-clustered standard errors.
    """
    weeks = sorted(int(w) for w in delivered_sl["week_num"].unique())
    user_grp = customers_enriched[["customer_id", "experiment_group"]].copy()
    user_grp["treat"] = (user_grp["experiment_group"] == "free_delivery").astype(int)
    n_t = int(user_grp["treat"].sum())
    n_c = int((user_grp["treat"] == 0).sum())

    # Aggregate weekly orders/CM per user for night and day
    night_wk = (
        delivered_sl.loc[delivered_sl["is_night"]]
        .groupby(["customer_id", "week_num"], as_index=False)
        .agg(night_orders=("order_id", "count"), night_cm=("contribution_margin", "sum"))
    )
    day_wk = (
        delivered_sl.loc[~delivered_sl["is_night"]]
        .groupby(["customer_id", "week_num"], as_index=False)
        .agg(day_orders=("order_id", "count"), day_cm=("contribution_margin", "sum"))
    )

    # Full summary per week using exact ITT denominators
    weekly_rows = []
    for wk in weeks:
        nw = user_grp.merge(night_wk.loc[night_wk["week_num"] == wk], on="customer_id", how="left").fillna(0)
        dw = user_grp.merge(day_wk.loc[day_wk["week_num"] == wk], on="customer_id", how="left").fillna(0)

        nt_ord = nw.loc[nw["treat"] == 1, "night_orders"].values
        nc_ord = nw.loc[nw["treat"] == 0, "night_orders"].values
        diff = float(nt_ord.mean() - nc_ord.mean())
        se = float(np.sqrt(nt_ord.var(ddof=1) / n_t + nc_ord.var(ddof=1) / n_c))
        _, pval = stats.ttest_ind(nt_ord, nc_ord, equal_var=False)

        dt_ord = dw.loc[dw["treat"] == 1, "day_orders"].values
        dc_ord = dw.loc[dw["treat"] == 0, "day_orders"].values
        day_lift_pct = 100.0 * (dt_ord.mean() / dc_ord.mean() - 1.0) if dc_ord.mean() > 0 else 0.0

        nt_cm = nw.loc[nw["treat"] == 1, "night_cm"].values
        nc_cm = nw.loc[nw["treat"] == 0, "night_cm"].values

        weekly_rows.append({
            "week_num": wk,
            "week_label": f"W{wk} (Post-W{wk - 8})",
            "control_night_ord_user": float(nc_ord.mean()),
            "treat_night_ord_user": float(nt_ord.mean()),
            "abs_lift": diff,
            "ci_low": diff - 1.96 * se,
            "ci_high": diff + 1.96 * se,
            "rel_lift_pct": 100.0 * (nt_ord.mean() / nc_ord.mean() - 1.0) if nc_ord.mean() > 0 else 0.0,
            "p_value": float(pval),
            "day_lift_pct": float(day_lift_pct),
            "control_night_cm_user": float(nc_cm.mean()),
            "treat_night_cm_user": float(nt_cm.mean()),
            "cm_diff_user": float(nt_cm.mean() - nc_cm.mean()),
        })

    weekly_df = pd.DataFrame(weekly_rows)

    # Formal treatment × week_index interaction test (user-clustered OLS on full panel)
    # Build numeric panel cleanly via numpy/pandas without huge string copies
    idx_w = pd.MultiIndex.from_product([user_grp["customer_id"].values, weeks], names=["customer_id", "week_num"])
    panel = pd.DataFrame(index=idx_w).reset_index()
    panel = panel.merge(night_wk[["customer_id", "week_num", "night_orders"]], on=["customer_id", "week_num"], how="left")
    panel["night_orders"] = panel["night_orders"].fillna(0.0)
    panel = panel.merge(user_grp[["customer_id", "treat"]], on="customer_id", how="left")
    panel["week_idx"] = panel["week_num"] - min(weeks)  # 0..7

    fit = smf.ols("night_orders ~ treat * week_idx", data=panel).fit(
        cov_type="cluster", cov_kwds={"groups": panel["customer_id"]}
    )
    slope_treat = float(fit.params["treat:week_idx"])
    p_interact = float(fit.pvalues["treat:week_idx"])
    ci_interact = fit.conf_int().loc["treat:week_idx"]

    early_lift = float(weekly_df.iloc[:2]["rel_lift_pct"].mean())
    late_lift = float(weekly_df.iloc[-2:]["rel_lift_pct"].mean())

    if p_interact < 0.05 and slope_treat < 0:
        verdict = "Statistically significant novelty decay detected: the free-delivery lift weakens over the 8-week window."
    elif p_interact < 0.05 and slope_treat > 0:
        verdict = "Statistically significant habit-building trend: the free-delivery lift strengthens over time."
    else:
        verdict = (
            "No statistically significant treatment-by-week decay detected (effect is broadly sustained "
            "or mildly fluctuating across the 8 post-launch weeks)."
        )

    return {
        "weekly_df": weekly_df,
        "interaction_coef": round(slope_treat, 6),
        "interaction_p_value": p_interact,
        "interaction_ci_low": round(float(ci_interact[0]), 6),
        "interaction_ci_high": round(float(ci_interact[1]), 6),
        "early_2w_avg_lift_pct": round(early_lift, 2),
        "late_2w_avg_lift_pct": round(late_lift, 2),
        "verdict": verdict,
    }

