"""Every bet of the versions shown, one dict each: the one source for the report, the site and Telegram.

Same rules as scripts/sports_report.py: a game cancelled and refunded 50/50 is "annulé", a bet whose
best ask was more than NO_SELLER above our probability is "carnet vide" (nobody really sold at that
price); both stay out of the results. Since 2 Dec every version counts only the bets where the whole
$10 was on sale ("pas 10 $" otherwise): a real $10 order would not have got the others at that price.
v8.1, v8.3, v8.4, v8.3.1, v8.3.2, v11.1, v8.3K (on Kalshi), v7.2 and v9.9.1 buy with a resting order: they count only when real trades filled the whole $10 (scripts.maker_fill).

v10 (from the night of 11 Dec) places no order of its own: it is the bets of the other versions that fall in
one of the 45 nuggets of V10_RULES, chosen on 11 Dec from the nights of 18 Nov to 10 Dec (one or two criteria
of one version, at least 20 bets on 7 nights, +1 % or more, the 45 most reliable that each add bets to the
ones before). A market counts once, whichever versions bet on it: the side of the most reliable nugget
that picked it (from 13 Dec, also for the nights before), its name in "pepite". It is judged only on the nights from 11 Dec, never seen when choosing.
v10.1 is the same with only the nuggets of more than 100 bets on those nights (26 of the 45), v10.2 (added on
13 Dec, from the same night of 11 Dec) with only those of more than 500 bets (7 of the 45). v10.3 (14 Dec, from
the night of 14 Dec) is v10 without the 12 nuggets of the v9 family (v9, v9.6, v9.7, v9.9): 33 of the 45.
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
    "sports_v72": ("v7.2", "p_v6"),
    "sports_v8": ("v8", "p_v6"),
    "sports_v81": ("v8.1", "p_v6"),
    "sports_v82": ("v8.2", "p_v6"),
    "sports_v83": ("v8.3", "p_v6"),
    "sports_v84": ("v8.4", "p_v6"),
    "sports_v831": ("v8.3.1", "p_v6"),
    "sports_v832": ("v8.3.2", "p_model"),
    "sports_v11": ("v11", "p_model"),
    "sports_v111": ("v11.1", "p_model"),
    "sports_v83k": ("v8.3K", "p_v6"),
    "sports_v9": ("v9", "p_model"),
    "sports_v96": ("v9.6", "p_model"),
    "sports_v97": ("v9.7", "p_model"),
    "sports_v99": ("v9.9", "p_model"),
    "sports_v991": ("v9.9.1", "p_model"),
}
V10_FROM = "2026-12-11"  # first night of v10
# (version, criteria, bets of 18 Nov - 10 Dec): the nuggets of v10, most reliable first, frozen on 11 Dec
V10_RULES = (
    ("v9", {"league_name": "Brésil D1"}, 144),
    ("v7.1", {"sport": "Hockey", "market_type": "moneyline"}, 62),
    ("v8", {"league_name": "Angleterre D1 (Premier League)", "market_type": "totals"}, 151),
    ("v8.1", {"sport": "Foot", "market_type": "spreads"}, 55),
    ("v9", {"league_name": "Italie D1 (Serie A)", "band": "10-30 c"}, 35),
    ("v9", {"league_name": "Italie D1 (Serie A)", "delay": "3 à 6 h"}, 137),
    ("v8.2", {"sport": "Hockey", "market_type": "moneyline"}, 62),
    ("v9.6", {"league_name": "Espagne D1 (Liga)", "market_type": "spreads"}, 20),
    ("v9.9", {"delay": "1 à 3 h"}, 231),
    ("v8", {"league_name": "NFL", "delay": "moins d'1 h"}, 1304),
    ("v7", {"sport": "Hockey", "market_type": "moneyline"}, 148),
    ("v8", {"league_name": "NFL", "market_type": "spreads"}, 845),
    ("v8.1", {"league_name": "NBA", "band": "50-70 c"}, 182),
    ("v8.1", {"market_type": "soccer_team_totals"}, 37),
    ("v8", {"sport": "Hockey", "market_type": "moneyline"}, 149),
    ("v7", {"market_type": "both_teams_to_score", "delay": "moins d'1 h"}, 23),
    ("v8", {"league_name": "Angleterre D1 (Premier League)", "market_type": "first_half_totals"}, 67),
    ("v8", {"league_name": "NFL", "band": "70 c et plus"}, 833),
    ("v7", {"market_type": "spreads", "band": "70 c et plus"}, 3473),
    ("v4", {"sport": "Hockey", "market_type": "moneyline"}, 151),
    ("v9", {"league_name": "Espagne D1 (Liga)", "market_type": "spreads"}, 23),
    ("v8.1", {"market_type": "spreads", "band": "70 c et plus"}, 97),
    ("v7", {"league_name": "France D1 (Ligue 1)", "market_type": "soccer_team_totals"}, 32),
    ("v7", {"league_name": "Basket NCAA (F)"}, 33),
    ("v9.9", {"band": "70 c et plus"}, 637),
    ("v9.6", {"sport": "Football US", "market_type": "totals"}, 262),
    ("v9.7", {"market_type": "soccer_halftime_result", "delay": "3 à 6 h"}, 37),
    ("v9", {"sport": "Football US", "market_type": "totals"}, 301),
    ("v4", {"league_name": "Italie D2", "delay": "moins d'1 h"}, 367),
    ("v7", {"league_name": "Football US NCAA", "market_type": "moneyline"}, 128),
    ("v8.1", {"league_name": "NBA", "market_type": "totals"}, 109),
    ("v8.1", {"sport": "Basket", "band": "50-70 c"}, 477),
    ("v4", {"market_type": "both_teams_to_score", "delay": "moins d'1 h"}, 24),
    ("v9", {"market_type": "first_half_spreads", "delay": "6 h et plus"}, 20),
    ("v4", {"league_name": "Football US NCAA", "market_type": "moneyline"}, 130),
    ("v7", {"league_name": "NFL", "market_type": "spreads"}, 840),
    ("v8.1", {"sport": "Basket", "market_type": "totals"}, 274),
    ("v8", {"league_name": "Italie D2", "market_type": "both_teams_to_score"}, 40),
    ("v7.1", {"market_type": "soccer_team_totals", "delay": "1 à 3 h"}, 38),
    ("v8", {"sport": "Football US", "market_type": "first_half_spreads"}, 176),
    ("v8", {"league_name": "Italie D2", "market_type": "totals"}, 359),
    ("v8.1", {"sport": "Basket"}, 557),
    ("v7.1", {"market_type": "both_teams_to_score_first_half"}, 23),
    ("v7", {"league_name": "France D1 (Ligue 1)", "market_type": "first_half_totals"}, 45),
    ("v9", {"league_name": "Italie D1 (Serie A)"}, 214),
)
# derived version -> (id offset: its bet is the offset + the id of the bet it copies, fewest bets a nugget needs,
# first night, families left out). v10.1 / v10.2 are v10 with only the nuggets of more than 100 / 500 bets;
# v10.3 is v10 without the v9 family, whose nuggets lost on the nights of 11-13 Dec (-385 $ of v10's -746 $)
DERIVED = {"v10": (100_000_000, 0, V10_FROM, ()), "v10.1": (200_000_000, 101, V10_FROM, ()),
           "v10.2": (300_000_000, 501, V10_FROM, ()), "v10.3": (400_000_000, 0, "2026-12-14", ("v9",))}
# how long before the game (as on the site, web/app.js DELAYS)
DELAYS = ((60, "moins d'1 h"), (180, "1 à 3 h"), (360, "3 à 6 h"), (float("inf"), "6 h et plus"))
NO_SELLER = 0.25
# price bands of 10 c, of 5 c above 90 c (13 Dec; before: 0-10, 10-30, 30-50, 50-70, 70 and more)
BANDS = ((0.10, "0-10 c"), (0.20, "10-20 c"), (0.30, "20-30 c"), (0.40, "30-40 c"), (0.50, "40-50 c"), (0.60, "50-60 c"),
         (0.70, "60-70 c"), (0.80, "70-80 c"), (0.90, "80-90 c"), (0.95, "90-95 c"), (2.0, "95-100 c"))
# the bands the v10 nuggets were chosen with on 11 Dec, kept for them
V10_BANDS = ((0.10, "0-10 c"), (0.30, "10-30 c"), (0.50, "30-50 c"), (0.70, "50-70 c"), (2.0, "70 c et plus"))
SPORTS = {"nba": "Basket", "cbb": "Basket", "cwbb": "Basket", "euroleague": "Basket", "bknbl": "Basket",
          "atp": "Tennis", "wta": "Tennis", "itf": "Tennis", "cs2": "E-sport", "dota2": "E-sport", "val": "E-sport",
          "lol": "E-sport", "mlbb": "E-sport", "codmw": "E-sport", "r6siege": "E-sport", "ow": "E-sport",
          "nfl": "Football US", "cfb": "Football US",
          "nhl": "Hockey"}
FULL_10_ONLY = set(VERSIONS)
MAKER = {"sports_v5", "sports_v81", "sports_v83", "sports_v84", "sports_v831", "sports_v832", "sports_v111", "sports_v83k", "sports_v72", "sports_v991"}  # bought with a resting order: the position holds what was filled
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


def band(price: float, bands: tuple = BANDS) -> str:
    return next(name for top, name in bands if price < top)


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
    # what happened in the game (scripts.game_details), when ESPN knows it
    has = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'game_details'").fetchone()  # read-only copies may lack it
    details = {tuple(r[:3]): r[3] for r in conn.execute("SELECT league, match, start_time, detail FROM game_details")} if has else {}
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
            "start_time": r["start_time"], "pepite": None, "detail": details.get((league, match, r["start_time"])),
        })
    return bets + [d for name in DERIVED for d in derived(bets, name)]


def delay(minutes: int | None) -> str:
    return "inconnu" if minutes is None else next(name for top, name in DELAYS if minutes < top)


def name_of(version: str, criteria: dict) -> str:
    return " · ".join([version, *criteria.values()])


NAMES = [name_of(v, c) for v, c, _ in V10_RULES]  # most reliable first


def nugget(bet: dict, least: int = 0) -> str | None:
    """Name of the first v10 nugget of at least `least` bets the bet falls in ("v8 · NFL · moins d'1 h"), or None."""
    fields = {**bet, "delay": delay(bet["minutes_before"]), "band": band(bet["price"], V10_BANDS)}
    for version, criteria, n in V10_RULES:
        if n >= least and bet["version"] == version and all(fields[k] == v for k, v in criteria.items()):
            return name_of(version, criteria)
    return None


def derived(bets: list[dict], version: str) -> list[dict]:
    """The bets of v10 / v10.1 / v10.2 / v10.3: one per market picked by a nugget."""
    offset, least, since, skip = DERIVED[version]
    best = {}
    for b in bets:
        # a nugget is of the version of the bet: leaving out a family leaves out its bets
        if b["night"] < since or b["version"].split(".")[0] in skip or not (name := nugget(b, least)):
            continue
        # one side per market: two nuggets on the two sides would only pay the spread twice (v9 Sevilla -1.5
        # at 27 c, v7 Elche +1.5 at 76 c, 12 Dec); the side of the most reliable nugget wins, then a bet that counts
        key = b["market_id"]
        rank = (NAMES.index(name), b["rule"] is not None, b["id"])
        if key not in best or rank < best[key][0]:
            best[key] = (rank, {**b, "id": offset + b["id"], "version": version, "pepite": name})
    return sorted((b for _, b in best.values()), key=lambda b: b["id"])
