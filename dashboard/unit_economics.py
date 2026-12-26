"""Page 04 — Unit Economics & Store-Night Cost Allocation."""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

from config.settings import COLORS, HOUR_BAND_ORDER
from dashboard.theme import render_hero, render_kpi_card, style_plotly
from src.analytics.unit_economics import (
    summarize_unit_economics,
    breakdown_by_dimension,
    build_scenario_comparison,
)
from src.utils.calculations import fmt_inr, fmt_inr_exact, fmt_pct


def render(df, sn, bundle, filters):
    render_hero(
        "04 · UNIT ECONOMICS (M2)",
        "Contribution Margin Waterfall & Store-Night Economics",
        "Exact cost_sheet.json accounting: Net Revenue = 22% × (GMV − Discount) + Delivery Fee, minus hourly rider cost, ₹7 packaging, and ₹2,300/store/night fixed cost.",
    )

    if df.empty:
        st.warning("No orders match the active filters.")
        return

    m = summarize_unit_economics(df, sn)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Net Rev / Order", fmt_inr_exact(m["net_rev_per_order"]), f"22%*(GMV−Disc)+Fee", "kpi-neu")
    with c2:
        render_kpi_card("Rider Cost / Order", fmt_inr_exact(m["rider_cost_per_order"]), "₹58 night / ₹42 shoulder / ₹34 day", "kpi-warn")
    with c3:
        render_kpi_card("Store Cost / Order", fmt_inr_exact(m["night_store_cost_per_order"]), f"Total: {fmt_inr(m['night_store_cost'])}", "kpi-warn")
    with c4:
        v_cls = "kpi-pos" if m["variable_cm_per_order"] >= 0 else "kpi-neg"
        render_kpi_card("Variable CM / Order", fmt_inr_exact(m["variable_cm_per_order"]), "Before fixed store cost", v_cls)
    with c5:
        cm_cls = "kpi-pos" if m["cm_per_order"] >= 0 else "kpi-neg"
        render_kpi_card("Fully Loaded CM / Ord", fmt_inr_exact(m["cm_per_order"]), f"Total: {fmt_inr(m['contribution_margin'])}", cm_cls)

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    # Row 1: Per-order Waterfall & Accounting Sensitivity
    left, right = st.columns([1.25, 1])
    with left:
        goods_m = 0.22 * (m["gmv"] - m["discount"]) / m["orders"]
        del_f = m["delivery_fee"] / m["orders"]
        rider = m["rider_cost_per_order"]
        pack = m["packaging_per_order"]
        store = m["night_store_cost_per_order"]
        final_cm = goods_m + del_f - rider - pack - store

        fig = go.Figure(go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "relative", "relative", "total"],
            x=["Goods Margin\n(22% Net)", "Delivery\nFee", "Rider\nCost", "Packaging\nCost", "Night Store\nFixed Cost", "Contribution\nMargin"],
            y=[goods_m, del_f, -rider, -pack, -store, final_cm],
            text=[f"+₹{goods_m:,.2f}", f"+₹{del_f:,.2f}", f"-₹{rider:,.2f}", f"-₹{pack:,.2f}", f"-₹{store:,.2f}", f"₹{final_cm:,.2f}"],
            textposition="outside",
            connector=dict(line=dict(color="#475569")),
            increasing=dict(marker=dict(color=COLORS["green"])),
            decreasing=dict(marker=dict(color=COLORS["red"])),
            totals=dict(marker=dict(color=COLORS["purple"] if final_cm >= 0 else COLORS["red"])),
        ))
        fig.update_layout(yaxis_title="₹ per Delivered Order")
        st.plotly_chart(style_plotly(fig, 380, "Per-Order Contribution Margin Waterfall (₹)"), width="stretch")

    with right:
        st.markdown("### Refund Accounting Sensitivity")
        sens_df = {
            "Accounting Basis": [
                "Primary (cost_sheet.json): 22%×(GMV−Disc)+Fee",
                "Post-Refund Margin: 22%×(GMV−Refund−Disc)+Fee",
                "Conservative Full-Refund Loss: Primary − Refund",
            ],
            "Total CM (₹)": [
                f"₹{m['contribution_margin']:,.0f}",
                f"₹{m['contribution_margin_post_refund']:,.0f}",
                f"₹{m['contribution_margin_full_refund']:,.0f}",
            ],
            "CM / Order (₹)": [
                f"₹{m['cm_per_order']:,.2f}",
                f"₹{m['cm_per_order_post_refund']:,.2f}",
                f"₹{m['contribution_margin_full_refund'] / m['orders']:,.2f}",
            ],
        }
        st.dataframe(sens_df, width="stretch", hide_index=True)

        st.markdown(
            f"""
            <div class="callout">
                <strong>Variable vs Fixed Cost Trap:</strong><br/>
                Order-level variable CM is <strong>{fmt_inr_exact(m['variable_cm_per_order'])}/order</strong>,
                but fixed store-night costs absorb <strong>{fmt_inr_exact(m['night_store_cost_per_order'])}/order</strong>.
                Always evaluate night operations on <em>fully loaded</em> CM, never variable CM alone.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Row 2: Hourly Contribution Margin & Hour Band Table
    h_df = breakdown_by_dimension(df, ["order_hour_ist", "period_type"], sort_by="order_hour_ist")
    if not h_df.empty:
        fig_h = go.Figure()
        for p_type, clr in [("Night", COLORS["night"]), ("Day", COLORS["day"])]:
            sub = h_df.loc[h_df["period_type"] == p_type]
            if not sub.empty:
                fig_h.add_trace(go.Bar(
                    x=sub["order_hour_ist"],
                    y=sub["cm_per_order"],
                    name=f"{p_type} Hours",
                    marker_color=clr,
                    text=[f"₹{v:.0f}" for v in sub["cm_per_order"]],
                    textposition="outside",
                ))
        fig_h.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
        fig_h.update_layout(xaxis=dict(tickmode="linear", dtick=1, title="Hour of Day (IST)"), yaxis_title="CM per Order (₹)")
        st.plotly_chart(style_plotly(fig_h, 360, "Contribution Margin per Order by Hour of Day (IST)"), width="stretch")

    # Hour Band & City Matrix
    b1, b2 = st.columns(2)
    with b1:
        hb = breakdown_by_dimension(df, "hour_band")
        if not hb.empty:
            hb["_ord"] = hb["hour_band"].apply(lambda x: HOUR_BAND_ORDER.index(x) if x in HOUR_BAND_ORDER else 99)
            hb = hb.sort_values("_ord").drop(columns=["_ord"])
            st.markdown("### Hour Band Economics")
            st.dataframe(
                hb[["hour_band", "orders", "aov", "net_rev_per_order", "rider_cost_per_order", "night_store_cost_per_order", "cm_per_order", "contribution_margin"]].round(2),
                width="stretch",
                hide_index=True,
            )
    with b2:
        cp = breakdown_by_dimension(df, ["city", "period_type"], sort_by="city")
        if not cp.empty:
            st.markdown("### City × Period Profitability")
            st.dataframe(
                cp[["city", "period_type", "orders", "net_rev_per_order", "rider_cost_per_order", "night_store_cost_per_order", "cm_per_order", "contribution_margin"]].round(2),
                width="stretch",
                hide_index=True,
            )

    # Order-level CM distribution & Strategic Scenarios (using full post-launch dataset for decision scenarios)
    d_sl = bundle["delivered"].loc[bundle["delivered"]["since_launch"]]
    c_left, c_right = st.columns([1, 1.35])
    with c_left:
        sample = df.sample(min(len(df), 12000), random_state=42)
        fig_d = px.histogram(
            sample,
            x="contribution_margin",
            color="period_type",
            nbins=60,
            barmode="overlay",
            color_discrete_map={"Night": COLORS["night"], "Day": COLORS["day"]},
            opacity=0.65,
        )
        fig_d.add_vline(x=0, line_dash="dash", line_color="#EF4444")
        fig_d.update_layout(xaxis_title="Order-Level Contribution Margin (₹)", yaxis_title="Order Count")
        st.plotly_chart(style_plotly(fig_d, 340, "Contribution Margin Distribution (Sampled)"), width="stretch")

    with c_right:
        st.markdown("### Strategic Decision Scenarios (All Post-Launch Data)")
        scen = build_scenario_comparison(d_sl)
        st.dataframe(
            scen.assign(
                **{
                    "Night CM (8W)": scen["night_cm_8w"].map(lambda v: fmt_inr_exact(v, 0)),
                    "Total CM (8W)": scen["total_cm_8w"].map(lambda v: fmt_inr_exact(v, 0)),
                    "Annualized Night CM": scen["night_cm_annualized"].map(lambda v: fmt_inr(v)),
                }
            )[["scenario", "night_orders_8w", "Night CM (8W)", "Total CM (8W)", "Annualized Night CM", "note"]],
            width="stretch",
            hide_index=True,
        )

