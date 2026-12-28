"""Strategy "sports_all": predict EVERY game-level sports market and bet our pick.

For each game starting before CUTOFF:
1. Build one score distribution from DraftKings odds (via ESPN) blended with
   our own stats (season points for/against, World Football Elo).
2. Read every Polymarket game market off that distribution (winner,
   spreads, totals, team totals, halves, quarters, exact score, BTTS...).
3. Paper-bet $STAKE on the outcome our model finds more likely, at the
   current ask. No bankroll limit: this run exists to measure the model.

Player props, corners and esports have no data source yet and are skipped.

Model v3 (strategy "sports_v3", same markets, same run) pools v2 with the
Polymarket mid price in log-odds; weights fitted on the night of 12-13 Nov
(see V3_WEIGHTS). Period and team-total markets follow the market only,
because v2 was worse than useless there.

Model v4 (strategy "sports_v4") is v3 built on Pinnacle odds instead of
DraftKings (the-odds-api for US sports, api-football for soccer), field by
field where Pinnacle quotes it; without Pinnacle it is v3. The v2-type
probability on Pinnacle odds is stored in predictions.p_pin, missing players
(api-football, soccer only) in predictions.absents as "home-away".

Model v5 (strategy "sports_v5") picks like v4 but does not pay the ask: it
posts a $STAKE buy order at the best bid, no fee, kept until kick-off. The
order and the size already waiting at that price (the queue ahead of us) go
to the table maker_orders; scripts.maker_fill decides the next morning, from
the real Polymarket trades, how much of it was filled. Sizes at the best bid
and ask of every token are stored in predictions.bid_size / ask_size.

Model v6 (strategy "sports_v6", bought at the ask like v4) is the v4 pool with
its weights refitted per bet type on every resolved market so far
(scripts.fit_v6 -> data/v6_weights.json, probability in predictions.p_v6).
Without that file there is no v6.

Model v7 (strategy "sports_v7", bought at the ask) takes the v6 pick only when
the book of the picked outcome is cheap: ask - bid <= V7_MAX_SPREAD. Chosen on
19 Nov: our model does not beat the Polymarket price, we lose about what the
spread costs us, and the v3 picks on books of 2c or less lost -3.2% (nights
13-18) instead of -6.0%. Betting only where the model sees an edge was worse
(-25%): when it disagrees with the market, the market is right.

Model v8 (strategy "sports_v8", run with --late every hour, from GitHub
Actions) is the v7 rule taken late: every game that starts within LATE_WINDOW,
at any hour, with fresh Polymarket books and Pinnacle odds. Chosen on 20 Nov:
after our 18h picks the price moved against us (-1.4c): the market learns
things (missing players, line-ups) that we only see if we bet closer to
kick-off. Redefined on 21 Nov (V8_SINCE): first taken every 2 hours on the
markets of the evening run only, which left out the games played during the
day (soccer, soon tennis); those first bets are kept as "sports_v8_old".
A late run finds its games straight from Gamma (no market collection), writes
its predictions with model LATE_MODEL and bets nothing for v2-v7.

Model v9 (strategy "sports_v9", evening run, bought at the ask) looks for
Polymarket contradicting itself. In a game where v2 and the Polymarket mid
agree on the winner (every moneyline market within V9_AGREE), the side
markets (spreads, totals, exact score...) are read off the same main line;
v9 bets the side where v2 - ask is between 0 and V9_MAX_EDGE, on books of
V7_MAX_SPREAD or less. Chosen on 21 Nov on nights 12-20: +7.8% on 2129 bets,
95% interval -6% to +22% (thresholds picked on those nights, so too good);
the same bets without the agreement on the winner: 0%.

Model v9.5 (strategy "sports_v95", evening run, from 25 Nov) = the v9 rule, with
two checks a real order would face: the edge is counted after the taker fee
(0 <= v2 - cost < V9_MAX_EDGE, cost = ask + fee), and the best ask must hold
the whole $STAKE (ask size >= STAKE / cost contracts), else no bet. On the real
nights 22-24 the depth check alone kept 992 of 1243 v9 bets: -190 $ -> +447 $.

v9.6 / v9.7 / v9.8 (strategies "sports_v96" / "sports_v97" / "sports_v98", evening run, from
26 Nov) = the v9 rule (edge before fees, as v9) with one change each, chosen on 26 Nov on
nights 21-25 rebuilt after the fact:
- v9.6: only if the best ask holds the whole $STAKE (18h, nights 21-24: +1.7%);
- v9.7: v9.6 without the bets priced 10 to 30 c (+5.5%);
- v9.8: v9 without the bets priced 10 to 30 c, no depth check (-0.6%).
"--only=strategy,..." places only those strategies (start new versions after the evening run).

v9.9 (strategy "sports_v99", evening run, from 2 Dec) = the v9 rule, only if the best ask holds the
whole $STAKE and the ask is V99_MIN_ASK or more. Chosen on 1 Dec on the live nights 22-30: v9 at 50 c
and more was about 0 % (1675 bets), every band below lost (0-30 c: -22 to -28 %; the longshot bias).

v8.1 (strategy "sports_v81", late runs, from 2 Dec) = the v8 pick, bought with a resting order
V81_UNDER below the ask instead of paying the ask (no fee: the maker pays none), kept until kick-off,
in the table maker_orders like v5. scripts.maker_fill decides from the real trades how much was filled;
only the orders filled for the whole $STAKE count. v8 loses about 1 %; 1 c less on a 78 c bet is +1.3 %.

v8.3 (strategy "sports_v83", late runs, from the night of 17 Dec) = v8.1 with the order V83_UNDER (2 c) under
the ask. Asked on 17 Dec: after a month no slice of any version won on fresh nights, v8.1 was the closest to
zero (-0.4 %) and its edge is the price, not the pick. Fewer orders fill, and the ones that do are more often
the ones the market moved against: v8.3 measures whether the extra cent beats that.
v8.4 (strategy "sports_v84", late runs, from the night of 23 Dec) = the same with the order V84_UNDER (3 c) under
the ask. Asked on 23 Dec: on the nights 17-22 v8.3 made +9.7 % (247 bets), v8.1 +0.3 %, v8 -2.6 % on the same picks.
v8.3.1 (strategy "sports_v831", late runs, from the night of 27 Dec) = v8.3 (the v8 pick, the order 2 c under the
ask) on the leagues EXTRA only: soccer leagues Polymarket lists that no version read (espn.EXTRA), the Euroleague
and the Australian NBL (pinnacle.ODDS_ONLY: no ESPN, the game and its odds are Pinnacle's from the-odds-api), and
that no other version bets on. Asked on 27 Dec: v8.3 fills about 30 orders a night, more games is the way to more bets.
v8.3.2 (strategy "sports_v832", late runs, from 27 Dec) = the v8.3 order on tennis and e-sport (FAVORITE_SERIES: no
ESPN, no model), on the Polymarket favourite: the outcome whose mid is above 50 c, on a book of 2 c at most, in the
same 75 minutes before the start. Asked on 27 Dec: v8 picks the Polymarket favourite 99.97 % of the time (13 529 of
13 533 bets at 50 c or more since 17 Dec) and v8.3 wins on its price; a surface Elo lost 8-10 % against the tennis
closing odds (tennis-data.co.uk, 2025-26). v8.3.2 also tells whether our model adds anything to the favourite.
v11 / v11.1 (strategies "sports_v11" / "sports_v111", late runs, from 28 Dec) = the Polymarket favourite on every
e-sport market (ESPORT: match, maps, totals), in the 75 minutes before the start, whatever the book: v11 at the ask
(counted when the $10 were on sale), v11.1 with the v8.1 order (1 c under the ask). Asked on 28 Dec: on the first
night no v8.3.2 order (2 c under) filled, the few sellers before an e-sport start stay at the ask.
v8.3K (strategy "sports_v83k", late runs, from 28 Dec) = the v8.3 pick on a game winner market, bought on Kalshi
instead of Polymarket: the same outcome (app.connectors.kalshi), an order 2 c under the Kalshi ask, behind the
orders already resting at that price (table kalshi_orders). scripts.kalshi_fill fills it from the real Kalshi trades
up to the start, with Kalshi's maker fee (KALSHI_MAKER_FEE, taken always); the bet settles on the Polymarket outcome
of the same game. Asked on 28 Dec: Kalshi has its own sellers, a second chance for the order to fill.

v7.2 / v9.9.1 (strategies "sports_v72" / "sports_v991", evening run, from 17 Dec) = the v7 / v9.9 pick, bought
like v8.1 with a resting order V81_UNDER under the ask, kept until kick-off. Asked on 17 Dec, the two versions
closest to zero after v8.1. On v8 the cent paid back about 3 % on the orders that filled, but those were the
picks the market moved against (v8 lost 4.3 % on them, 1.3 % on the others); an order posted at 18h waits
longer, so it fills more often and maybe more against us: these two measure it.

v7.1 / v8.2 (strategies "sports_v71" / "sports_v82", from 3 Dec) = the v7 / v8 pick, bought the same way,
without the basketball games (CUT_LEAGUES) and without the soccer exact score and half-time result markets
(CUT_TYPES). Chosen on 3 Dec on the nights 18-27 Nov (each bet once, reliability by match), checked on
28 Nov - 2 Dec before deciding: basketball lost in every version on every night (NCAA -7 %, NBA -6 %), the
two soccer markets lost on nights A. v8 without them: -0.01 % (A), +0.25 % (B); v7: -0.58 %, +1.17 %.

Fill check (from 3 Dec, every bet bought at the ask): the books are read once, then the bets are decided.
A real order would reach the book a moment later. RECHECK_DELAY seconds after the read, the books of the
bet tokens are read again and $STAKE is walked down the asks: the cost per contract (fee included) and
the dollars that found a seller go to the table fill_checks. Measured, not used yet: it says how far
the paper price is from what a real order would have paid.

Stopped on 29 Nov (STOPPED, user choice): v2, v3, v5, v6, v9.5 and v9.8 place no more bets.
Their probabilities are still computed: v4 is built on v3, v7 and v8 on v6.

Pre-bet checks, reason stored in predictions.alert:
- no bet: the ESPN game is not "scheduled" (postponed, cancelled) or the
  kick-off times disagree;
- bet but tagged: a market where v2 and a tight Polymarket book differ by
  more than MAX_DISAGREEMENT, or a whole game where SUSPECT_SHARE of the
  markets do (the ranking measures these tags separately).
"""

