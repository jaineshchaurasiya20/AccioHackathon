"""Duplicate detection and resolution on the order_id business key."""

from typing import Tuple, Dict, Any
import pandas as pd

CONFLICT_CHECK_COLS = [
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "created_at_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]


def deduplicate_orders(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Remove duplicate `order_id` rows after canonicalizing city and IST timestamps.

    Resolution strategy:
        Prefer `app` (native IST source) over `legacy_pos` when both records share
        the same `order_id`, then keep the first occurrence deterministically.
        Distinguishes exact raw duplicates from cross-system / spelling-variant
        duplicates and verifies whether any real conflicts remain post-normalization.
    """
    raw_count = len(df)

    # Exact duplicates on original unmodified raw columns
    raw_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city_raw",
        "created_at_raw", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promo_code", "promised_minutes", "delivered_minutes", "is_test",
    ]
    raw_cols = [c for c in raw_cols if c in df.columns]
    exact_raw_dups = int(df.duplicated(subset=raw_cols, keep="first").sum())

    # All order_id duplicates
    dup_mask_all = df.duplicated(subset=["order_id"], keep=False)
    dup_group = df.loc[dup_mask_all]
    unique_dup_ids = int(dup_group["order_id"].nunique())

    # Check raw conflicts vs normalized conflicts
    raw_check_cols = [c for c in CONFLICT_CHECK_COLS if c != "created_at_ist"] + ["created_at_raw", "city_raw", "source_system"]
    raw_check_cols = [c for c in raw_check_cols if c in df.columns]
    raw_nu = dup_group.groupby("order_id")[raw_check_cols].nunique(dropna=False) if unique_dup_ids else pd.DataFrame()
    raw_conflicting_ids = int((raw_nu > 1).any(axis=1).sum()) if len(raw_nu) else 0

    norm_cols = [c for c in CONFLICT_CHECK_COLS if c in df.columns]
    norm_nu = dup_group.groupby("order_id")[norm_cols].nunique(dropna=False) if unique_dup_ids else pd.DataFrame()
    true_conflicting_ids = int((norm_nu > 1).any(axis=1).sum()) if len(norm_nu) else 0

    # Deterministic priority: prefer native `app` source, preserve original order tie-break
    work = df.copy()
    work["_source_priority"] = work["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
    work["_orig_idx"] = range(len(work))
    work = work.sort_values(["_source_priority", "_orig_idx"], kind="mergesort")

    removed_mask = work.duplicated(subset=["order_id"], keep="first")
    removed_df = work.loc[removed_mask]
    by_status = {str(k): int(v) for k, v in removed_df["status"].value_counts().to_dict().items()}
    by_is_test = {str(k): int(v) for k, v in removed_df["is_test"].value_counts().to_dict().items()}

    # Also track UTC count among removed duplicates for full audit trail
    utc_removed = int(removed_df["is_utc_raw"].sum()) if "is_utc_raw" in removed_df.columns else 0

    dedup = (
        work.loc[~removed_mask]
        .sort_values("_orig_idx", kind="mergesort")
        .drop(columns=["_source_priority", "_orig_idx"])
        .reset_index(drop=True)
    )

    audit = {
        "raw_rows_before_dedup": raw_count,
        "rows_after_dedup": len(dedup),
        "duplicate_rows_removed": int(raw_count - len(dedup)),
        "exact_raw_duplicate_rows": exact_raw_dups,
        "format_variant_duplicate_rows": int((raw_count - len(dedup)) - exact_raw_dups),
        "unique_duplicate_order_ids": unique_dup_ids,
        "raw_conflicting_order_ids": raw_conflicting_ids,
        "post_normalization_conflicting_order_ids": true_conflicting_ids,
        "removed_by_status": by_status,
        "removed_by_is_test": by_is_test,
        "removed_utc_rows": utc_removed,
        "remaining_duplicate_order_ids": int(dedup["order_id"].duplicated().sum()),
    }
    return dedup, audit
