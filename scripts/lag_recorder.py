"""Does Polymarket follow the others late? Record both prices, minute by minute, before kick-off. No bet.

The idea to check (7 Dec): when news comes out (line-up, a player out), a sharper market moves first and
Polymarket a few minutes later; a bet in between would buy before the price moves. Before any bet, this
measures whether that delay exists and how many cents it is worth. Kalshi also gives the cross-market check:
how often the YES of one side plus the NO of the other cost less than $1.

Two references, one per machine:
- "--source kalshi" (Oracle server, always on): Kalshi game markets (public API, no key). ESPN refuses
  data-centre addresses, so the server finds the games from Polymarket and Kalshi only.
- "--source espn" (home PC, when it is on): DraftKings moneyline read on ESPN (no key).

Every TICK seconds, for the Polymarket games starting within WINDOW minutes (events of the ESPN leagues):
the reference price and one Polymarket request for all the books (POST /books). Moneyline markets only,
one row per outcome (side t0 / t1 = Polymarket teams[0] / teams[1], or draw) per tick in data/lag.db.
A game stops being recorded at kick-off; the game list is refreshed every REFRESH seconds.

  python -m scripts.lag_recorder --source kalshi           loop until stopped
  python -m scripts.lag_recorder --source espn --once      one refresh and one tick (test)
"""

import asyncio
import re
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
from scripts.sports_predict import iso, match