import asyncio
import json
import math
import re
import sys
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from app import books as bookmakers
from app.connectors import kalshi
from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.clob import ClobClient
from app.connectors.polymarket.parser import fee_rate, parse_list
from app.database.sqlite import connect
from app.sports import elo, espn, pinnacle
from app.sports.model import (BOOK_WEIGHT, SPORT, book_margin, book_total, clamp, devig,
                              logit_pool, own_margin_total, soccer_elo_1x2)
from app.sports.scores import GoalsGame, PointsGame, fit_1x2, fit_total_goals

STRATEGY = "sports_all"
MODEL_VERSION = "v2-score-book70-own30"
V3_STRATEGY = "sports_v3"
# z = w_model * logit(v2) + w_mid * logit(Polymarket mid). Fitted by logistic
# regression on 3256 resolved markets (12-13 Nov), rounded.
V3_WEIGHTS = {"main": (0.4, 0.5), "other": (0.0, 1.0)}
V3_MAX_SPREAD = 0.10  # wider books: the mid is not a price, keep v2 (shrunk)
V4_STRATEGY = "sports_v4"
V5_STRATEGY = "sports_v5"
V6_STRATEGY = "sports_v6"
V6_WEIGHTS = Path("data/v6_weights.json")
V7_STRATEGY = "sports_v7"
V7_MAX_SPREAD = 0.02
V8_STRATEGY = "sports_v8"
LATE_WINDOW = timedelta(minutes=75)  # runs every hour, with some overlap
V8_SINCE = "2026-11-21T18:15:00"     # v8 bets before this are the first definition, renamed sports_v8_old
LATE_MODEL = "v8-late"
V9_STRATEGY = "sports_v9"
V9_AGREE = 0.02     # v2 vs Polymarket mid, on every moneyline market of the game
V9_MAX_EDGE = 0.06
V95_STRATEGY = "sports_v95"
V96_STRATEGY, V97_STRATEGY, V98_STRATEGY = "sports_v96", "sports_v97", "sports_v98"
STOPPED = {STRATEGY, V3_STRATEGY, V5_STRATEGY, V6_STRATEGY, V95_STRATEGY, V98_STRATEGY}
V97_SKIP = (0.10, 0.30)  # v9.7 / v9.8: no bet when the ask is in this band
V99_STRATEGY = "sports_v99"
V99_MIN_ASK = 0.50
V81_STRATEGY = "sports_v81"
V81_UNDER = 0.01  # the v8.1 order: one tick under the ask
V83_STRATEGY = "sports_v83"
V83_UNDER = 0.02  # the v8.3 order: two ticks under the ask
V831_STRATEGY = "sports_v831"
V832_STRATEGY = "sports_v832"
FAVORITE_MODEL = "v8.3.2-favori"  # its rows in predictions: p_model is the mid of the outcome
# Polymarket series of the v8.3.2 games (gamma /sports)
FAVORITE_SERIES = {"atp": 10365, "wta": 10366, "itf": 11634, "cs2": 10310, "dota2": 10309, "val": 10369, "lol": 10311,
                   "mlbb": 10426, "codmw": 10427, "r6siege": 10432, "ow": 10430}
ESPORT = {"cs2", "dota2", "val", "lol", "mlbb", "codmw", "r6siege", "ow"}  # v11 / v11.1
V11_STRATEGY, V111_STRATEGY = "sports_v11", "sports_v111"
V83K_STRATEGY = "sports_v83k"
KALSHI_MAKER_FEE = 0.0175  # x price x (1 - price) a contract: Kalshi's maker fee on the markets that have one
LOOSE_START = timedelta(minutes=15)  # v8.3.1: the same kick-off, for a game found on one team's name
V84_STRATEGY = "sports_v84"
V84_UNDER = 0.03  # the v8.4 order: three ticks under the ask
V72_STRATEGY, V991_STRATEGY = "sports_v72", "sports_v991"  # v7 / v9.9 bought with the v8.1 order
V71_STRATEGY, V82_STRATEGY = "sports_v71", "sports_v82"
CUT_LEAGUES = {"nba", "cbb", "cwbb"}  # v7.1 / v8.2: no basketball
CUT_TYPES = {"soccer_exact_score", "soccer_halftime_result"}
KALSHI_ORDERS = """
CREATE TABLE IF NOT EXISTS kalshi_orders (
    strategy TEXT NOT NULL, taken_at TEXT NOT NULL,
    ticker TEXT NOT NULL, side TEXT NOT NULL,   -- the Kalshi market and the side bought: yes / no
    token_id TEXT NOT NULL,                     -- the Polymarket token of the same outcome (results, predictions)
    event_id TEXT, market_id TEXT NOT NULL, question TEXT, outcome TEXT NOT NULL,
    start_time TEXT NOT NULL, end_date TEXT, price REAL NOT NULL, contracts REAL NOT NULL,
    queue REAL NOT NULL,                        -- contracts already waiting at our price when we posted
    status TEXT NOT NULL DEFAULT 'resting',     -- resting / filled / partial / unfilled
    filled REAL, traded REAL, checked_at TEXT,
    PRIMARY KEY (strategy, market_id)
);
"""
MAKER_ORDERS = """
CREATE TABLE IF NOT EXISTS maker_orders (
    strategy TEXT NOT NULL, taken_at TEXT NOT NULL, token_id TEXT NOT NULL, other_token TEXT,
    condition_id TEXT, event_id TEXT, market_id TEXT NOT NULL, question TEXT, outcome TEXT NOT NULL,
    start_time TEXT NOT NULL, end_date TEXT, price REAL NOT NULL, contracts REAL NOT NULL,
    queue REAL NOT NULL,             -- contracts already waiting at our price when we posted
    status TEXT NOT NULL DEFAULT 'resting',  -- resting / filled / partial / unfilled
    filled REAL, traded REAL, checked_at TEXT,
    PRIMARY KEY (strategy, market_id)
);
"""
RECHECK_DELAY = 3.0  # seconds between the book read and the fill check
FILL_CHECKS = """
CREATE TABLE IF NOT EXISTS fill_checks (
    strategy TEXT NOT NULL, market_id TEXT NOT NULL, token_id TEXT NOT NULL, taken_at TEXT NOT NULL,
    delay_s REAL NOT NULL,           -- seconds from the book read to the second read
    ask REAL, cost REAL,             -- what the paper bet paid (cost = ask + fee)
    ask_now REAL, cost_now REAL,     -- the second read: best ask, and cost per contract of $STAKE walked down the asks
    filled REAL,                     -- dollars of the $STAKE that found a seller on the second read
    PRIMARY KEY (strategy, market_id)
);
"""
ODDS_FIELDS = ("ml_home", "ml_away", "ml_draw", "spread_home", "spread_home_odds", "spread_away_odds",
               "total", "over_odds", "under_odds")
