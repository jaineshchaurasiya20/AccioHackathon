"""Automated tests for data cleaning, reconciliation, and invariants."""

import json
import pandas as pd

from config import settings


def test_reconciliation_equation_balances():
    with open(settings.AUDIT_JSON, "r", encoding="utf-8") as f:
        audit = json.load(f)
    assert audit["reconciliation"]["balanced"] is True
    assert audit["reconciliation"]["lhs"] == audit["final_delivered_orders"]


def test_no_duplicate_order_ids():
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    clean_all = pd.read_parquet(settings.CLEAN_ALL_PARQUET)
    assert delivered["order_id"].nunique() == len(delivered)
    assert clean_all["order_id"].nunique() == len(clean_all)


def test_no_test_orders_in_delivered():
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    assert (delivered["is_test"] == True).sum() == 0
    assert delivered["customer_id"].str.contains("TEST", case=False, na=False).sum() == 0


def test_no_negative_gmv_or_refunds_counted_as_orders():
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    assert (delivered["gmv"] <= 0).sum() == 0
    assert (delivered["status"] != "DELIVERED").sum() == 0
    assert delivered["order_id"].str.endswith("-R").sum() == 0


def test_refund_conservation():
    refunds = pd.read_parquet(settings.REFUNDS_PARQUET)
    clean_all = pd.read_parquet(settings.CLEAN_ALL_PARQUET)
    assert abs(refunds["refund_amount"].sum() - clean_all["refund_amount"].sum()) < 0.01


def test_city_normalization_matches_stores():
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    stores = pd.read_csv(settings.STORES_CSV)
    assert set(delivered["city"].unique()) == set(settings.CANONICAL_CITIES)
    merged = delivered[["store_id", "city"]].merge(stores[["store_id", "city"]], on="store_id", suffixes=("_ord", "_store"))
    assert (merged["city_ord"] != merged["city_store"]).sum() == 0


def test_timezone_and_night_day_partition():
    delivered = pd.read_parquet(settings.DELIVERED_PARQUET)
    sl = delivered.loc[delivered["since_launch"]]
    assert (sl["is_night"].sum() + (~sl["is_night"]).sum()) == len(sl)
    # Night must strictly be hours 0, 1, 2, 3 IST
    assert set(sl.loc[sl["is_night"], "order_hour_ist"].unique()).issubset({0, 1, 2, 3})
    assert set(sl.loc[~sl["is_night"], "order_hour_ist"].unique()).intersection({0, 1, 2, 3}) == set()
    # Pre-launch should have zero night orders
    assert delivered.loc[~delivered["since_launch"], "is_night"].sum() == 0


def test_exact_vs_format_variant_duplicates():
    with open(settings.AUDIT_JSON, "r", encoding="utf-8") as f:
        audit = json.load(f)
    dup = audit["duplicate_audit"]
    assert dup["exact_raw_duplicate_rows"] + dup["format_variant_duplicate_rows"] == dup["duplicate_rows_removed"]
    assert dup["post_normalization_conflicting_order_ids"] == 0
    assert dup["remaining_duplicate_order_ids"] == 0

