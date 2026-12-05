"""Read-only DuckDB access.

One shared read-only connection; each request gets its own cursor, which is
DuckDB's supported way to query from multiple threads.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

import duckdb

DB_PATH = Path(os.environ.get("CREASE_DB", Path(__file__).resolve().parent.parent / "data" / "ipl.duckdb"))

_lock = threading.Lock()
_con: duckdb.DuckDBPyConnection | None = None


def connection() -> duckdb.DuckDBPyConnection:
    global _con
    with _lock:
        if _con is None:
            if not DB_PATH.exists():
                raise RuntimeError(f"{DB_PATH} not found. Run: python -m pipeline.ingest")
            _con = duckdb.connect(str(DB_PATH), read_only=True)
        return _con


def rows(sql: str, params: list | tuple = ()) -> list[dict]:
    cur = connection().cursor()
    try:
        res = cur.execute(sql, params)
        cols = [c[0] for c in res.description]
        return [dict(zip(cols, r)) for r in res.fetchall()]
    finally:
        cur.close()


def one(sql: str, params: list | tuple = ()) -> dict | None:
    r = rows(sql, params)
    return r[0] if r else None
