"""Crease HTTP API."""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from functools import lru_cache

import orjson
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api import stats

app = FastAPI(title="Crease", description="IPL ball-by-ball stats API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
                   allow_methods=["GET", "POST"], allow_headers=["*"])

# Stats only change when the data is rebuilt, so let browsers and a CDN cache them.
CACHE_SECONDS = int(os.environ.get("CACHE_SECONDS", "3600"))


@app.middleware("http")
async def cache_and_timing(request: Request, call_next):
    t0 = time.perf_counter()
    resp = await call_next(request)
    resp.headers["Server-Timing"] = f"app;dur={1000 * (time.perf_counter() - t0):.1f}"
    if request.method == "GET" and request.url.path.startswith("/api/") and resp.status_code == 200:
        resp.headers["Cache-Control"] = f"public, max-age={CACHE_SECONDS}"
    return resp


@app.get("/api/health")
def health():
    return {"ok": True}


# Stats are immutable between data rebuilds, so cache the *serialized* bytes.
# Profiling showed FastAPI's generic JSON encoding of large player payloads cost
# more than the cached query itself; orjson plus byte caching removes both.
@lru_cache(maxsize=4096)
def _json(fn_name: str, *args) -> bytes:
    return orjson.dumps(getattr(stats, fn_name)(*args))


def cached(fn_name: str, *args) -> Response:
    body = _json(fn_name, *args)
    if body == b"null":
        raise HTTPException(404, "Not found")
    return Response(body, media_type="application/json")


@app.get("/api/meta")
def meta():
    return cached("meta")


@app.get("/api/players")
def players(q: str = Query(..., min_length=2, max_length=40), limit: int = Query(10, le=25)):
    return cached("search_players", q.strip().lower(), limit)


@app.get("/api/players/{name}")
def player(name: str):
    if _json("player", name) == b"null":
        raise HTTPException(404, f"No IPL player named '{name}'")
    return cached("player", name)


@app.get("/api/matchup")
def matchup(batter: str, bowler: str):
    return cached("matchup", batter, bowler)


@app.get("/api/leaderboard/{stat}")
def leaderboard(stat: str, season: int | None = None,
                phase: str | None = Query(None, pattern="^(powerplay|middle|death)$"),
                team: str | None = None, min_balls: int | None = Query(None, ge=0),
                limit: int = Query(20, le=100)):
    if stat not in stats.LEADERBOARDS:
        raise HTTPException(404, f"stat must be one of {sorted(stats.LEADERBOARDS)}")
    return cached("leaderboard", stat, season, phase, team, min_balls, limit)


@app.get("/api/seasons/{year}")
def season(year: int):
    if _json("season", year) == b"null":
        raise HTTPException(404, f"No IPL season {year} in the data")
    return cached("season", year)


# ---- Ask: plain-English questions -> SQL. Costs money per call, so rate-limit per IP.

class AskBody(BaseModel):
    question: str = Field(..., min_length=5, max_length=300)


ASK_LIMIT = int(os.environ.get("ASK_PER_HOUR", "20"))
_ask_log: dict[str, deque] = defaultdict(deque)


@app.post("/api/ask")
def ask(body: AskBody, request: Request):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(503, "Ask is disabled: ANTHROPIC_API_KEY is not set on the server")
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
    log, now = _ask_log[ip], time.time()
    while log and now - log[0] > 3600:
        log.popleft()
    if len(log) >= ASK_LIMIT:
        return JSONResponse({"detail": "Rate limit: try again in a while"}, status_code=429)
    log.append(now)
    from api.ask import ask as run_ask
    return run_ask(body.question)


# ---- Serve the built frontend from the same process in production.

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        return FileResponse(WEB_DIST / "index.html")
