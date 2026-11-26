"""
Enterprise Text-to-SQL & Analytics BI Bot - Database Engine
Provides PostgreSQL connection pooling, safe read-only query execution,
table validation, and query plan explanation.
"""

import time
import re
from typing import Tuple, Optional, Dict, Any, List
import pandas as pd
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.pool import QueuePool

try:
    from config import DATABASE_URL, DB_HOST, DB_PORT, DB_NAME, DB_USER
except ImportError:
    from store_analytics_bot.config import DATABASE_URL, DB_HOST, DB_PORT, DB_NAME, DB_USER


# Create a persistent SQLAlchemy engine with connection pooling
_engine = None

def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            DATABASE_URL,
            poolclass=QueuePool,
            pool_size=5,
            max_overflow=10,
            pool_timeout=30,
            pool_recycle=1800,
            pool_pre_ping=True
        )
    return _engine


# List of destructive or disallowed SQL keywords
DISALLOWED_PATTERNS = [
    r"\bDROP\b",
    r"\bDELETE\b",
    r"\bTRUNCATE\b",
    r"\bINSERT\b",
    r"\bUPDATE\b",
    r"\bALTER\b",
    r"\bCREATE\b",
    r"\bREPLACE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
    r"\bEXEC\b",
    r"\bEXECUTE\b",
    r"\bCALL\b",
    r"\bMERGE\b",
    r"\bUPSERT\b",
    r"\bVACUUM\b",
    r"\bREINDEX\b",
    r"\bLOCK\b",
    r"\bCOPY\b",
]


def is_safe_query(sql_query: str) -> Tuple[bool, Optional[str]]:
    """
    Validates whether an SQL query is safe and strictly read-only.
    Blocks any data-modifying or destructive statements.
    """
    if not sql_query or not sql_query.strip():
        return False, "Query is empty."

    # Remove single-line comments (-- comment) and multi-line comments (/* ... */)
    cleaned_query = re.sub(r"--.*$", "", sql_query, flags=re.MULTILINE)
    cleaned_query = re.sub(r"/\*[\s\S]*?\*/", "", cleaned_query).strip()

    if not cleaned_query:
        return False, "Query contains only comments."

    # Check for disallowed destructive command keywords
    for pattern in DISALLOWED_PATTERNS:
        if re.search(pattern, cleaned_query, re.IGNORECASE):
            matched_kw = pattern.replace(r"\b", "")
            return False, f"Security Violation: Destructive command '{matched_kw}' is strictly prohibited. Only read-only SELECT queries are allowed."

    # Ensure query begins with SELECT or WITH (for Common Table Expressions)
    starts_with_select_or_with = bool(
        re.match(r"^\s*(SELECT|WITH)\b", cleaned_query, re.IGNORECASE)
    )
    if not starts_with_select_or_with:
        return False, "Security Violation: Query must start with 'SELECT' or 'WITH' (CTE). Non-SELECT operations are rejected."

    # Disallow multiple semicolon-separated statements (stacked queries)
    # Split on semicolon that is not inside quotes
    statements = [stmt.strip() for stmt in re.split(r";\s*", cleaned_query) if stmt.strip()]
    if len(statements) > 1:
        return False, "Security Violation: Multiple stacked SQL statements are not permitted."

    return True, None


def test_connection() -> Tuple[bool, str, Dict[str, Any]]:
    """
    Tests PostgreSQL connectivity and verifies that the required tables exist.
    Returns (is_connected, status_message, table_info).
    """
    table_info = {}
    try:
        engine = get_engine()
        with engine.connect() as conn:
            # Query existing tables in public schema
            result = conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")
            )
            tables = [row[0] for row in result.fetchall()]

            required_tables = ["store_products", "store_sales"]
            missing_tables = [t for t in required_tables if t not in tables]

            # Get row count for each table
            for tbl in tables:
                if tbl in required_tables:
                    cnt_res = conn.execute(text(f"SELECT COUNT(*) FROM {tbl};"))
                    table_info[tbl] = cnt_res.scalar()

            if missing_tables:
                return (
                    False,
                    f"Connected to PostgreSQL, but missing required tables: {', '.join(missing_tables)}",
                    table_info
                )

            return (
                True,
                f"Connected to PostgreSQL at {DB_HOST}:{DB_PORT}/{DB_NAME}",
                table_info
            )
    except Exception as e:
        return (
            False,
            f"Failed to connect to PostgreSQL: {str(e)}",
            table_info
        )


