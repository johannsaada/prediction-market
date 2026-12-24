"""Bookmakers project (from 24 Dec): bets where a French bookmaker pays more than the true chance.

Not a Polymarket version: its own tables, its own page on the site (web/books.html). The true chance of each
outcome is Pinnacle's price without its margin; a French bookmaker (FR_BOOKS) whose odds give at least MIN_EDGE
more than that is a "value" bet. Each one is staked STAKE euros on paper, at the best French odds of that moment,
once per game, market, outcome and line, and settled on the final score.

The odds come from the-odds-api, Pinnacle and the French books in the same call (up to 10 bookmakers cost the
same credits as one): the US sports are the calls scripts.sports_predict already makes for Pinnacle (every hour
in the late runs), soccer and tennis one call a day (scripts.books collect).
"""

import json
import sqlite3
from datetime import datetime

FR_BOOKS = {"betclic_fr": "Betclic", "winamax_fr": "Winamax", "unibet_fr": "Unibet", "pmu_fr": "PMU", "netbet_fr": "NetBet"}
BOOKMAKERS = ",".join(["pinnacle", *FR_BOOKS])
MIN_EDGE = 0.02  # 2 %: chosen by the user on 24 Dec, to adapt
MAX_EDGE = 0.25  # more than that is a wrong or old line, not a bookmaker's mistake
STALE = 60 * 60  # seconds: odds older than that at the time of the call are not used
STAKE = 10.0

SCHEMA = """
CREATE TABLE IF NOT EXISTS book_snapshots (
    taken_at TEXT NOT NULL, sport_key TEXT NOT NULL, event_id TEXT NOT NULL, data TEXT NOT NULL,
    PRIMARY KEY (taken_at, event_id)
);
CREATE TABLE IF NOT EXISTS book_bets (
    id INTEGER PRIMARY KEY, found_at TEXT NOT NULL, sport_key TEXT NOT NULL, event_id TEXT NOT NULL,
    commence TEXT NOT NULL, home TEXT, away TEXT,
    market TEXT NOT NULL,            -- h2h / spreads / totals
    outcome TEXT NOT NULL,           -- a team, "Draw", "Over" or "Under"
    point REAL,                      -- the line of a spread or a total
    book TEXT NOT NULL,              -- the French bookmaker with the best odds (FR_BOOKS key)
    odds REAL NOT NULL,              -- its decimal odds
    p_fair REAL NOT NULL,            -- the chance from Pinnacle without its margin
    edge REAL NOT NULL,              -- p_fair * odds - 1
    stake REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'en cours',  -- en cours / gagné / perdu / remboursé
    pnl REAL, score TEXT, settled_at TEXT,
    UNIQUE (event_id, market, outcome, point)
);
"""


def decimal(american: float) -> float:
    return 1 + american / 100 if american > 0 else 1 + 100 / -american


def _age(update: str | None, at: datetime) -> float:
    if not update:
        return float("inf")
    return (at - datetime.fromisoformat(update.replace("Z", "+00:00"))).total_seconds()


def _prices(book: dict, market: str) -> dict[tuple[str, float | None], float] | None:
    m = next((x for x in book.get("markets", []) if x["key"] == market), None)
    if not m:
        return None
    return {(o["name"], o.get("point")): decimal(o["price"]) for o in m["outcomes"]}


def value_bets(event: dict, at: datetime) -> list[dict]:
    """The value bets of one the-odds-api event (American odds) at the time of the call."""
    if datetime.fromisoformat(event["commence_time"].replace("Z", "+00:00")) <= at:
        return []
    books = {b["key"]: b for b in event.get("bookmakers", [])}
    pin = books.get("pinnacle")
    if not pin or _age(pin.get("last_update"), at) > STALE:
        return []
    out = []
    for market in ("h2h", "spreads", "totals"):
        fair = _prices(pin, market)
        if not fair or len(fair) < 2:
            continue
        total = sum(1 / d for d in fair.values())
        best = {}
        for key, name in FR_BOOKS.items():
            b = books.get(key)
            if not b or _age(b.get("last_update"), at) > STALE:
                continue
            offer = _prices(b, market)
            # the same outcomes on the same line only: a 3-way market (hockey in 90 min) against Pinnacle's
            # 2-way one, or another handicap, would look like value and is not
            if not offer or set(offer) != set(fair):
                continue
            for side, odds in offer.items():
                if side not in best or odds > best[side][1]:
                    best[side] = (key, odds)
        for (outcome, point), (key, odds) in best.items():
            p = (1 / fair[(outcome, point)]) / total
            edge = p * odds - 1
            if MIN_EDGE <= edge <= MAX_EDGE:
                out.append({"market": market, "outcome": outcome, "point": point, "book": key, "odds": odds,
                            "p_fair": p, "edge": edge})
    return out


def record(conn: sqlite3.Connection, taken_at: datetime, sport_key: str, events: list[dict]) -> int:
    """Keep the odds of the call and stake the value bets not taken yet; the number of new bets."""
    conn.executescript(SCHEMA)
    stamp = taken_at.isoformat(timespec="seconds")
    new = 0
    for e in events:
        conn.execute("INSERT OR IGNORE INTO book_snapshots VALUES (?, ?, ?, ?)",
                     (stamp, sport_key, e["id"], json.dumps(e, separators=(",", ":"))))
        for v in value_bets(e, taken_at):
            cur = conn.execute(
                """INSERT OR IGNORE INTO book_bets (found_at, sport_key, event_id, commence, home, away, market, outcome,
                   point, book, odds, p_fair, edge, stake) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (stamp, sport_key, e["id"], e["commence_time"], e.get("home_team"), e.get("away_team"), v["market"],
                 v["outcome"], v["point"], v["book"], v["odds"], v["p_fair"], v["edge"], STAKE))
            new += cur.rowcount
    return new


def outcome_of(bet: dict, home: float, away: float) -> str:
    """gagné / perdu / remboursé for a final score (home, away)."""
    if bet["market"] == "h2h":
        won = {bet["home"]: home > away, bet["away"]: away > home, "Draw": home == away}.get(bet["outcome"])
        return "gagné" if won else "perdu"
    if bet["market"] == "spreads":
        mine, other = (home, away) if bet["outcome"] == bet["home"] else (away, home)
        diff = mine + bet["point"] - other
    else:
        diff = (home + away - bet["point"]) * (1 if bet["outcome"] == "Over" else -1)
    return "gagné" if diff > 0 else "perdu" if diff < 0 else "remboursé"


def pnl_of(bet: dict, status: str) -> float:
    return bet["stake"] * (bet["odds"] - 1) if status == "gagné" else -bet["stake"] if status == "perdu" else 0.0
