"""Pinnacle odds (the sharpest bookmaker) and missing players, from two keyed APIs.

- the-odds-api.com: US sports (NBA, NCAA, NFL, NHL). One call per league and
  per night, 3 credits (winner, spread, total). Free plan: 500 credits a
  month per key. Keys are read from .env: every name starting with
  "the_odds_api" (the_odds_api, the_odds_api_2...), the one with the most
  credits left is used first.
- api-football.com: soccer. One call per date for the fixtures, one per
  game for the odds, one per date for injuries. Free plan: 100 requests a day
  per key. Keys: every name starting with "api_football", used one after the
  other. A run stops at MAX_FOOTBALL_CALLS; a key is left when the requests
  left for the day (response header) fall to FOOTBALL_RESERVE.
Keys also come from the environment (GitHub Actions), which wins over .env.

Games come back in the ESPN game format (American odds), so that the same
model can be built from them: {"start", "home": {"name"}, "away": {"name"},
"ml_home", "ml_away", "ml_draw", "spread_home", "spread_home_odds",
"spread_away_odds", "total", "over_odds", "under_odds"}.
"""

import os
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

import httpx

from app.books import BOOKMAKERS

ODDS_API = "https://api.the-odds-api.com/v4"
FOOTBALL_API = "https://v3.football.api-sports.io"
PINNACLE_ID = 4  # api-football bookmaker id
ODDS_SPORTS = {"nba": "basketball_nba", "cbb": "basketball_ncaab", "cwbb": "basketball_wncaab",
               "cfb": "americanfootball_ncaaf", "nfl": "americanfootball_nfl", "nhl": "icehockey_nhl"}
# Added on 27 Dec for v8.3.1 only: basketball leagues ESPN lacks, the games and the odds come from the-odds-api alone
ODDS_ONLY = {"euroleague": "basketball_euroleague", "bknbl": "basketball_nbl"}
ODDS_SPORTS.update(ODDS_ONLY)
MIN_CREDITS = 10          # keep a few the-odds-api credits for manual checks
ODDS_RESERVE = 0          # credits per key kept for later runs (the evening runs of v4 / v6)
MAX_FOOTBALL_CALLS = 70   # out of 100 a day (resets at 00:00 UTC), leaves room for a test run
FOOTBALL_RESERVE = 0      # requests of the day kept for a later run


def env(path: str = ".env") -> dict[str, str]:
    out = {}
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    out.update({k.lower(): v for k, v in os.environ.items() if k.lower().startswith(("the_odds_api", "api_football")) and v})
    return out


def american(decimal: float) -> float:
    return (decimal - 1) * 100 if decimal >= 2 else -100 / (decimal - 1)


# ---------- the-odds-api: US sports ----------

def us_games(client: httpx.Client, leagues: set[str], start: datetime, end: datetime, log: list[str],
             raw: dict[str, list[dict]] | None = None) -> dict[str, list[dict]]:
    """{league: [game]} for the leagues played tonight; `raw` gets the events as the API sent them, by sport key.

    The French bookmakers come in the same call (app.books, same credits: up to 10 bookmakers cost one region);
    only Pinnacle's odds are read here."""
    keys = [v for k, v in env().items() if k.startswith("the_odds_api") and v]
    left = {k: None for k in keys}  # credits left, learnt from the response headers
    out = {}
    for lg in sorted(leagues & set(ODDS_SPORTS)):
        # a spent key answers 401 (429 if too fast): the league goes to the next key instead of being lost
        # (until 28 Dec the first leagues of a run, often the NBA, went without Pinnacle that way)
        for _ in range(len(keys)):
            usable = [k for k in keys if left[k] is None or left[k] >= MIN_CREDITS + ODDS_RESERVE + 3]
            if not usable:
                break
            key = max(usable, key=lambda k: left[k] if left[k] is not None else 10**6)
            r = client.get(f"{ODDS_API}/sports/{ODDS_SPORTS[lg]}/odds", params={
                "apiKey": key, "bookmakers": BOOKMAKERS, "markets": "h2h,spreads,totals", "oddsFormat": "american",
                "commenceTimeFrom": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "commenceTimeTo": end.strftime("%Y-%m-%dT%H:%M:%SZ")})
            if r.headers.get("x-requests-remaining"):
                left[key] = float(r.headers["x-requests-remaining"])
            if r.status_code not in (401, 429):
                break
            left[key] = 0.0
        else:
            r = None
        if not usable:
            log.append(f"the-odds-api: no credits left, {lg} skipped")
            continue
        if r is None or r.status_code != 200:
            log.append(f"the-odds-api {lg}: HTTP {r.status_code if r is not None else 401}")
            continue
        out[lg] = [g for g in map(_odds_api_game, r.json()) if g]
        if raw is not None:
            raw[ODDS_SPORTS[lg]] = r.json()
    log.append("the-odds-api credits left: " + ", ".join(f"key {i + 1} {int(v)}" for i, v in enumerate(left.values()) if v is not None))
    return out