# Pre-bet checks. Hard ones ("BLOQUÉ") stop the bet; soft ones only tag it,
# so that we can measure whether a big disagreement is a trap or a chance.
MAX_START_GAP_H = 3      # ESPN and Polymarket kick-off times disagree: maybe not the same game
MAX_DISAGREEMENT = 0.30  # v2 vs Polymarket mid on a tight book: the market knows something we don't
SUSPECT_SHARE = 0.25     # share of a game's markets in big disagreement: the whole game is suspect
STAKE = 10.0


def next_morning(now: datetime) -> str:
    """06:00 UTC after tonight's games: the default cutoff."""
    day = now + timedelta(days=1) if now.hour >= 6 else now
    return day.strftime("%Y-%m-%dT06:00:00Z")


ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
LATE = "--late" in sys.argv  # v8 run: games starting within LATE_WINDOW, v8 bets only
CUTOFF = ARGS[0] if ARGS else ((datetime.now(timezone.utc) + LATE_WINDOW).strftime("%Y-%m-%dT%H:%M:%SZ") if LATE
                               else next_morning(datetime.now(timezone.utc)))
DRY = "--dry" in sys.argv  # test run: everything is computed and printed, nothing is saved
ONLY = {s for a in sys.argv if a.startswith("--only=") for s in a[len("--only="):].split(",")}

# Share of the points/goals scored in each period (late fouls and overtime
# make basketball second halves richer; football scores most in Q2 and Q4).
BASKETBALL_PERIODS = {None: 1.0, "first_half": 0.48, "second_half": 0.52,
                      "q1": 0.245, "q2": 0.235, "q3": 0.24, "q4": 0.28}
FOOTBALL_PERIODS = {None: 1.0, "first_half": 0.5, "second_half": 0.5,
                    "q1": 0.19, "q2": 0.31, "q3": 0.21, "q4": 0.29}
GOAL_PERIODS = {None: 1.0, "first_half": 0.45, "second_half": 0.55}

PREDICTIONS = """
CREATE TABLE IF NOT EXISTS predictions (
    taken_at TEXT NOT NULL, model TEXT NOT NULL, event_slug TEXT, market_id TEXT NOT NULL,
    token_id TEXT NOT NULL, token_index INTEGER, label TEXT, market_type TEXT, line REAL,
    start_time TEXT, p_model REAL, p_book REAL, p_own REAL, best_ask REAL, best_bid REAL,
    cost REAL, edge REAL, bet INTEGER, PRIMARY KEY (taken_at, token_id)
);
"""


def v3(p_v2: float, kind: str, ask: float | None, bid: float | None) -> float:
    """Model v3 probability that token 0 wins (inputs are token 0 prices)."""
    period, base = split_kind(kind or "")
    group = "main" if period is None and base in ("moneyline", "spreads", "totals") else "other"
    w_model, w_mid = V3_WEIGHTS[group]
    logit = lambda p: math.log(clamp(p) / (1 - clamp(p)))
    if ask is None or bid is None or ask - bid > V3_MAX_SPREAD:
        z = (w_model + w_mid) * logit(p_v2) if group == "main" else 0.9 * logit(p_v2)
    else:
        z = w_model * logit(p_v2) + w_mid * logit((ask + bid) / 2)
    return 1 / (1 + math.exp(-z))


def load_v6():
    """Model v6 probability that token 0 wins, or None when scripts.fit_v6 has not been run."""
    if not V6_WEIGHTS.exists():
        return None
    from scripts.fit_v6 import cell, features, prior  # fit_v6 imports this module
    weights = json.loads(V6_WEIGHTS.read_text(encoding="utf-8"))["weights"]

    def v6(p_model: float, kind: str, ask: float | None, bid: float | None) -> float:
        theta = weights.get(cell(kind)) or prior(kind)
        return 1 / (1 + math.exp(-sum(t * x for t, x in zip(theta, features(p_model, ask, bid)))))
    return v6


# ---------- matching Polymarket <-> ESPN ----------

def iso(s: str) -> datetime:
    s = s.replace(" ", "T").replace("Z", "+00:00")
    return datetime.fromisoformat(s[:-3] + ":00" if re.search(r"[+-]\d\d$", s) else s)


def names(team: dict) -> set[str]:
    keys = ("name", "short", "abbr", "abbreviation", "alias")
    return {elo.norm(str(team[k])) for k in keys if team.get(k)}


def is_team(label: str, team: dict) -> bool:
    """Labels are often short ("Commanders"), teams full ("Washington Commanders")."""
    a = elo.norm(label)
    return any(a == n or (len(a) > 2 and n.endswith(" " + a)) or (len(n) > 3 and a.endswith(" " + n))
               for n in names(team))


def match(event: dict, games: list[dict], loose: bool = False) -> tuple[dict, bool] | None:
    """ESPN game for a Polymarket event, and whether Polymarket teams[0] is ESPN home.

    loose (the v8.3.1 leagues): one team is enough when the kick-off is the same to LOOSE_START, since the names
    of these leagues often differ ("St. Truidense VV" on Polymarket, "Sint-Truidense" on ESPN)."""
    teams = event.get("teams") or []
    if len(teams) != 2:
        return None
    start = iso(event["startTime"])
    for g in games:
        if abs((iso(g["start"]) - start).total_seconds()) > 6 * 3600:
            continue
        for t0_home in (True, False):
            home, away = (teams[0], teams[1]) if t0_home else (teams[1], teams[0])
            if (is_team(home["name"], g["home"]) or names(home) & names(g["home"])) and \
               (is_team(away["name"], g["away"]) or names(away) & names(g["away"])):
                return g, t0_home
    if loose:
        near = [g for g in games if abs((iso(g["start"]) - start).total_seconds()) <= LOOSE_START.total_seconds()]
        hits = [(g, t0_home) for g in near for t0_home in (True, False)
                if same_team(teams[0], g["home"] if t0_home else g["away"])
                and not same_team(teams[1], g["home"] if t0_home else g["away"])]
        if len(hits) == 1:
            return hits[0]
    return None


def same_team(a: dict, b: dict) -> bool:
    return is_team(a["name"], b) or is_team(b["name"], a) or bool(names(a) & names(b))


def align(pin: dict, game: dict) -> dict | None:
    """Pinnacle odds for an ESPN game, flipped if the two sources swap home and away."""
    if abs((iso(pin["start"]) - iso(game["start"])).total_seconds()) > 6 * 3600:
        return None
    if same_team(pin["home"], game["home"]) and same_team(pin["away"], game["away"]):
        return pin
    if same_team(pin["home"], game["away"]) and same_team(pin["away"], game["home"]):
        spread = pin.get("spread_home")
        return {**pin, "home": pin["away"], "away": pin["home"], "ml_home": pin.get("ml_away"), "ml_away": pin.get("ml_home"),
                "spread_home": -spread if spread is not None else None,
                "spread_home_odds": pin.get("spread_away_odds"), "spread_away_odds": pin.get("spread_home_odds")}
    return None


# ---------- game models ----------

def blend(book: float | None, own: float | None) -> float | None:
    if book is not None and own is not None:
        return BOOK_WEIGHT * book + (1 - BOOK_WEIGHT) * own
    return book if book is not None else own


