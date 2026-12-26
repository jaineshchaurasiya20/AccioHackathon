"""Randomization validation, SRM check, and baseline covariate balance tests."""

from typing import Dict, Any
import numpy as np
import pandas as pd
from scipy import stats


def _smd(mean_t: float, mean_c: float, var_t: float, var_c: float) -> float:
    denom = np.sqrt(0.5 * (var_t + var_c))
    if denom == 0:
        return 0.0
    return float((mean_t - mean_c) / denom)


def check_randomization(customers_enriched: pd.DataFrame) -> Dict[str, Any]:
    """Validate sample ratio, city balance, and pre-launch covariate balance."""
    c = customers_enriched.copy()
    t = c.loc[c["experiment_group"] == "free_delivery"]
    ctrl = c.loc[c["experiment_group"] == "control"]

    n_total = len(c)
    n_t = len(t)
    n_c = len(ctrl)

    # 1. Sample Ratio Mismatch (SRM) test against 50:50
    chi2_srm, p_srm = stats.chisquare([n_t, n_c], f_exp=[n_total / 2.0, n_total / 2.0])
    srm_flag = bool(p_srm < 0.01)

    # 2. City distribution chi-square test
    city_ct = pd.crosstab(c["city"], c["experiment_group"])
    chi2_city, p_city, dof_city, _ = stats.chi2_contingency(city_ct)

    # 3. Pre-experiment continuous baseline balance checks
    covariates = [
        ("pre_orders", "Pre-Launch Orders / User (W1-W8)"),
        ("pre_gmv", "Pre-Launch GMV / User (₹)"),
        ("pre_cm", "Pre-Launch Contribution Margin / User (₹)"),
        ("tenure_days_at_launch", "Account Tenure at Launch (Days)"),
    ]
    balance_rows = []
    for col, label in covariates:
        vt = t[col].values.astype(float)
        vc = ctrl[col].values.astype(float)
        stat, pval = stats.ttest_ind(vt, vc, equal_var=False)
        smd = _smd(vt.mean(), vc.mean(), vt.var(ddof=1), vc.var(ddof=1))
        balance_rows.append({
            "covariate": label,
            "control_mean": round(float(vc.mean()), 4),
            "treatment_mean": round(float(vt.mean()), 4),
            "abs_diff": round(float(vt.mean() - vc.mean()), 4),
            "smd": round(smd, 4),
            "t_stat": round(float(stat), 4),
            "p_value": float(pval),
            "balanced": bool(abs(smd) < 0.05 and pval >= 0.05),
        })

    # Pre-launch night ordering check (should be 0 for both since launched Week 9)
    pre_night_total = int(c["pre_night_orders"].sum())

    # City balance percentage table
    city_bal = (
        c.groupby(["city", "experiment_group"], as_index=False)
        .size()
        .pivot(index="city", columns="experiment_group", values="size")
        .fillna(0)
        .astype(int)
        .reset_index()
    )
    city_bal["total"] = city_bal["control"] + city_bal["free_delivery"]
    city_bal["treatment_share_pct"] = 100.0 * city_bal["free_delivery"] / city_bal["total"]

    all_balanced = (not srm_flag) and (p_city >= 0.05) and all(r["balanced"] for r in balance_rows)

    return {
        "n_total": n_total,
        "n_treatment": n_t,
        "n_control": n_c,
        "treatment_share_pct": round(100.0 * n_t / n_total, 3),
        "srm_chi2": round(float(chi2_srm), 4),
        "srm_p_value": float(p_srm),
        "srm_detected": srm_flag,
        "city_chi2": round(float(chi2_city), 4),
        "city_dof": int(dof_city),
        "city_p_value": float(p_city),
        "city_balance_df": city_bal,
        "balance_table": pd.DataFrame(balance_rows),
        "pre_launch_night_orders": pre_night_total,
        "overall_randomization_pass": bool(all_balanced),
    }

