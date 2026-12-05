"""Stat queries. All functions are pure over a read-only database, so results
are memoized in-process; the cache is cleared when the server restarts after
a data rebuild."""

from __future__ import annotations

from functools import lru_cache

from api.db import one, rows

PHASES = ("powerplay", "middle", "death")

# Shared SQL fragments for batting and bowling aggregates over `balls`.
BAT_AGG = """
    SUM(runs_batter)                                        AS runs,
    SUM(CASE WHEN faced THEN 1 ELSE 0 END)                  AS balls,
    ROUND(100.0 * SUM(runs_batter) / NULLIF(SUM(CASE WHEN faced THEN 1 ELSE 0 END), 0), 1) AS strike_rate,
    SUM(CASE WHEN is_four THEN 1 ELSE 0 END)                AS fours,
    SUM(CASE WHEN is_six THEN 1 ELSE 0 END)                 AS sixes,
    ROUND(100.0 * SUM(CASE WHEN faced AND runs_batter = 0 THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN faced THEN 1 ELSE 0 END), 0), 1) AS dot_pct
"""

BOWL_AGG = """
    SUM(CASE WHEN is_legal THEN 1 ELSE 0 END)               AS balls,
    SUM(runs_batter + wides + noballs)                      AS runs_conceded,
    SUM(CASE WHEN bowler_wicket THEN 1 ELSE 0 END)          AS wickets,
    ROUND(6.0 * SUM(runs_batter + wides + noballs)
          / NULLIF(SUM(CASE WHEN is_legal THEN 1 ELSE 0 END), 0), 2) AS economy,
    ROUND(100.0 * SUM(CASE WHEN is_legal AND runs_total = 0 THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN is_legal THEN 1 ELSE 0 END), 0), 1) AS dot_pct
"""


@lru_cache(maxsize=1)
def meta() -> dict:
    m = one("""SELECT COUNT(*) AS matches, MIN(season) AS first_season,
                      MAX(season) AS last_season, MAX(date) AS last_match FROM matches""")
    m["deliveries"] = one("SELECT COUNT(*) AS n FROM balls")["n"]
    m["seasons"] = [r["season"] for r in rows("SELECT DISTINCT season FROM matches ORDER BY 1 DESC")]
    m["teams"] = [r["t"] for r in rows("SELECT DISTINCT batting_team AS t FROM balls ORDER BY 1")]
    return m


@lru_cache(maxsize=1024)
def search_players(q: str, limit: int = 10) -> list[dict]:
    q = q.strip().lower()
    if len(q) < 2:
        return []
    return rows(
        """
        WITH p AS (
            SELECT player, MAX(season) AS last_season, COUNT(DISTINCT match_id) AS matches
            FROM match_players GROUP BY player
        )
        SELECT p.player, p.matches, p.last_season,
               COALESCE(b.runs, 0) AS runs, COALESCE(w.wickets, 0) AS wickets
        FROM p
        LEFT JOIN batting_career b USING (player)
        LEFT JOIN bowling_career w USING (player)
        WHERE lower(p.player) LIKE ?
        ORDER BY (lower(p.player) LIKE ?) DESC, p.matches DESC
        LIMIT ?
        """,
        [f"%{q}%", f"% {q}%", limit],
    )


@lru_cache(maxsize=512)
def player(name: str) -> dict | None:
    info = one(
        """SELECT player, COUNT(DISTINCT match_id) AS matches, MIN(season) AS first_season,
                  MAX(season) AS last_season, arg_max(team, season) AS latest_team
           FROM match_players WHERE player = ? GROUP BY player""",
        [name],
    )
    if not info:
        return None
    info["teams"] = [r["team"] for r in rows(
        "SELECT team, MIN(season) s FROM match_players WHERE player = ? GROUP BY team ORDER BY s", [name])]
    info["batting"] = one("SELECT * EXCLUDE (player) FROM batting_career WHERE player = ?", [name])
    info["bowling"] = one("SELECT * EXCLUDE (player) FROM bowling_career WHERE player = ?", [name])

    if info["batting"]:
        info["batting_by_season"] = rows(
            f"""SELECT season, COUNT(DISTINCT match_id) AS innings, {BAT_AGG}
                FROM balls WHERE batter = ? GROUP BY season ORDER BY season""", [name])
        info["batting_by_phase"] = rows(
            f"""SELECT b.phase, {BAT_AGG},
                       (SELECT COUNT(*) FROM balls d WHERE d.player_out = ? AND d.phase = b.phase
                          AND d.is_wicket AND d.wicket_kind NOT IN ('retired hurt','retired not out')) AS outs
                FROM balls b WHERE batter = ? GROUP BY b.phase""", [name, name])
        info["batting_by_over"] = rows(
            f"""SELECT over, {BAT_AGG} FROM balls WHERE batter = ? GROUP BY over ORDER BY over""", [name])
        info["batting_vs_teams"] = rows(
            f"""SELECT bowling_team AS team, COUNT(DISTINCT match_id) AS innings, {BAT_AGG}
                FROM balls WHERE batter = ? GROUP BY bowling_team ORDER BY runs DESC""", [name])
        info["dismissal_kinds"] = rows(
            """SELECT wicket_kind AS kind, COUNT(*) AS n FROM dismissals
               WHERE batter = ? GROUP BY 1 ORDER BY 2 DESC""", [name])
        info["nemeses"] = rows(
            f"""SELECT bowler, {BAT_AGG},
                       SUM(CASE WHEN bowler_wicket AND player_out = ? THEN 1 ELSE 0 END) AS outs
                FROM balls WHERE batter = ? GROUP BY bowler
                HAVING outs >= 3 ORDER BY outs DESC, strike_rate ASC LIMIT 8""", [name, name])
    if info["bowling"]:
        info["bowling_by_season"] = rows(
            f"""SELECT season, COUNT(DISTINCT match_id) AS matches, {BOWL_AGG}
                FROM balls WHERE bowler = ? GROUP BY season ORDER BY season""", [name])
        info["bowling_by_over"] = rows(
            f"""SELECT over, {BOWL_AGG} FROM balls WHERE bowler = ? GROUP BY over ORDER BY over""", [name])
        info["bowling_by_phase"] = rows(
            f"""SELECT phase, {BOWL_AGG} FROM balls WHERE bowler = ? GROUP BY phase""", [name])
        info["bunnies"] = rows(
            f"""SELECT batter, SUM(CASE WHEN bowler_wicket AND player_out = batter THEN 1 ELSE 0 END) AS wickets,
                       {BAT_AGG.replace('AS runs,', 'AS runs_conceded,', 1)}
                FROM balls WHERE bowler = ? GROUP BY batter
                HAVING wickets >= 3 ORDER BY wickets DESC LIMIT 8""", [name])
    for k in ("batting_by_phase", "bowling_by_phase"):
        if k in info:
            info[k].sort(key=lambda r: PHASES.index(r["phase"]))
    return info


