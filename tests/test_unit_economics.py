"""Automated tests for unit economics and store-night cost allocation."""

import pandas as pd

from config import settings
from src.analytics.unit_economics import summarize_unit_economics, breakdown_by_dimension


def test_store_night_calendar_exhaustive_and_reconciled():
    stores = pd.read_csv(settings.STORES_CSV)
    sn = pd.read_parquet(settings.STORE_NIGHT_PARQUET)
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    cost_sheet = settings.load_cost_sheet()

    expected_stores = int(stores["night_enabled"].sum())
    expected_nights = 56  # Sep 28 to Nov 22 inclusive
    assert len(sn) == expected_stores * expected_nights

    expected_cost = len(sn) * float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    assert abs(sn["night_store_cost"].sum() - expected_cost) < 0.01
    assert abs(delivered["night_store_cost_alloc"].sum() - expected_cost) < 0.01


def test_unit_economics_reconciliation():
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    sn = pd.read_parquet(settings.STORE_NIGHT_PARQUET)
    sl = delivered.loc[delivered["since_launch"]]

    tot = summarize_unit_economics(sl, sn)
    city_df = breakdown_by_dimension(sl, "city")

    assert city_df["orders"].sum() == tot["orders"]
    assert abs(city_df["gmv"].sum() - tot["gmv"]) < 0.01
    assert abs(city_df["contribution_margin"].sum() - tot["contribution_margin"]) < 0.01

    # Manual check of formula
    manual_cm = (
        0.22 * (sl["gmv"].sum() - sl["discount"].sum())
        + sl["delivery_fee"].sum()
        - sl["rider_cost_per_order"].sum()
        - sl["packaging_cost"].sum()
        - sn["night_store_cost"].sum()
    )
    assert abs(manual_cm - tot["contribution_margin"]) < 0.01


def test_zero_order_store_night_handling():
    # Synthetic check: ensure build_store_night_calendar assigns fixed cost even when 0 orders exist
    from src.cleaning.validation import build_store_night_calendar
    stores = pd.read_csv(settings.STORES_CSV)
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    cost_sheet = settings.load_cost_sheet()
    # Drop all orders from one night-enabled store
    subset = delivered.loc[delivered["store_id"] != "SBEN00"]
    cal = build_store_night_calendar(subset, stores, cost_sheet)
    sben00 = cal.loc[cal["store_id"] == "SBEN00"]
    assert len(sben00) == 56
    assert sben00["is_zero_order_night"].all()
    assert abs(sben00["night_store_cost"].sum() - 56 * float(cost_sheet["night_store_cost_per_store_per_night_inr"])) < 0.01

