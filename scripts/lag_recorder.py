"""Does Polymarket follow DraftKings late? Record both, minute by minute, in the hour before kick-off. No bet.

The idea to check (7 Dec): when news comes out (line-up, a player out), DraftKings moves first and Polymarket a
few minutes later; a bet in between would buy before the price moves. Before any bet, this measures whether
that delay exists and how many cents it is worth.

Every TICK seconds, for the games starting within WINDOW minutes (Polymarket events of the ESPN leagues, matched
to the ESPN game as in scripts.sports_predict): one ESPN scoreboard request per league (DraftKings moneyline,
no key) and one Polymarket request for all the books (POST /books). Moneyline markets only: home / away (and
draw in soccer). A row per token per tick in data/lag.db, table ticks. A game stops being recorded at kick-off.
The game list is refreshed every REFRESH seconds.

Free sources only, no quota spent (no the-odds-api, no api-football). Meant to run on an always-on machine:
  python -m scripts.lag_recorder           loop until stopped
  python -m scripts.lag_recorder --once    one refresh and one tick (test)
"""

import asyncio
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.clob import ClobClient
from app.connectors.polymarket.parser import parse_list
from app.sports import elo, espn
from scripts.sports_predict import is_team, iso, match

LAG_DB = Path("data/lag.db")
TICK = 60
REFRESH = 900
WINDOW = 90  # minutes before kick-off

SCHEMA = """
CREATE TABLE IF NOT EXISTS ticks (
    ts TEXT NOT NULL,                       -- time of the tick (UTC)
    espn_id TEXT NOT NULL, slug TEXT, league TEXT, start TEXT,
    dk_home REAL, dk_away REAL, dk_draw REAL,  -- DraftKings moneyline (American odds) read on ESPN at this tick
    espn_status TEXT,
    side TEXT NOT NULL,                     -- home / away / draw: what the token wins on
    token TEXT NOT NULL,
    bid REAL, ask REAL, bid_size REAL, ask_size REAL,
    PRIMARY KEY (ts, token)
);
"""


def sides(e: dict, game: dict, t0_home: bool) -> list[tuple[str, str]]:
    """(side, token) of the moneyline tokens of a Polymarket event: home / away / draw."""
    home, away = (e["teams"][0], e["teams"][1]) if t0_home else (e["teams"][1], e["teams"][0])
    out = []
    for m in e.get("markets") or []:
        if m.get("sportsMarketType") != "moneyline" or m.get("closed"):
            continue
        toks = [str(t) for t in parse_list(m.get("clobTokenIds"))]
        outcomes = [str(o) for o in parse_list(m.get("outcomes"))]
        if len(toks) != 2 or len(outcomes) != 2:
            continue
        if outcomes[0].lower() == "yes":  # soccer: one yes/no market per result
            title = elo.norm(m.get("groupItemTitle") or "")
            s = "draw" if title.startswith("draw") else "home" if is_team(title, home) else "away" if is_team(title, away) else None
            if s:
                out.append((s, toks[0]))
        else:  # one market, a token per team
            s0 = "home" if is_team(outcomes[0], home) else "away" if is_team(outcomes[0], away) else None
            if s0:
                out += [(s0, toks[0]), ("away" if s0 == "home" else "home", toks[1])]
    return out


async def watched(now: datetime) -> list[dict]:
    """Games starting within WINDOW minutes, with their ESPN league and moneyline tokens."""
    async with PolymarketClient() as gamma:
        found = await gamma.get_events_ending(now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                              (now + timedelta(minutes=WINDOW + REFRESH / 60)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        ids = [str(e["id"]) for e in found if e.get("slug", "").split("-")[0] in espn.LEAGUES]
        events = [e for e in await gamma.get_events(ids) if e.get("startTime") and e.get("teams")]
    leagues = {e["slug"].split("-")[0] for e in events}
    dates = sorted({(now + timedelta(days=d)).strftime("%Y%m%d") for d in (-1, 0, 1)})
    with httpx.Client(timeout=30) as http:
        games = {lg: espn.scoreboard(http, lg, dates) for lg in leagues}
    out = []
    for e in events:
        lg = e["slug"].split("-")[0]
        f = match(e, games.get(lg, []))
        if f and (toks := sides(e, *f)):
            out.append({"espn_id": f[0]["espn_id"], "slug": e["slug"], "league": lg, "start": e["startTime"], "tokens": toks})
    return out


async def tick(games: list[dict], conn: sqlite3.Connection) -> int:
    now = datetime.now(timezone.utc)
    live = [g for g in games if now < iso(g["start"]) <= now + timedelta(minutes=WINDOW)]
    if not live:
        return 0
    dates = sorted({iso(g["start"]).strftime("%Y%m%d") for g in live})
    with httpx.Client(timeout=30) as http:
        espn_games = {g["espn_id"]: g for lg in {x["league"] for x in live} for g in espn.scoreboard(http, lg, dates)}
    async with ClobClient() as clob:
        books = {b["asset_id"]: b for b in await clob.get_books([t for g in live for _, t in g["tokens"]])}
    ts, rows = now.strftime("%Y-%m-%dT%H:%M:%SZ"), []
    for g in live:
        dk = espn_games.get(g["espn_id"]) or {}
        for side, tok in g["tokens"]:
            b = books.get(tok) or {}
            asks, bids = b.get("asks") or [], b.get("bids") or []
            rows.append((ts, g["espn_id"], g["slug"], g["league"], g["start"], dk.get("ml_home"), dk.get("ml_away"),
                         dk.get("ml_draw"), dk.get("status"), side, tok,
                         float(bids[-1]["price"]) if bids else None, float(asks[-1]["price"]) if asks else None,
                         float(bids[-1]["size"]) if bids else None, float(asks[-1]["size"]) if asks else None))
    conn.executemany(f"INSERT OR REPLACE INTO ticks VALUES ({', '.join('?' * 15)})", rows)
    conn.commit()
    return len(rows)


async def main() -> None:
    LAG_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(LAG_DB)
    conn.executescript(SCHEMA)
    games, refreshed = [], 0.0
    while True:
        started = time.monotonic()
        try:
            if started - refreshed >= REFRESH:
                games, refreshed = await watched(datetime.now(timezone.utc)), started
                print(f"{datetime.now(timezone.utc):%H:%M} {len(games)} games to watch", flush=True)
            n = await tick(games, conn)
            if n:
                print(f"{datetime.now(timezone.utc):%H:%M} {n} rows", flush=True)
        except Exception as exc:  # a failed tick is a missing minute, the loop goes on
            print(f"{datetime.now(timezone.utc):%H:%M} tick failed: {exc!r}", flush=True)
        if "--once" in sys.argv:
            break
        await asyncio.sleep(max(1.0, TICK - (time.monotonic() - started)))
    conn.close()


if __name__ == "__main__":
    asyncio.run(main())
