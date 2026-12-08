"""Builds the demo company database used by the Data MCP server.

A small, deterministic SQLite database for "Nexora Ltd", a fictional company:
products, monthly sales by region, quarterly financials and employees.
"""

from __future__ import annotations

import random
import sqlite3
from pathlib import Path

REGIONS = ["North", "South", "East", "West"]
DEPARTMENTS = {
    "Engineering": ["Software Engineer", "Senior Engineer", "Engineering Manager"],
    "Sales": ["Account Executive", "Sales Manager"],
    "Marketing": ["Marketing Specialist", "Content Lead"],
    "Finance": ["Accountant", "Financial Analyst"],
    "HR": ["HR Generalist", "Recruiter"],
    "Operations": ["Operations Analyst", "Logistics Coordinator"],
}
PRODUCTS = [
    ("Nexus Cloud Basic", "Software", 49.0),
    ("Nexus Cloud Pro", "Software", 149.0),
    ("Nexus Analytics", "Software", 299.0),
    ("Edge Gateway X1", "Hardware", 899.0),
    ("Sensor Pack S4", "Hardware", 129.0),
    ("Onboarding Service", "Services", 1500.0),
    ("Premium Support", "Services", 600.0),
    ("Data Migration", "Services", 2500.0),
]
FIRST_NAMES = [
    "Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Meera", "Arjun", "Kavya", "Ishaan", "Diya",
    "Liam", "Emma", "Noah", "Olivia", "Ethan", "Sophia", "Lucas", "Mia", "Mateo", "Zara",
]
LAST_NAMES = ["Sharma", "Patel", "Iyer", "Khan", "Reddy", "Smith", "Garcia", "Chen", "Mehta", "Rao"]

SCHEMA = """
CREATE TABLE products (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
    unit_price REAL NOT NULL, units_sold INTEGER NOT NULL, revenue REAL NOT NULL
);
CREATE TABLE monthly_sales (
    year INTEGER NOT NULL, month INTEGER NOT NULL, region TEXT NOT NULL, total REAL NOT NULL
);
CREATE TABLE quarterly_performance (
    year INTEGER NOT NULL, quarter TEXT NOT NULL,
    revenue REAL NOT NULL, expenses REAL NOT NULL, profit REAL NOT NULL
);
CREATE TABLE employees (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, department TEXT NOT NULL,
    role TEXT NOT NULL, hire_year INTEGER NOT NULL, leave_days_remaining INTEGER NOT NULL
);
"""


def build_demo_database(path: str | Path, overwrite: bool = False) -> Path:
    """Create the demo database at ``path`` (idempotent unless ``overwrite``)."""
    path = Path(path)
    if path.exists() and not overwrite:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()

    rng = random.Random(42)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)

        for i, (name, category, price) in enumerate(PRODUCTS, start=1):
            units = rng.randint(40, 900) if category != "Services" else rng.randint(10, 120)
            conn.execute(
                "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)",
                (i, name, category, price, units, round(units * price, 2)),
            )

        for year in (2024, 2025):
            growth = 1.0 if year == 2024 else 1.18
            for month in range(1, 13):
                seasonal = 1.0 + 0.25 * (month in (10, 11, 12)) - 0.1 * (month in (6, 7))
                for region in REGIONS:
                    base = {"North": 52000, "South": 41000, "East": 47000, "West": 58000}[region]
                    total = base * growth * seasonal * rng.uniform(0.9, 1.1)
                    conn.execute(
                        "INSERT INTO monthly_sales VALUES (?, ?, ?, ?)",
                        (year, month, region, round(total, 2)),
                    )

        for year in (2024, 2025):
            for q in range(1, 5):
                months = range(3 * q - 2, 3 * q + 1)
                revenue = conn.execute(
                    "SELECT SUM(total) FROM monthly_sales WHERE year = ? AND month IN (?, ?, ?)",
                    (year, *months),
                ).fetchone()[0]
                expenses = revenue * rng.uniform(0.68, 0.82)
                conn.execute(
                    "INSERT INTO quarterly_performance VALUES (?, ?, ?, ?, ?)",
                    (year, f"Q{q}", round(revenue, 2), round(expenses, 2),
                     round(revenue - expenses, 2)),
                )

        emp_id = 1
        for department, roles in DEPARTMENTS.items():
            headcount = {"Engineering": 18, "Sales": 9, "Operations": 6}.get(department, 4)
            for _ in range(headcount):
                name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                conn.execute(
                    "INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?)",
                    (emp_id, name, department, rng.choice(roles),
                     rng.randint(2017, 2025), rng.randint(0, 24)),
                )
                emp_id += 1

        conn.commit()
    finally:
        conn.close()
    return path
