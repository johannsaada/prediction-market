"""Live layer of the site: the result of the open bets and the score of their games, every few minutes.

Results come from Polymarket, as in the runs (same payout, same rules: app.analysis.bets.settled), so the
site counts a bet as soon as its market resolves instead of waiting for the next run. Scores come from the
ESPN scoreboard (no key) for the leagues ESPN covers; a game ESPN does not know simply has no score.
Nothing is written anywhere: the next run settles the same bets in the database.
"""

import asyncio
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import httpx

from app.analysis.bets import settled
from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.parser import parse_list
from app.sports import elo, espn
from scripts.sports_predict import iso, match

SCORE_WINDOW = (timedelta(hours=36), timedelta(hours=12))  # games started up to 36 h ago, or starting within 12 h
# words that one source puts in a club's name and the other leaves out ("Sunderland AFC" / "Sunderland")
NOISE = {"fc", "afc", "cf", "sc", "ac", "as", "ss", "ssc", "us", "cd", "ud", "sd", "rc", "rcd", "ca", "club", "de", "del",
         "la", "le", "futbol", "calcio", "1907", "1909", "1911", "1913", "(w)", "w"}


def words(name: str) -> set[str]:
    return {w for w in re.split(r"[\s.\-']+", elo.norm(name)) if w and w not in NOISE}


def same_club(a: str, team: dict) -> bool:
    """Loose name match for the score only: every word of the shorter name is in the longer one."""
    x = words(a)
    for key in ("name", "short"):
        y = words(team.get(key) or "")
        if x and y and (x <= y or y <= x):
            return True
    return False


def find_game(first: str, second: str, start: str, games: list[dict]) -> tuple[dict, bool] | None:
    """The ESPN game of "first vs. second" starting within 6 h of start, and whether first is ESPN home."""
    found = match({"teams": [{"name": first}, {"name": second}], "startTime": start}, games)
    if found:
        return found
    t = iso(start)
    for g in games:
        if abs((iso(g["start"]) - t).total_seconds()) > 6 * 3600:
            continue
        if same_club(first, g["home"]) and same_club(second, g["away"]):
            return g, True
        if same_club(first, g["away"]) and same_club(second, g["home"]):
            return g, False
    return None


def resolve(bet: dict, market: dict) -> dict | None:
    """Status and P&L of an open bet once its market is closed, as app.paper.portfolio.settle would pay it."""
    prices = parse_list(market.get("outcomePrices"))
    if len(prices) != 2:
        return None
    final = {"YES": float(prices[0]), "NO": float(prices[1])}
    payout = bet["contracts"] * final[bet["outcome"]]
    pnl = payout - bet["stake"]
    return {"status": settled(payout, bet["contracts"], pnl, bet["rule"]), "pnl": pnl}


def score_text(game: dict, first_is_home: bool) -> str:
    """The score in the order of the bet's match title ("A vs. B"), with the state of the game."""
    a, b = (game["home_score"], game["away_score"]) if first_is_home else (game["away_score"], game["home_score"])
    if game.get("state") == "pre":
        return "À venir"
    if game.get("state") == "post":
        return f"Terminé · {a}-{b}" if a is not None else "Terminé"
    return f"En cours · {game.get('detail') or ''} · {a}-{b}".replace(" ·  · ", " · ")


def espn_dates(start: datetime) -> list[str]:
    # ESPN files games under the US date: a 01:00 UTC kick-off is on the day before
    return sorted({(start - timedelta(hours=h)).strftime("%Y%m%d") for h in (0, 8)})


def found_games(bets: list[dict], now: datetime, client: httpx.Client) -> list[tuple[dict, dict, bool, list[str]]]:
    """(bet, ESPN game, first team of the title is ESPN home, ESPN dates) for the bets whose game started
    recently or starts soon and that ESPN knows."""
    games, wanted = {}, defaultdict(set)
    recent = []
    for b in bets:
        if not b["start_time"] or b["league"] not in espn.LEAGUES:
            continue
        start = datetime.fromisoformat(b["start_time"].replace("Z", "+00:00"))
        if now - SCORE_WINDOW[0] <= start <= now + SCORE_WINDOW[1]:
            recent.append((b, start))
            wanted[b["league"]].update(espn_dates(start))
    for league, dates in wanted.items():
        try:
            games[league] = espn.scoreboard(client, league, sorted(dates))
        except httpx.HTTPError:
            games[league] = []
    out, found = [], {}
    for b, start in recent:
        key = (b["league"], b["match"], b["start_time"])
        if key not in found:
            first, _, second = b["match"].partition(" vs. ")
            found[key] = find_game(first, second, b["start_time"], games.get(b["league"], [])) if second else None
        if found[key]:
            game, first_is_home = found[key]
            out.append((b, game, first_is_home, espn_dates(start)))
    return out


def scores(bets: list[dict], now: datetime, client: httpx.Client) -> dict[int, str]:
    """Bet id -> score, for the bets whose game started recently or starts soon."""
    return {b["id"]: score_text(game, home) for b, game, home, _ in found_games(bets, now, client)}


def plan(bets: list[dict], found: list[tuple[dict, dict, bool, list[str]]]) -> dict:
    """What a phone needs to follow the games and the open bets by itself (web/app.js, online):
    the ESPN game of each group of bets, and the Polymarket market of each open bet."""
    events = {}
    for b, game, home, dates in found:
        key = (b["league"], game["espn_id"])
        if key not in events:
            events[key] = [b["league"], espn.LEAGUES[b["league"]], game["espn_id"], home, ",".join(dates), []]
        events[key][5].append(b["id"])
    open_bets = [[b["id"], b["market_id"], b["outcome"], b["contracts"], b["stake"], b["rule"], b["start_time"]]
                 for b in bets if b["status"] == "en cours"]
    return {"events": list(events.values()), "open": open_bets}


async def closed_markets(ids: list[str]) -> list[dict]:
    async with PolymarketClient() as gamma:
        return await gamma.get_closed_markets(ids) if ids else []


def update(conn: sqlite3.Connection) -> dict:
    """{"results": {bet id: {status, pnl}}, "scores": {bet id: text}, "at": time, "plan": see plan()} for data/bets.db now."""
    conn.row_factory = sqlite3.Row
    now = datetime.now(timezone.utc)
    since = (now - SCORE_WINDOW[0]).isoformat()
    bets = [dict(r) for r in conn.execute(
        "SELECT id, league, match, start_time, status, rule, market_id, outcome, contracts, stake FROM bets"
        " WHERE status = 'en cours' OR start_time >= ?", (since,))]
    pending = [b for b in bets if b["status"] == "en cours"]
    markets = {str(m["id"]): m for m in asyncio.run(closed_markets(sorted({b["market_id"] for b in pending})))}
    results = {}
    for b in pending:
        m = markets.get(b["market_id"])
        r = resolve(b, m) if m else None
        if r:
            results[b["id"]] = r
    with httpx.Client(timeout=20) as client:
        found = found_games(bets, now, client)
    score = {b["id"]: score_text(game, home) for b, game, home, _ in found}
    still_open = [{**b, "status": "en cours"} for b in pending if b["id"] not in results]
    return {"results": results, "scores": score, "at": now.isoformat(timespec="seconds"),
            "plan": plan(still_open, found)}
