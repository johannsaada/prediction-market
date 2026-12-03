"""Every bet of the versions shown, one dict each: the one source for the report, the site and Telegram.

Same rules as scripts/sports_report.py: a game cancelled and refunded 50/50 is "annulé", a bet whose
best ask was more than NO_SELLER above our probability is "carnet vide" (nobody really sold at that
price); both stay out of the results. Since 2 Dec every version counts only the bets where the whole
$10 was on sale ("pas 10 $" otherwise): a real $10 order would not have got the others at that price.
v8.1 buys with a resting order: it counts only when real trades filled the whole $10 (scripts.maker_fill).
"""

import re
import sqlite3
from datetime import datetime

from scripts.export_predictions import LEAGUES, night_of

# strategy -> (name shown, column of the probability the version bet on)
VERSIONS = {
    "sports_v4": ("v4", "p_v4"),
    "sports_v7": ("v7", "p_v6"),
    "sports_v71": ("v7.1", "p_v6"),
    "sports_v8": ("v8", "p_v6"),
    "sports_v81": ("v8.1", "p_v6"),
    "sports_v82": ("v8.2", "p_v6"),
    "sports_v9": ("v9", "p_model"),
    "sports_v96": ("v9.6", "p_model"),
    "sports_v97": ("v9.7", "p_model"),
    "sports_v99": ("v9.9", "p_model"),
}
NO_SELLER = 0.25
BANDS = ((0.10, "0-10 c"), (0.30, "10-30 c"), (0.50, "30-50 c"), (0.70, "50-70 c"), (2.0, "70 c et plus"))
SPORTS = {"nba": "Basket", "cbb": "Basket", "cwbb": "Basket", "nfl": "Football US", "cfb": "Football US",
          "nhl": "Hockey"}
FULL_10_ONLY = set(VERSIONS)
MAKER = {"sports_v5", "sports_v81"}  # bought with a resting order: the position holds what was filled
STAKE = 10.0
COUNTED = ("gagné", "perdu")  # the other statuses stay out of the results
# "Heat vs. Cavaliers", "Heat vs. Cavaliers: O/U 238.5", "Heat vs. Cavaliers -> Cavaliers"; not "Spread: Heat (-1.5)"
TITLE = re.compile(r"^(.+? vs\.? .+?)(?=: | -> |$)")
GAME = re.compile(r"^.*?\d{4}-\d{2}-\d{2}")  # one game, several Polymarket events: "-more-markets", "-exact-score"...


def game_of(slug: str | None) -> str:
    m = GAME.match(slug or "")
    return m.group(0) if m else slug or "?"


def titles(conn: sqlite3.Connection, questions: list[tuple[str, str]]) -> dict[str, str]:
    """Game -> "Team A vs. Team B", from the markets of the game that name both teams.

    Soccer questions wrap the teams ("Will A vs. B end in a draw?", "A to score first vs. B?"): those are
    unwrapped or skipped, and the shortest title of a game wins ("Heat vs. Cavaliers", not its O/U line).
    """
    out = {}
    rows = list(questions) + list(conn.execute("SELECT event_slug, question FROM markets WHERE question LIKE '% vs%'"))
    for slug, question in rows:
        q = re.sub(r"^Will (.+?) end in a draw\?$", r"\1", question or "")
        if " to score first" in q or q.startswith("Will "):
            continue
        m = TITLE.match(q)
        game = game_of(slug)
        if m and (game not in out or len(m.group(1)) < len(out[game])):
            out[game] = m.group(1)
    return out


def band(price: float) -> str:
    return next(name for top, name in BANDS if price < top)


def sport(league: str) -> str:
    return SPORTS.get(league, "Foot")


def rule(row: sqlite3.Row, p: float | None) -> str | None:
    """Why a bet stays out of the results whatever the score, known when it is placed; None if it counts."""
    if p is not None and row["best_ask"] is not None and row["best_ask"] - p > NO_SELLER:
        return "carnet vide"
    if row["strategy"] in FULL_10_ONLY and not full_10(row):
        return "pas 10 $"
    return None


def settled(payout: float, contracts: float, pnl: float, out: str | None) -> str:
    """Status of a resolved bet: the same rules whether the morning run or the site resolved it."""
    if 0.001 < payout < contracts - 0.001:
        return "annulé"
    return out or ("gagné" if pnl > 0 else "perdu")


def status(row: sqlite3.Row, p: float | None) -> str:
    if row["status"] != "closed":
        return "en cours"
    return settled(row["payout"], row["contracts"], row["pnl"], rule(row, p))


def full_10(row: sqlite3.Row | dict) -> bool:
    if row["strategy"] in MAKER:
        return (row["stake"] if "stake" in row.keys() else row["cost"]) >= STAKE - 1e-6
    return row["ask_size"] is not None and row["ask_size"] >= row["contracts"] - 1e-9


def load_bets(conn: sqlite3.Connection, strategies: dict = VERSIONS) -> list[dict]:
    rows = conn.execute(
        f"""
        SELECT pp.id, pp.strategy, pp.opened_at, pp.market_id, pp.outcome, pp.question, pp.contracts, pp.cost AS stake,
               pp.status, pp.payout, pp.pnl, pr.event_slug, pr.market_type, pr.start_time, pr.best_ask,
               pr.ask_size, pr.p_model, pr.p_v4, pr.p_v6
        FROM paper_positions pp
        JOIN predictions pr ON pr.token_id = pp.token_id AND pr.taken_at = pp.opened_at
        WHERE pp.strategy IN ({','.join('?' * len(strategies))})
        ORDER BY pp.id
        """, tuple(strategies)).fetchall()
    names = titles(conn, [(r["event_slug"], r["question"]) for r in rows])
    bets = []
    for r in rows:
        version, col = strategies[r["strategy"]]
        league = (r["event_slug"] or "?").split("-")[0]
        question = r["question"] or ""
        match = names.get(game_of(r["event_slug"])) or question.partition(" -> ")[0]
        market = question[len(match) + 2:] if question.startswith(match + ": ") else question
        price = r["stake"] / r["contracts"]
        start = r["start_time"] and datetime.fromisoformat(r["start_time"].replace("Z", "+00:00"))
        opened = datetime.fromisoformat(r["opened_at"].replace("Z", "+00:00"))
        bets.append({
            "id": r["id"], "version": version, "night": night_of(r["opened_at"]), "opened_at": r["opened_at"],
            "sport": sport(league), "league": league, "league_name": LEAGUES.get(league, league),
            "market_type": r["market_type"] or "?", "match": match, "market": market, "price": price,
            "band": band(price), "stake": r["stake"], "pnl": r["pnl"], "status": status(r, r[col]),
            "minutes_before": round((start - opened).total_seconds() / 60) if start else None,
            "full_10": int(full_10(r)), "rule": rule(r, r[col]),
            # what the site needs to resolve an open bet and find its game (web/live.py)
            "market_id": r["market_id"], "outcome": r["outcome"], "contracts": r["contracts"],
            "start_time": r["start_time"],
        })
    return bets