LAG_DB = Path("data/lag.db")
TICK = 60
REFRESH = 900
WINDOW = 90  # minutes before kick-off
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
# Polymarket league prefix -> Kalshi series of the game winner markets
KALSHI_SERIES = {
    "nba": "KXNBAGAME", "nhl": "KXNHLGAME", "nfl": "KXNFLGAME", "cbb": "KXNCAAMBGAME", "cwbb": "KXNCAAWBGAME",
    "cfb": "KXNCAAFGAME", "epl": "KXEPLGAME", "lal": "KXLALIGAGAME", "sea": "KXSERIEAGAME", "bun": "KXBUNDESLIGAGAME",
    "fl1": "KXLIGUE1GAME", "ucl": "KXUCLGAME", "uel": "KXUELGAME", "mls": "KXMLSGAME", "elc": "KXEFLCHAMPIONSHIPGAME",
    "el1": "KXEFLL1GAME", "bl2": "KXBUNDESLIGA2GAME", "itsb": "KXSERIEBGAME", "ere": "KXEREDIVISIEGAME",
    "scop": "KXSCOTTISHPREMGAME", "mex": "KXLIGAMXGAME", "bra": "KXBRASILEIROGAME", "es2": "KXLALIGA2GAME",
    "fr2": "KXLIGUE2GAME", "tur": "KXSUPERLIGGAME", "jap": "KXJLEAGUEGAME", "bel": "KXBELGIANPLGAME",
    "arg": "KXARGPREMDIVGAME", "chi1": "KXCHLLDPGAME",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS ticks (
    ts TEXT NOT NULL,                        -- time of the tick (UTC)
    source TEXT NOT NULL,                    -- kalshi / espn
    event_id TEXT NOT NULL, slug TEXT, league TEXT, start TEXT,
    side TEXT NOT NULL,                      -- t0 / t1 (Polymarket teams[0] / teams[1]) / draw
    token TEXT NOT NULL,
    bid REAL, ask REAL, bid_size REAL, ask_size REAL,                  -- Polymarket book
    ref_bid REAL, ref_ask REAL, ref_bid_size REAL, ref_ask_size REAL,  -- Kalshi YES book of the same side
    ref_odds REAL,                           -- DraftKings moneyline of the same side (American odds)
    ref_status TEXT,
    PRIMARY KEY (ts, source, token)
);
"""
STOP = {"fc", "cf", "sc", "afc", "ac", "club", "de", "the", "cd", "ud", "rc", "sd", "us", "as", "ssc", "vfb", "vfl",
        "fk", "sk", "bk", "if", "calcio", "1", "04", "05", "1899", "1909"}


def words(name: str) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9]+", elo.norm(name)) if w and w not in STOP}


def same_team(label: str, team: dict) -> bool:
    """Loose name match between markets ("Sevilla" / "Sevilla FC", "Man City" / "Manchester City")."""
    a = words(label)
    if not a:
        return False
    for k in ("name", "abbreviation", "alias", "shortName"):
        b = words(str(team.get(k) or ""))
        if b and (a <= b or b <= a):
            return True
    return elo.norm(label) == elo.norm(str(team.get("abbreviation") or "#"))


def side_of(label: str, teams: list[dict]) -> str | None:
    t = elo.norm(label)
    if t.startswith("draw") or t in ("tie", "draw"):
        return "draw"
    hits = [f"t{i}" for i, team in enumerate(teams[:2]) if same_team(label, team)]
    return hits[0] if len(hits) == 1 else None


def sides(e: dict) -> list[tuple[str, str]]:
    """(side, token) of the moneyline tokens of a Polymarket event: t0 / t1 / draw."""
    teams, out = e.get("teams") or [], []
    if len(teams) != 2:
        return out
    for m in e.get("markets") or []:
        if m.get("sportsMarketType") != "moneyline" or m.get("closed"):
            continue
        toks = [str(t) for t in parse_list(m.get("clobTokenIds"))]
        outcomes = [str(o) for o in parse_list(m.get("outcomes"))]
        if len(toks) != 2 or len(outcomes) != 2:
            continue
        if outcomes[0].lower() == "yes":  # soccer: one yes/no market per result
            if s := side_of(m.get("groupItemTitle") or "", teams):
                out.append((s, toks[0]))
        elif (s0 := side_of(outcomes[0], teams)) in ("t0", "t1"):  # one market, a token per team
            out += [(s0, toks[0]), ("t1" if s0 == "t0" else "t0", toks[1])]
    return out if len({s for s, _ in out}) == len(out) else []


def kalshi_get(http: httpx.Client, path: str, params: dict) -> list[dict]:
    """Every page of a Kalshi list (events or markets)."""
    key, out, cursor = path.strip("/"), [], None
    for _ in range(20):
        r = http.get(f"{KALSHI}{path}", params={**params, "limit": 200, **({"cursor": cursor} if cursor else {})})
        if r.status_code != 200:
            break
        d = r.json()
        out += d.get(key) or []
        cursor = d.get("cursor")
        if not cursor:
            break
    return out


def kalshi_match(e: dict, kevents: list[dict]) -> dict[str, str]:
    """{side: Kalshi market ticker} of the Kalshi event of the same game (same teams, within 12 hours)."""
    start, teams = iso(e["startTime"]), e["teams"]
    for k in kevents:
        mk = k.get("markets") or []
        when = next((m.get("occurrence_datetime") or m.get("expected_expiration_time") for m in mk), None)
        if not when or abs((iso(when) - start).total_seconds()) > 12 * 3600:
            continue
        got = {}
        for m in mk:
            s = side_of(m.get("yes_sub_title") or "", teams)
            if s:
                got[s] = m["ticker"]
        if {"t0", "t1"} <= set(got) and len(got) == len(mk):
            return got
    return {}


async def watched(now: datetime, source: str) -> list[dict]:
    """Games starting within WINDOW minutes, with their moneyline tokens and how to read the reference."""
    async with PolymarketClient() as gamma:
        found = await gamma.get_events_ending(now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                              (now + timedelta(minutes=WINDOW + REFRESH / 60)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        ids = [str(e["id"]) for e in found if e.get("slug", "").split("-")[0] in espn.LEAGUES]
        events = [e for e in await gamma.get_events(ids) if e.get("startTime") and len(e.get("teams") or []) == 2]
    leagues = {e["slug"].split("-")[0] for e in events}
    out = []
    with httpx.Client(timeout=30) as http:
        if source == "kalshi":
            kev = {lg: kalshi_get(http, "/events", {"series_ticker": KALSHI_SERIES[lg], "status": "open",
                                                   "with_nested_markets": "true"})
                   for lg in leagues if lg in KALSHI_SERIES}
            for e in events:
                lg = e["slug"].split("-")[0]
                if (toks := sides(e)) and (ref := kalshi_match(e, kev.get(lg, []))):
                    out.append({"event_id": str(e["id"]), "slug": e["slug"], "league": lg, "start": e["startTime"],
                                "tokens": toks, "ref": ref})
        else:
            dates = sorted({(now + timedelta(days=d)).strftime("%Y%m%d") for d in (-1, 0, 1)})
            games = {lg: espn.scoreboard(http, lg, dates) for lg in leagues}
            for e in events:
                lg = e["slug"].split("-")[0]
                if (toks := sides(e)) and (f := match(e, games.get(lg, []))):
                    g, t0_home = f
                    out.append({"event_id": str(e["id"]), "slug": e["slug"], "league": lg, "start": e["startTime"],
                                "tokens": toks, "espn_id": g["espn_id"],
                                "ref": {"t0": "ml_home" if t0_home else "ml_away", "t1": "ml_away" if t0_home else "ml_home",
                                        "draw": "ml_draw"}})
    return out


def num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


async def tick(games: list[dict], conn: sqlite3.Connection, source: str) -> int:
    now = datetime.now(timezone.utc)
    live = [g for g in games if now < iso(g["start"]) <= now + timedelta(minutes=WINDOW)]
    if not live:
        return 0
    with httpx.Client(timeout=30) as http:
        if source == "kalshi":
            ref = {m["ticker"]: m for lg in {g["league"] for g in live}
                   for m in kalshi_get(http, "/markets", {"series_ticker": KALSHI_SERIES[lg], "status": "open"})}
        else:
            dates = sorted({iso(g["start"]).strftime("%Y%m%d") for g in live})
            ref = {x["espn_id"]: x for lg in {g["league"] for g in live} for x in espn.scoreboard(http, lg, dates)}
    async with ClobClient() as clob:
        books = {b["asset_id"]: b for b in await clob.get_books([t for g in live for _, t in g["tokens"]])}
    ts, rows = now.strftime("%Y-%m-%dT%H:%M:%SZ"), []
    for g in live:
        for side, tok in g["tokens"]:
            b = books.get(tok) or {}
            asks, bids = b.get("asks") or [], b.get("bids") or []
            pm = (float(bids[-1]["price"]) if bids else None, float(asks[-1]["price"]) if asks else None,
                  float(bids[-1]["size"]) if bids else None, float(asks[-1]["size"]) if asks else None)
            if source == "kalshi":
                m = ref.get(g["ref"].get(side, "")) or {}
                r = (num(m.get("yes_bid_dollars")), num(m.get("yes_ask_dollars")), num(m.get("yes_bid_size_fp")),
                     num(m.get("yes_ask_size_fp")), None, m.get("status"))
            else:
                x = ref.get(g["espn_id"]) or {}
                r = (None, None, None, None, x.get(g["ref"].get(side, "")), x.get("status"))
            rows.append((ts, source, g["event_id"], g["slug"], g["league"], g["start"], side, tok, *pm, *r))
    conn.executemany(f"INSERT OR REPLACE INTO ticks VALUES ({', '.join('?' * 18)})", rows)
    conn.commit()
    return len(rows)


async def main() -> None:
    source = sys.argv[sys.argv.index("--source") + 1] if "--source" in sys.argv else "kalshi"
    LAG_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(LAG_DB)
    conn.executescript(SCHEMA)
    games, refreshed = [], -REFRESH
    while True:
        started = time.monotonic()
        try:
            if started - refreshed >= REFRESH:
                games, refreshed = await watched(datetime.now(timezone.utc), source), started
                print(f"{datetime.now(timezone.utc):%H:%M} {source}: {len(games)} games to watch", flush=True)
            n = await tick(games, conn, source)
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