def points_game(league: str, game: dict, table: dict) -> tuple[PointsGame, dict] | None:
    cfg = SPORT[league]
    own = None
    hs, as_ = table.get(game["home"]["name"]), table.get(game["away"]["name"])
    if hs and as_:
        own = own_margin_total(league, hs, as_, sum(t["pf"] for t in table.values()) / len(table))
    mu = blend(book_margin(game, cfg["margin_sd"]), own[0] if own else None)
    total = blend(book_total(game, cfg["total_sd"]), own[1] if own else None)
    if mu is None or total is None:
        return None
    ml = devig(game["ml_home"], game["ml_away"])
    info = {"p_home_book": ml[0] if ml else None,
            "p_home_own": PointsGame(own[0], own[1], cfg["margin_sd"], cfg["total_sd"]).p_margin_over(0) if own else None}
    return PointsGame(mu, total, cfg["margin_sd"], cfg["total_sd"]), info


def hockey_game(game: dict, table: dict) -> tuple[GoalsGame, dict] | None:
    ml = devig(game["ml_home"], game["ml_away"])
    q = devig(game["over_odds"], game["under_odds"])
    book_total_goals = fit_total_goals(game["total"], q[0] if q else 0.5) if game["total"] else None
    hs, as_ = table.get(game["home"]["name"]), table.get(game["away"]["name"])
    own_total = (hs["pf"] + as_["pa"] + as_["pf"] + hs["pa"]) / 2 if hs and as_ else None
    own_p = None
    if hs and as_:
        own_p = PointsGame(*own_margin_total("nhl", hs, as_, sum(t["pf"] for t in table.values()) / len(table)),
                           SPORT["nhl"]["margin_sd"], 1).p_margin_over(0)
    total = blend(book_total_goals, own_total)
    parts = [(clamp(p), w) for p, w in ((ml[0] if ml else None, BOOK_WEIGHT), (own_p, 1 - BOOK_WEIGHT)) if p]
    if total is None or not parts:
        return None
    p_home = logit_pool(parts)
    return GoalsGame.fit(p_home, 1 - p_home, total, ot=True), {"p_home_book": ml[0] if ml else None, "p_home_own": own_p}


def soccer_game(league: str, game: dict, ratings: dict) -> tuple[GoalsGame, dict] | None:
    book = devig(game["ml_home"], game["ml_draw"], game["ml_away"])
    own = None
    if league in espn.NATIONAL_TEAMS:
        h, a = ratings.get(elo.norm(game["home"]["name"])), ratings.get(elo.norm(game["away"]["name"]))
        own = soccer_elo_1x2(h, a) if h and a else None
    if not book and not own:
        return None
    x12 = []
    for i in range(3):
        parts = [(clamp(p[i]), w) for p, w in ((book, BOOK_WEIGHT), (own, 1 - BOOK_WEIGHT)) if p]
        x12.append(logit_pool(parts))
    s = sum(x12)
    x12 = [p / s for p in x12]
    q = devig(game["over_odds"], game["under_odds"])
    info = {"1x2": x12, "book": book, "own": own}
    if game["total"]:
        return GoalsGame.fit(x12[0], x12[2], fit_total_goals(game["total"], q[0] if q else 0.5)), info
    return fit_1x2(*x12), info  # no total quoted: the draw probability pins the goals


def build(lg: str, game: dict, tables: dict, ratings: dict) -> tuple[tuple | None, str]:
    """(score model and info, sport) for an ESPN game."""
    if lg in espn.SOCCER:
        return soccer_game(lg, game, ratings), "soccer"
    if lg == "nhl":
        return hockey_game(game, tables.get("nhl", {})), "hockey"
    return points_game(lg, game, tables.get(lg, {})), "football" if lg in ("nfl", "cfb") else "basketball"


# ---------- reading a market off the model ----------

def split_kind(kind: str) -> tuple[str | None, str]:
    k = kind.removeprefix("soccer_")
    if k == "halftime_result":
        return "first_half", "result"
    for per in ("first_half", "second_half", "q1", "q2", "q3", "q4"):
        if k.startswith(per + "_"):
            return per, k[len(per) + 1:]
        if k.endswith("_" + per):
            return per, k[: -len(per) - 1]
    return None, k


def team_side(text: str, home: dict, away: dict) -> str | None:
    """Which team a market text is about ("Czechia vs. Spain: Czechia O/U 0.5")."""
    part = text.split(":", 1)[1] if ":" in text else text
    for chunk in (part, text):
        hits = [(side, t) for side, t in (("home", home), ("away", away))
                if any(n and n in elo.norm(chunk) for n in names(t) if len(n) > 2)]
        if len(hits) == 1:
            return hits[0][0]
        if len(hits) == 2:  # both named: the one mentioned first
            pos = {s: min(elo.norm(chunk).find(n) for n in names(t) if len(n) > 2 and n in elo.norm(chunk))
                   for s, t in hits}
            return min(pos, key=pos.get)
    return None


def predict(m: dict, model, info: dict, sport: str, home: dict, away: dict) -> tuple[float, float | None, float | None] | None:
    """(model, book, own) probability that token 0 of market m wins."""
    kind = m.get("sportsMarketType") or ""
    period, base = split_kind(kind)
    outcomes = [str(o) for o in parse_list(m.get("outcomes"))]
    q, line = m.get("question") or "", m.get("line")
    goals = isinstance(model, GoalsGame)
    periods = GOAL_PERIODS if goals else FOOTBALL_PERIODS if sport == "football" else BASKETBALL_PERIODS
    if period not in periods or len(outcomes) != 2:
        return None
    g = model if period is None else model.scaled(periods[period])

    def side(label: str) -> str | None:
        return "home" if is_team(label, home) else "away" if is_team(label, away) else None

    def flip_if(s: str, p: float) -> float:
        return p if s == "home" else 1 - p

    yes_no = outcomes[0].lower() == "yes"

    if base == "moneyline" and not yes_no:
        s = side(outcomes[0])
        if not s:
            return None
        if goals:
            p_home = g.prob(lambda h, a, ot: h > a)
            # quarter/half: no overtime, a draw loses both sides
        else:
            p_home = g.p_margin_over(0)
        book = info.get("p_home_book") if period is None else None
        own = info.get("p_home_own") if period is None else None
        if period is None and sport != "soccer" and book is not None:
            parts = [(clamp(book), BOOK_WEIGHT)] + ([(clamp(own), 1 - BOOK_WEIGHT)] if own else [])
            p_home = logit_pool(parts)
        return flip_if(s, p_home), (flip_if(s, book) if book is not None else None), (flip_if(s, own) if own is not None else None)

    if base == "moneyline" and yes_no and sport == "soccer" and period is None:
        title = elo.norm(m.get("groupItemTitle") or "")
        x12 = info["1x2"]
        if title.startswith("draw"):
            i = 1
        elif side(title) == "home":
            i = 0
        elif side(title) == "away":
            i = 2
        else:
            return None
        return x12[i], (info["book"][i] if info["book"] else None), (info["own"][i] if info["own"] else None)

    if base == "spreads" and line is not None:
        s = side(outcomes[0])
        if not s:
            return None
        L = float(line)
        if goals:
            return g.prob(lambda h, a, ot: ((h - a) if s == "home" else (a - h)) + L > 0), None, None
        return g.p_margin_over(-L, home=s == "home"), None, None

    if base == "totals" and line is not None and outcomes[0].lower() == "over":
        if goals:
            return g.prob(lambda h, a, ot: h + a > float(line)), None, None
        return g.p_total_over(float(line)), None, None

    if base == "team_totals" and line is not None and outcomes[0].lower() == "over":
        s = team_side(q, home, away)
        if not s:
            return None
        if goals:
            return g.prob(lambda h, a, ot: (h if s == "home" else a) > float(line)), None, None
        return g.p_team_over(float(line), s == "home"), None, None

    if not goals or not yes_no:
        return None

    if base == "exact_score":
        found = re.search(r"Exact Score: (.+?) (\d+) - (\d+) (.+?)\?", q)
        if not found:
            return None
        s = team_side(found.group(1), home, away)
        if not s:
            return None
        x, y = int(found.group(2)), int(found.group(3))
        hx, ay = (x, y) if s == "home" else (y, x)
        return g.prob(lambda h, a, ot: h == hx and a == ay), None, None

    if base == "both_teams_to_score":
        return g.prob(lambda h, a, ot: h > 0 and a > 0), None, None

    if base == "result":  # "X leading at halftime?", "X to win the second half?"
        if "draw" in q.lower():
            return g.prob(lambda h, a, ot: h == a), None, None
        s = team_side(q, home, away)
        if not s:
            return None
        return g.prob(lambda h, a, ot: (h > a) if s == "home" else (a > h)), None, None

    if base == "first_to_score":
        if "neither" in q.lower():
            return g.prob(lambda h, a, ot: h == 0 and a == 0), None, None
        s = team_side(q.split(" vs")[0], home, away)
        return (g.p_first_to_score(s == "home"), None, None) if s else None

    return None


