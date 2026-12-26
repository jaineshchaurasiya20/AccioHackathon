"""Page 05 — Experiment Lab: Randomization, ITT Lift, CIs, and Novelty Effect."""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from config.settings import COLORS
from dashboard.data_loader import load_experiment_bundle
from dashboard.theme import render_hero, render_kpi_card, style_plotly
from src.utils.calculations import fmt_p_value, fmt_inr_exact


def render(df, sn, bundle, filters):
    render_hero(
        "05 · EXPERIMENT LAB (M4)",
        "Free-Delivery Waiver: Causal Impact Evaluation",
        "Intention-to-treat (ITT) evaluation across ALL 42,000 assigned users (including non-converters), with SRM checks, Welch/bootstrap CIs, FDR correction, and novelty-effect interaction test. Note: global sidebar filters are intentionally locked on this page to preserve causal ITT validity.",
    )

    eb = load_experiment_bundle()
    rand = eb["randomization"]
    exp = eb["experiment"]
    nov = eb["novelty"]
    res_df = exp["results_df"]
    inc = exp["incremental_economics"]

    # Highlight KPIs
    ord_row = res_df.loc[res_df["metric"] == "Night Orders / Assigned User"].iloc[0]
    conv_row = res_df.loc[res_df["metric"] == "Night Conversion Rate (%)"].iloc[0]
    cm_row = res_df.loc[res_df["metric"] == "Night CM / Assigned User (₹)"].iloc[0]

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("SRM Check", "PASS" if not rand["srm_detected"] else "FAIL", f"p = {fmt_p_value(rand['srm_p_value'])}", "kpi-pos" if not rand["srm_detected"] else "kpi-neg")
    with c2:
        render_kpi_card("Night Orders Lift", f"{ord_row['rel_lift_pct']:+.2f}%", f"p = {fmt_p_value(ord_row['p_value'])}", "kpi-pos" if ord_row["rel_lift_pct"] > 0 else "kpi-neg")
    with c3:
        render_kpi_card("Night Conv. Lift", f"{conv_row['diff']:+.2f} pp", f"{conv_row['control']:.2f}% → {conv_row['treatment']:.2f}%", "kpi-neu")
    with c4:
        render_kpi_card("Night CM / User Diff", fmt_inr_exact(cm_row["diff"]), f"p = {fmt_p_value(cm_row['p_value'])}", "kpi-pos" if cm_row["diff"] >= 0 else "kpi-neg")
    with c5:
        render_kpi_card("Waived Fee Cost", f"₹{inc['waived_delivery_fees_inr']:,.0f}", f"+{inc['inc_night_orders']:,.0f} inc. night orders", "kpi-warn")

    tab1, tab2, tab3, tab4 = st.tabs([
        "1. Treatment Effects & CIs",
        "2. Randomization Validation",
        "3. Novelty Effect (W9–W16)",
        "4. City Heterogeneity & Economics",
    ])

    with tab1:
        st.markdown("### Primary & Secondary Outcomes (ITT + User-Clustered Order Metrics)")
        disp = res_df.copy()
        disp["95% CI"] = disp.apply(lambda r: f"[{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]", axis=1)
        disp["p-value"] = disp["p_value"].map(fmt_p_value)
        disp["FDR p-value"] = disp["p_value_fdr"].map(fmt_p_value)
        disp["Control"] = disp["control"].round(4)
        disp["Treatment"] = disp["treatment"].round(4)
        disp["Abs Diff"] = disp["diff"].round(4)
        disp["Rel Lift %"] = disp["rel_lift_pct"].map(lambda v: f"{v:+.2f}%" if pd.notna(v) else "—")
        disp["Sig (95%)"] = disp["significant_95"].map({True: "YES", False: "NO"})
        st.dataframe(
            disp[["level", "metric", "Control", "Treatment", "Abs Diff", "Rel Lift %", "95% CI", "p-value", "FDR p-value", "Sig (95%)", "test"]],
            width="stretch",
            hide_index=True,
        )

        # Forest plot of relative lift (%) on key ITT metrics
        forest_metrics = [
            "Night Conversion Rate (%)",
            "Night Orders / Assigned User",
            "Total Orders / Assigned User",
            "Day Orders / Assigned User",
            "GMV / Assigned User (₹)",
            "Net Revenue / Assigned User (₹)",
        ]
        f_sub = res_df.loc[res_df["metric"].isin(forest_metrics)].copy()
        f_sub["ci_lo_pct"] = 100.0 * f_sub["ci_low"] / f_sub["control"].abs()
        f_sub["ci_hi_pct"] = 100.0 * f_sub["ci_high"] / f_sub["control"].abs()
        fig_f = go.Figure()
        fig_f.add_trace(go.Scatter(
            x=f_sub["rel_lift_pct"],
            y=f_sub["metric"],
            mode="markers",
            marker=dict(size=10, color=[COLORS["green"] if p < 0.05 and l > 0 else (COLORS["red"] if p < 0.05 else COLORS["muted"]) for p, l in zip(f_sub["p_value"], f_sub["rel_lift_pct"])]),
            error_x=dict(
                type="data",
                symmetric=False,
                array=f_sub["ci_hi_pct"] - f_sub["rel_lift_pct"],
                arrayminus=f_sub["rel_lift_pct"] - f_sub["ci_lo_pct"],
                color="#94A3B8",
                thickness=1.8,
            ),
            name="Relative Lift % (95% CI)",
        ))
        fig_f.add_vline(x=0, line_dash="dash", line_color="#EF4444")
        fig_f.update_layout(xaxis_title="Relative Lift vs Control (%) with 95% CI")
        st.plotly_chart(style_plotly(fig_f, 340, "Forest Plot: Intention-to-Treat Relative Lift (%)"), width="stretch")

    with tab2:
        r1, r2 = st.columns([1.2, 1])
        with r1:
            st.markdown("### Baseline Covariate Balance (W1–W8 Pre-Launch)")
            bal = rand["balance_table"].copy()
            bal["p_value"] = bal["p_value"].map(fmt_p_value)
            bal["Balanced"] = bal["balanced"].map({True: "PASS", False: "CHECK"})
            st.dataframe(bal, width="stretch", hide_index=True)

            st.markdown(
                f"""
                <div class="callout {'callout-green' if rand['overall_randomization_pass'] else 'callout-amber'}">
                    <strong>Randomization Diagnostic Summary:</strong><br/>
                    • Split: <strong>{rand['n_treatment']:,}</strong> treatment ({rand['treatment_share_pct']:.2f}%) vs. <strong>{rand['n_control']:,}</strong> control
                    (SRM χ² = {rand['srm_chi2']:.3f}, p = {fmt_p_value(rand['srm_p_value'])})<br/>
                    • City distribution: χ² = {rand['city_chi2']:.3f} (df={rand['city_dof']}), p = {fmt_p_value(rand['city_p_value'])}<br/>
                    • Pre-launch night orders: <strong>{rand['pre_launch_night_orders']}</strong> (clean pre-period)
                </div>
                """,
                unsafe_allow_html=True,
            )
        with r2:
            cb = rand["city_balance_df"]
            fig_cb = go.Figure()
            fig_cb.add_trace(go.Bar(name="Control", x=cb["city"], y=cb["control"], marker_color=COLORS["control"]))
            fig_cb.add_trace(go.Bar(name="Free Delivery", x=cb["city"], y=cb["free_delivery"], marker_color=COLORS["treatment"]))
            fig_cb.update_layout(barmode="group", yaxis_title="Assigned Users")
            st.plotly_chart(style_plotly(fig_cb, 320, "Assigned Users by City & Group"), width="stretch")

    with tab3:
        wk = nov["weekly_df"]
        st.markdown(
            f"""
            <div class="callout {'callout-amber' if nov['interaction_p_value'] < 0.05 else ''}">
                <strong>Novelty-Effect Interaction Test (User-Clustered OLS):</strong><br/>
                Slope <code>treat × week_idx</code> = <strong>{nov['interaction_coef']:+.6f}</strong> orders/user/week
                (95% CI: [{nov['interaction_ci_low']:+.6f}, {nov['interaction_ci_high']:+.6f}], p = <strong>{fmt_p_value(nov['interaction_p_value'])}</strong>).<br/>
                First 2 weeks avg lift: <strong>{nov['early_2w_avg_lift_pct']:+.2f}%</strong> · Last 2 weeks avg lift: <strong>{nov['late_2w_avg_lift_pct']:+.2f}%</strong>.<br/>
                <em>{nov['verdict']}</em>
            </div>
            """,
            unsafe_allow_html=True,
        )
        n1, n2 = st.columns(2)
        with n1:
            fig_n = go.Figure()
            fig_n.add_trace(go.Scatter(
                x=wk["week_label"], y=wk["treat_night_ord_user"], name="Free Delivery",
                mode="lines+markers", line=dict(color=COLORS["treatment"], width=2.8),
            ))
            fig_n.add_trace(go.Scatter(
                x=wk["week_label"], y=wk["control_night_ord_user"], name="Control",
                mode="lines+markers", line=dict(color=COLORS["control"], width=2.8),
            ))
            fig_n.update_layout(yaxis_title="Night Orders / Assigned User")
            st.plotly_chart(style_plotly(fig_n, 340, "Weekly Night Orders per Assigned User"), width="stretch")
        with n2:
            fig_l = go.Figure()
            fig_l.add_trace(go.Bar(
                x=wk["week_label"], y=wk["rel_lift_pct"],
                marker_color=[COLORS["green"] if p < 0.05 else COLORS["amber"] for p in wk["p_value"]],
                text=[f"{v:+.1f}%" for v in wk["rel_lift_pct"]], textposition="outside",
                name="Night Lift %",
            ))
            fig_l.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
            fig_l.update_layout(yaxis_title="Relative Lift vs Control (%)")
            st.plotly_chart(style_plotly(fig_l, 340, "Weekly Relative Lift (%) — Green = p < 0.05"), width="stretch")

        st.dataframe(
            wk.assign(p_value=wk["p_value"].map(fmt_p_value)).round(4),
            width="stretch",
            hide_index=True,
        )

    with tab4:
        st.markdown("### City-Level Treatment Heterogeneity")
        st.caption(
            "`control_cm_user_standalone` allocates each city's fixed store-night cost (₹5,15,200) equally by assigned-user share "
            "(removing the cross-subsidy bias where higher-volume `free_delivery` absorbs >50% of fixed costs)."
        )
        ce = exp["city_effects_df"].copy()
        ce["order_p_value"] = ce["order_p_value"].map(fmt_p_value)
        ce["cm_p_value"] = ce["cm_p_value"].map(fmt_p_value)
        st.dataframe(ce.round(4), width="stretch", hide_index=True)

        st.markdown("### Incremental P&L of Free Delivery (8-Week Actuals)")
        inc_df = pd.DataFrame([
            {"Metric": "Incremental Night Orders (treatment vs scaled control)", "Value": f"{inc['inc_night_orders']:+,.1f}"},
            {"Metric": "Incremental Night Net Revenue (₹)", "Value": fmt_inr_exact(inc["inc_night_net_revenue_inr"])},
            {"Metric": "Waived Delivery Fees Foregone (₹25 × free_del night orders)", "Value": fmt_inr_exact(inc["waived_delivery_fees_inr"])},
            {"Metric": "Incremental Night Contribution Margin (₹)", "Value": fmt_inr_exact(inc["inc_night_cm_inr"])},
            {"Metric": "Incremental Total CM incl. Day Spillover (₹)", "Value": fmt_inr_exact(inc["inc_total_cm_inr"])},
            {"Metric": "Incremental Night CM per Incremental Order (₹)", "Value": fmt_inr_exact(inc["inc_cm_per_inc_night_order"])},
        ])
        st.dataframe(inc_df, width="stretch", hide_index=True)

