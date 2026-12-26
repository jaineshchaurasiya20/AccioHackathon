"""Intention-to-treat (ITT) treatment effects, confidence intervals, and hypothesis tests."""

from typing import Dict, Any, Tuple
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf

from src.utils.calculations import benjamini_hochberg


def _bootstrap_diff_ci(
    vt: np.ndarray,
    vc: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
) -> Tuple[float, float]:
    """Vectorized user-level bootstrap 95% CI for mean(treatment) - mean(control)."""
    rng = np.random.default_rng(seed)
    nt, nc = len(vt), len(vc)
    diffs = np.empty(n_boot, dtype=float)
    # Chunked to stay fast and memory-light
    chunk = 200
    for start in range(0, n_boot, chunk):
        m = min(chunk, n_boot - start)
        idx_t = rng.integers(0, nt, size=(m, nt))
        idx_c = rng.integers(0, nc, size=(m, nc))
        diffs[start:start + m] = vt[idx_t].mean(axis=1) - vc[idx_c].mean(axis=1)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float(lo), float(hi)


def _two_proportion_test(k_t: int, n_t: int, k_c: int, n_c: int) -> Dict[str, float]:
    p_t = k_t / n_t
    p_c = k_c / n_c
    p_pool = (k_t + k_c) / (n_t + n_c)
    se_pool = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_t + 1.0 / n_c))
    z = (p_t - p_c) / se_pool if se_pool > 0 else 0.0
    pval = 2.0 * (1.0 - stats.norm.cdf(abs(z)))
    se_unpool = np.sqrt(p_t * (1.0 - p_t) / n_t + p_c * (1.0 - p_c) / n_c)
    ci_lo = (p_t - p_c) - 1.959964 * se_unpool
    ci_hi = (p_t - p_c) + 1.959964 * se_unpool
    return {
        "control": p_c,
        "treatment": p_t,
        "diff": p_t - p_c,
        "rel_lift_pct": 100.0 * (p_t / p_c - 1.0) if p_c > 0 else 0.0,
        "ci_low": ci_lo,
        "ci_high": ci_hi,
        "p_value": float(pval),
        "test": "Two-Proportion z-Test",
    }


def _welch_test_with_boot(
    vt: np.ndarray,
    vc: np.ndarray,
    metric_name: str,
    use_bootstrap: bool = False,
) -> Dict[str, Any]:
    mt, mc = float(vt.mean()), float(vc.mean())
    diff = mt - mc
    stat, pval = stats.ttest_ind(vt, vc, equal_var=False)
    se = np.sqrt(vt.var(ddof=1) / len(vt) + vc.var(ddof=1) / len(vc))
    # Welch-Satterthwaite degrees of freedom
    s1 = vt.var(ddof=1) / len(vt)
    s2 = vc.var(ddof=1) / len(vc)
    df = (s1 + s2) ** 2 / ((s1 ** 2) / (len(vt) - 1) + (s2 ** 2) / (len(vc) - 1)) if (s1 + s2) > 0 else 1.0
    t_crit = float(stats.t.ppf(0.975, df))
    ci_lo, ci_hi = diff - t_crit * se, diff + t_crit * se

    test_label = "Welch's t-Test"
    if use_bootstrap:
        ci_lo, ci_hi = _bootstrap_diff_ci(vt, vc, n_boot=600, seed=42)
        test_label = "Welch's t-Test + Bootstrap CI"

    return {
        "metric": metric_name,
        "control": mc,
        "treatment": mt,
        "diff": diff,
        # Suppress misleading relative % lift when control baseline is <= 0
        "rel_lift_pct": (100.0 * (mt / mc - 1.0)) if mc > 0 else np.nan,
        "ci_low": float(ci_lo),
        "ci_high": float(ci_hi),
        "p_value": float(pval),
        "t_stat": float(stat),
        "test": test_label,
    }


