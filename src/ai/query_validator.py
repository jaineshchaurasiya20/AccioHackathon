"""Strict SELECT-only SQL validator with DuckDB defense-in-depth for Ask the Data."""

import re
from typing import Tuple

APPROVED_TABLES = {
    "orders_delivered",
    "orders_clean_all",
    "refunds",
    "store_nights",
    "customers_enriched",
    "stores",
    "riders",
    "experiment_assignment",
    "cost_rider_by_hour",
    "raw_orders",
}

MAX_ROW_LIMIT = 500

FORBIDDEN_KEYWORDS = [
    r"\bINSERT\b", r"\bUPDATE\b", r"\bDELETE\b", r"\bDROP\b", r"\bALTER\b",
    r"\bCREATE\b", r"\bTRUNCATE\b", r"\bREPLACE\b", r"\bMERGE\b", r"\bGRANT\b",
    r"\bREVOKE\b", r"\bATTACH\b", r"\bDETACH\b", r"\bCOPY\b", r"\bEXPORT\b",
    r"\bIMPORT\b", r"\bPRAGMA\b", r"\bCALL\b", r"\bEXEC\b", r"\bINSTALL\b",
    r"\bLOAD\b", r"\bDESCRIBE\b", r"\bSUMMARIZE\b", r"\bEXPLAIN\b", r"\bSET\b",
    r"\bRESET\b", r"\bUSE\b", r"\bCHECKPOINT\b", r"\bVACUUM\b",
]

FORBIDDEN_FUNCTIONS = [
    r"\bREAD_CSV\w*\s*\(",
    r"\bREAD_PARQUET\s*\(",
    r"\bREAD_JSON\w*\s*\(",
    r"\bREAD_TEXT\s*\(",
    r"\bREAD_BLOB\s*\(",
    r"\bGLOB\s*\(",
    r"\bGETENV\s*\(",
    r"\bCURRENT_SETTING\s*\(",
    r"\bDUCKDB_\w*\s*\(",
    r"\bPRAGMA_\w*\s*\(",
    r"\bINFORMATION_SCHEMA\b",
    r"\bPG_CATALOG\b",
    r"\bSYSTEM\s*\(",
]


def _strip_comments_and_strings(sql: str) -> str:
    """Remove SQL comments and replace single-quoted string literals with placeholders."""
    no_comments = re.sub(r"--[^\n]*", " ", sql)
    no_comments = re.sub(r"/\*.*?\*/", " ", no_comments, flags=re.DOTALL)
    # Replace escaped quotes '' inside string literals safely
    return re.sub(r"'(?:''|[^'])*'", "'__STR__'", no_comments)


def _extract_from_tables(scan: str) -> list:
    """Extract all table references from FROM/JOIN clauses, including comma-joins."""
    refs = []
    # Match direct quoted file-path replacement scans (e.g. FROM 'file.csv' or FROM "file.csv")
    if re.search(r"\b(?:FROM|JOIN)\s+(?:'__STR__'|\"[^\"]+\")", scan, flags=re.IGNORECASE):
        refs.append("__QUOTED_PATH__")
    # Match comma-separated quoted paths right after a table name in FROM clause
    for clause in re.findall(
        r"\bFROM\s+(.*?)(?=\bWHERE\b|\bGROUP\b|\bHAVING\b|\bORDER\b|\bLIMIT\b|\bUNION\b|\bINTERSECT\b|\bEXCEPT\b|\)|$)",
        scan,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        for part in clause.split(","):
            tok = part.strip()
            if not tok or tok.startswith("("):
                continue
            if tok.startswith(("'__STR__'", '"')):
                refs.append("__QUOTED_PATH__")
                continue
            # Also split out JOIN clauses embedded inside the FROM slice
            for jpart in re.split(r"\b(?:LEFT|RIGHT|INNER|OUTER|FULL|CROSS|NATURAL)?\s*JOIN\b", tok, flags=re.IGNORECASE):
                jt = jpart.strip()
                if not jt or jt.startswith("("):
                    continue
                if jt.startswith(("'__STR__'", '"')):
                    refs.append("__QUOTED_PATH__")
                    continue
                m = re.match(r"([a-zA-Z_][a-zA-Z0-9_\.]*)\s*(\()?", jt)
                if m:
                    # Reject any table-valued function call in FROM/JOIN
                    if m.group(2) == "(":
                        refs.append(f"__FUNC__:{m.group(1)}")
                    else:
                        refs.append(m.group(1))
    # Catch standalone JOINs elsewhere
    for m in re.finditer(r"\bJOIN\s+([a-zA-Z_][a-zA-Z0-9_\.]*)\s*(\()?", scan, flags=re.IGNORECASE):
        if m.group(2) == "(":
            refs.append(f"__FUNC__:{m.group(1)}")
        else:
            refs.append(m.group(1))
    return refs


def validate_sql(sql: str, max_rows: int = MAX_ROW_LIMIT) -> Tuple[bool, str, str]:
    """Validate that SQL is a single safe read-only SELECT/WITH query touching approved tables only."""
    if not sql or not sql.strip():
        return False, "Empty SQL query.", ""

    cleaned = sql.strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    scan = _strip_comments_and_strings(cleaned)
    if ";" in scan:
        return False, "Multiple SQL statements are blocked for safety.", ""

    upper_scan = scan.upper().strip()
    if not (upper_scan.startswith("SELECT") or upper_scan.startswith("WITH")):
        return False, "Only read-only SELECT / WITH queries are permitted.", ""

    for pattern in FORBIDDEN_KEYWORDS:
        if re.search(pattern, upper_scan):
            kw = pattern.replace(r"\b", "")
            return False, f"Blocked forbidden SQL operation: {kw}.", ""

    for pattern in FORBIDDEN_FUNCTIONS:
        if re.search(pattern, upper_scan):
            return False, f"Blocked unsafe DuckDB function/schema access.", ""

    # Block CTE names that shadow approved table names
    cte_names = [
        m.lower()
        for m in re.findall(r"(?:\bWITH\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(", scan, flags=re.IGNORECASE)
    ]
    for cname in cte_names:
        if cname in APPROVED_TABLES:
            return False, f"CTE name '{cname}' cannot shadow an approved table.", ""
    cte_set = set(cte_names)

    # Validate every table reference across FROM, JOIN, and comma-joins
    table_refs = _extract_from_tables(scan)
    for tbl in table_refs:
        if tbl == "__QUOTED_PATH__":
            return False, "Direct file-path queries (quoted table names) are blocked.", ""
        if tbl.startswith("__FUNC__:"):
            return False, f"Table-valued function '{tbl.split(':', 1)[1]}()' is blocked.", ""
        base = tbl.split(".")[-1].lower()
        if base not in APPROVED_TABLES and base not in cte_set:
            return False, f"Table '{tbl}' is not in the approved analytical views: {sorted(APPROVED_TABLES)}.", ""

    # Enforce maximum LIMIT bound (reject or clamp excessive row limits)
    limit_match = re.search(r"\bLIMIT\s+(\d+)\b", upper_scan)
    if limit_match:
        requested = int(limit_match.group(1))
        if requested > max_rows:
            return False, f"LIMIT {requested} exceeds maximum allowed row cap ({max_rows}).", ""
    else:
        cleaned = f"{cleaned}\nLIMIT {int(max_rows)}"

    return True, "Validated read-only SELECT query.", cleaned
