import pytest

from api.ask import ask, candidate_players
from api.sql_guard import UnsafeSQL, check
from eval.run_eval import matches


@pytest.mark.parametrize("sql", [
    "DROP TABLE matches",
    "SELECT * FROM read_csv('/etc/passwd')",
    "SELECT 1; SELECT 2",
    "SELECT * FROM information_schema.tables",
    "SELECT getenv('HOME')",
    "COPY matches TO 'out.csv'",
    "ATTACH 'other.db'",
])
def test_guard_blocks(sql):
    with pytest.raises(UnsafeSQL):
        check(sql)


def test_guard_allows_ctes_and_wraps_limit():
    out = check("WITH t AS (SELECT batter FROM balls) SELECT * FROM t")
    assert out.endswith("LIMIT 200")


def test_candidate_players():
    assert candidate_players("How many times has Bumrah dismissed Kohli?")[:2] == ["V Kohli", "JJ Bumrah"]


def test_metric_ignores_names_and_extra_columns():
    gold = {"columns": ["player", "runs"], "rows": [["V Kohli", 9336]]}
    pred = {"columns": ["name", "total", "balls"], "rows": [["V Kohli", 9336, 1]]}
    assert matches(gold, pred)
    assert not matches(gold, {"columns": ["x"], "rows": [["V Kohli"]]})


def test_ask_retries_after_bad_sql():
    calls = []

    def fake(system, messages, model):
        calls.append(messages)
        if len(calls) == 1:
            return {"sql": "SELECT nope FROM balls"}
        return {"sql": "SELECT COUNT(*) AS n FROM matches", "explanation": "count"}

    out = ask("How many matches are there?", call=fake)
    assert out["attempts"] == 2 and out["rows"][0][0] > 1000
    assert "failed with" in calls[1][-1]["content"]