def analyze_experiment(
    customers_enriched: pd.DataFrame,
    delivered_sl: pd.DataFrame,
) -> Dict[str, Any]:
    """Run complete ITT & order-level (user-clustered) evaluation of free delivery."""
    c = customers_enriched.copy()
    t = c.loc[c["experiment_group"] == "free_delivery"]
    ctrl = c.loc[c["experiment_group"] == "control"]

    rows = []

    # 1. Night conversion rate (binary ITT)
    conv = _two_proportion_test(
        int(t["is_night_customer"].sum()), len(t),
        int(ctrl["is_night_customer"].sum()), len(ctrl),
    )
    rows.append({"metric": "Night Conversion Rate (%)", "unit": "pp", "scale": 100.0, **conv, "primary": True, "level": "User (ITT)"})

    # 2. Night repeat rate among ALL assigned users (binary ITT)
    rep_itt = _two_proportion_test(
        int(t["is_night_repeat"].sum()), len(t),
        int(ctrl["is_night_repeat"].sum()), len(ctrl),
    )
    rows.append({"metric": "Night Repeat Rate — All Users (%)", "unit": "pp", "scale": 100.0, **rep_itt, "primary": False, "level": "User (ITT)"})

    # 3. Continuous ITT outcomes (all 42,000 assigned users)
    itt_metrics = [
        ("post_night_orders", "Night Orders / Assigned User", True, False),
        ("post_orders", "Total Orders / Assigned User", False, False),
        ("post_day_orders", "Day Orders / Assigned User", False, False),
        ("post_gmv", "GMV / Assigned User (₹)", False, True),
        ("post_net_revenue", "Net Revenue / Assigned User (₹)", False, True),
        ("post_cm", "Contribution Margin / Assigned User (₹)", True, True),
        ("post_night_cm", "Night CM / Assigned User (₹)", False, True),
    ]
    for col, label, is_primary, boot in itt_metrics:
        res = _welch_test_with_boot(
            t[col].values.astype(float),
            ctrl[col].values.astype(float),
            label,
            use_bootstrap=boot,
        )
        res.update({"unit": "abs", "scale": 1.0, "primary": is_primary, "level": "User (ITT)"})
        rows.append(res)

    # 4. Conditional Night Repeat Rate (among night converters — clearly labeled as conditional!)
    nt_conv = t.loc[t["is_night_customer"]]
    nc_conv = ctrl.loc[ctrl["is_night_customer"]]
    rep_cond = _two_proportion_test(
        int(nt_conv["is_night_repeat"].sum()), len(nt_conv),
        int(nc_conv["is_night_repeat"].sum()), len(nc_conv),
    )
    rows.append({"metric": "Night Repeat Rate — Converters Only (%)", "unit": "pp", "scale": 100.0, **rep_cond, "primary": False, "level": "Conditional"})

    # 5. Order-level outcomes on Night Orders using user-clustered SEs
    night_ord = delivered_sl.loc[delivered_sl["is_night"]].copy()
    night_ord["treat"] = (night_ord["experiment_group"] == "free_delivery").astype(int)
    for col, label in [
        ("gmv", "Night AOV — GMV / Order (₹)"),
        ("contribution_margin", "Night CM / Order (₹)"),
        ("net_revenue_gross", "Night Net Revenue / Order (₹)"),
    ]:
        fit = smf.ols(f"{col} ~ treat", data=night_ord).fit(
            cov_type="cluster", cov_kwds={"groups": night_ord["customer_id"]}
        )
        mc = float(fit.params["Intercept"])
        diff = float(fit.params["treat"])
        mt = mc + diff
        ci = fit.conf_int().loc["treat"]
        rows.append({
            "metric": label,
            "unit": "abs",
            "scale": 1.0,
            "control": mc,
            "treatment": mt,
            "diff": diff,
            # Suppress misleading relative % lift when control baseline is <= 0
            "rel_lift_pct": (100.0 * (mt / mc - 1.0)) if mc > 0 else np.nan,
            "ci_low": float(ci[0]),
            "ci_high": float(ci[1]),
            "p_value": float(fit.pvalues["treat"]),
            "test": "OLS (User-Clustered SE)",
            "primary": False,
            "level": "Order (Night)",
        })

    results_df = pd.DataFrame(rows)
    # Apply scale for percentage metrics
    for col in ["control", "treatment", "diff", "ci_low", "ci_high"]:
        results_df[col] = results_df[col] * results_df["scale"]
    # Multiple-testing correction (Benjamini-Hochberg FDR) on secondary metrics
    sec_mask = ~results_df["primary"]
    results_df["p_value_fdr"] = results_df["p_value"]
    if sec_mask.any():
        results_df.loc[sec_mask, "p_value_fdr"] = benjamini_hochberg(results_df.loc[sec_mask, "p_value"].values)
    results_df["significant_95"] = results_df["p_value"] < 0.05
    results_df["significant_fdr"] = results_df["p_value_fdr"] < 0.05

    # City-level ITT treatment effect heterogeneity
    # IMPORTANT: Also compute standalone user-share fixed-cost CM (50/50 split of ₹515,200/city)
    # to eliminate cross-subsidy bias where higher-volume free_delivery absorbs >50% of fixed costs.
    cost_sheet_local = __import__("config.settings", fromlist=["load_cost_sheet"]).load_cost_sheet()
    city_fixed_cost = 4 * 56 * float(cost_sheet_local["night_store_cost_per_store_per_night_inr"])
    city_rows = []
    for city in sorted(c["city"].unique()):
        ct = t.loc[t["city"] == city]
        cc = ctrl.loc[ctrl["city"] == city]
        u_all = len(ct) + len(cc)
        ord_res = _welch_test_with_boot(
            ct["post_night_orders"].values.astype(float),
            cc["post_night_orders"].values.astype(float),
            f"{city} night orders/user",
        )
        cm_res = _welch_test_with_boot(
            ct["post_night_cm"].values.astype(float),
            cc["post_night_cm"].values.astype(float),
            f"{city} night CM/user",
        )
        # Standalone ₹25-fee variable CM (no fixed-cost cross-subsidy from free-delivery arm)
        ctrl_ord_sub = night_ord.loc[(night_ord["city"] == city) & (night_ord["experiment_group"] == "control")]
        treat_ord_sub = night_ord.loc[(night_ord["city"] == city) & (night_ord["experiment_group"] == "free_delivery")]
        ctrl_var_cm = float(ctrl_ord_sub["variable_cm"].sum())
        treat_var_cm = float(treat_ord_sub["variable_cm"].sum())
        ctrl_cm_standalone = (ctrl_var_cm - city_fixed_cost * (len(cc) / u_all)) / len(cc)
        treat_cm_standalone = (treat_var_cm - city_fixed_cost * (len(ct) / u_all)) / len(ct)
        city_rows.append({
            "city": city,
            "control_users": len(cc),
            "treatment_users": len(ct),
            "control_night_ord_per_user": ord_res["control"],
            "treat_night_ord_per_user": ord_res["treatment"],
            "order_lift_pct": ord_res["rel_lift_pct"],
            "order_p_value": ord_res["p_value"],
            "control_night_cm_per_user": cm_res["control"],
            "treat_night_cm_per_user": cm_res["treatment"],
            "control_cm_user_standalone": round(ctrl_cm_standalone, 4),
            "treat_cm_user_standalone": round(treat_cm_standalone, 4),
            "cm_diff_per_user": cm_res["diff"],
            "cm_p_value": cm_res["p_value"],
        })

    # Incremental unit economics summary (total treatment - scaled control)
    scale_factor = len(t) / len(ctrl)
    inc_night_orders = float(t["post_night_orders"].sum() - ctrl["post_night_orders"].sum() * scale_factor)
    inc_night_net_rev = float(
        delivered_sl.loc[delivered_sl["is_night"] & (delivered_sl["experiment_group"] == "free_delivery"), "net_revenue_gross"].sum()
        - delivered_sl.loc[delivered_sl["is_night"] & (delivered_sl["experiment_group"] == "control"), "net_revenue_gross"].sum() * scale_factor
    )
    inc_night_cm = float(t["post_night_cm"].sum() - ctrl["post_night_cm"].sum() * scale_factor)
    inc_total_cm = float(t["post_cm"].sum() - ctrl["post_cm"].sum() * scale_factor)
    waived_delivery_fees = float((delivered_sl.loc[delivered_sl["is_night"] & (delivered_sl["experiment_group"] == "free_delivery")]).shape[0] * 25.0)

    return {
        "results_df": results_df.drop(columns=["scale", "unit"]),
        "city_effects_df": pd.DataFrame(city_rows),
        "incremental_economics": {
            "treatment_users": len(t),
            "control_users": len(ctrl),
            "inc_night_orders": round(inc_night_orders, 1),
            "inc_night_net_revenue_inr": round(inc_night_net_rev, 2),
            "inc_night_cm_inr": round(inc_night_cm, 2),
            "inc_total_cm_inr": round(inc_total_cm, 2),
            "waived_delivery_fees_inr": round(waived_delivery_fees, 2),
            "inc_cm_per_inc_night_order": round(inc_night_cm / inc_night_orders, 2) if inc_night_orders else 0.0,
        },
    }

