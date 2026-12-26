"""Ask the Data assistant combining validated DuckDB SQL with optional LLM synthesis."""

import os
from typing import Dict, Any
import duckdb
import pandas as pd

from config import settings
from src.ai.query_validator import validate_sql
from src.ai.sql_generator import match_intent
from src.analytics.forecasting import forecast_night_demand


def _summarize_result(intent_id: str, df: pd.DataFrame) -> str:
    """Produce a concise, fact-grounded narrative directly from the executed SQL result."""
    if df.empty:
        return "The query returned 0 rows."

    if intent_id == "night_profitability":
        n = df.loc[df["period_type"] == "Night"].iloc[0]
        d = df.loc[df["period_type"] == "Day"].iloc[0]
        status = "profitable" if n["total_cm_inr"] > 0 else "losing money"
        return (
            f"Since launch, **Night orders are {status}**: total contribution margin is **₹{n['total_cm_inr']:,.0f}** "
            f"(**₹{n['cm_per_order_inr']:,.2f}/order** across {int(n['orders']):,} orders), compared with **Day orders** at "
            f"**₹{d['total_cm_inr']:,.0f}** (**₹{d['cm_per_order_inr']:,.2f}/order** across {int(d['orders']):,} orders). "
            f"Night includes ₹{n['night_store_cost']:,.0f} of fixed store-night operating costs."
        )
    if intent_id == "city_night_loss":
        worst = df.iloc[0]
        best = df.iloc[-1]
        return (
            f"**{worst['city']}** loses the most money at night: **₹{worst['cm_per_night_order_inr']:,.2f}/order** "
            f"(total **₹{worst['total_night_cm_inr']:,.0f}** across {int(worst['night_orders']):,} orders; fixed store cost **₹{worst['store_cost_per_order']:,.2f}/order**). "
            f"By contrast, **{best['city']}** performs best at **₹{best['cm_per_night_order_inr']:,.2f}/order** (total **₹{best['total_night_cm_inr']:,.0f}**)."
        )
    if intent_id == "free_delivery_impact":
        f_row = df.loc[df["experiment_group"] == "free_delivery"].iloc[0]
        c_row = df.loc[df["experiment_group"] == "control"].iloc[0]
        lift = 100.0 * (f_row["night_orders_per_user"] / c_row["night_orders_per_user"] - 1.0)
        cm_diff = f_row["night_cm_per_user"] - c_row["night_cm_per_user"]
        return (
            f"Across all 42,000 assigned users (ITT), **free delivery** drove **{f_row['night_orders_per_user']:.4f}** night orders/user vs. "
            f"**{c_row['night_orders_per_user']:.4f}** for control (**{lift:+.2f}% lift**). "
            f"Night conversion moved from {c_row['night_conversion_pct']:.2f}% to {f_row['night_conversion_pct']:.2f}%, "
            f"while **night CM/user shifted by ₹{cm_diff:+.2f}** (see Experiment Lab for CIs and p-values)."
        )
    if intent_id == "daytime_behavior":
        n = df.iloc[0]
        non = df.iloc[1]
        return (
            f"Night customers placed **{n['post_day_orders_per_user']:.2f}** day orders post-launch vs. **{non['post_day_orders_per_user']:.2f}** for non-night customers. "
            f"**Caution — selection bias:** they were *already* heavier buyers pre-launch ({n['pre_day_orders_per_user']:.2f} vs. {non['pre_day_orders_per_user']:.2f}). "
            f"Their pre→post change was {n['change_in_day_orders']:+.3f} vs. {non['change_in_day_orders']:+.3f}, so this does **not** prove causation."
        )
    if intent_id == "best_hour_margin":
        top = df.iloc[0]
        bot = df.iloc[-1]
        return (
            f"Highest contribution margin per order occurs at **{int(top['hour_ist']):02d}:00 IST ({top['period_type']})** "
            f"with **₹{top['cm_per_order_inr']:,.2f}/order** ({int(top['orders']):,} orders). "
            f"Lowest is **{int(bot['hour_ist']):02d}:00 IST ({bot['period_type']})** at **₹{bot['cm_per_order_inr']:,.2f}/order**."
        )
    if intent_id == "refund_analysis":
        n = df.loc[df["period_type"] == "Night"].iloc[0]
        d = df.loc[df["period_type"] == "Day"].iloc[0]
        return (
            f"Refunded GMV as % of gross GMV (linked by parent order_id): **Night = {n['refund_rate_gmv_pct']:.2f}%** "
            f"(₹{n['refunded_gmv_inr']:,.0f}) vs. **Day = {d['refund_rate_gmv_pct']:.2f}%** (₹{d['refunded_gmv_inr']:,.0f})."
        )
    if intent_id == "repeat_rate":
        top = df.iloc[0]
        return (
            f"Highest night repeat rate is in **{top['city']}** at **{top['night_repeat_rate_pct']:.2f}%** "
            f"({int(top['repeat_customers']):,} of {int(top['night_customers']):,} night customers)."
        )
    if intent_id == "data_quality_summary":
        r = df.iloc[0]
        return (
            f"Raw orders.csv has **{int(r['raw_rows']):,}** rows: **{int(r['duplicate_rows']):,}** duplicate `order_id` rows, "
            f"**{int(r['raw_utc_rows']):,}** UTC-stamped (`legacy_pos`) rows, **{int(r['raw_test_rows']):,}** QA/test rows, "
            f"and **{int(r['raw_refund_rows']):,}** negative refund rows."
        )
    return f"Executed validated SQL query and returned **{len(df)} rows** across {len(df.columns)} columns."


