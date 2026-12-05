"""Load Cricsheet IPL ball-by-ball JSON into a DuckDB database.

Usage:
    python -m pipeline.ingest                     # download latest zip, rebuild db
    python -m pipeline.ingest --src raw/ipl       # use an already-extracted folder

The build is idempotent: it writes to a temp file and swaps it in, so the API
can keep serving the old database while a rebuild runs.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import time
import urllib.request
import zipfile
from pathlib import Path

import duckdb

from pipeline.teams import franchise, season_from_date

CRICSHEET_URL = "https://cricsheet.org/downloads/ipl_json.zip"
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "ipl.duckdb"

# Dismissals credited to the bowler.
BOWLER_WICKETS = {"bowled", "caught", "lbw", "stumped", "caught and bowled", "hit wicket"}


def phase_of(over: int) -> str:
    """over is 0-indexed in Cricsheet."""
    if over < 6:
        return "powerplay"
    if over < 15:
        return "middle"
    return "death"


def clean_venue(v: str | None) -> str | None:
    if not v:
        return v
    v = v.split(",")[0]
    v = v.replace(".", " ")
    v = re.sub(r"\s+", " ", v).strip()
    aliases = {
        "Feroz Shah Kotla": "Arun Jaitley Stadium",
        "Sardar Patel Stadium": "Narendra Modi Stadium",
        "Punjab Cricket Association IS Bindra Stadium": "Punjab Cricket Association Stadium",
        "Punjab Cricket Association Stadium": "Punjab Cricket Association Stadium",
        "Sheikh Zayed Stadium": "Zayed Cricket Stadium",
        "Rajiv Gandhi Intl Cricket Stadium": "Rajiv Gandhi International Stadium",
    }
    return aliases.get(v, v)


def iter_match_files(src: Path | None):
    if src is not None:
        for p in sorted(src.glob("*.json")):
            yield p.stem, p.read_bytes()
        return
    print(f"Downloading {CRICSHEET_URL} ...")
    with urllib.request.urlopen(CRICSHEET_URL, timeout=120) as r:
        blob = r.read()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in sorted(z.namelist()):
            if name.endswith(".json"):
                yield Path(name).stem, z.read(name)


def parse_match(match_id: str, raw: bytes):
    d = json.loads(raw)
    info = d["info"]
    date = info["dates"][0]
    season = season_from_date(date)
    teams = [franchise(t) for t in info["teams"]]
    outcome = info.get("outcome", {})
    by = outcome.get("by", {})
    toss = info.get("toss", {})

    event = info.get("event", {})
    stage = event.get("stage") or ("league" if event.get("match_number") else None)

    match = {
        "match_id": int(match_id),
        "season": season,
        "date": date,
        "city": info.get("city"),
        "venue": clean_venue(info.get("venue")),
        "team1": teams[0],
        "team2": teams[1],
        "toss_winner": franchise(toss.get("winner")),
        "toss_decision": toss.get("decision"),
        "winner": franchise(outcome.get("winner")),
        "result": outcome.get("result") or ("win" if outcome.get("winner") else None),
        "eliminator": franchise(outcome.get("eliminator")),
        "win_by_runs": by.get("runs"),
        "win_by_wickets": by.get("wickets"),
        "method": outcome.get("method"),
        "stage": stage,
        "player_of_match": (info.get("player_of_match") or [None])[0],
    }

    registry = info.get("registry", {}).get("people", {})
    players = []
    for team, names in info.get("players", {}).items():
        for n in names:
            players.append(
                {"match_id": int(match_id), "season": season, "team": franchise(team),
                 "player": n, "player_id": registry.get(n)}
            )

    deliveries = []
    for inn_idx, inn in enumerate(d.get("innings", []), start=1):
        bat = franchise(inn["team"])
        bowl = teams[1] if bat == teams[0] else teams[0]
        super_over = bool(inn.get("super_over", False))
        seq = 0
        for ov in inn.get("overs", []):
            over = ov["over"]
            for b in ov["deliveries"]:
                seq += 1
                ex = b.get("extras", {})
                wides = ex.get("wides", 0)
                noballs = ex.get("noballs", 0)
                wkts = b.get("wickets", [])
                w = wkts[0] if wkts else {}
                kind = w.get("kind")
                deliveries.append(
                    {
                        "match_id": int(match_id),
                        "season": season,
                        "innings": inn_idx,
                        "super_over": super_over,
                        "batting_team": bat,
                        "bowling_team": bowl,
                        "over": over + 1,  # 1-indexed for humans
                        "ball_seq": seq,
                        "phase": phase_of(over),
                        "batter": b["batter"],
                        "bowler": b["bowler"],
                        "non_striker": b["non_striker"],
                        "runs_batter": b["runs"]["batter"],
                        "runs_extras": b["runs"]["extras"],
                        "runs_total": b["runs"]["total"],
                        "wides": wides,
                        "noballs": noballs,
                        "byes": ex.get("byes", 0),
                        "legbyes": ex.get("legbyes", 0),
                        "is_legal": wides == 0 and noballs == 0,
                        "faced": wides == 0,  # a no-ball counts as a ball faced
                        "is_four": b["runs"]["batter"] == 4 and not b["runs"].get("non_boundary", False),
                        "is_six": b["runs"]["batter"] == 6,
                        "is_wicket": bool(wkts),
                        "wicket_kind": kind,
                        "player_out": w.get("player_out"),
                        "bowler_wicket": kind in BOWLER_WICKETS,
                        "fielder": (w.get("fielders") or [{}])[0].get("name"),
                    }
                )
    return match, players, deliveries


VIEWS = """
-- Exclude super overs from all career stats (standard practice).
CREATE OR REPLACE VIEW balls AS SELECT * FROM deliveries WHERE NOT super_over;