def _odds_api_game(e: dict) -> dict | None:
    book = next((b for b in e.get("bookmakers", []) if b["key"] == "pinnacle"), None)
    if not book:
        return None
    g = {"start": e["commence_time"], "home": {"name": e["home_team"]}, "away": {"name": e["away_team"]}}
    for m in book["markets"]:
        o = {x["name"]: x for x in m["outcomes"]}
        home, away = o.get(e["home_team"]), o.get(e["away_team"])
        if m["key"] == "h2h" and home and away:
            g.update(ml_home=home["price"], ml_away=away["price"], ml_draw=(o.get("Draw") or {}).get("price"))
        elif m["key"] == "spreads" and home and away and "point" in home:
            g.update(spread_home=home["point"], spread_home_odds=home["price"], spread_away_odds=away["price"])
        elif m["key"] == "totals" and "Over" in o and "Under" in o:
            g.update(total=o["Over"]["point"], over_odds=o["Over"]["price"], under_odds=o["Under"]["price"])
    return g


# ---------- api-football: soccer ----------

class Football:
    def __init__(self, client: httpx.Client, log: list[str]):
        self.client, self.log, self.calls, self.left = client, log, 0, None
        self.keys = [v for k, v in sorted(env().items()) if k.startswith("api_football") and v]
        self.key = self.keys[0] if self.keys else None

    def get(self, path: str, **params) -> list:
        while self.key and self.left is not None and self.left <= FOOTBALL_RESERVE:
            nxt = self.keys.index(self.key) + 1
            self.key, self.left = (self.keys[nxt] if nxt < len(self.keys) else None), None
        if not self.key or self.calls >= MAX_FOOTBALL_CALLS:
            return []
        self.calls += 1
        r = self.client.get(f"{FOOTBALL_API}/{path}", params=params, headers={"x-apisports-key": self.key})
        if r.headers.get("x-ratelimit-requests-remaining"):
            self.left = float(r.headers["x-ratelimit-requests-remaining"])
        j = r.json() if r.status_code == 200 else {}
        if j.get("errors"):
            self.log.append(f"api-football {path}: {j['errors']}")
            return []
        return j.get("response", [])

    def fixtures(self, start: datetime, end: datetime) -> list[dict]:
        days = sorted({(start + timedelta(days=d)).strftime("%Y-%m-%d") for d in range((end - start).days + 2)
                       if start + timedelta(days=d) <= end + timedelta(days=1)})
        return [f for d in days for f in self.get("fixtures", date=d)]

    def odds(self, fixture: dict) -> dict:
        g = {"start": fixture["fixture"]["date"], "home": {"name": fixture["teams"]["home"]["name"]},
             "away": {"name": fixture["teams"]["away"]["name"]}}
        for r in self.get("odds", fixture=fixture["fixture"]["id"], bookmaker=PINNACLE_ID):
            for b in r["bookmakers"]:
                for bet in b["bets"]:
                    v = {x["value"]: float(x["odd"]) for x in bet["values"]}
                    if bet["name"] == "Match Winner" and {"Home", "Draw", "Away"} <= set(v):
                        g.update(ml_home=american(v["Home"]), ml_draw=american(v["Draw"]), ml_away=american(v["Away"]))
                    elif bet["name"] == "Goals Over/Under":
                        # Main line: the x.5 line closest to 50/50.
                        lines = [float(k[5:]) for k in v if k.startswith("Over ") and f"Under {k[5:]}" in v
                                 and float(k[5:]) % 1 == 0.5]
                        if lines:
                            best = min(lines, key=lambda x: abs(1 / v[f"Over {x:g}"] - 1 / v[f"Under {x:g}"]))
                            g.update(total=best, over_odds=american(v[f"Over {best:g}"]),
                                     under_odds=american(v[f"Under {best:g}"]))
        return g

    def missing(self, start: datetime, end: datetime) -> dict[int, dict[str, int]]:
        """{fixture id: {team name: players out or doubtful}}."""
        out = defaultdict(lambda: defaultdict(int))
        for d in sorted({start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")}):
            for x in self.get("injuries", date=d):
                out[x["fixture"]["id"]][x["team"]["name"]] += 1
        return out


def soccer_games(client: httpx.Client, wanted: list[dict], start: datetime, end: datetime,
                 same: Callable[[dict, dict], bool], log: list[str]) -> dict[str, tuple[dict, dict[str, int]]]:
    """{ESPN id: (Pinnacle game, {"home": missing, "away": missing})} for the ESPN soccer games wanted.

    same(api_game, espn_game) says whether two fixtures are the same game.
    """
    if not wanted:
        return {}
    api = Football(client, log)
    fixtures = [f for f in api.fixtures(start, end)
                if start <= datetime.fromisoformat(f["fixture"]["date"]) <= end + timedelta(hours=6)]
    missing = api.missing(start, end)
    out = {}
    for game in wanted:
        f = next((f for f in fixtures if same({"start": f["fixture"]["date"], "home": {"name": f["teams"]["home"]["name"]},
                                                "away": {"name": f["teams"]["away"]["name"]}}, game)), None)
        if not f:
            continue
        m = missing.get(f["fixture"]["id"], {})
        out[game["espn_id"]] = (api.odds(f), {"home": m.get(f["teams"]["home"]["name"], 0),
                                              "away": m.get(f["teams"]["away"]["name"], 0)})
    log.append(f"api-football: {len(out)}/{len(wanted)} soccer games found, {api.calls} requests")
    return out
