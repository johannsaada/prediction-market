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
    # Added on 21 Nov: the big leagues (ESPN has DraftKings odds for most of their games).
    "epl": "soccer/eng.1",
    "elc": "soccer/eng.2",
    "el1": "soccer/eng.3",
    "lal": "soccer/esp.1",
    "es2": "soccer/esp.2",
    "sea": "soccer/ita.1",
    "itsb": "soccer/ita.2",
    "bun": "soccer/ger.1",
    "bl2": "soccer/ger.2",
    "fl1": "soccer/fra.1",
    "fr2": "soccer/fra.2",
    "ere": "soccer/ned.1",
    "tur": "soccer/tur.1",
    "scop": "soccer/sco.1",
    "bel": "soccer/bel.1",
    "ucl": "soccer/uefa.champions",
    "uel": "soccer/uefa.europa",
    "mex": "soccer/mex.1",
    "mls": "soccer/usa.1",
    "bra": "soccer/bra.1",
    "arg": "soccer/arg.1",
    "col": "soccer/col.1",
    "chi1": "soccer/chi.1",
    "jap": "soccer/jpn.1",
}
SOCCER = {"unl", "afcq", "fif", "conl", "uwcl", "bra2", "col1", "uru1", "mex2", "ven1", "gtm",
          "epl", "elc", "el1", "lal", "es2", "sea", "itsb", "bun", "bl2", "fl1", "fr2", "ere", "tur", "scop", "bel", "ucl", "uel", "mex", "mls", "bra", "arg", "col", "chi1", "jap"}
# Added on 27 Dec for v8.3.1 only (scripts.sports_predict, the other versions skip them): soccer leagues
# Polymarket lists that no version read. Belgium is "bel" above but Polymarket writes "bel1".
# No ESPN league for Egypt (egy1), UAE (uae1), Croatia (hr1), Portugal D2 (pt2) or Azerbaijan (aze1).
EXTRA = {
    "spl": "soccer/ksa.1", "por": "soccer/por.1", "sui": "soccer/sui.1", "isp": "soccer/ind.1",
    "cdr": "soccer/esp.copa_del_rey", "cze1": "soccer/cze.1", "cde": "soccer/fra.coupe_de_france",
    "bel1": "soccer/bel.1", "el2": "soccer/eng.4", "efl": "soccer/eng.league_cup", "gre1": "soccer/gre.1",
    "enl": "soccer/eng.5", "tur2": "soccer/tur.2", "nor": "soccer/nor.1", "fpd": "soccer/crc.1",
    "itc": "soccer/ita.coppa_italia", "ptc": "soccer/por.taca.portugal", "rou1": "soccer/rou.1", "ned2": "soccer/ned.2",
}
LEAGUES.update(EXTRA)
SOCCER |= set(EXTRA)
# Added on 27 Dec for v8.3.1 only (scripts.sports_predict, the other versions skip them): soccer leagues
# Polymarket lists that no version read. Belgium is "bel" above but Polymarket writes "bel1".
# No ESPN league for Egypt (egy1), UAE (uae1), Croatia (hr1), Portugal D2 (pt2) or Azerbaijan (aze1).
EXTRA = {
    "spl": "soccer/ksa.1", "por": "soccer/por.1", "sui": "soccer/sui.1", "isp": "soccer/ind.1",
    "cdr": "soccer/esp.copa_del_rey", "cze1": "soccer/cze.1", "cde": "soccer/fra.coupe_de_france",
    "bel1": "soccer/bel.1", "el2": "soccer/eng.4", "efl": "soccer/eng.league_cup", "gre1": "soccer/gre.1",
    "enl": "soccer/eng.5", "tur2": "soccer/tur.2", "nor": "soccer/nor.1", "fpd": "soccer/crc.1",
    "itc": "soccer/ita.coppa_italia", "ptc": "soccer/por.taca.portugal", "rou1": "soccer/rou.1", "ned2": "soccer/ned.2",
}
LEAGUES.update(EXTRA)
SOCCER |= set(EXTRA)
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
        "state": comp["status"]["type"].get("state"),  # pre / in / post
        "detail": comp["status"]["type"].get("shortDetail"),  # "Final", "Q3 5:12", "HT", "7:30 PM ET"
        "home_score": next((c.get("score") for c in comp["competitors"] if c["homeAway"] == "home"), None),
        "away_score": next((c.get("score") for c in comp["competitors"] if c["homeAway"] == "away"), None),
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
        # the score of each period (basketball, American football, hockey; none for soccer)
        "home_periods": _periods(comp, "home"),
        "away_periods": _periods(comp, "away"),
        "plays": _plays(comp),
    }


def _periods(comp: dict, side: str) -> list[float]:
    c = next((c for c in comp["competitors"] if c["homeAway"] == side), {})
    return [ls.get("value") for ls in c.get("linescores") or []]


def _plays(comp: dict) -> list[dict]:
    """Soccer goals and red cards in order: minute ("45'+2'"), side scoring (an own goal counts for the
    other side, as ESPN files it), kind (goal / pen / own / red), player."""
    sides = {c["team"]["id"]: c["homeAway"] for c in comp["competitors"]}
    out = []
    for d in comp.get("details") or []:
        if not (d.get("scoringPlay") or d.get("redCard")) or d.get("shootout"):
            continue
        kind = "red" if d.get("redCard") else "own" if d.get("ownGoal") else "pen" if d.get("penaltyKick") else "goal"
        who = (d.get("athletesInvolved") or [{}])[0]
        out.append({"clock": (d.get("clock") or {}).get("displayValue"), "side": sides.get((d.get("team") or {}).get("id")),
                    "kind": kind, "who": who.get("shortName") or who.get("displayName")})
    return out


def scoreboard(client: httpx.Client, league: str, dates: list[str]) -> list[dict[str, Any]]:
    games = []
    for d in dates:
        params = {"dates": d, "limit": "300"}
        if league in ("cbb", "cwbb"):
            params["groups"] = "50"  # all Division I, not only top 25
        elif league == "cfb":
            params["groups"] = "80"  # all FBS games, not only the ranked teams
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