def execute_query(sql_query: str) -> Tuple[Optional[pd.DataFrame], float, Optional[str]]:
    """
    Executes a read-only SQL query on PostgreSQL via SQLAlchemy.
    Measures execution time in milliseconds.
    Returns (dataframe, execution_time_ms, error_message).
    """
    # Security verification
    safe, sec_err = is_safe_query(sql_query)
    if not safe:
        return None, 0.0, sec_err

    start_time = time.perf_counter()
    try:
        engine = get_engine()
        with engine.connect() as conn:
            df = pd.read_sql_query(text(sql_query), conn)
        execution_time_ms = (time.perf_counter() - start_time) * 1000
        return df, round(execution_time_ms, 2), None
    except Exception as e:
        execution_time_ms = (time.perf_counter() - start_time) * 1000
        error_msg = str(e).strip()
        return None, round(execution_time_ms, 2), error_msg


def explain_query(sql_query: str) -> Dict[str, Any]:
    """
    Analyzes an SQL query using both PostgreSQL EXPLAIN and static schema analysis.
    Identifies tables, joins, aggregations, and execution plan details.
    """
    explanation = {
        "tables_used": [],
        "joins_used": [],
        "aggregations": [],
        "filters": [],
        "raw_plan": "",
        "summary": ""
    }

    # Static analysis of tables used
    if re.search(r"\bstore_products\b", sql_query, re.IGNORECASE):
        explanation["tables_used"].append("store_products (Catalog & Pricing)")
    if re.search(r"\bstore_sales\b", sql_query, re.IGNORECASE):
        explanation["tables_used"].append("store_sales (Transactions & Revenue)")

    # Detect JOIN condition
    if re.search(r"\bJOIN\b", sql_query, re.IGNORECASE):
        if re.search(r"product_id\s*=\s*[a-zA-Z0-9_]+\.product_id", sql_query, re.IGNORECASE):
            explanation["joins_used"].append("store_sales.product_id = store_products.product_id")
        else:
            explanation["joins_used"].append("Relational JOIN detected")

    # Detect Aggregations
    for agg in ["SUM", "AVG", "COUNT", "MIN", "MAX", "ROUND"]:
        if re.search(rf"\b{agg}\s*\(", sql_query, re.IGNORECASE):
            explanation["aggregations"].append(agg)

    # Detect Filters / Groupings
    if re.search(r"\bWHERE\b", sql_query, re.IGNORECASE):
        where_match = re.search(r"\bWHERE\s+([^GROUP^ORDER^LIMIT;]+)", sql_query, re.IGNORECASE)
        if where_match:
            explanation["filters"].append(where_match.group(1).strip()[:100])
    if re.search(r"\bGROUP BY\b", sql_query, re.IGNORECASE):
        grp_match = re.search(r"\bGROUP BY\s+([^ORDER^HAVING^LIMIT;]+)", sql_query, re.IGNORECASE)
        if grp_match:
            explanation["filters"].append(f"Grouped by: {grp_match.group(1).strip()[:80]}")

    # Generate human-readable summary
    tables_str = ", ".join(explanation["tables_used"]) if explanation["tables_used"] else "Unknown table"
    joins_str = f" joined on {', '.join(explanation['joins_used'])}" if explanation["joins_used"] else " (single table query)"
    aggs_str = f" using aggregations [{', '.join(explanation['aggregations'])}]" if explanation["aggregations"] else ""
    explanation["summary"] = f"Queries {tables_str}{joins_str}{aggs_str}."

    # Run PostgreSQL EXPLAIN for deep engine diagnostics
    try:
        engine = get_engine()
        with engine.connect() as conn:
            explain_res = conn.execute(text(f"EXPLAIN {sql_query}"))
            plan_lines = [row[0] for row in explain_res.fetchall()]
            explanation["raw_plan"] = "\n".join(plan_lines)
    except Exception as e:
        explanation["raw_plan"] = f"Could not generate database EXPLAIN plan: {str(e)}"

    return explanation

