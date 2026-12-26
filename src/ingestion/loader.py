"""Schema constants and raw data loader for Zippto Night Owl Intelligence."""

from pathlib import Path
from typing import Dict
import pandas as pd

from config import settings

ORDERS_REQUIRED_COLUMNS = [
    "order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "created_at",
    "source_system",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]


def load_raw_orders(path: Path = settings.ORDERS_CSV) -> pd.DataFrame:
    """Load raw orders.csv without mutating values."""
    df = pd.read_csv(
        path,
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "promo_code": "string",
        },
    )
    missing = [c for c in ORDERS_REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"orders.csv missing required columns: {missing}")
    return df


def load_dimensions() -> Dict[str, pd.DataFrame]:
    """Load customers, stores, riders, experiment assignments, and rider hourly costs."""
    return {
        "customers": pd.read_csv(
            settings.CUSTOMERS_CSV,
            dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
        ),
        "stores": pd.read_csv(
            settings.STORES_CSV,
            dtype={"store_id": "string", "city": "string", "night_enabled": bool},
        ),
        "riders": pd.read_csv(
            settings.RIDERS_CSV,
            dtype={"rider_id": "string", "city": "string"},
        ),
        "experiment": pd.read_csv(
            settings.EXPERIMENT_CSV,
            dtype={"customer_id": "string", "experiment_group": "string", "assigned_at": "string"},
        ),
        "rider_cost": pd.read_csv(settings.RIDER_COST_CSV),
    }

