"""Checks against publicly known IPL figures, so a parsing bug shows up as a
wrong number instead of a silently wrong website."""

from api import stats
from api.db import one


def season_runs(player, year):
    return one("SELECT SUM(runs_batter) AS r FROM balls WHERE batter = ? AND season = ?", [player, year])["r"]


def test_kohli_season_totals():
    # Orange Cap-era totals widely reported for these seasons.
    assert season_runs("V Kohli", 2016) == 973
    assert season_runs("V Kohli", 2024) == 741


def test_highest_individual_score():
    top = one("SELECT batter, runs FROM batting_innings ORDER BY runs DESC LIMIT 1")
    assert top == {"batter": "CH Gayle", "runs": 175}


def test_title_count_csk():
    n = one("""SELECT COUNT(*) AS n FROM matches WHERE stage = 'Final'
               AND COALESCE(winner, eliminator) = 'Chennai Super Kings'""")["n"]
    assert n == 5


def test_franchise_renames_are_merged():
    teams = stats.meta()["teams"]
    assert "Delhi Daredevils" not in teams and "Delhi Capitals" in teams
    assert "Kings XI Punjab" not in teams


def test_phase_outs_add_up_to_career_outs():
    p = stats.player("V Kohli")
    assert sum(r["outs"] for r in p["batting_by_phase"]) == p["batting"]["outs"]
    assert sum(r["runs"] for r in p["batting_by_phase"]) == p["batting"]["runs"]


def test_search_finds_surname():
    names = [r["player"] for r in stats.search_players("bumrah")]
    assert names[0] == "JJ Bumrah"


def test_leaderboard_respects_min_balls():
    rows = stats.leaderboard("strike_rate", min_balls=500)
    assert all(r["balls"] >= 500 for r in rows)
