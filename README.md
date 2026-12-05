[README.md](https://github.com/user-attachments/files/35916264/README.md)
# Crease

Ball-by-ball IPL stats you can actually search. Every delivery since 2008 (about 296,000 balls from 1,243 matches), loaded from [Cricsheet](https://cricsheet.org) into DuckDB and served by a FastAPI backend and a React frontend.

Most cricket sites show career totals. Crease is built around the questions fans argue about:

- **How does a player score through an innings?** A strip of 20 cells shows his strike rate (or a bowler's economy) in every over.
- **Who gets him out?** Every batter against every bowler, with the season-by-season record.
- **Who is best at the death, or in the powerplay?** Leaderboards filtered by season, phase and team.
- **Anything else?** Type a question in plain English. Claude writes the SQL, the server checks that it is read-only, runs it, and shows you the query alongside the answer.

![Player page](docs/kohli.png)

| Batter against bowler | Leaderboards | Mobile |
|---|---|---|
| ![Matchup](docs/matchup.png) | ![Leaders](docs/leaders.png) | ![Mobile](docs/bumrah_mobile.png) |

## How it works

```
Cricsheet zip ──► pipeline/ingest.py ──► data/ipl.duckdb ──► FastAPI (api/) ──► React (web/)
 1,243 JSON files    parse, normalise,      tables + SQL views    cached JSON          Vite SPA
                     load in bulk                                  /api/ask ─► Claude ─► SQL guard ─► DuckDB
```

**Pipeline.** `pipeline/ingest.py` downloads the Cricsheet IPL archive and flattens each match into three tables: `matches`, `match_players` and `deliveries` (one row per ball). It fixes the things that make raw cricket data misleading:

- Renamed franchises are merged (Delhi Daredevils into Delhi Capitals, Kings XI Punjab into Punjab Kings, and so on).
- Seasons come from match dates, because Cricsheet labels the 2008 season "2007/08" and the 2020 season "2020/21".
- Venue names are normalised, so Feroz Shah Kotla and Arun Jaitley Stadium count as one ground.
- Super overs are flagged and left out of career numbers.
- Cricket's accounting rules are encoded once, in SQL views. Wides aren't balls faced. Byes don't count against the bowler. Run outs aren't the bowler's wicket. A batter run out at the non-striker's end without facing a ball still played an innings.

The build writes to a temporary file and swaps it in atomically, so a running server is never left reading a half-built database. A full rebuild takes about 5 seconds.

**API.** FastAPI over a read-only DuckDB connection. The data only changes when it's rebuilt, so responses are cached in-process as serialized JSON bytes and sent with `Cache-Control` headers, which lets a CDN cache them too.

**Ask.** `/api/ask` turns a question into SQL in four steps:
1. Find candidate player names in the question. Cricsheet stores "V Kohli", not "Virat Kohli", so "Kohli" is matched against the player list first.
2. Prompt Claude with the schema and cricket's definitions.
3. Validate the SQL with `sqlglot`. Only a single `SELECT` is allowed, only over known tables. File-reading functions like `read_csv`, `ATTACH`, `COPY` and multiple statements are blocked, and every result is capped at 200 rows.
4. Run it with a 5-second timeout. If it fails, the error goes back to the model once so it can fix the query. Requests are rate-limited per IP.

## Checking the numbers

`tests/test_stats.py` compares the database against figures that are publicly known: Kohli's 973 runs in 2016 and 741 in 2024, Gayle's 175 as the highest score, five titles for CSK. A parsing bug then fails a test instead of quietly putting a wrong number on the site.

The Ask feature has its own evaluation in `eval/`: 30 hand-written questions, each with a gold SQL answer, covering career, season, phase, matchup, team, records and some deliberately tricky ones. A prediction counts as correct when its result contains the gold answer, whatever the column names or extra columns. The eval compares two prompt versions:

- **v1:** the schema only.
- **v2:** adds cricket definitions plus player-name candidates.

```bash
python -m eval.run_eval --version v1 --version v2
python -m eval.run_eval --version v2 --model claude-haiku-5-5   # cheaper model, same questions
```

Each run writes accuracy by category, the retry count and token usage to `eval/results/`.

| Prompt | Model | Accuracy | Notes |
|---|---|---|---|
| v1 | _to run_ | | |
| v2 | _to run_ | | |

## Performance

`loadtest/run.py` sends a realistic mix of requests: 40% player pages, plus leaderboards, matchups and search.

Measured on a 2-vCPU machine with the load generator running on the same box, 2 uvicorn workers and a warm cache:

| Concurrency | Throughput | p50 | p95 | p99 |
|---|---|---|---|---|
| 1 | 353 req/s | 1.9 ms | 9.4 ms | 13.6 ms |
| 10 | 739 req/s | 9.9 ms | 33.4 ms | 59.0 ms |

Three findings from profiling, in order of impact:

1. **A 44 ms latency floor caused by TCP.** Every request on a reused connection took about 44 ms, even though the server's own timing (the `Server-Timing` header) showed under 1 ms. The plain `uvicorn` install uses the pure-Python HTTP parser, which writes the headers and the body separately. Nagle's algorithm then held back the second write until the client's delayed ACK arrived. Switching to `uvicorn[standard]` (httptools + uvloop, which sets `TCP_NODELAY`) cut p50 from 44 ms to 1.9 ms.
2. **Serialization cost more than the query.** Once query results were cached, FastAPI's generic JSON encoding of a player page (about 20 KB) was the slowest step. Caching the serialized `orjson` bytes removed it.
3. **The load generator also went through the sandbox's HTTP proxy at first.** It now sets `trust_env=False`, so local tests measure the server and not the proxy.

Uncached player pages take about 70–100 ms (around 10 aggregate queries over the full ball-by-ball table). The next step would be materialising per-player aggregates at build time.

## Run it locally

```bash
pip install -r requirements-dev.txt
python -m pipeline.ingest            # downloads Cricsheet data, builds data/ipl.duckdb
pytest -q
uvicorn api.main:app --reload        # API on :8000

cd web && npm install && npm run dev # site on :5173, proxies /api to :8000
```

Ask needs `ANTHROPIC_API_KEY` (see `.env.example`). Everything else works without it.

## Deploy

The Docker image builds the frontend, installs the API, downloads the latest data at build time and serves everything from one process:

```bash
docker build -t crease .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=... crease
```

On AWS, the simplest setup is to push the image to ECR and run it on App Runner, or on a small EC2 instance. CloudFront in front respects the API's `Cache-Control` headers, so repeat page views never reach the server. To pick up new matches during the season, rebuild the image on a schedule (for example a nightly GitHub Actions job).

CI (`.github/workflows/ci.yml`) builds the database from Cricsheet, runs the tests, builds the frontend and builds the Docker image on every push.

## Layout

```
pipeline/   ingest.py (download + parse + load), teams.py (franchise names)
api/        main.py (routes, caching), stats.py (queries), ask.py (NL to SQL),
            sql_guard.py (SQL validation), prompts/ (schema and rules)
eval/       questions.jsonl (30 questions with gold SQL), run_eval.py
tests/      data checks against known figures, API, SQL guard, eval metric
loadtest/   async load generator
web/        React + Vite frontend
```

## Limits and next steps

- Cricsheet has no player metadata (batting hand, bowling style), so questions like "against left-arm spin" can't be answered yet. Joining a player-attributes source is the next data task.
- The points table is computed from league results and leaves out net run rate.
- Women's Premier League and T20 internationals use the same Cricsheet format, so supporting them is mostly a matter of adding competitions.

Data: [Cricsheet](https://cricsheet.org), released under the Open Data Commons Attribution License. Not affiliated with the IPL or BCCI.
