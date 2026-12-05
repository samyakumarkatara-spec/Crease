"""Answer plain-English questions by having Claude write SQL over the stats DB.

Flow: find candidate player names in the question -> prompt the model with
the schema (+ rules in v2) -> validate the SQL -> run it with a timeout ->
if it fails, show the model the error once and let it retry.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from functools import lru_cache
from pathlib import Path

from api import db
from api.sql_guard import check

PROMPTS = Path(__file__).parent / "prompts"
MODEL = os.environ.get("CREASE_MODEL", "claude-sonnet-5-5")
QUERY_TIMEOUT_S = 5.0

STOPWORDS = set("""
the and for with who what which how many most best highest lowest top against than more less
did does has have was were are is in of on at by to from a an all time ever season seasons ipl
runs wickets strike rate economy average balls overs over death powerplay middle phase scored
take taken bowler bowlers batter batters batsman player players team teams match matches
since between per each among when where year years last first final finals show list give me
""".split())


@lru_cache(maxsize=1)
def _player_index() -> list[tuple[str, int]]:
    return [(r["player"], r["n"]) for r in db.rows(
        "SELECT player, COUNT(DISTINCT match_id) AS n FROM match_players GROUP BY player")]


def candidate_players(question: str, per_token: int = 6) -> list[str]:
    """Map words like 'Kohli' or 'Bumrah' to stored names like 'V Kohli'."""
    tokens = {t.lower() for t in re.findall(r"[A-Za-z]{3,}", question)} - STOPWORDS
    found: dict[str, int] = {}
    for tok in tokens:
        hits = [(p, n) for p, n in _player_index()
                if tok in (part.lower() for part in p.split())]
        for p, n in sorted(hits, key=lambda x: -x[1])[:per_token]:
            found[p] = n
    return [p for p, _ in sorted(found.items(), key=lambda x: -x[1])]


def build_prompt(question: str, version: str = "v2") -> tuple[str, str]:
    system = ("You write a single DuckDB SQL query that answers a question about IPL cricket "
              "using only the tables below.\n\n" + (PROMPTS / "schema.md").read_text())
    if version == "v2":
        system += "\n" + (PROMPTS / "rules_v2.md").read_text()
    system += ('\nReply with JSON only: {"sql": "<query or null>", '
               '"explanation": "<one sentence on how the query answers the question>"}')
    user = f"Question: {question}"
    if version == "v2":
        names = candidate_players(question)
        user += "\n\nMatching player names: " + (", ".join(names) if names else "(none found)")
    return system, user


def _call_model(system: str, messages: list[dict], model: str) -> dict:
    import anthropic  # imported lazily so the stats API runs without it

    client = anthropic.Anthropic()
    resp = client.messages.create(model=model, max_tokens=800, system=system, messages=messages)
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"model did not return JSON: {text[:200]}")
    out = json.loads(m.group(0))
    out["_usage"] = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    return out


def run_sql(sql: str) -> dict:
    safe = check(sql)
    con = db.connection()
    cur = con.cursor()
    timer = threading.Timer(QUERY_TIMEOUT_S, cur.interrupt)
    timer.start()
    try:
        res = cur.execute(safe)
        cols = [c[0] for c in res.description]
        data = [list(r) for r in res.fetchall()]
    finally:
        timer.cancel()
        cur.close()
    return {"columns": cols, "rows": data}


def ask(question: str, version: str = "v2", model: str = MODEL, call=_call_model) -> dict:
    t0 = time.time()
    system, user = build_prompt(question, version)
    messages = [{"role": "user", "content": user}]
    attempts = []
    for attempt in range(2):
        out = call(system, messages, model)
        sql = out.get("sql")
        attempts.append(out.get("_usage", {}))
        if not sql:
            return {"question": question, "sql": None, "explanation": out.get("explanation"),
                    "columns": [], "rows": [], "attempts": len(attempts), "ms": _ms(t0)}
        try:
            result = run_sql(sql)
            return {"question": question, "sql": sql, "explanation": out.get("explanation"),
                    **result, "attempts": len(attempts), "ms": _ms(t0)}
        except Exception as e:  # noqa: BLE001 - unsafe SQL or any DB error is fed back once
            if attempt == 1:
                return {"question": question, "sql": sql, "error": str(e), "columns": [], "rows": [],
                        "attempts": len(attempts), "ms": _ms(t0)}
            messages += [
                {"role": "assistant", "content": json.dumps({"sql": sql})},
                {"role": "user", "content": f"That query failed with: {e}\nFix it and reply with JSON only."},
            ]


def _ms(t0: float) -> int:
    return int(1000 * (time.time() - t0))