# ---------- main ----------

EXTRA = set(espn.EXTRA) | set(pinnacle.ODDS_ONLY)  # v8.3.1's leagues, no other version bets on them
EVENING_LEAGUES = [lg for lg in espn.LEAGUES if lg not in EXTRA]  # v8.3.1 is a late version


async def favorite_events(gamma: PolymarketClient, now: datetime) -> list[dict]:
    """v8.3.2: the tennis and e-sport events starting in the window (their end date is a week later: by series)."""
    out = []
    for series in FAVORITE_SERIES.values():
        for offset in range(0, 1100, 100):
            r = await gamma.client.get("/events", params={"series_id": series, "closed": "false", "limit": 100, "offset": offset})
            r.raise_for_status()
            page = r.json()
            out += [e for e in page if e.get("startTime") and now + timedelta(minutes=2) < iso(e["startTime"]) <= iso(CUTOFF)]
            if len(page) < 100:
                break
    return out


async def main() -> None:
    now = datetime.now(timezone.utc)
    with connect() as conn:
        conn.executescript(PREDICTIONS)
        if LATE:
            conn.execute("UPDATE paper_positions SET strategy = 'sports_v8_old' WHERE strategy = ? AND opened_at < ?",
                         (V8_STRATEGY, V8_SINCE))
            conn.commit()
        else:
            event_ids = [r[0] for r in conn.execute(
                "SELECT DISTINCT event_id FROM markets WHERE end_date BETWEEN ? AND ? AND ("
                + " OR ".join("event_slug LIKE ?" for _ in EVENING_LEAGUES) + ")",
                (now.isoformat(), CUTOFF, *[f"{lg}-%" for lg in EVENING_LEAGUES]),
            )]

    async with PolymarketClient() as gamma:
        if LATE:
            found = await gamma.get_events_ending((now + timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ"), CUTOFF)
            event_ids = [str(e["id"]) for e in found
                         if e.get("slug", "").split("-")[0] in espn.LEAGUES or e.get("slug", "").split("-")[0] in EXTRA]
        favorites = []
        if LATE:
            try:
                favorites = await favorite_events(gamma, now)
            except Exception as exc:  # the other versions go on without them
                print(f"  v8.3.2 events failed: {exc!r}")
        events = [e for e in await gamma.get_events(event_ids)
                  if e.get("startTime") and e.get("teams") and iso(e["startTime"]) > now + timedelta(minutes=2)
                  and (not LATE or iso(e["startTime"]) <= iso(CUTOFF))]

    leagues = {e["slug"].split("-")[0] for e in events} & (set(espn.LEAGUES) | EXTRA)
    dates = sorted({(now + timedelta(days=d)).strftime("%Y%m%d") for d in (-1, 0, 1)})
    with httpx.Client(timeout=30) as http:
        games = {lg: espn.scoreboard(http, lg, dates) for lg in leagues & set(espn.LEAGUES)}
        tables = {lg: espn.standings(http, lg) for lg in leagues & {"nba", "nhl", "nfl"}}
        ratings = elo.ratings(http) if leagues & espn.NATIONAL_TEAMS else {}
        # Pinnacle, only for the games we are about to bet on.
        pin_log: list[str] = []
        if DRY:
            pinnacle.MAX_FOOTBALL_CALLS = 4
        elif LATE:
            # api-football gives 100 requests a day (reset 00:00 UTC): keep 75 for the 16:00 UTC evening run.
            pinnacle.MAX_FOOTBALL_CALLS = 12
            pinnacle.FOOTBALL_RESERVE = 75 if now.hour < 16 else 5
            # the-odds-api: about 15 credits per evening run, shared by the keys, kept until the end of the month
            # (free credits come back each month).
            days_left = ((now.replace(day=28) + timedelta(days=4)).replace(day=1) - now).days + 1
            n_keys = max(1, sum(k.startswith("the_odds_api") for k in pinnacle.env()))
            pinnacle.ODDS_RESERVE = math.ceil(15 * days_left / n_keys)
        end = iso(CUTOFF)
        odds_events: dict[str, list[dict]] = {}
        us_pins = pinnacle.us_games(http, leagues, now, end, pin_log, odds_events)
        # no ESPN for these: Pinnacle's game stands for it (still to be played, it is in the call's time window)
        for lg in leagues & set(pinnacle.ODDS_ONLY):
            games[lg] = [{**g, "espn_id": f"{lg}-{i}", "status": "STATUS_SCHEDULED"} for i, g in enumerate(us_pins.get(lg, []))]
        found_games = {e["id"]: match(e, games.get(e["slug"].split("-")[0], []), e["slug"].split("-")[0] in EXTRA)
                       for e in events}
        kalshi_events = {}  # v8.3K
        if LATE:
            try:
                kalshi_events = {lg: kalshi.kalshi_get(http, "/events", {"series_ticker": kalshi.KALSHI_SERIES[lg], "status": "open",
                                                                        "with_nested_markets": "true"})
                                 for lg in leagues & set(kalshi.KALSHI_SERIES)}
            except httpx.HTTPError as exc:
                pin_log.append(f"kalshi: {exc!r}")
        wanted = {f[0]["espn_id"]: f[0] for e in events if (f := found_games[e["id"]])
                  and e["slug"].split("-")[0] in espn.SOCCER}
        soccer_pins = pinnacle.soccer_games(http, list(wanted.values()), now, end,
                                            lambda a, g: align(a, g) is not None, pin_log)

    def pin_for(lg: str, game: dict) -> tuple[dict | None, str | None]:
        """(Pinnacle odds aligned on the ESPN game, missing players "home-away")."""
        if lg in espn.SOCCER:
            if game["espn_id"] not in soccer_pins:
                return None, None
            pin, out = soccer_pins[game["espn_id"]]
            return align(pin, game), f"{out['home']}-{out['away']}"
        return next((a for p in us_pins.get(lg, []) if (a := align(p, game))), None), None

    priced, unmatched, no_model, total_markets, n_pin = [], [], [], 0, 0
    game_alert: dict[str, str] = {}
    for e in events:
        lg = e["slug"].split("-")[0]
        total_markets += len(e["markets"])
        found = found_games[e["id"]]
        if not found:
            unmatched.append(e["slug"])
            continue
        game, t0_home = found
        if game["status"] != "STATUS_SCHEDULED":
            game_alert[str(e["id"])] = f"BLOQUÉ: ESPN {game['status']}"
        elif abs((iso(game["start"]) - iso(e["startTime"])).total_seconds()) > MAX_START_GAP_H * 3600:
            game_alert[str(e["id"])] = "BLOQUÉ: horaires ESPN / Polymarket différents"
        home, away = (e["teams"][0], e["teams"][1]) if t0_home else (e["teams"][1], e["teams"][0])
        built, sport = build(lg, game, tables, ratings)
        if not built:
            no_model.append(e["slug"])
            continue
        model, info = built
        pin, absents = pin_for(lg, game)
        pin_odds = {k: pin[k] for k in ODDS_FIELDS if pin and pin.get(k) is not None}
        built_pin = build(lg, {**game, **pin_odds}, tables, ratings)[0] if pin_odds else None
        n_pin += built_pin is not None
        for m in e["markets"]:
            if m.get("closed") or not m.get("acceptingOrders", True):
                continue
            r = predict(m, model, info, sport, home, away)
            if r and r[0] is not None:
                rp = predict(m, *built_pin, sport, home, away) if built_pin else None
                priced.append((e, m, *r, rp[0] if rp else None, absents))

    tokens = [str(t) for _, m, *_ in priced for t in parse_list(m.get("clobTokenIds"))]
    tokens += [str(t) for e in favorites for m in e["markets"] for t in parse_list(m.get("clobTokenIds"))]
    async with ClobClient() as clob:
        books = {b["asset_id"]: b for b in await clob.get_books(tokens)}
    read_at = time.monotonic()

    taken_at = now.isoformat()
    placed = []  # (strategy, market_id, token, ask, cost, fee rate) of the bets bought at the ask, for the fill check
    v6 = load_v6()
    rows, new_bets = [], {STRATEGY: 0, V3_STRATEGY: 0, V4_STRATEGY: 0, V5_STRATEGY: 0, V6_STRATEGY: 0, V7_STRATEGY: 0,
                    V8_STRATEGY: 0, V9_STRATEGY: 0, V95_STRATEGY: 0, V96_STRATEGY: 0, V97_STRATEGY: 0, V98_STRATEGY: 0,
                    V99_STRATEGY: 0, V81_STRATEGY: 0, V83_STRATEGY: 0, V84_STRATEGY: 0, V72_STRATEGY: 0, V991_STRATEGY: 0, V831_STRATEGY: 0, V832_STRATEGY: 0, V11_STRATEGY: 0, V111_STRATEGY: 0, V83K_STRATEGY: 0, V71_STRATEGY: 0, V82_STRATEGY: 0}

    def top(tok: str) -> tuple[float | None, float | None]:
        book = books.get(tok) or {}
        asks, bids = book.get("asks") or [], book.get("bids") or []
        return (float(asks[-1]["price"]) if asks else None, float(bids[-1]["price"]) if bids else None)

    def sizes(tok: str) -> tuple[float | None, float | None]:
        """Contracts waiting at the best bid and at the best ask."""
        book = books.get(tok) or {}
        asks, bids = book.get("asks") or [], book.get("bids") or []
        return (float(bids[-1]["size"]) if bids else None, float(asks[-1]["size"]) if asks else None)

    def waiting(tok: str, price: float) -> float:
        """Contracts of the buy orders already resting at `price`: served before a new order at that price."""
        bids = (books.get(tok) or {}).get("bids") or []
        return sum(float(b["size"]) for b in bids if abs(float(b["price"]) - price) < 1e-9)

    # Market-level check, then whole game if too many of its markets disagree.
    market_alert, share = {}, defaultdict(lambda: [0, 0])
    for e, m, p0, *_ in priced:
        toks = [str(t) for t in parse_list(m.get("clobTokenIds"))][:2]
        ask, bid = top(toks[0])
        game = e["slug"].replace("-more-markets", "").replace("-exact-score", "").replace("-halftime-result", "")
        if ask is not None and bid is not None and ask - bid <= V3_MAX_SPREAD:
            share[game][1] += 1
            if abs(p0 - (ask + bid) / 2) > MAX_DISAGREEMENT:
                share[game][0] += 1
                market_alert[str(m["id"])] = f"désaccord > {MAX_DISAGREEMENT:.0%} avec le marché"
    # v9: games where v2 and the Polymarket mid agree on the winner.
    agree = defaultdict(lambda: True)
    for e, m, p0, *_ in priced:
        if m.get("sportsMarketType") == "moneyline":
            game = e["slug"].replace("-more-markets", "").replace("-exact-score", "").replace("-halftime-result", "")
            ask, bid = top([str(t) for t in parse_list(m.get("clobTokenIds"))][0])
            agree[game] &= ask is not None and bid is not None and abs(p0 - (ask + bid) / 2) <= V9_AGREE
    for e, *_ in priced:
        game = e["slug"].replace("-more-markets", "").replace("-exact-score", "").replace("-halftime-result", "")
        bad, n = share[game]
        if n >= 5 and bad / n >= SUSPECT_SHARE and str(e["id"]) not in game_alert:
            game_alert[str(e["id"])] = f"match suspect: {bad}/{n} marchés en gros désaccord avec le marché"

    with connect() as conn:
        columns = {r[1] for r in conn.execute("PRAGMA table_info(predictions)")}
        for col, kind in (("alert", "TEXT"), ("p_v3", "REAL"), ("p_pin", "REAL"), ("p_v4", "REAL"), ("absents", "TEXT"),
                          ("bid_size", "REAL"), ("ask_size", "REAL"), ("p_v6", "REAL")):
            if col not in columns:
                conn.execute(f"ALTER TABLE predictions ADD COLUMN {col} {kind}")
        conn.executescript(MAKER_ORDERS)
        conn.executescript(KALSHI_ORDERS)
        # the Bookmakers project (app.books, not a version): the French odds that came with Pinnacle's
        n_value = sum(bookmakers.record(conn, now, key, found) for key, found in odds_events.items())
        held = {(r[0], r[1]) for r in conn.execute(
            "SELECT strategy, market_id FROM paper_positions WHERE strategy IN (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (STRATEGY, V3_STRATEGY, V4_STRATEGY, V6_STRATEGY, V7_STRATEGY, V8_STRATEGY, V9_STRATEGY, V95_STRATEGY,
             V96_STRATEGY, V97_STRATEGY, V98_STRATEGY, V99_STRATEGY, V71_STRATEGY, V82_STRATEGY, V11_STRATEGY))}
        held |= {(r[0], r[1]) for r in conn.execute("SELECT strategy, market_id FROM maker_orders")}
        held |= {(r[0], r[1]) for r in conn.execute("SELECT strategy, market_id FROM kalshi_orders")}
        kal = httpx.Client(timeout=20)
        kalshi_books, kalshi_games = {}, {}

        def on_kalshi(strategy, e, m, idx, tok, label):
            """v8.3K: the same outcome on Kalshi, an order 2 c under its ask, behind the orders at that price."""
            if strategy in STOPPED or (strategy, str(m["id"])) in held or (ONLY and strategy not in ONLY):
                return
            lg = e["slug"].split("-")[0]
            if str(e["id"]) not in kalshi_games:
                kalshi_games[str(e["id"])] = kalshi.kalshi_match(e, kalshi_events.get(lg, [])) if lg in kalshi_events else {}
            tickers = kalshi_games[str(e["id"])]
            outcomes = [str(o) for o in parse_list(m.get("outcomes"))]
            if outcomes and outcomes[0].lower() == "yes":  # soccer: a yes / no market per result
                who, side = kalshi.side_of(m.get("groupItemTitle") or "", e.get("teams") or []), ("yes" if idx == 0 else "no")
            else:
                who, side = kalshi.side_of(label, e.get("teams") or []), "yes"
            if who not in tickers:
                return
            ticker = tickers[who]
            if ticker not in kalshi_books:
                try:
                    kalshi_books[ticker] = kalshi.book(kal, ticker)
                except httpx.HTTPError:
                    kalshi_books[ticker] = None
            ob = kalshi_books[ticker]
            other = ob and ob["no" if side == "yes" else "yes"]
            if not other:
                return
            price = round(1 - other[0][0] - V83_UNDER, 4)
            if price <= 0:
                return
            held.add((strategy, str(m["id"])))
            new_bets[strategy] += 1
            conn.execute(
                """INSERT INTO kalshi_orders (strategy, taken_at, ticker, side, token_id, event_id, market_id, question,
                   outcome, start_time, end_date, price, contracts, queue) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (strategy, taken_at, ticker, side, tok, str(e["id"]), str(m["id"]), f"{m['question']} -> {label}",
                 "YES" if idx == 0 else "NO", e["startTime"], m.get("endDate"), price, STAKE / price,
                 sum(q for pr, q in ob[side] if abs(pr - price) < 1e-9)))

        def post(strategy, e, m, idx, tok, other, label, price, queue):
            """v5 / v8.1: a resting buy order at `price`, filled or not decided by scripts.maker_fill.

            queue: contracts already waiting at that price, served before us."""
            if strategy in STOPPED or not price or price <= 0 or (strategy, str(m["id"])) in held or (ONLY and strategy not in ONLY):
                return
            held.add((strategy, str(m["id"])))
            new_bets[strategy] += 1
            conn.execute(
                """INSERT INTO maker_orders (strategy, taken_at, token_id, other_token, condition_id, event_id,
                   market_id, question, outcome, start_time, end_date, price, contracts, queue)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (strategy, taken_at, tok, other, m.get("conditionId"), str(e["id"]), str(m["id"]),
                 f"{m['question']} -> {label}", "YES" if idx == 0 else "NO", e["startTime"], m.get("endDate"),
                 price, STAKE / price, queue or 0.0),
            )

        def maker(strategy, e, m, idx, tok, other, label, ask, bid):
            """v8.1 / v7.2 / v9.9.1: the order one tick under the ask (on a 1 c book: at the bid, behind its queue)."""
            price = round(ask - V81_UNDER, 4)
            post(strategy, e, m, idx, tok, other, label, price, sizes(tok)[0] if abs(price - bid) < 1e-9 else 0.0)

        def place(strategy, e, m, idx, tok, label, cost):
            if strategy in STOPPED or not cost or (strategy, str(m["id"])) in held or (ONLY and strategy not in ONLY):
                return 0
            held.add((strategy, str(m["id"])))
            new_bets[strategy] += 1
            conn.execute(
                """INSERT INTO paper_positions (strategy, group_id, opened_at, event_id,
                   market_id, question, token_id, outcome, contracts, cost, end_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (strategy, uuid.uuid4().hex, taken_at, str(e["id"]), str(m["id"]),
                 f"{m['question']} -> {label}", tok, "YES" if idx == 0 else "NO", STAKE / cost, STAKE, m.get("endDate")),
            )
            placed.append((strategy, str(m["id"]), tok, top(tok)[0], cost, fee_rate(m)))
            return 1

        for e, m, p0, pb0, po0, pp0, absents in priced:
            toks = [str(t) for t in parse_list(m.get("clobTokenIds"))][:2]
            labels = [str(x) for x in parse_list(m.get("outcomes"))]
            rate = fee_rate(m)
            q0 = v3(p0, m.get("sportsMarketType"), *top(toks[0]))
            q4 = v3(pp0, m.get("sportsMarketType"), *top(toks[0])) if pp0 is not None else q0
            q6 = v6(pp0 if pp0 is not None else p0, m.get("sportsMarketType"), *top(toks[0])) if v6 else None
            alert = game_alert.get(str(e["id"])) or market_alert.get(str(m["id"]))
            extra = e["slug"].split("-")[0] in EXTRA  # v8.3.1 only
            kept = e["slug"].split("-")[0] not in CUT_LEAGUES and m.get("sportsMarketType") not in CUT_TYPES  # v7.1 / v8.2
            pick, pick_v3, pick_v4 = (0 if p0 >= 0.5 else 1), (0 if q0 >= 0.5 else 1), (0 if q4 >= 0.5 else 1)
            for idx, tok in enumerate(toks):
                flip = lambda x: None if x is None else (x if idx == 0 else 1 - x)
                p, pb, po, pv3, ppin, pv4, pv6 = flip(p0), flip(pb0), flip(po0), flip(q0), flip(pp0), flip(q4), flip(q6)
                label = labels[idx] if idx < len(labels) else str(idx)
                ask, bid = top(tok)
                cost = ask + rate * ask * (1 - ask) if ask else None
                blocked = (alert or "").startswith("BLOQUÉ")
                bid_size, ask_size = sizes(tok)
                cheap = ask is not None and bid is not None and ask - bid <= V7_MAX_SPREAD + 1e-9
                if LATE:
                    pick_v8 = q6 is not None and idx == (0 if q6 >= 0.5 else 1) and not blocked and cheap
                    if pick_v8 and extra:
                        if len(toks) == 2:  # v8.3.1: the v8.3 order, on the leagues no other version bets on
                            price = round(ask - V83_UNDER, 4)
                            post(V831_STRATEGY, e, m, idx, tok, toks[1 - idx], label, price, waiting(tok, price))
                    elif pick_v8:
                        place(V8_STRATEGY, e, m, idx, tok, label, cost)
                        if kept:
                            place(V82_STRATEGY, e, m, idx, tok, label, cost)
                        if len(toks) == 2:
                            # v8.1: the same pick, an order one tick under the ask (on a 1 c book: at the bid, behind its queue)
                            maker(V81_STRATEGY, e, m, idx, tok, toks[1 - idx], label, ask, bid)
                            # v8.3: two ticks under, behind the orders already resting at that price
                            price = round(ask - V83_UNDER, 4)
                            post(V83_STRATEGY, e, m, idx, tok, toks[1 - idx], label, price, waiting(tok, price))
                            # v8.4: three ticks under, the same way
                            price = round(ask - V84_UNDER, 4)
                            post(V84_STRATEGY, e, m, idx, tok, toks[1 - idx], label, price, waiting(tok, price))
                        if m.get("sportsMarketType") == "moneyline":
                            on_kalshi(V83K_STRATEGY, e, m, idx, tok, label)
                    rows.append((taken_at, LATE_MODEL, e["slug"], str(m["id"]), tok, idx, label, m.get("sportsMarketType"),
                                 m.get("line"), e["startTime"], p, pb, po, ask, bid, cost,
                                 (p - cost) if cost else None, 0, pv3, alert, ppin, pv4, absents, bid_size, ask_size, pv6))
                    continue
                bet = place(STRATEGY, e, m, idx, tok, label, cost) if idx == pick and not blocked else 0
                game = e["slug"].replace("-more-markets", "").replace("-exact-score", "").replace("-halftime-result", "")
                if (m.get("sportsMarketType") != "moneyline" and agree.get(game) and cheap and not blocked
                        and 0 <= p - ask < V9_MAX_EDGE):
                    place(V9_STRATEGY, e, m, idx, tok, label, cost)
                if (m.get("sportsMarketType") != "moneyline" and agree.get(game) and cheap and not blocked
                        and 0 <= p - cost < V9_MAX_EDGE and ask_size is not None and ask_size >= STAKE / cost):
                    place(V95_STRATEGY, e, m, idx, tok, label, cost)
                if (m.get("sportsMarketType") != "moneyline" and agree.get(game) and cheap and not blocked
                        and 0 <= p - ask < V9_MAX_EDGE):
                    full = ask_size is not None and ask_size >= STAKE / cost
                    band = V97_SKIP[0] <= ask < V97_SKIP[1]
                    if full:
                        place(V96_STRATEGY, e, m, idx, tok, label, cost)
                    if full and not band:
                        place(V97_STRATEGY, e, m, idx, tok, label, cost)
                    if not band:
                        place(V98_STRATEGY, e, m, idx, tok, label, cost)
                    if full and ask >= V99_MIN_ASK - 1e-9:
                        place(V99_STRATEGY, e, m, idx, tok, label, cost)
                        if len(toks) == 2:  # v9.9.1: the same pick, the v8.1 order
                            maker(V991_STRATEGY, e, m, idx, tok, toks[1 - idx], label, ask, bid)
                if idx == pick_v3 and not blocked:
                    place(V3_STRATEGY, e, m, idx, tok, label, cost)
                if q6 is not None and idx == (0 if q6 >= 0.5 else 1) and not blocked:
                    place(V6_STRATEGY, e, m, idx, tok, label, cost)
                    if cheap:
                        place(V7_STRATEGY, e, m, idx, tok, label, cost)
                        if len(toks) == 2:  # v7.2: the same pick, the v8.1 order
                            maker(V72_STRATEGY, e, m, idx, tok, toks[1 - idx], label, ask, bid)
                        if kept:
                            place(V71_STRATEGY, e, m, idx, tok, label, cost)
                if idx == pick_v4 and not blocked:
                    # v5 = the same picks as v4, only the way of buying differs (stopped: post() places nothing).
                    if place(V4_STRATEGY, e, m, idx, tok, label, cost) and len(toks) == 2:
                        post(V5_STRATEGY, e, m, idx, tok, toks[1 - idx], label, bid, bid_size)
                rows.append((taken_at, MODEL_VERSION, e["slug"], str(m["id"]), tok, idx,
                             labels[idx] if idx < len(labels) else None, m.get("sportsMarketType"),
                             m.get("line"), e["startTime"], p, pb, po, ask, bid, cost,
                             (p - cost) if cost else None, bet, pv3, alert, ppin, pv4, absents, bid_size, ask_size, pv6))
        for e in favorites:  # v8.3.2 / v11 / v11.1: the Polymarket favourite
            esport = e["slug"].split("-")[0] in ESPORT
            for m in e["markets"]:
                toks = [str(t) for t in parse_list(m.get("clobTokenIds"))]
                if m.get("closed") or not m.get("acceptingOrders", True) or len(toks) != 2:
                    continue
                labels = [str(x) for x in parse_list(m.get("outcomes"))]
                for idx, tok in enumerate(toks):
                    ask, bid = top(tok)
                    if ask is None or bid is None or (ask + bid) / 2 <= 0.5:
                        continue
                    tight = ask - bid <= V7_MAX_SPREAD + 1e-9
                    if not (esport or tight):
                        continue
                    label = labels[idx] if idx < len(labels) else str(idx)
                    cost = ask + fee_rate(m) * ask * (1 - ask)
                    if tight:  # v8.3.2: the v8.3 order, 2 c under
                        price = round(ask - V83_UNDER, 4)
                        post(V832_STRATEGY, e, m, idx, tok, toks[1 - idx], label, price, waiting(tok, price))
                    if esport:  # v11 at the ask, v11.1 the v8.1 order
                        place(V11_STRATEGY, e, m, idx, tok, label, cost)
                        maker(V111_STRATEGY, e, m, idx, tok, toks[1 - idx], label, ask, bid)
                    bid_size, ask_size = sizes(tok)
                    rows.append((taken_at, FAVORITE_MODEL, e["slug"], str(m["id"]), tok, idx, label, m.get("sportsMarketType"),
                                 m.get("line"), e["startTime"], (ask + bid) / 2, None, None, ask, bid,
                                 cost, None, 0, None, None, None, None, None,
                                 bid_size, ask_size, (ask + bid) / 2))
        kal.close()
        conn.executemany(
            "INSERT OR REPLACE INTO predictions (taken_at, model, event_slug, market_id, token_id, token_index,"
            " label, market_type, line, start_time, p_model, p_book, p_own, best_ask, best_bid, cost, edge, bet, p_v3, alert,"
            f" p_pin, p_v4, absents, bid_size, ask_size, p_v6) VALUES ({','.join('?' * 26)})", rows)
        total_bets = conn.execute("SELECT COUNT(*) FROM paper_positions WHERE strategy = ?", (STRATEGY,)).fetchone()[0]
        if DRY:
            conn.rollback()
            print("DRY RUN: nothing saved")
        else:
            conn.commit()

    if not DRY:
        try:
            await recheck(placed, read_at, taken_at)
        except Exception as exc:  # the bets are saved; a failed check only loses the measure
            print(f"  fill check failed: {exc!r}")

    print(f"{taken_at} | pre-game events {len(events)} ({total_markets} markets)"
          f" | matched {len(events) - len(unmatched)} | modelled markets {len(priced)}"
          f" | new picks v2 {new_bets[STRATEGY]} v3 {new_bets[V3_STRATEGY]} v4 {new_bets[V4_STRATEGY]}"
          f" | v5 orders at our price {new_bets[V5_STRATEGY]} | v6 {new_bets[V6_STRATEGY]} | v7 {new_bets[V7_STRATEGY]}"
          f" | v8 {new_bets[V8_STRATEGY]} | v9 {new_bets[V9_STRATEGY]} | v9.5 {new_bets[V95_STRATEGY]} | v9.6 {new_bets[V96_STRATEGY]} | v9.7 {new_bets[V97_STRATEGY]} | v9.8 {new_bets[V98_STRATEGY]} | v9.9 {new_bets[V99_STRATEGY]} | v7.1 {new_bets[V71_STRATEGY]} | v8.2 {new_bets[V82_STRATEGY]} | v8.1 orders {new_bets[V81_STRATEGY]} | v8.3 orders {new_bets[V83_STRATEGY]} | v8.4 orders {new_bets[V84_STRATEGY]} | v7.2 orders {new_bets[V72_STRATEGY]} | v9.9.1 orders {new_bets[V991_STRATEGY]} | v8.3.1 orders {new_bets[V831_STRATEGY]} | v8.3.2 orders {new_bets[V832_STRATEGY]} | v11 {new_bets[V11_STRATEGY]} | v11.1 orders {new_bets[V111_STRATEGY]} | v8.3K orders {new_bets[V83K_STRATEGY]}{' (late run, until ' + CUTOFF + ')' if LATE else ''}"
          f" | total v2 picks {total_bets} | bookmakers: {n_value} value bets")
    gaps = [abs(r[2] - r[5]) for r in priced if r[5] is not None]
    print(f"  Pinnacle odds: {n_pin} events, {len(gaps)} markets"
          + (f", mean |v2 DraftKings - v2 Pinnacle| {sum(gaps) / len(gaps):.3f}, max {max(gaps):.2f}" if gaps else "")
          + " | " + " | ".join(pin_log))
    if unmatched:
        print(f"  unmatched ({len(unmatched)}): {', '.join(unmatched[:12])}")
    print(f"  pre-bet checks: {len(market_alert)} markets in big disagreement (tagged),"
          f" {sum(a.startswith('BLOQUÉ') for a in game_alert.values())} events blocked, {len(game_alert)} events flagged")
    for eid, why in sorted(game_alert.items(), key=lambda kv: kv[1]):
        slug = next((e["slug"] for e in events if str(e["id"]) == eid), eid)
        print(f"    {slug}: {why}")
    if no_model:
        print(f"  no odds/stats ({len(no_model)}): {', '.join(no_model[:12])}")


def walk(book: dict, rate: float, stake: float = STAKE) -> tuple[float | None, float]:
    """$stake walked down the asks: (cost per contract with the taker fee, dollars that found a seller)."""
    spent = got = 0.0
    for level in reversed(book.get("asks") or []):  # best ask last
        price = float(level["price"])
        unit = price + rate * price * (1 - price)
        take = min(float(level["size"]), (stake - spent) / unit)
        spent, got = spent + take * unit, got + take
        if spent >= stake - 1e-9:
            break
    return (spent / got if got else None), spent


async def recheck(placed: list, read_at: float, taken_at: str) -> None:
    """Read the books of the bets again RECHECK_DELAY seconds after the first read (table fill_checks)."""
    if not placed:
        return
    await asyncio.sleep(max(0.0, read_at + RECHECK_DELAY - time.monotonic()))
    async with ClobClient() as clob:
        books = {b["asset_id"]: b for b in await clob.get_books(sorted({t for _, _, t, *_ in placed}))}
    delay = time.monotonic() - read_at
    rows, by = [], defaultdict(lambda: [0, 0.0, 0])
    for strategy, market_id, tok, ask, cost, rate in placed:
        book = books.get(tok) or {}
        asks = book.get("asks") or []
        cost_now, filled = walk(book, rate)
        rows.append((strategy, market_id, tok, taken_at, delay, ask, cost,
                     float(asks[-1]["price"]) if asks else None, cost_now, filled))
        if cost_now is not None:
            b = by[strategy]
            b[0] += 1; b[1] += cost_now - cost; b[2] += filled >= STAKE - 1e-6
    with connect() as conn:
        conn.executescript(FILL_CHECKS)
        conn.executemany("INSERT OR REPLACE INTO fill_checks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        conn.commit()
    print(f"  fill check after {delay:.1f} s: " + " | ".join(
        f"{k.replace('sports_', '')} {n} bets, {100 * d / n:+.2f} c, whole $10 {100 * f / n:.0f}%"
        for k, (n, d, f) in sorted(by.items())))


if __name__ == "__main__":
    asyncio.run(main())
