"""Cached data access and global filter engine for Streamlit pages."""

import json
from typing import Dict, Any, Tuple
import pandas as pd
import streamlit as st

from config import settings
from src.cleaning.validation import run_cleaning_pipeline
from src.analytics.questions import answer_all_questions
from src.analytics.customer_analysis import analyze_night_vs_non_night_customers
from src.analytics.forecasting import forecast_night_demand
from src.statistics.randomization import check_randomization
from src.statistics.experiment import analyze_experiment
from src.statistics.novelty_effect import analyze_novelty_effect


@st.cache_resource(show_spinner=False)
def load_processed_bundle() -> Dict[str, Any]:
    """Load processed Parquet artifacts (auto-building them once on fresh deployments).

    Uses `st.cache_resource` so large read-only DataFrames are shared in memory
    rather than copied per session (keeps Streamlit Community Cloud RAM low).
    """
    if not settings.DELIVERED_PARQUET.exists() or not settings.DUCKDB_PATH.exists():
        required = [
            settings.ORDERS_CSV,
            settings.CUSTOMERS_CSV,
            settings.STORES_CSV,
            settings.RIDERS_CSV,
            settings.EXPERIMENT_CSV,
            settings.COST_SHEET_JSON,
            settings.RIDER_COST_CSV,
        ]
        missing = [str(p.name) for p in required if not p.exists()]
        if missing:
            st.error(f"Required raw dataset files are missing from `data/`: {', '.join(missing)}")
            st.stop()
        with st.spinner("Initializing Zippto analytical warehouse on first boot (~30–45s)..."):
            run_cleaning_pipeline(save=True)

    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    store_nights = pd.read_parquet(settings.STORE_NIGHT_PARQUET)
    customers = pd.read_parquet(settings.CUSTOMERS_ENRICHED_PARQUET)
    refunds = pd.read_parquet(settings.REFUNDS_PARQUET)
    with open(settings.AUDIT_JSON, "r", encoding="utf-8") as f:
        audit = json.load(f)
    return {
        "delivered": delivered,
        "store_nights": store_nights,
        "customers": customers,
        "refunds": refunds,
        "audit": audit,
        "cost_sheet": settings.load_cost_sheet(),
    }


@st.cache_data(show_spinner=False)
def load_questions_results():
    return answer_all_questions()


@st.cache_data(show_spinner=False)
def load_experiment_bundle():
    bundle = load_processed_bundle()
    delivered_sl = bundle["delivered"].loc[bundle["delivered"]["since_launch"]]
    rand = check_randomization(bundle["customers"])
    exp = analyze_experiment(bundle["customers"], delivered_sl)
    nov = analyze_novelty_effect(bundle["customers"], delivered_sl)
    return {"randomization": rand, "experiment": exp, "novelty": nov}


@st.cache_data(show_spinner=False)
def load_customer_bundle():
    bundle = load_processed_bundle()
    return analyze_night_vs_non_night_customers(bundle["customers"], bundle["delivered"])


@st.cache_data(show_spinner=False)
def load_forecast_bundle():
    bundle = load_processed_bundle()
    return forecast_night_demand(bundle["delivered"])


def apply_global_filters(
    delivered: pd.DataFrame,
    store_nights: pd.DataFrame,
    filters: Dict[str, Any],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Filter delivered orders and store_nights consistently across all dashboard views."""
    df = delivered
    sn = store_nights

    if filters.get("since_launch_only", True):
        df = df.loc[df["since_launch"]]

    cities = filters.get("cities", [])
    if cities:
        df = df.loc[df["city"].isin(cities)]
        sn = sn.loc[sn["city"].isin(cities)]

    date_range = filters.get("date_range")
    if date_range and len(date_range) == 2:
        d0, d1 = date_range
        df = df.loc[(df["order_date_ist"] >= d0) & (df["order_date_ist"] <= d1)]
        sn = sn.loc[(sn["order_date_ist"] >= d0) & (sn["order_date_ist"] <= d1)]

    weeks = filters.get("weeks", [])
    if weeks:
        df = df.loc[df["week_num"].isin(weeks)]
        sn = sn.loc[sn["week_num"].isin(weeks)]

    period = filters.get("period", "All")
    if period in ("Night", "Day"):
        df = df.loc[df["period_type"] == period]
        if period == "Day":
            sn = sn.iloc[0:0]

    hour_bands = filters.get("hour_bands", [])
    if hour_bands:
        df = df.loc[df["hour_band"].isin(hour_bands)]
        if "Night (00-04)" not in hour_bands:
            sn = sn.iloc[0:0]

    exp_group = filters.get("experiment_group", "All")
    if exp_group in ("free_delivery", "control"):
        df = df.loc[df["experiment_group"] == exp_group]
        # Note: store-night fixed costs are shared across experiment groups;
        # when filtered to one experiment group, allocate proportionally by order share
        # using `night_store_cost_alloc` already embedded on each order.
        sn = None

    return df, sn

