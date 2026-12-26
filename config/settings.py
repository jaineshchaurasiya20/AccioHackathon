"""Central configuration for Zippto Night Owl Intelligence."""

from pathlib import Path
import json

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw" if (DATA_DIR / "raw" / "orders.csv").exists() else DATA_DIR
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = PROJECT_ROOT / "sql"

# Ensure output directories exist
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Raw input files
ORDERS_CSV = RAW_DIR / "orders.csv"
CUSTOMERS_CSV = RAW_DIR / "customers.csv"
STORES_CSV = RAW_DIR / "stores.csv"
RIDERS_CSV = RAW_DIR / "riders.csv"
EXPERIMENT_CSV = RAW_DIR / "experiment_assignment.csv"
COST_SHEET_JSON = RAW_DIR / "cost_sheet.json"
RIDER_COST_CSV = RAW_DIR / "cost_rider_by_hour.csv"

# Processed Parquet / DuckDB artifacts
CLEAN_ALL_PARQUET = PROCESSED_DIR / "orders_clean_all.parquet"
DELIVERED_PARQUET = PROCESSED_DIR / "orders_delivered.parquet"
REFUNDS_PARQUET = PROCESSED_DIR / "refunds.parquet"
STORE_NIGHT_PARQUET = PROCESSED_DIR / "store_nights.parquet"
CUSTOMERS_ENRICHED_PARQUET = PROCESSED_DIR / "customers_enriched.parquet"
AUDIT_JSON = PROCESSED_DIR / "cleaning_audit.json"
DUCKDB_PATH = PROCESSED_DIR / "zippto.duckdb"

# Business definitions (from data/questions.md)
TIMEZONE = "Asia/Kolkata"
DATASET_START_DATE = "2026-08-03"
LAUNCH_TIMESTAMP_IST = "2026-09-28 00:00:00"
DATASET_END_DATE = "2026-11-22"  # Inclusive last date of week 16 (Aug 3 + 111 days)
NIGHT_HOURS = (0, 1, 2, 3)  # 00:00 inclusive to 04:00 exclusive IST

# Hour bands (IST, non-overlapping, exhaustive across 0..23)
HOUR_BAND_ORDER = [
    "Night (00-04)",
    "Early Morning (04-06)",
    "Morning (06-12)",
    "Afternoon (12-17)",
    "Evening (17-22)",
    "Late Evening (22-24)",
]


def assign_hour_band(hour: int) -> str:
    """Map an IST hour (0..23) to its business hour band."""
    if 0 <= hour < 4:
        return "Night (00-04)"
    if 4 <= hour < 6:
        return "Early Morning (04-06)"
    if 6 <= hour < 12:
        return "Morning (06-12)"
    if 12 <= hour < 17:
        return "Afternoon (12-17)"
    if 17 <= hour < 22:
        return "Evening (17-22)"
    return "Late Evening (22-24)"


# Canonical city spelling normalization
CITY_NORMALIZATION_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "hyderbad": "Hyderabad",
}

CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def load_cost_sheet() -> dict:
    """Load the authoritative cost sheet JSON from disk."""
    with open(COST_SHEET_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


# Dashboard visual palette
COLORS = {
    "bg": "#0B1120",
    "surface": "#111A2E",
    "surface_alt": "#17233D",
    "border": "#243352",
    "text": "#E2E8F0",
    "muted": "#94A3B8",
    "purple": "#8B5CF6",
    "purple_dark": "#6D28D9",
    "blue": "#38BDF8",
    "indigo": "#6366F1",
    "green": "#10B981",
    "amber": "#F59E0B",
    "red": "#EF4444",
    "night": "#8B5CF6",
    "day": "#38BDF8",
    "control": "#64748B",
    "treatment": "#10B981",
}

