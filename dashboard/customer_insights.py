"""Page 06 — Customer Intelligence & Selection-Bias Analysis."""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

from config.settings import COLORS
from dashboard.data_loader import load_customer_bundle
from dashboard.theme import render_hero, render_kpi_card, style_plotly
from src.utils.calculations import fmt_p_value, fmt_inr_exact


def render(df, sn, bundle, filters):
    render_hero(
        "06 · CUSTOMER INTELLIGENCE",
        "Repeat Rates, Cohorts & Night-vs-Day Behavior",
        "Do night customers buy more during the day? Separating real behavioral change from self-selection bias using full pre-launch (W1–W8) vs post-launch (W9–W16) baselines. Note: uses full canonical customer base rather than sidebar filters.",
    )

    cb = load_customer_bundle()
    summary = cb["summary"]
    tests = cb["tests"]
    night_s = summary.loc[summary["is_night_customer"]].iloc[0]
    non_s = summary.loc[~summary["is_night_customer"]].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Night Customers (≥1)", f"{int(night_s['users']):,}", f"{100*night_s['users']/(night_s['users']+non_s['users']):.1f}% of base", "kpi-neu")
    with c2:
        render_kpi_card("Night Repeat Rate", f"{cb['night_repeat_rate_pct']:.2f}%", "≥2 night orders in 8W", "kpi-pos")
    with c3:
        render_kpi_card("Post Day Ord/User Diff", f"{tests['post_day_diff']:+.3f}", f"p = {fmt_p_value(tests['post_day_p'])}", "kpi-neu")
    with c4:
        render_kpi_card("Pre→Post DiD Shift", f"{tests['did_diff']:+.3f}", f"p = {fmt_p_value(tests['did_p'])}", "kpi-warn")

    st.markdown(
        f"""
        <div class="callout callout-amber">
            <strong>⚠️ Selection Bias Check (Correlation ≠ Causation):</strong><br/>
            Night customers placed <strong>{night_s['post_day_orders_per_user']:.2f}</strong> daytime orders post-launch vs.
            <strong>{non_s['post_day_orders_per_user']:.2f}</strong> for non-night customers (diff: <strong>{tests['post_day_diff']:+.3f}</strong>, p = {fmt_p_value(tests['post_day_p'])}).
            <em>However</em>, they were already heavier daytime buyers <strong>pre-launch</strong>
            (<strong>{night_s['pre_day_orders_per_user']:.2f}</strong> vs. <strong>{non_s['pre_day_orders_per_user']:.2f}</strong>, diff: <strong>{tests['pre_day_diff']:+.3f}</strong>, p = {fmt_p_value(tests['pre_day_p'])}).
            The Difference-in-Differences (pre→post shift) is only <strong>{tests['did_diff']:+.3f}</strong> orders/user (p = <strong>{fmt_p_value(tests['did_p'])}</strong>).
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        fig_s = go.Figure()
        for metric_col, label, clr in [
            ("pre_day_orders_per_user", "Pre-Launch Day Ord/User (W1–W8)", COLORS["control"]),
            ("post_day_orders_per_user", "Post-Launch Day Ord/User (W9–W16)", COLORS["blue"]),
        ]:
            fig_s.add_trace(go.Bar(name=label, x=summary["segment"], y=summary[metric_col], marker_color=clr, text=[f"{v:.2f}" for v in summary[metric_col]], textposition="outside"))
        fig_s.update_layout(barmode="group", yaxis_title="Daytime Orders per User")
        st.plotly_chart(style_plotly(fig_s, 350, "Daytime Frequency: Pre-Launch vs Post-Launch"), width="stretch")

    with col2:
        fd = cb["freq_dist"]
        fig_fd = go.Figure(go.Bar(
            x=fd["label"], y=fd["customers"],
            marker_color=COLORS["purple"],
            text=[f"{v:.1f}%" for v in fd["share_pct"]], textposition="outside",
        ))
        fig_fd.update_layout(xaxis_title="Night Orders Placed (8-Week Window)", yaxis_title="Number of Customers")
        st.plotly_chart(style_plotly(fig_fd, 350, "Night Order Frequency Distribution"), width="stretch")

    # Weekly daytime behavior + Cohort heatmap
    w_left, w_right = st.columns(2)
    with w_left:
        wd = cb["weekly_day"]
        fig_wd = go.Figure()
        for seg, clr in [("Night Customers", COLORS["purple"]), ("Non-Night Customers", COLORS["blue"])]:
            sub = wd.loc[wd["segment"] == seg]
            fig_wd.add_trace(go.Scatter(x=[f"W{int(w)}" for w in sub["week_num"]], y=sub["day_orders_per_user"], name=seg, mode="lines+markers", line=dict(color=clr, width=2.5)))
        fig_wd.update_layout(yaxis_title="Day Orders per User / Week")
        st.plotly_chart(style_plotly(fig_wd, 340, "Weekly Daytime Orders / User by Segment"), width="stretch")

    with w_right:
        cpct = cb["cohort_pct"]
        if not cpct.empty:
            fig_ch = px.imshow(
                cpct.round(1),
                labels=dict(x="Weeks Since First Night Order", y="Cohort Week", color="Retention %"),
                color_continuous_scale="Purples",
                text_auto=".1f",
                aspect="auto",
            )
            st.plotly_chart(style_plotly(fig_ch, 340, "Weekly Night Customer Retention Cohort (%)"), width="stretch")

    st.markdown("### City-Wise Customer Segmentation")
    cs = cb["city_seg"].copy()
    st.dataframe(cs.round(2), width="stretch", hide_index=True)

    st.markdown("### Segment Summary Table")
    st.dataframe(
        summary[[
            "segment", "users", "pre_day_orders_per_user", "post_day_orders_per_user",
            "day_orders_delta", "post_night_orders_per_user", "post_gmv_per_user", "post_cm_per_user", "avg_tenure_days"
        ]].round(3),
        width="stretch",
        hide_index=True,
    )

