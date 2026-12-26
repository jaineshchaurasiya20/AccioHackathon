"""Page 08 — Ask the Data (Validated DuckDB SQL Analytics Assistant)."""

import streamlit as st

from dashboard.theme import render_hero
from src.ai.assistant import ask_question
from src.ai.query_validator import APPROVED_TABLES

EXAMPLE_QUESTIONS = [
    "Are night orders profitable?",
    "Which city loses the most money at night?",
    "What is the impact of free delivery?",
    "Did night customers also increase their daytime purchases?",
    "Which hour has the highest contribution margin?",
    "What is the expected night demand next month?",
    "How do refund rates compare between night and day?",
    "What is the night repeat rate by city?",
    "What data quality issues were cleaned?",
]


def render(df, sn, bundle, filters):
    render_hero(
        "08 · ASK THE DATA",
        "Verified SQL Analytics Assistant",
        "Ask business questions in plain English or run custom read-only SQL against the DuckDB warehouse. Every query passes strict SELECT-only safety validation and returns source tables.",
    )

    st.markdown("**Quick questions:**")
    cols = st.columns(3)
    clicked_q = None
    for idx, q in enumerate(EXAMPLE_QUESTIONS):
        if cols[idx % 3].button(q, key=f"ex_q_{idx}", width="stretch"):
            clicked_q = q

    mode = st.radio("Input Mode", ["Natural Language Question", "Custom Read-Only SQL (DuckDB)"], horizontal=True)

    result = None
    if mode == "Natural Language Question":
        default_val = clicked_q or st.session_state.get("ask_last_q", "Are night orders profitable?")
        if clicked_q:
            st.session_state["ask_last_q"] = clicked_q
        q_input = st.text_input("Ask a question about Zippto Night Owl data:", value=default_val)
        if st.button("Run Verified Analysis", type="primary") or clicked_q:
            result = ask_question(q_input)
    else:
        st.caption(f"Approved tables: `{', '.join(sorted(APPROVED_TABLES))}` · Write ops (INSERT/UPDATE/DELETE/DROP) are strictly blocked.")
        sql_input = st.text_area(
            "Enter SELECT / WITH query:",
            value="""SELECT city, period_type, COUNT(*) AS orders, ROUND(AVG(contribution_margin), 2) AS cm_per_order
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2
ORDER BY 1, 2 DESC;""",
            height=140,
        )
        if st.button("Validate & Execute SQL", type="primary"):
            result = ask_question("", custom_sql=sql_input)

    if result:
        if result["ok"]:
            st.markdown(f'<div class="callout callout-green">{result["answer"]}</div>', unsafe_allow_html=True)
            st.caption(f"Engine: `{result['mode']}` · {result.get('validation_note', '')}")
            if not result["df"].empty:
                st.dataframe(result["df"], width="stretch", hide_index=True)
            with st.expander("View Executed SQL Query", expanded=True):
                st.code(result["sql"], language="sql")
        else:
            st.error(result["answer"])
            if result.get("sql"):
                with st.expander("Blocked / Failed SQL"):
                    st.code(result["sql"], language="sql")

