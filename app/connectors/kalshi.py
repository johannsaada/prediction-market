"""Kalshi public API (no key): the game winner markets, their book and their trades.

Used by scripts.lag_recorder (prices next to Polymarket's) and by v8.3K (scripts.sports_predict / scripts.kalshi_fill).
A Kalshi game is one event with a market per outcome (each team, the draw in soccer); each market has a YES and a
NO side, and its book lists the bids of both: the YES ask is 1 - the best NO bid.
"""

import re
from datetime import datetime

import httpx

from app.sports import elo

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
STOP = {"fc", "cf", "sc", "afc", "ac", "club", "de", "the", "cd", "ud", "rc", "sd", "us", "as", "ssc", "vfb", "vfl",
        "fk", "sk", "bk", "if", "calcio", "1", "04", "05", "1899", "1909"}


def iso(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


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


def kalshi_get(http: httpx.Client, path: str, params: dict) -> list[dict]:
    """Every page of a Kalshi list (events or markets)."""
    key, out, cursor = path.strip("/").split("/")[-1], [], None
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


def book(http: httpx.Client, ticker: str) -> dict[str, list[tuple[float, float]]] | None:
    """{"yes": [(price, contracts)], "no": [...]}: the bids of both sides, best first; None if the API failed."""
    r = http.get(f"{KALSHI}/markets/{ticker}/orderbook")
    if r.status_code != 200:
        return None
    ob = r.json().get("orderbook_fp") or {}
    return {side: sorted(((float(p), float(q)) for p, q in ob.get(f"{side}_dollars") or []), reverse=True)
            for side in ("yes", "no")}


def trades(http: httpx.Client, ticker: str, since: float) -> list[dict] | None:
    """Every trade of a market newer than `since` (epoch seconds), newest first; None if the API failed."""
    out, cursor = [], None
    for _ in range(100):
        r = http.get(f"{KALSHI}/markets/trades", params={"ticker": ticker, "limit": 1000, "min_ts": int(since),
                                                          **({"cursor": cursor} if cursor else {})})
        if r.status_code != 200:
            return None
        d = r.json()
        out += d.get("trades") or []
        cursor = d.get("cursor")
        if not cursor or not d.get("trades"):
            return out
    return out
