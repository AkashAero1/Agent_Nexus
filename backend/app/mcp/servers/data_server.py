"""Data MCP server — read-only access to the company database.

Only predefined, parameterised queries can run (no raw SQL from the model),
over a read-only SQLite connection, with a row limit on every query.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastmcp import FastMCP

from backend.app.config import get_settings
from backend.app.mcp.servers.demo_data import build_demo_database

mcp = FastMCP(
    "data-server",
    instructions="Read-only analytics over Nexora Ltd's sales, products, finance and staff data.",
)

QUERY_TEMPLATES: dict[str, dict[str, Any]] = {
    "monthly_sales": {
        "description": "Monthly sales totals (all regions combined) for a year",
        "sql": "SELECT month, ROUND(SUM(total), 2) AS total FROM monthly_sales "
        "WHERE year = :year GROUP BY month ORDER BY month",
        "parameters": {"year": int},
    },
    "sales_by_region": {
        "description": "Total sales per region for a year",
        "sql": "SELECT region, ROUND(SUM(total), 2) AS total FROM monthly_sales "
        "WHERE year = :year GROUP BY region ORDER BY total DESC",
        "parameters": {"year": int},
    },
    "top_products": {
        "description": "Top N products by revenue",
        "sql": "SELECT name, category, unit_price, units_sold, revenue FROM products "
        "ORDER BY revenue DESC LIMIT :limit",
        "parameters": {"limit": int},
    },
    "quarterly_performance": {
        "description": "Quarterly revenue, expenses and profit for a year",
        "sql": "SELECT quarter, revenue, expenses, profit FROM quarterly_performance "
        "WHERE year = :year ORDER BY quarter",
        "parameters": {"year": int},
    },
    "department_headcount": {
        "description": "Number of employees in each department",
        "sql": "SELECT department, COUNT(*) AS headcount FROM employees "
        "GROUP BY department ORDER BY headcount DESC",
        "parameters": {},
    },
    "leave_balances": {
        "description": "Average and total remaining leave days per department",
        "sql": "SELECT department, ROUND(AVG(leave_days_remaining), 1) AS avg_days, "
        "SUM(leave_days_remaining) AS total_days FROM employees GROUP BY department",
        "parameters": {},
    },
}

ROW_LIMIT = 200


def _connect() -> sqlite3.Connection:
    path = build_demo_database(get_settings().DEMO_DB_PATH)
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _run(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    conn = _connect()
    try:
        rows = conn.execute(sql, params).fetchmany(ROW_LIMIT)
        return [dict(r) for r in rows]
    finally:
        conn.close()


@mcp.tool()
def list_queries() -> dict[str, Any]:
    """List the predefined queries that query_database can run, with their parameters."""
    return {
        "queries": {
            qid: {
                "description": q["description"],
                "parameters": {name: t.__name__ for name, t in q["parameters"].items()},
            }
            for qid, q in QUERY_TEMPLATES.items()
        },
        "available_years": [2024, 2025],
    }


@mcp.tool()
def query_database(
    query_id: str, year: int | None = None, limit: int | None = None
) -> dict[str, Any]:
    """Run a predefined read-only query against the company database.

    Args:
        query_id: One of: monthly_sales (needs year), sales_by_region (needs year),
            top_products (needs limit), quarterly_performance (needs year),
            department_headcount, leave_balances.
        year: Year for year-based queries (2024 or 2025).
        limit: Number of rows for top_products (max 50).
    """
    template = QUERY_TEMPLATES.get(query_id)
    if template is None:
        return {"error": f"Unknown query_id '{query_id}'", "available": list(QUERY_TEMPLATES)}

    supplied = {"year": year, "limit": limit}
    params: dict[str, Any] = {}
    for name, typ in template["parameters"].items():
        value = supplied.get(name)
        if value is None:
            return {"error": f"Missing required parameter '{name}'"}
        try:
            params[name] = typ(value)
        except (TypeError, ValueError):
            return {"error": f"Parameter '{name}' must be {typ.__name__}"}
    if "limit" in params:
        params["limit"] = max(1, min(params["limit"], 50))

    rows = _run(template["sql"], params)
    return {
        "query_id": query_id,
        "description": template["description"],
        "parameters": params,
        "rows": rows,
        "row_count": len(rows),
    }


@mcp.tool()
def get_analytics(year: int = 2025) -> dict[str, Any]:
    """Headline business metrics for a year: revenue, profit, margin, growth and headcount."""
    totals = _run(
        "SELECT ROUND(SUM(revenue), 2) AS revenue, ROUND(SUM(expenses), 2) AS expenses, "
        "ROUND(SUM(profit), 2) AS profit FROM quarterly_performance WHERE year = :year",
        {"year": year},
    )[0]
    if totals["revenue"] is None:
        return {"error": f"No data for year {year}", "available_years": [2024, 2025]}
    previous = _run(
        "SELECT SUM(revenue) AS revenue FROM quarterly_performance WHERE year = :year",
        {"year": year - 1},
    )[0]["revenue"]
    headcount = _run("SELECT COUNT(*) AS n FROM employees", {})[0]["n"]
    return {
        "year": year,
        **totals,
        "profit_margin_pct": round(100 * totals["profit"] / totals["revenue"], 1),
        "revenue_growth_pct": (
            round(100 * (totals["revenue"] - previous) / previous, 1) if previous else None
        ),
        "employee_count": headcount,
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8103)
