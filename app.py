"""Zippto Night Owl Intelligence — Main Streamlit Application."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
from config.settings import CANONICAL_CITIES, HOUR_BAND_ORDER
from dashboard.theme import inject_css
from dashboard.data_loader import load_processed_bundle, apply_global_filters
from dashboard import (
    overview,
    data_quality,
    business_questions,
    unit_economics,
    experimentation,
    customer_insights,
    forecasting,
    ask_data,
)

st.set_page_config(
    page_title="Zippto Night Owl Intelligence",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()

bundle = load_processed_bundle()
delivered_all = bundle["delivered"]
store_nights_all = bundle["store_nights"]

# Sidebar branding & navigation
with st.sidebar:
    st.markdown(
        """
        <div class="brand-box">
            <p class="brand-name">🦉 Zippto Night Owl</p>
            <p class="brand-tag">Are Late-Night Orders Making or Losing Money?</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page = st.radio(
        "NAVIGATION",
        [
            "01 · Executive Overview",
            "02 · Data Quality Audit",
            "03 · 12 Business Questions",
            "04 · Unit Economics",
            "05 · Experiment Lab",
            "06 · Customer Intelligence",
            "07 · Demand Forecast",
            "08 · Ask the Data",
        ],
        index=0,
    )

    st.markdown("---")
    st.markdown("#### Global Filters")

    since_launch_only = st.toggle("Since Launch Only (W9–W16)", value=True, help="Toggle off to include pre-launch baseline Weeks 1–8.")
    sel_cities = st.multiselect("City", options=CANONICAL_CITIES, default=CANONICAL_CITIES)

    base_df = delivered_all.loc[delivered_all["since_launch"]] if since_launch_only else delivered_all
    min_d = base_df["order_date_ist"].min()
    max_d = base_df["order_date_ist"].max()
    date_range = st.date_input("Date Range (IST)", value=(min_d, max_d), min_value=min_d, max_value=max_d)

    avail_weeks = sorted(int(w) for w in base_df["week_num"].unique())
    sel_weeks = st.multiselect("Week Number", options=avail_weeks, default=[])

    period = st.selectbox("Day vs Night", options=["All", "Night", "Day"], index=0)
    sel_bands = st.multiselect("Hour Band (IST)", options=HOUR_BAND_ORDER, default=[])
    exp_group = st.selectbox("Experiment Group", options=["All", "free_delivery", "control"], index=0)

    filters = {
        "since_launch_only": since_launch_only,
        "cities": sel_cities,
        "date_range": date_range if isinstance(date_range, (tuple, list)) and len(date_range) == 2 else (min_d, max_d),
        "weeks": sel_weeks,
        "period": period,
        "hour_bands": sel_bands,
        "experiment_group": exp_group,
    }

    st.markdown("---")
    st.caption(
        f"Data: 16 wks · {len(delivered_all):,} clean delivered orders  \n"
        "Timezone: Asia/Kolkata (IST)  \n"
        "Store cost: ₹2,300 / night-enabled store / night"
    )

filtered_df, filtered_sn = apply_global_filters(delivered_all, store_nights_all, filters)

page_map = {
    "01 · Executive Overview": overview.render,
    "02 · Data Quality Audit": data_quality.render,
    "03 · 12 Business Questions": business_questions.render,
    "04 · Unit Economics": unit_economics.render,
    "05 · Experiment Lab": experimentation.render,
    "06 · Customer Intelligence": customer_insights.render,
    "07 · Demand Forecast": forecasting.render,
    "08 · Ask the Data": ask_data.render,
}
page_map[page](filtered_df, filtered_sn, bundle, filters)