@lru_cache(maxsize=2048)
def matchup(batter: str, bowler: str) -> dict:
    total = one(
        f"""SELECT {BAT_AGG},
                   SUM(CASE WHEN bowler_wicket AND player_out = batter THEN 1 ELSE 0 END) AS outs
            FROM balls WHERE batter = ? AND bowler = ?""", [batter, bowler])
    by_season = rows(
        f"""SELECT season, {BAT_AGG},
                   SUM(CASE WHEN bowler_wicket AND player_out = batter THEN 1 ELSE 0 END) AS outs
            FROM balls WHERE batter = ? AND bowler = ? GROUP BY season ORDER BY season""",
        [batter, bowler])
    how_out = rows(
        """SELECT wicket_kind AS kind, COUNT(*) AS n FROM balls
           WHERE batter = ? AND bowler = ? AND bowler_wicket AND player_out = batter
           GROUP BY 1 ORDER BY 2 DESC""", [batter, bowler])
    return {"batter": batter, "bowler": bowler, "total": total, "by_season": by_season, "how_out": how_out}


LEADERBOARDS = {
    # stat: (kind, order expression, default minimum balls)
    "runs": ("bat", "runs DESC", 0),
    "strike_rate": ("bat", "strike_rate DESC", 250),
    "sixes": ("bat", "sixes DESC", 0),
    "wickets": ("bowl", "wickets DESC", 0),
    "economy": ("bowl", "economy ASC", 300),
    "dot_pct": ("bowl", "dot_pct DESC", 300),
}


@lru_cache(maxsize=512)
def leaderboard(stat: str, season: int | None = None, phase: str | None = None,
                team: str | None = None, min_balls: int | None = None, limit: int = 20) -> list[dict]:
    kind, order, default_min = LEADERBOARDS[stat]
    if min_balls is None:
        # Scale the qualification bar down for a single season or phase.
        min_balls = default_min // (10 if season else 1) // (2 if phase else 1)
    where, params = ["TRUE"], []
    if season:
        where.append("season = ?"); params.append(season)
    if phase:
        where.append("phase = ?"); params.append(phase)
    who = "batter" if kind == "bat" else "bowler"
    if team:
        where.append("batting_team = ?" if kind == "bat" else "bowling_team = ?"); params.append(team)
    agg = BAT_AGG if kind == "bat" else BOWL_AGG
    params += [min_balls, limit]
    return rows(
        f"""SELECT {who} AS player, COUNT(DISTINCT match_id) AS matches, {agg}
            FROM balls WHERE {' AND '.join(where)}
            GROUP BY {who} HAVING balls >= ? ORDER BY {order}, balls DESC LIMIT ?""",
        params,
    )


@lru_cache(maxsize=64)
def season(year: int) -> dict | None:
    final = one(
        """SELECT team1, team2, COALESCE(winner, eliminator) AS winner, venue, date,
                  player_of_match, win_by_runs, win_by_wickets
           FROM matches WHERE season = ? AND stage = 'Final'""", [year])
    if not one("SELECT 1 AS x FROM matches WHERE season = ? LIMIT 1", [year]):
        return None
    table = rows(
        """WITH g AS (
               SELECT team1 AS team, COALESCE(winner, eliminator) AS w, result FROM matches
               WHERE season = ? AND stage = 'league'
               UNION ALL
               SELECT team2, COALESCE(winner, eliminator), result FROM matches
               WHERE season = ? AND stage = 'league'
           )
           SELECT team, COUNT(*) AS played,
                  SUM(CASE WHEN w = team THEN 1 ELSE 0 END) AS won,
                  SUM(CASE WHEN result = 'no result' THEN 1 ELSE 0 END) AS no_result,
                  SUM(CASE WHEN w IS NOT NULL AND w <> team THEN 1 ELSE 0 END) AS lost,
                  2 * SUM(CASE WHEN w = team THEN 1 ELSE 0 END)
                    + SUM(CASE WHEN result = 'no result' THEN 1 ELSE 0 END) AS points
           FROM g GROUP BY team ORDER BY points DESC, won DESC""",
        [year, year])
    return {
        "season": year,
        "final": final,
        "table": table,
        "top_run_scorers": leaderboard("runs", season=year, limit=5),
        "top_wicket_takers": leaderboard("wickets", season=year, limit=5),
        "note": "Points table is computed from league results only; net run rate is not shown.",
    }
