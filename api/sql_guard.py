"""Validate model-written SQL before it touches the database.

The database is already opened read-only, so the worst a bad query could do
is read files from disk (DuckDB table functions like read_csv) or run for a
long time. This module blocks the first and the caller enforces a timeout
for the second.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {
    "matches", "match_players", "deliveries", "balls",
    "batting_innings", "dismissals", "batting_career", "bowling_career",
}

MAX_ROWS = 200


class UnsafeSQL(ValueError):
    pass


def check(sql: str) -> str:
    """Return a safe, row-limited version of `sql`, or raise UnsafeSQL."""
    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except sqlglot.errors.ParseError as e:
        raise UnsafeSQL(f"could not parse SQL: {e}") from e
    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise UnsafeSQL("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise UnsafeSQL(f"only SELECT queries are allowed, got {type(tree).__name__}")

    for node in tree.walk():
        if isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop,
                             exp.Alter, exp.Command, exp.Copy, exp.Pragma)):
            raise UnsafeSQL(f"{type(node).__name__} is not allowed")

    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        # A table "name" that is really a function call, e.g. FROM read_csv('x').
        if isinstance(t.this, (exp.Func, exp.Anonymous)) or t.args.get("db") or t.args.get("catalog"):
            raise UnsafeSQL("table functions and qualified table names are not allowed")
        name = t.name.lower()
        if name and name not in ALLOWED_TABLES and name not in ctes:
            raise UnsafeSQL(f"unknown table '{t.name}'")

    for f in tree.find_all(exp.Anonymous, exp.Func):
        fname = (f.name if isinstance(f, exp.Anonymous) else f.sql_name()).lower()
        if fname.startswith(("read_", "glob", "getenv", "load", "install", "attach", "query")):
            raise UnsafeSQL(f"function '{fname}' is not allowed")

    # Wrap rather than edit, so the model's own ORDER BY/LIMIT still apply.
    return f"SELECT * FROM ({tree.sql(dialect='duckdb')}) AS q LIMIT {MAX_ROWS}"
