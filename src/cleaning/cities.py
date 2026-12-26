"""City spelling normalization preserving original raw values."""

from typing import Tuple, Dict, Any
import pandas as pd

from config.settings import CITY_NORMALIZATION_MAP


def normalize_cities(df: pd.DataFrame, col: str = "city") -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Standardize city names while keeping original raw value in `city_raw`.

    Returns:
        (updated DataFrame, audit dict with counts and mapping breakdown)
    """
    out = df.copy()
    raw_series = out[col].astype("string")
    out["city_raw"] = raw_series

    key = raw_series.str.strip().str.lower()
    canonical = key.map(CITY_NORMALIZATION_MAP)

    unmapped_mask = canonical.isna()
    unmapped_values = raw_series[unmapped_mask].value_counts(dropna=False).to_dict()

    changed_mask = raw_series.notna() & canonical.notna() & (raw_series != canonical)
    correction_breakdown = (
        out.loc[changed_mask]
        .assign(_canonical=canonical.loc[changed_mask])
        .groupby(["city_raw", "_canonical"], dropna=False)
        .size()
        .reset_index(name="rows_affected")
        .sort_values("rows_affected", ascending=False)
        .to_dict(orient="records")
    )

    out[col] = canonical.fillna(raw_series).astype("string")

    audit = {
        "rows_with_inconsistent_city": int(changed_mask.sum()),
        "unmapped_city_rows": int(unmapped_mask.sum()),
        "unmapped_values": {str(k): int(v) for k, v in unmapped_values.items()},
        "corrections": correction_breakdown,
    }
    return out, audit

