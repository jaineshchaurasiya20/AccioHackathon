"""Page 01 — Executive Overview."""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

from config.settings import COLORS
from dashboard.theme import render_hero, render_kpi_card, style_plotly
from src.analytics.unit_economics import summarize_unit_economics, breakdown_by_dimension
from src.utils.calculations import fmt_inr, fmt_inr_exact, fmt_pct


def render(df, sn, bundle, filters):
    render_hero(
        "01 · EXECUTIVE OVERVIEW",
        "Zippto Night Owl Intelligence",
        "Are late-night (00:00–04:00 IST) orders making or losing money? Evidence-backed reconciliation across 4 cities and 42,000 assigned users.",
    )

    if df.empty:
        st.warning("No orders match the current filters. Adjust filters in the sidebar.")
        return

    metrics = summarize_unit_economics(df, sn)
    night_df = df.loc[df["is_night"]]
    day_df = df.loc[~df["is_night"]]
    night_share = 100.0 * len(night_df) / len(df)
    night_cust = night_df.groupby("customer_id").size()
    night_repeat_rate = 100.0 * (night_cust >= 2).mean() if len(night_cust) else 0.0

    # Row 1 KPIs (5 glass cards)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Delivered Orders", f"{metrics['orders']:,}", f"Night share: {night_share:.2f}%", "kpi-neu")
    with c2:
        render_kpi_card("Gross GMV", fmt_inr(metrics["gmv"]), f"AOV: {fmt_inr_exact(metrics['aov'])}", "kpi-neu")
    with c3:
        render_kpi_card("Net GMV (Post-Refund)", fmt_inr(metrics["net_gmv"]), f"Refund rate: {fmt_pct(metrics['refund_rate_pct'])}", "kpi-warn")
    with c4:
        cm_cls = "kpi-pos" if metrics["contribution_margin"] >= 0 else "kpi-neg"
        render_kpi_card("Contribution Margin", fmt_inr(metrics["contribution_margin"]), f"{fmt_pct(metrics['cm_margin_pct_of_net_rev'])} of net rev", cm_cls)
    with c5:
        cmo_cls = "kpi-pos" if metrics["cm_per_order"] >= 0 else "kpi-neg"
        render_kpi_card("CM / Order", fmt_inr_exact(metrics["cm_per_order"]), f"Net Rev/ord: {fmt_inr_exact(metrics['net_rev_per_order'])}", cmo_cls)

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    # Row 2 KPIs
    d1, d2, d3, d4, d5 = st.columns(5)
    with d1:
        render_kpi_card("Night Orders", f"{len(night_df):,}", f"Day: {len(day_df):,}", "kpi-neu")
    with d2:
        render_kpi_card("Night Repeat Rate", fmt_pct(night_repeat_rate), f"{len(night_cust):,} night buyers", "kpi-pos" if night_repeat_rate >= 40 else "kpi-neu")
    with d3:
        render_kpi_card("On-Time SLA", fmt_pct(metrics["on_time_pct"]), f"Night: {100*night_df['is_on_time'].mean():.1f}%" if len(night_df) else "—", "kpi-pos")
    with d4:
        render_kpi_card("Refunded GMV", fmt_inr(metrics["refunds"]), f"{int(df['is_refunded'].sum()):,} orders", "kpi-warn")
    with d5:
        render_kpi_card("Night Store Cost", fmt_inr(metrics["night_store_cost"]), "Full calendar incl. 0-ord", "kpi-neg" if metrics["night_store_cost"] > 0 else "kpi-neu")

    st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)

    # Dynamic Verdict Callout (uses filtered night & day CM)
    if len(night_df) and len(day_df):
        n_m = summarize_unit_economics(night_df, sn)
        d_m = summarize_unit_economics(day_df, sn.iloc[0:0] if sn is not None else None)
        city_n = breakdown_by_dimension(night_df, "city", sort_by="cm_per_order", ascending=False)
        best_city = city_n.iloc[0]
        worst_city = city_n.iloc[-1]
        tone = "callout-green" if n_m["cm_per_order"] >= 0 else "callout-red"
        verdict_word = "profitable" if n_m["cm_per_order"] >= 0 else "loss-making"
        st.markdown(
            f"""
            <div class="callout {tone}">
                <strong>Executive Snapshot:</strong> Under the active filters, <strong>Night orders are {verdict_word}</strong>
                at <strong>{fmt_inr_exact(n_m['cm_per_order'])}/order</strong> (Total: <strong>{fmt_inr(n_m['contribution_margin'])}</strong>),
                vs. <strong>Day orders at {fmt_inr_exact(d_m['cm_per_order'])}/order</strong> (Total: <strong>{fmt_inr(d_m['contribution_margin'])}</strong>).
                Strongest night city: <strong>{best_city['city']} ({fmt_inr_exact(best_city['cm_per_order'])}/ord)</strong> ·
                Weakest night city: <strong>{worst_city['city']} ({fmt_inr_exact(worst_city['cm_per_order'])}/ord)</strong>.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Charts Row 1: Night vs Day Unit Economics + City Night Profitability
    left, right = st.columns([1, 1.15])
    with left:
        p_df = breakdown_by_dimension(df, "period_type")
        if not p_df.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(name="Net Rev / Order", x=p_df["period_type"], y=p_df["net_rev_per_order"], marker_color=COLORS["blue"]))
            fig.add_trace(go.Bar(name="Rider + Pack + Store Cost / Ord", x=p_df["period_type"], y=p_df["rider_cost_per_order"] + p_df["packaging_per_order"] + p_df["night_store_cost_per_order"], marker_color=COLORS["amber"]))
            fig.add_trace(go.Bar(name="CM / Order", x=p_df["period_type"], y=p_df["cm_per_order"], marker_color=[COLORS["green"] if v >= 0 else COLORS["red"] for v in p_df["cm_per_order"]]))
            fig.update_layout(barmode="group", yaxis_title="₹ per Order")
            st.plotly_chart(style_plotly(fig, 360, "Night vs Day: Per-Order Economics (₹)"), width="stretch")

    with right:
        city_src = night_df if not night_df.empty else df
        c_df = breakdown_by_dimension(city_src, "city", sort_by="cm_per_order", ascending=True)
        label_suffix = "Night Orders" if not night_df.empty else "Selected Orders"
        if not c_df.empty:
            fig = go.Figure(
                go.Bar(
                    x=c_df["cm_per_order"],
                    y=c_df["city"],
                    orientation="h",
                    marker_color=[COLORS["green"] if v >= 0 else COLORS["red"] for v in c_df["cm_per_order"]],
                    text=[f"₹{v:,.2f}/ord  (Total {fmt_inr(t)})" for v, t in zip(c_df["cm_per_order"], c_df["contribution_margin"])],
                    textposition="outside",
                )
            )
            fig.add_vline(x=0, line_dash="dash", line_color="#94A3B8", line_width=1)
            fig.update_layout(xaxis_title="Contribution Margin per Order (₹)")
            max_abs = max(abs(c_df["cm_per_order"].min()), abs(c_df["cm_per_order"].max()), 10)
            fig.update_xaxes(range=[c_df["cm_per_order"].min() - max_abs * 0.4, c_df["cm_per_order"].max() + max_abs * 0.65])
            st.plotly_chart(style_plotly(fig, 360, f"City Profitability ({label_suffix})"), width="stretch")

    # Charts Row 2: Weekly Revenue vs CM Trend
    w_df = breakdown_by_dimension(df, ["week_num", "period_type"], sort_by="week_num")
    if not w_df.empty:
        fig_w = make_subplots(specs=[[{"secondary_y": True}]])
        for period, clr in [("Night", COLORS["night"]), ("Day", COLORS["day"])]:
            sub = w_df.loc[w_df["period_type"] == period]
            if not sub.empty:
                fig_w.add_trace(
                    go.Bar(x=[f"W{int(w)}" for w in sub["week_num"]], y=sub["orders"], name=f"{period} Orders", marker_color=clr, opacity=0.72),
                    secondary_y=False,
                )
        w_tot = breakdown_by_dimension(df, "week_num", sort_by="week_num")
        fig_w.add_trace(
            go.Scatter(
                x=[f"W{int(w)}" for w in w_tot["week_num"]],
                y=w_tot["contribution_margin"] / 1e5,
                name="Total CM (₹ Lakhs)",
                mode="lines+markers",
                line=dict(color=COLORS["green"], width=3),
                marker=dict(size=7),
            ),
            secondary_y=True,
        )
        fig_w.update_layout(barmode="stack")
        fig_w.update_yaxes(title_text="Delivered Orders", secondary_y=False)
        fig_w.update_yaxes(title_text="Contribution Margin (₹ Lakhs)", secondary_y=True, showgrid=False)
        st.plotly_chart(style_plotly(fig_w, 370, "Weekly Order Volume (Stacked) vs Total Contribution Margin"), width="stretch")

    # Key Insights Grid
    st.markdown("### Key Evidence-Based Takeaways")
    city_all = breakdown_by_dimension(df, "city", sort_by="net_gmv", ascending=False)
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(
            f"""
            <div class="callout">
                <strong>1. Revenue vs Margin Gap</strong><br/>
                Gross GMV of <strong>{fmt_inr(metrics['gmv'])}</strong> yields <strong>{fmt_inr(metrics['net_revenue'])}</strong>
                net revenue (22% take on GMV − discounts + delivery fees). After rider ({fmt_inr(metrics['rider_cost'])}),
                packaging ({fmt_inr(metrics['packaging_cost'])}), and night store fixed costs ({fmt_inr(metrics['night_store_cost'])}),
                net CM is <strong>{fmt_inr(metrics['contribution_margin'])}</strong>.
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k2:
        top_c = city_all.iloc[0]
        st.markdown(
            f"""
            <div class="callout callout-green">
                <strong>2. Density Drives Viability</strong><br/>
                Fixed night store costs (₹2,300/store/night) are spread over far fewer orders in Tier-1.5 markets.
                <strong>{top_c['city']}</strong> leads Net GMV at <strong>{fmt_inr(top_c['net_gmv'])}</strong>
                ({int(top_c['orders']):,} orders), creating markedly stronger fixed-cost absorption.
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""
            <div class="callout callout-amber">
                <strong>3. Strategic Decision Path</strong><br/>
                Do <em>not</em> evaluate night orders only on gross revenue or order-level variable margin.
                Explore <strong>Unit Economics</strong> for the full store-night waterfall and <strong>Experiment Lab</strong>
                to verify whether free delivery pays back incremental cost.
            </div>
            """,
            unsafe_allow_html=True,
        )

