"""Page 02 — Data Quality & Cleaning Audit Engine."""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from config.settings import COLORS
from dashboard.theme import render_hero, render_kpi_card, style_plotly


def render(df, sn, bundle, filters):
    audit = bundle["audit"]
    dup = audit["duplicate_audit"]
    tz = audit["timezone_audit"]
    city = audit["city_audit"]
    ref = audit["refund_audit"]
    test = audit["test_audit"]
    sn_a = audit["store_night_audit"]
    rec = audit["reconciliation"]

    render_hero(
        "02 · DATA QUALITY ENGINE",
        "Forensic Cleaning Pipeline & Audit Trail",
        "Every planted data defect detected, quantified, corrected, and mathematically reconciled without mutating raw source files.",
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Raw Rows", f"{audit['raw_row_count']:,}", "orders.csv untouched", "kpi-neu")
    with c2:
        render_kpi_card("After Dedup", f"{dup['rows_after_dedup']:,}", f"-{dup['duplicate_rows_removed']:,} duplicates", "kpi-warn")
    with c3:
        render_kpi_card("Test Orders Excl.", f"{test['dedup_test_rows_excluded']:,}", f"Raw: {test['raw_test_rows']:,} (C_TEST_QA)", "kpi-warn")
    with c4:
        render_kpi_card("Final Delivered", f"{audit['final_delivered_orders']:,}", f"Balanced: {'✓' if rec['balanced'] else '✗'}", "kpi-pos" if rec["balanced"] else "kpi-neg")
    with c5:
        render_kpi_card("Clean Success Rate", f"{audit['cleaning_success_rate_pct']:.2f}%", "0 invalid timestamps", "kpi-pos")

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

    # Mandatory Cleaning Audit Table
    st.markdown("### Mandatory Cleaning Audit Summary")
    audit_table = pd.DataFrame([
        {
            "Issue": "Duplicate order_id rows",
            "Rows Affected": dup["duplicate_rows_removed"],
            "Action Taken": f"Removed ({dup['exact_raw_duplicate_rows']:,} exact + {dup['format_variant_duplicate_rows']:,} cross-system/spelling variants; 0 true conflicts post-normalization)",
            "Remaining": dup["remaining_duplicate_order_ids"],
        },
        {
            "Issue": "City spelling inconsistencies",
            "Rows Affected": city["rows_with_inconsistent_city"],
            "Action Taken": "Standardized to canonical names (raw preserved in `city_raw`)",
            "Remaining": audit["city_store_mismatches_after_clean"],
        },
        {
            "Issue": "UTC timestamps (legacy_pos / 'Z')",
            "Rows Affected": tz["raw_utc_rows"],
            "Action Taken": "Converted UTC → Asia/Kolkata (+05:30); no double conversion",
            "Remaining": tz["invalid_timestamps"],
        },
        {
            "Issue": "Refund rows (negative GMV, -R)",
            "Rows Affected": audit["raw_refund_rows"],
            "Action Taken": f"Classified & linked to parent `order_id` ({ref['refund_rows_dedup']:,} dedup, ₹{ref['total_refunded_gmv']:,.0f})",
            "Remaining": ref["negative_gmv_remaining_in_orders"],
        },
        {
            "Issue": "Internal / QA test orders",
            "Rows Affected": test["raw_test_rows"],
            "Action Taken": f"Excluded `is_test = TRUE` / `C_TEST_QA` ({test['dedup_test_rows_excluded']:,} post-dedup)",
            "Remaining": 0,
        },
    ])
    st.dataframe(audit_table, width="stretch", hide_index=True)

    # Waterfall / Reconciliation visual + UTC reclassification note
    col1, col2 = st.columns([1.2, 1])
    with col1:
        fig = go.Figure(go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "relative", "relative", "relative", "total"],
            x=["Raw Rows", "Duplicates", "Test/QA", "Refund Rows", "Cancelled", "Final Delivered"],
            y=[
                audit["raw_row_count"],
                -dup["duplicate_rows_removed"],
                -test["dedup_test_rows_excluded"],
                -ref["refund_rows_dedup"],
                -audit["cancelled_non_test_dedup"],
                audit["final_delivered_orders"],
            ],
            text=[
                f"{audit['raw_row_count']:,}",
                f"-{dup['duplicate_rows_removed']:,}",
                f"-{test['dedup_test_rows_excluded']:,}",
                f"-{ref['refund_rows_dedup']:,}",
                f"-{audit['cancelled_non_test_dedup']:,}",
                f"{audit['final_delivered_orders']:,}",
            ],
            textposition="outside",
            connector=dict(line=dict(color="#475569")),
            increasing=dict(marker=dict(color=COLORS["blue"])),
            decreasing=dict(marker=dict(color=COLORS["red"])),
            totals=dict(marker=dict(color=COLORS["green"])),
        ))
        st.plotly_chart(style_plotly(fig, 370, "Row Reconciliation Waterfall (Raw → Final Delivered)"), width="stretch")

    with col2:
        st.markdown("### Critical Forensic Findings")
        st.markdown(
            f"""
            <div class="callout callout-amber">
                <strong>1. Exact Dedup Trap Avoided</strong><br/>
                Using <code>drop_duplicates()</code> removes only <strong>{dup['exact_raw_duplicate_rows']:,}</strong> rows.
                Deduplicating on business key <code>order_id</code> removes <strong>{dup['duplicate_rows_removed']:,}</strong> rows
                because <strong>{dup['format_variant_duplicate_rows']:,}</strong> duplicates differ in city spelling or UTC vs IST formatting.
            </div>
            <div class="callout">
                <strong>2. UTC → IST Night Reclassification</strong><br/>
                Both <code>source_system = 'legacy_pos'</code> and trailing <code>'Z'</code> flag the exact same
                <strong>{tz['raw_utc_rows']:,}</strong> rows (0 disagreements). Converting UTC→IST reclassified
                <strong>{tz['utc_reclassified_day_to_night']:,}</strong> Day→Night and <strong>{tz['utc_reclassified_night_to_day']:,}</strong> Night→Day rows.
            </div>
            <div class="callout callout-green">
                <strong>3. 6-Hour Refund Lag Discovered</strong><br/>
                Every refund row is stamped exactly <strong>{ref['avg_refund_delay_minutes']:.0f} min (6 hrs)</strong> after its parent order.
                Linking by <code>base_order_id</code> prevented <strong>{ref['refunds_crossing_night_day_boundary']:,}</strong> refunds from flipping Night/Day
                and <strong>{ref['refunds_crossing_launch_boundary']:,}</strong> refunds from crossing the launch date!
            </div>
            """,
            unsafe_allow_html=True,
        )

    # City Corrections + Nulls + Store-Night Calendar Verification
    b1, b2 = st.columns(2)
    with b1:
        st.markdown("### City Normalization Breakdown")
        corr_df = pd.DataFrame(city["corrections"]).rename(
            columns={"city_raw": "Raw Spelling", "_canonical": "Canonical City", "rows_affected": "Rows Fixed"}
        )
        if not corr_df.empty:
            fig_c = go.Figure(go.Bar(
                x=corr_df["Rows Fixed"],
                y=corr_df["Raw Spelling"].astype(str) + " → " + corr_df["Canonical City"].astype(str),
                orientation="h",
                marker_color=COLORS["purple"],
                text=[f"{v:,}" for v in corr_df["Rows Fixed"]],
                textposition="outside",
            ))
            fig_c.update_layout(yaxis=dict(autorange="reversed"), xaxis_title="Raw Rows Standardized")
            st.plotly_chart(style_plotly(fig_c, 340, "Inconsistent City Spellings Corrected"), width="stretch")

    with b2:
        st.markdown("### Null Values & Store-Night Calendar Check")
        null_df = pd.DataFrame([
            {"Column": k, "Raw Null Count": v, "Meaning": "No promo applied" if k == "promo_code" else "CANCELLED + REFUNDED rows (never delivered)"}
            for k, v in audit["raw_nulls"].items()
        ])
        st.dataframe(null_df, width="stretch", hide_index=True)

        sn_check = pd.DataFrame([
            {"Metric": "Night-enabled stores", "Value": sn_a["night_enabled_stores"]},
            {"Metric": "Calendar nights (Sep 28–Nov 22)", "Value": sn_a["total_calendar_nights"]},
            {"Metric": "Total store-nights in calendar", "Value": sn_a["total_store_nights"]},
            {"Metric": "Zero-order store-nights", "Value": sn_a["zero_order_store_nights"]},
            {"Metric": "Min / Max orders per store-night", "Value": f"{sn_a['min_orders_per_store_night']} / {sn_a['max_orders_per_store_night']}"},
            {"Metric": "Total store-night cost reconciled", "Value": f"₹{sn_a['total_store_night_cost_inr']:,.0f}"},
        ])
        st.dataframe(sn_check, width="stretch", hide_index=True)

