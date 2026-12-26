"""Automated tests verifying all 12 business questions and SQL validator safety."""

from src.analytics.questions import answer_all_questions
from src.ai.query_validator import validate_sql
from src.ai.assistant import ask_question


def test_all_12_questions_pass_sql_python_validation():
    results = answer_all_questions()
    assert len(results) == 12
    assert [r["num"] for r in results] == list(range(1, 13))
    for r in results:
        assert r["validated"] is True, f"Q{r['num']} failed SQL vs Python validation!"
        assert r["sql"].strip() != ""
        assert r["answer"].strip() != ""


def test_sql_validator_blocks_unsafe_queries():
    unsafe = [
        "DROP TABLE orders_delivered;",
        "DELETE FROM orders_delivered WHERE city = 'Mumbai';",
        "UPDATE orders_delivered SET gmv = 0;",
        "INSERT INTO orders_delivered VALUES (1);",
        "SELECT * FROM orders_delivered; DROP TABLE raw_orders;",
        "SELECT * FROM read_csv_auto('secret.csv');",
        "SELECT * FROM unauthorized_table;",
        "SELECT * FROM 'data/orders.csv';",
        'SELECT * FROM "data/orders.csv";',
        "SELECT * FROM orders_delivered, read_csv_auto('x.csv');",
        "SELECT * FROM orders_delivered, 'data/orders.csv';",
        "SELECT getenv('PATH');",
        "SELECT current_setting('access_mode');",
        "WITH orders_delivered AS (SELECT 1 AS x) SELECT * FROM orders_delivered;",
        "SELECT * FROM orders_delivered LIMIT 999999;",
        "DESCRIBE orders_delivered;",
        "SELECT * FROM (SELECT 1 FROM 'secret.txt') a;",
    ]
    for q in unsafe:
        ok, _, _ = validate_sql(q)
        assert ok is False, f"Validator failed to block unsafe query: {q}"


def test_sql_validator_allows_safe_string_literals():
    ok, _, safe = validate_sql("SELECT 'UPDATE' AS note, COUNT(*) AS n FROM orders_delivered")
    assert ok is True
    assert "LIMIT" in safe.upper()


def test_sql_validator_allows_safe_select():
    ok, _, safe = validate_sql("SELECT city, COUNT(*) FROM orders_delivered GROUP BY city")
    assert ok is True
    assert "LIMIT" in safe.upper()


def test_ask_data_assistant_answers_core_questions():
    res = ask_question("Are night orders profitable?")
    assert res["ok"] is True
    assert not res["df"].empty
    assert "SELECT" in res["sql"].upper() or "WITH" in res["sql"].upper()

