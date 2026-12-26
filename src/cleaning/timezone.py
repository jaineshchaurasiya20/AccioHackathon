"""UTC vs IST timezone detection and normalization into Asia/Kolkata."""

from typing import Tuple, Dict, Any
import pandas as pd

from config.settings import TIMEZONE, NIGHT_HOURS, LAUNCH_TIMESTAMP_IST, assign_hour_band


def normalize_timestamps(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Convert mixed UTC (`legacy_pos`, trailing 'Z') and IST (`app`) timestamps to Asia/Kolkata.

    Detection rule:
        A row is flagged as UTC if `created_at` ends with 'Z' (ISO-8601 UTC marker)
        OR `source_system == 'legacy_pos'`. We verify that both rules agree 100%
        in the dataset and prevent double conversion by converting each subset
        separately.
    """
    out = df.copy()
    raw_ts = out["created_at"].astype("string")
    out["created_at_raw"] = raw_ts

    has_z = raw_ts.str.endswith("Z", na=False)
    is_legacy_pos = out["source_system"].eq("legacy_pos").fillna(False)
    is_utc = has_z | is_legacy_pos
    rule_disagreements = int((has_z != is_legacy_pos).sum())

    out["is_utc_raw"] = is_utc

    ts_ist = pd.Series(pd.NaT, index=out.index, dtype=f"datetime64[ns, {TIMEZONE}]")

    if is_utc.any():
        parsed_utc = pd.to_datetime(raw_ts.loc[is_utc], utc=True, errors="coerce")
        ts_ist.loc[is_utc] = parsed_utc.dt.tz_convert(TIMEZONE)

    if (~is_utc).any():
        parsed_ist = pd.to_datetime(raw_ts.loc[~is_utc], format="mixed", errors="coerce")
        ts_ist.loc[~is_utc] = parsed_ist.dt.tz_localize(
            TIMEZONE, ambiguous="NaT", nonexistent="NaT"
        )

    invalid_count = int(ts_ist.isna().sum())

    # Store both tz-aware IST timestamp and naive IST datetime (for clean DuckDB/Parquet SQL compatibility)
    out["created_at_ist_tz"] = ts_ist
    out["created_at_ist"] = ts_ist.dt.tz_localize(None)
    out["order_date_ist"] = ts_ist.dt.date
    out["order_hour_ist"] = ts_ist.dt.hour.astype("Int64")
    out["day_of_week"] = ts_ist.dt.day_name()
    out["is_weekend"] = ts_ist.dt.dayofweek >= 5
    out["is_night"] = out["order_hour_ist"].isin(NIGHT_HOURS)
    out["period_type"] = out["is_night"].map({True: "Night", False: "Day"})
    out["hour_band"] = out["order_hour_ist"].apply(
        lambda h: assign_hour_band(int(h)) if pd.notna(h) else "Unknown"
    )

    launch_dt = pd.Timestamp(LAUNCH_TIMESTAMP_IST, tz=TIMEZONE)
    out["since_launch"] = ts_ist >= launch_dt

    # Week number: Week 1 starts 2026-08-03 00:00 IST
    start_dt = pd.Timestamp("2026-08-03", tz=TIMEZONE)
    day_offset = (ts_ist.dt.normalize() - start_dt).dt.days
    out["week_num"] = (day_offset // 7 + 1).astype("Int64")
    out["week_start_date"] = (
        start_dt + pd.to_timedelta((day_offset // 7) * 7, unit="D")
    ).dt.date

    # Audit comparison: naive hour vs normalized IST hour for UTC rows
    utc_raw_hour = pd.to_datetime(raw_ts.loc[is_utc], utc=True, errors="coerce").dt.hour
    utc_ist_hour = ts_ist.loc[is_utc].dt.hour
    reclassified_to_night = int((~utc_raw_hour.isin(NIGHT_HOURS) & utc_ist_hour.isin(NIGHT_HOURS)).sum())
    reclassified_to_day = int((utc_raw_hour.isin(NIGHT_HOURS) & ~utc_ist_hour.isin(NIGHT_HOURS)).sum())

    audit = {
        "raw_utc_rows": int(is_utc.sum()),
        "raw_ist_rows": int((~is_utc).sum()),
        "has_z_rows": int(has_z.sum()),
        "legacy_pos_rows": int(is_legacy_pos.sum()),
        "rule_disagreements": rule_disagreements,
        "invalid_timestamps": invalid_count,
        "utc_reclassified_day_to_night": reclassified_to_night,
        "utc_reclassified_night_to_day": reclassified_to_day,
    }
    return out, audit