CREATE OR REPLACE VIEW batting_innings AS
SELECT match_id, season, innings, batting_team, bowling_team, batter,
       SUM(runs_batter)                         AS runs,
       SUM(CASE WHEN faced THEN 1 ELSE 0 END)   AS balls,
       SUM(CASE WHEN is_four THEN 1 ELSE 0 END) AS fours,
       SUM(CASE WHEN is_six THEN 1 ELSE 0 END)  AS sixes
FROM balls GROUP BY ALL;

-- Dismissals are attributed to player_out, who may be the non-striker.
CREATE OR REPLACE VIEW dismissals AS
SELECT match_id, season, innings, player_out AS batter, wicket_kind, bowler,
       bowler_wicket
FROM balls WHERE is_wicket AND wicket_kind NOT IN ('retired hurt', 'retired not out');

CREATE OR REPLACE VIEW batting_career AS
WITH appearances AS (
    -- A batter run out at the non-striker's end without facing a ball still
    -- batted, so innings come from strikers *and* dismissed players.
    SELECT match_id, innings, batter FROM balls
    UNION
    SELECT match_id, innings, batter FROM dismissals
),
inn AS (
    SELECT a.match_id, a.innings, a.batter,
           COALESCE(bi.runs, 0) AS runs, COALESCE(bi.balls, 0) AS balls,
           COALESCE(bi.fours, 0) AS fours, COALESCE(bi.sixes, 0) AS sixes,
           d.batter IS NOT NULL AS out
    FROM appearances a
    LEFT JOIN batting_innings bi USING (match_id, innings, batter)
    LEFT JOIN dismissals d USING (match_id, innings, batter)
)
SELECT batter AS player,
       COUNT(*)                                   AS innings,
       SUM(runs)                                  AS runs,
       SUM(balls)                                 AS balls,
       SUM(CASE WHEN out THEN 1 ELSE 0 END)       AS outs,
       ROUND(SUM(runs) / NULLIF(SUM(CASE WHEN out THEN 1 ELSE 0 END), 0), 2) AS average,
       ROUND(100.0 * SUM(runs) / NULLIF(SUM(balls), 0), 2) AS strike_rate,
       MAX(runs)                                  AS high_score,
       SUM(CASE WHEN runs >= 50 AND runs < 100 THEN 1 ELSE 0 END) AS fifties,
       SUM(CASE WHEN runs >= 100 THEN 1 ELSE 0 END) AS hundreds,
       SUM(fours) AS fours, SUM(sixes) AS sixes
FROM inn GROUP BY batter;

CREATE OR REPLACE VIEW bowling_career AS
SELECT bowler AS player,
       COUNT(DISTINCT match_id)                                   AS matches,
       SUM(CASE WHEN is_legal THEN 1 ELSE 0 END)                  AS balls,
       SUM(runs_batter + wides + noballs)                         AS runs_conceded,
       SUM(CASE WHEN bowler_wicket THEN 1 ELSE 0 END)             AS wickets,
       ROUND(6.0 * SUM(runs_batter + wides + noballs) / NULLIF(SUM(CASE WHEN is_legal THEN 1 ELSE 0 END), 0), 2) AS economy,
       ROUND(SUM(runs_batter + wides + noballs) / NULLIF(SUM(CASE WHEN bowler_wicket THEN 1 ELSE 0 END), 0), 2) AS average,
       ROUND(1.0 * SUM(CASE WHEN is_legal THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN bowler_wicket THEN 1 ELSE 0 END), 0), 2) AS strike_rate,
       ROUND(100.0 * SUM(CASE WHEN is_legal AND runs_total = 0 THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN is_legal THEN 1 ELSE 0 END), 0), 1) AS dot_pct
FROM balls GROUP BY bowler;
"""


def build(db_path: Path, src: Path | None) -> dict:
    t0 = time.time()
    matches, players, deliveries = [], [], []
    for mid, raw in iter_match_files(src):
        m, p, d = parse_match(mid, raw)
        matches.append(m)
        players.extend(p)
        deliveries.extend(d)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".building")
    if tmp.exists():
        tmp.unlink()
    con = duckdb.connect(str(tmp))
    # Load via JSON-lines staging files: much faster than row-by-row inserts.
    stage = db_path.parent / "_stage"
    stage.mkdir(exist_ok=True)
    for name, rows in (("matches", matches), ("match_players", players), ("deliveries", deliveries)):
        f = stage / f"{name}.jsonl"
        with f.open("w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_json_auto('{f.as_posix()}', format='newline_delimited')")
        f.unlink()
    stage.rmdir()
    con.execute("ALTER TABLE matches ALTER date TYPE DATE")
    con.execute(VIEWS)
    stats = {
        "matches": len(matches),
        "deliveries": len(deliveries),
        "seasons": con.execute("SELECT MIN(season), MAX(season) FROM matches").fetchone(),
        "seconds": round(time.time() - t0, 1),
    }
    con.close()
    os.replace(tmp, db_path)
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, help="folder of extracted Cricsheet JSON files")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    a = ap.parse_args()
    print(build(a.db, a.src))


if __name__ == "__main__":
    main()
