"""Page 03 — All 12 Mandatory Business Questions with SQL & Validation."""

import pandas as pd
import streamlit as st

from dashboard.data_loader import load_questions_results
from dashboard.theme import render_hero, render_kpi_card


def render(df, sn, bundle, filters):
    render_hero(
        "03 · BUSINESS QUESTIONS (M3)",
        "All 12 Mandatory Questions — SQL Verified",
        "Every answer is computed dynamically in DuckDB against cleaned warehouse tables and independently cross-validated in Python. Global sidebar filters do not alter the canonical 12 answers.",
    )

    results = load_questions_results()
    n_valid = sum(1 for r in results if r["validated"])

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Questions Answered", f"{len(results)} / 12", "Source: data/questions.md", "kpi-neu")
    with c2:
        render_kpi_card("SQL == Python Checks", f"{n_valid} / 12", "100% reconciled" if n_valid == 12 else "Check mismatch", "kpi-pos" if n_valid == 12 else "kpi-neg")
    with c3:
        render_kpi_card("Night Definition", "00:00–04:00 IST", "Since launch: 2026-09-28", "kpi-neu")

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    # Summary Table
    summary_df = pd.DataFrame([
        {
            "#": r["num"],
            "Business Question": r["question"],
            "Final Answer": r["answer"],
            "Validated": "PASS" if r["validated"] else "FAIL",
        }
        for r in results
    ])
    st.markdown("### Master Answer Table")
    st.dataframe(summary_df, width="stretch", hide_index=True)

    # Downloadable CSV and Markdown report
    dl1, dl2 = st.columns([1, 1])
    with dl1:
        csv_bytes = summary_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Answer Table (CSV)",
            data=csv_bytes,
            file_name="zippto_12_business_questions.csv",
            mime="text/csv",
            width="stretch",
        )
    with dl2:
        md_lines = ["# Zippto Night Owl — Answers to All 12 Business Questions\n"]
        for r in results:
            md_lines.append(f"## Q{r['num']}: {r['question']}\n")
            md_lines.append(f"**Answer:** {r['answer']}  \n**Validation:** {'PASS (SQL == Python)' if r['validated'] else 'FAIL'}\n")
            md_lines.append(f"{r['explanation']}\n")
            md_lines.append(f"**Filters:** {r['filters']}  \n**Assumptions:** {r['assumptions']}\n")
            md_lines.append(f"```sql\n{r['sql']}\n```\n")
        st.download_button(
            "Download Full Report + SQL (Markdown)",
            data="\n".join(md_lines).encode("utf-8"),
            file_name="zippto_12_questions_with_sql.md",
            mime="text/markdown",
            width="stretch",
        )

    st.markdown("### Detailed Question Cards & DuckDB Queries")
    for r in results:
        badge = "✅ PASS" if r["validated"] else "❌ FAIL"
        with st.expander(f"Q{r['num']}: {r['answer']}   —   {r['question']}", expanded=(r["num"] in (6, 7, 12))):
            st.markdown(f"**Status:** {badge} &nbsp;|&nbsp; **Filters:** {r['filters']}")
            st.markdown(f"**Explanation:** {r['explanation']}")
            st.markdown(f"**Assumptions:** {r['assumptions']}")
            st.code(r["sql"], language="sql")
            st.dataframe(r["result_df"], width="stretch", hide_index=True)

