"""ESPN public site API (no key): fixtures, DraftKings odds, standings."""

from typing import Any

import httpx

BASE = "https://site.api.espn.com/apis"

# Polymarket league prefix -> ESPN path
LEAGUES = {
    "nba": "basketball/nba",
    "nfl": "football/nfl",
    "nhl": "hockey/nhl",
    "cbb": "basketball/mens-college-basketball",
    "cfb": "football/college-football",
    "cwbb": "basketball/womens-college-basketball",
    "unl": "soccer/uefa.nations",
    "afcq": "soccer/caf.nations_qual",
    "fif": "soccer/fifa.friendly",
    "conl": "soccer/concacaf.nations.league",
    "uwcl": "soccer/uefa.wchampions",
    "bra2": "soccer/bra.2",
    "col1": "soccer/col.1",
    "uru1": "soccer/uru.1",
    "mex2": "soccer/mex.2",
    "ven1": "soccer/ven.1",
    "gtm": "soccer/gua.1",
}
SOCCER = {"unl", "afcq", "fif", "conl", "uwcl", "bra2", "col1", "uru1", "mex2", "ven1", "gtm"}
NATIONAL_TEAMS = {"unl", "afcq", "fif", "conl"}  # World Football Elo only rates countries


def _odds(value: Any) -> float | None:
    """American odds string/number ("-125", "+105", 195, "EVEN") -> float."""
    if value in (None, ""):
        return None
    if str(value).upper() == "EVEN":
        return 100.0
    try:
        return float(str(value).replace("+", ""))
    except ValueError:
        return None


def _line(value: Any) -> float | None:
    try:
        return float(str(value).lstrip("ou"))
    except (TypeError, ValueError):
        return None


def _close(side: dict | None, key: str = "odds") -> Any:
    side = side or {}
    return (side.get("close") or {}).get(key, (side.get("open") or {}).get(key))


def parse_game(event: dict[str, Any]) -> dict[str, Any]:
    comp = event["competitions"][0]
    teams = {c["homeAway"]: c["team"] for c in comp["competitors"]}
    o = (comp.get("odds") or [None])[0] or {}
    ml, ps, tot = o.get("moneyline") or {}, o.get("pointSpread") or {}, o.get("total") or {}
    return {
        "espn_id": event["id"],
        "start": event["date"],
        "status": comp["status"]["type"]["name"],
        "home": {"name": teams["home"]["displayName"], "short": teams["home"].get("name") or teams["home"].get("shortDisplayName"), "abbr": teams["home"].get("abbreviation")},
        "away": {"name": teams["away"]["displayName"], "short": teams["away"].get("name") or teams["away"].get("shortDisplayName"), "abbr": teams["away"].get("abbreviation")},
        "ml_home": _odds(_close(ml.get("home"))),
        "ml_away": _odds(_close(ml.get("away"))),
        "ml_draw": _odds((o.get("drawOdds") or {}).get("moneyLine")),
        "spread_home": _line(_close(ps.get("home"), "line")) if ps else o.get("spread"),
        "spread_home_odds": _odds(_close(ps.get("home"))),
        "spread_away_odds": _odds(_close(ps.get("away"))),
        "total": _line(_close(tot.get("over"), "line")) if tot else o.get("overUnder"),
        "over_odds": _odds(_close(tot.get("over"))),
        "under_odds": _odds(_close(tot.get("under"))),
    }


def scoreboard(client: httpx.Client, league: str, dates: list[str]) -> list[dict[str, Any]]:
    games = []
    for d in dates:
        params = {"dates": d, "limit": "300"}
        if league in ("cbb", "cwbb"):
            params["groups"] = "50"  # all Division I, not only top 25
        response = client.get(f"{BASE}/site/v2/sports/{LEAGUES[league]}/scoreboard", params=params)
        if response.status_code != 200:
            continue
        for e in response.json().get("events", []):
            try:
                games.append(parse_game(e))
            except (KeyError, IndexError, TypeError):
                continue  # malformed fixture (e.g. teams not announced yet)
    return games


def standings(client: httpx.Client, league: str) -> dict[str, dict[str, float]]:
    """Team display name -> games, points for / against per game."""
    data = client.get(f"{BASE}/v2/sports/{LEAGUES[league]}/standings").json()
    teams = {}
    for child in data.get("children", []):
        for e in child["standings"]["entries"]:
            s = {x["name"]: x.get("value") or 0 for x in e["stats"]}
            games = s.get("wins", 0) + s.get("losses", 0) + s.get("otLosses", 0) + s.get("ties", 0)
            if games:
                teams[e["team"]["displayName"]] = {
                    "games": games,
                    "pf": s.get("pointsFor", 0) / games,
                    "pa": s.get("pointsAgainst", 0) / games,
                }
    return teams
