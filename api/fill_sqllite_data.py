"""
Fill the SQLite DB with your dataset.

This script reads three JSON files:
- data-tradingflows.json
- data-employees.json
- data-analysis.json

and populates three tables in app.db:
- tradingflow
- employee
- analysis

Run from the api directory:
  uv run python fill_sqllite_data.py           # create tables + load data
  uv run python fill_sqllite_data.py --clear   # drop tables only
"""

import json
import sys
from pathlib import Path

from database import get_connection


def load_dataset_tradingflow(path: Path) -> list[tuple]:
    """Load tradingflow dataset from JSON file."""
    with open(path) as f:
        rows = json.load(f)
    return [
        (
            r["name"],
            r["team"],
            r["manager"],
            r["short_description"],
            r["long_description"],
            r["last_pnl_snaphshot"],
            r["params"],
            json.dumps(r["asset_class"]),  # list -> JSON string for SQLite
        )
        for r in rows
    ]


def load_dataset_employee(path: Path) -> list[tuple]:
    """Load employee dataset from JSON file."""
    with open(path) as f:
        rows = json.load(f)
    return [(r["name"], r["role"], r["location"], r["team"], r["is_allocated_to_flow"]) for r in rows]


def load_dataset_analysis(path: Path) -> list[tuple]:
    """Load analysis dataset from JSON file."""
    with open(path) as f:
        rows = json.load(f)
    # store dataframe list as JSON text in the DB
    return [
        (
            r["name"],
            r["tradingflow"],
            r["employee"],
            json.dumps(r["dataframe"]),
            r.get("notebook_link", ""),
            r["created_at"],
        )
        for r in rows
    ]


def fill_db(dataset: list[tuple], clear: bool = False, table: str = "") -> int :
    """Create the database and tables if they don't exist, then insert data for one table."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tradingflow (
                name TEXT PRIMARY KEY NOT NULL,
                team TEXT NOT NULL,
                manager TEXT NOT NULL,
                short_description TEXT NOT NULL,
                long_description TEXT NOT NULL,
                last_pnl_snaphshot INT NOT NULL,
                params TEXT NOT NULL,
                asset_class TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS employee (
                name TEXT PRIMARY KEY NOT NULL,
                role TEXT NOT NULL,
                location TEXT NOT NULL,
                team TEXT NOT NULL,
                is_allocated_to_flow TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis (
                name TEXT PRIMARY KEY NOT NULL,
                tradingflow TEXT NOT NULL,
                employee TEXT NOT NULL,
                dataframe TEXT NOT NULL,
                notebook_link TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.commit()

    with get_connection() as conn:
        if clear:
            conn.execute("DROP TABLE IF EXISTS tradingflow")
            conn.execute("DROP TABLE IF EXISTS employee")
            conn.execute("DROP TABLE IF EXISTS analysis")
            conn.commit()
            return

        if dataset is None:
            raise ValueError("dataset must not be None when clear is False")

        cur = None
        if table == "tradingflow":
            cur = conn.executemany(
                "INSERT INTO tradingflow (name, team, manager, short_description, long_description, last_pnl_snaphshot, params, asset_class) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                dataset,
            )
        elif table == "employee":
            cur = conn.executemany(
                "INSERT INTO employee (name, role, location, team, is_allocated_to_flow) VALUES (?, ?, ?, ?, ?)",
                dataset,
            )
        elif table == "analysis":
            cur = conn.executemany(
                "INSERT INTO analysis (name, tradingflow, employee, dataframe, notebook_link, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                dataset,
            )
        else:
            raise ValueError(f"Invalid table: {table}")

        conn.commit()
        return cur.rowcount if cur and cur.rowcount is not None else len(dataset)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--clear"]
    clear = "--clear" in sys.argv

    tradingflow_path = Path("data-tradingflows.json")
    employee_path = Path("data-employees.json")
    analysis_path = Path("data-analysis.json")

    data_tradingflow = None
    data_employee = None
    data_analysis = None

    if not clear:
        if not (tradingflow_path.exists() and employee_path.exists() and analysis_path.exists()):
            print(
                f"File not found: {tradingflow_path}, {employee_path} or {analysis_path}"
            )
            sys.exit(1)
        data_tradingflow = load_dataset_tradingflow(tradingflow_path)
        data_employee = load_dataset_employee(employee_path)
        data_analysis = load_dataset_analysis(analysis_path)

    if clear:
        # Just drop all three tables
        fill_db(None, clear=True, table="tradingflow")
    else:
        fill_db(data_tradingflow, clear=False, table="tradingflow")
        fill_db(data_employee, clear=False, table="employee")
        fill_db(data_analysis, clear=False, table="analysis")
