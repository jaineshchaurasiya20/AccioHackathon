"""Page 07 — 4-Week Night Demand Forecast with Temporal Backtesting."""

import streamlit as st
import plotly.graph_objects as go

from config.settings import COLORS
from dashboard.data_loader import load_forecast_bundle
from dashboard.theme import render_hero, render_kpi_card, style_plotly


def render(df, sn, bundle, filters):
    render_hero(
        "07 · DEMAND FORECAST",
        "4-Week Night Demand Forecast (Weeks 17–20)",
        "Strict temporal holdout validation (42 train days / 14 test days — zero random shuffling) comparing 5 candidate time-series models. Note: uses the full 56-day post-launch series rather than sidebar filters.",
    )

    fc = load_forecast_bundle()
    bm = fc["best_metrics"]
    hd = fc["historical_daily"]
    fd = fc["forecast_daily"]
    fw = fc["forecast_weekly"]
    hw = fc["historical_weekly"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Selected Model", fc["best_model"], "Lowest 14d holdout RMSE", "kpi-neu")
    with c2:
        render_kpi_card("Expected 4W Orders", f"{fc['total_forecast_4w']:,.0f}", f"~{fc['total_forecast_4w']/4:,.0f}/week", "kpi-pos")
    with c3:
        render_kpi_card("Holdout MAE", f"{bm['MAE']:.1f} / day", f"MAPE: {bm['MAPE_pct']:.2f}%", "kpi-neu")
    with c4:
        render_kpi_card("Holdout RMSE", f"{bm['RMSE']:.1f} / day", f"Residual SD: {fc['residual_std_daily']:.1f}", "kpi-neu")

    # Main daily forecast chart with 80% & 95% intervals
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=list(fd["date"]) + list(fd["date"][::-1]),
        y=list(fd["upper_95"]) + list(fd["lower_95"][::-1]),
        fill="toself", fillcolor="rgba(139,92,246,0.14)",
        line=dict(color="rgba(255,255,255,0)"),
        name="95% Prediction Interval", hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=list(fd["date"]) + list(fd["date"][::-1]),
        y=list(fd["upper_80"]) + list(fd["lower_80"][::-1]),
        fill="toself", fillcolor="rgba(139,92,246,0.28)",
        line=dict(color="rgba(255,255,255,0)"),
        name="80% Prediction Interval", hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=hd["order_date_ist"], y=hd["orders"],
        name="Actual Night Orders", mode="lines+markers",
        line=dict(color=COLORS["blue"], width=2.2), marker=dict(size=4),
    ))
    fig.add_trace(go.Scatter(
        x=fd["date"], y=fd["forecast_orders"],
        name=f"Forecast ({fc['best_model']})", mode="lines+markers",
        line=dict(color=COLORS["purple"], width=2.5, dash="dot"), marker=dict(size=4),
    ))
    fig.update_layout(yaxis_title="Daily Night Orders")
    st.plotly_chart(style_plotly(fig, 400, "Daily Night Orders: 8-Week History + 4-Week Forecast"), width="stretch")

    left, right = st.columns([1, 1.15])
    with left:
        st.markdown("### Model Backtest Comparison (14-Day Holdout)")
        st.dataframe(fc["model_comparison"], width="stretch", hide_index=True)

        st.markdown("### Weekly Forecast (Weeks 17–20)")
        st.dataframe(
            fw[["week_num", "week_start", "orders", "lower_80", "upper_80", "lower_95", "upper_95"]].round(0).rename(
                columns={"orders": "expected_orders"}
            ),
            width="stretch",
            hide_index=True,
        )

    with right:
        bt = fc["backtest_df"]
        fig_bt = go.Figure()
        fig_bt.add_trace(go.Scatter(x=bt["date"], y=bt["actual"], name="Actual (Holdout)", mode="lines+markers", line=dict(color=COLORS["text"], width=2.6)))
        fig_bt.add_trace(go.Scatter(x=bt["date"], y=bt[fc["best_model"]], name=fc["best_model"], mode="lines+markers", line=dict(color=COLORS["green"], width=2.2, dash="dash")))
        fig_bt.add_trace(go.Scatter(x=bt["date"], y=bt["7-Day Moving Average"], name="7-Day Moving Avg", mode="lines", line=dict(color=COLORS["amber"], width=1.6, dash="dot")))
        fig_bt.update_layout(yaxis_title="Daily Night Orders")
        st.plotly_chart(style_plotly(fig_bt, 340, "Out-of-Sample Backtest (Final 14 Days)"), width="stretch")

    st.markdown("### City-Level 4-Week Night Demand Forecast")
    st.dataframe(fc["city_forecasts"], width="stretch", hide_index=True)

    st.markdown(
        """
        <div class="callout">
            <strong>Forecasting Limitations:</strong> Only 8 weeks (56 days) of post-launch night history exist, so monthly
            and annual seasonality cannot be estimated. Forecasts assume current pricing and the 50/50 free-delivery split remain unchanged;
            if Zippto ends free delivery or closes unprofitable cities, demand will shift accordingly.
        </div>
        """,
        unsafe_allow_html=True,
    )