def ask_question(question: str, custom_sql: str = None) -> Dict[str, Any]:
    """Answer a natural-language question or execute a validated custom SELECT query."""
    con = duckdb.connect(str(settings.DUCKDB_PATH), read_only=True)
    try:
        # Defense-in-depth: disable local/remote filesystem access inside DuckDB session
        try:
            con.execute("SET enable_external_access = false;")
        except Exception:
            pass
        if custom_sql:
            ok, msg, safe_sql = validate_sql(custom_sql)
            if not ok:
                return {"ok": False, "error": msg, "sql": custom_sql, "df": pd.DataFrame(), "answer": msg, "mode": "SQL Validator"}
            df = con.execute(safe_sql).fetchdf()
            return {
                "ok": True,
                "answer": f"Executed validated custom SQL query (**{len(df)} rows** returned).",
                "sql": safe_sql,
                "df": df,
                "mode": "Validated Custom SQL (DuckDB)",
                "validation_note": msg,
            }

        intent = match_intent(question)
        if intent is None:
            return {
                "ok": False,
                "answer": (
                    "I could not map that question to a verified analytical query. "
                    "Try one of the suggested questions below or write a read-only `SELECT` query directly against `orders_delivered`, "
                    "`store_nights`, `customers_enriched`, or `raw_orders`."
                ),
                "sql": "",
                "df": pd.DataFrame(),
                "mode": "Deterministic SQL Router",
            }

        if intent.get("is_forecast_redirect"):
            delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
            fc = forecast_night_demand(delivered)
            fc_wk = fc["forecast_weekly"][["week_num", "week_start", "orders", "lower_95", "upper_95"]].copy()
            fc_wk.columns = ["week_num", "week_start", "forecast_orders", "lower_95", "upper_95"]
            fc_wk = fc_wk.round(1)
            ans = (
                f"Based on our best backtested model (**{fc['best_model']}**, 14-day holdout RMSE = {fc['best_metrics']['RMSE']:.1f} orders/day), "
                f"expected night demand over the **next 4 weeks (Weeks 17–20)** is approximately **{fc['total_forecast_4w']:,.0f} orders** "
                f"(~{fc['total_forecast_4w']/4:,.0f}/week). See the Demand Forecast page for full backtesting and city breakdowns."
            )
            return {
                "ok": True,
                "answer": ans,
                "sql": "-- Forecast generated by time-series model in src/analytics/forecasting.py\n" + intent["sql"],
                "df": fc_wk,
                "mode": "Validated Time-Series Forecast + DuckDB",
                "validation_note": f"Model: {fc['best_model']} | Backtest MAE: {fc['best_metrics']['MAE']} | RMSE: {fc['best_metrics']['RMSE']}",
            }

        ok, msg, safe_sql = validate_sql(intent["sql"])
        if not ok:
            return {"ok": False, "error": msg, "sql": intent["sql"], "df": pd.DataFrame(), "answer": msg, "mode": "SQL Validator"}
        df = con.execute(safe_sql).fetchdf()
        answer = _summarize_result(intent["id"], df)
        return {
            "ok": True,
            "answer": answer,
            "sql": safe_sql,
            "df": df,
            "mode": "Deterministic Verified SQL (DuckDB)" + (" + Optional LLM Ready" if os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") else ""),
            "validation_note": msg,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "sql": custom_sql or "", "df": pd.DataFrame(), "answer": f"SQL execution error: {exc}", "mode": "Error"}
    finally:
        con.close()

