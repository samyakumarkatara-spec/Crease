"""Small async load test for the read API.

    python loadtest/run.py --base http://localhost:8000 --concurrency 50 --seconds 20

Requests are spread over a realistic mix: player pages (the heaviest),
leaderboards, matchups and search. Reports throughput and latency
percentiles per endpoint.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import statistics
import time
from collections import defaultdict
from urllib.parse import quote

import httpx

PLAYERS = ["V Kohli", "JJ Bumrah", "MS Dhoni", "RG Sharma", "SP Narine", "AB de Villiers", "YS Chahal",
           "RA Jadeja", "Rashid Khan", "SA Yadav", "H Klaasen", "Shubman Gill", "B Kumar", "KL Rahul"]
MATCHUPS = [("V Kohli", "JJ Bumrah"), ("MS Dhoni", "SP Narine"), ("RG Sharma", "RA Jadeja"), ("AB de Villiers", "YS Chahal")]


def next_request() -> tuple[str, str]:
    r = random.random()
    if r < 0.4:
        return "player", f"/api/players/{quote(random.choice(PLAYERS))}"
    if r < 0.65:
        stat = random.choice(["runs", "wickets", "strike_rate", "economy"])
        season = random.choice(["", f"&season={random.randint(2008, 2026)}"])
        phase = random.choice(["", "&phase=death", "&phase=powerplay"])
        return "leaderboard", f"/api/leaderboard/{stat}?limit=20{season}{phase}"
    if r < 0.85:
        b, w = random.choice(MATCHUPS)
        return "matchup", f"/api/matchup?batter={quote(b)}&bowler={quote(w)}"
    return "search", f"/api/players?q={random.choice(['koh', 'bum', 'sharma', 'khan', 'singh', 'gill'])}"


async def worker(client, deadline, lat, errors):
    while time.perf_counter() < deadline:
        kind, path = next_request()
        t0 = time.perf_counter()
        try:
            r = await client.get(path)
            ok = r.status_code == 200
        except httpx.HTTPError:
            ok = False
        dt = (time.perf_counter() - t0) * 1000
        lat[kind].append(dt)
        lat["all"].append(dt)
        if not ok:
            errors[kind] += 1


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--concurrency", type=int, default=50)
    ap.add_argument("--seconds", type=int, default=20)
    a = ap.parse_args()

    lat, errors = defaultdict(list), defaultdict(int)
    limits = httpx.Limits(max_connections=a.concurrency)
    # trust_env=False: ignore HTTP(S)_PROXY settings so localhost tests measure the server, not a proxy.
    async with httpx.AsyncClient(base_url=a.base, limits=limits, timeout=10, trust_env=False) as client:
        start = time.perf_counter()
        deadline = start + a.seconds
        await asyncio.gather(*(worker(client, deadline, lat, errors) for _ in range(a.concurrency)))
        elapsed = time.perf_counter() - start

    print(f"{len(lat['all'])} requests in {elapsed:.1f}s at concurrency {a.concurrency}: "
          f"{len(lat['all']) / elapsed:.0f} req/s, {sum(errors.values())} errors\n")
    print(f"{'endpoint':<12}{'count':>8}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}")
    for k in ["all", "player", "leaderboard", "matchup", "search"]:
        xs = lat[k]
        if xs:
            print(f"{k:<12}{len(xs):>8}{statistics.median(xs):>9.1f}{pct(xs, 95):>9.1f}{pct(xs, 99):>9.1f}")


if __name__ == "__main__":
    asyncio.run(main())
