"""Every bet of the versions shown, one dict each: the one source for the report, the site and Telegram.

Same rules as scripts/sports_report.py: a game cancelled and refunded 50/50 is "annulé", a bet whose
best ask was more than NO_SELLER above our probability is "carnet vide" (nobody really sold at that
price); both stay out of the results. v8 only counts the bets where the whole $10 was on sale.
"""

import sqlite3
from datetime import datetime

from scripts.export_predictions import LEAGUES, night_of

# strategy -> (name shown, column of the probability the version bet on)
VERSIONS = {
    "sports_v4": ("v4", "p_v4"),
    "sports_v7": ("v7", "p_v6"),
    "sports_v8": ("v8", "p_v6"),
    "sports_v9": ("v9", "p_model"),
    "sports_v96": ("v9.6", "p_model"),
    "sports_v97": ("v9.7", "p_model"),
}
NO_SELLER = 0.25
BANDS = ((0.10, "0-10 c"), (0.30, "10-30 c"), (0.50, "30-50 c"), (0.70, "50-70 c"), (2.0, "70 c et plus"))
SPORTS = {"nba": "Basket", "cbb": "Basket", "cwbb": "Basket", "nfl": "Football US", "cfb": "Football US",
          "nhl": "Hockey"}
FULL_10_ONLY = {"sports_v8"}
COUNTED = ("gagné", "perdu")  # the other statuses stay out of the results


def band(price: float) -> str:
    return next(name for top, name in BANDS if price < top)


def sport(league: str) -> str:
    return SPORTS.get(league, "Foot")


def status(row: sqlite3.Row, p: float | None) -> str:
    if row["status"] != "closed":
        return "en cours"
    if 0.001 < row["payout"] < row["contracts"] - 0.001:
        return "annulé"
    if p is not None and row["best_ask"] is not None and row["best_ask"] - p > NO_SELLER:
        return "carnet vide"
    if row["strategy"] in FULL_10_ONLY and not full_10(row):
        return "pas 10 $"
    return "gagné" if row["pnl"] > 0 else "perdu"


def full_10(row: sqlite3.Row) -> bool:
    return row["ask_size"] is not None and row["ask_size"] >= row["contracts"] - 1e-9


def load_bets(conn: sqlite3.Connection, strategies: dict = VERSIONS) -> list[dict]:
    rows = conn.execute(
        f"""
        SELECT pp.id, pp.strategy, pp.opened_at, pp.market_id, pp.question, pp.contracts, pp.cost AS stake,
               pp.status, pp.payout, pp.pnl, pr.event_slug, pr.market_type, pr.start_time, pr.best_ask,
               pr.ask_size, pr.p_model, pr.p_v4, pr.p_v6
        FROM paper_positions pp
        JOIN predictions pr ON pr.token_id = pp.token_id AND pr.taken_at = pp.opened_at
        WHERE pp.strategy IN ({','.join('?' * len(strategies))})
        ORDER BY pp.id
        """, tuple(strategies)).fetchall()
    bets = []
    for r in rows:
        version, col = strategies[r["strategy"]]
        league = (r["event_slug"] or "?").split("-")[0]
        match, _, market = (r["question"] or "").partition(": ")
        price = r["stake"] / r["contracts"]
        start = r["start_time"] and datetime.fromisoformat(r["start_time"].replace("Z", "+00:00"))
        opened = datetime.fromisoformat(r["opened_at"].replace("Z", "+00:00"))
        bets.append({
            "id": r["id"], "version": version, "night": night_of(r["opened_at"]), "opened_at": r["opened_at"],
            "sport": sport(league), "league": league, "league_name": LEAGUES.get(league, league),
            "market_type": r["market_type"] or "?", "match": match, "market": market, "price": price,
            "band": band(price), "stake": r["stake"], "pnl": r["pnl"], "status": status(r, r[col]),
            "minutes_before": round((start - opened).total_seconds() / 60) if start else None,
            "full_10": int(full_10(r)),
        })
    return bets
