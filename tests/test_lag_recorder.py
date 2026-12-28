import json

from app.connectors.kalshi import kalshi_match, same_team
from scripts.lag_recorder import sides

TEAMS = [{"name": "Sevilla FC", "abbreviation": "sev"}, {"name": "Málaga CF", "abbreviation": "mal"}]


def market(kind, outcomes, toks, title=None):
    return {"sportsMarketType": kind, "outcomes": json.dumps(outcomes), "clobTokenIds": json.dumps(toks), "groupItemTitle": title}


def test_soccer_yes_no_markets():
    e = {"teams": TEAMS, "markets": [
        market("moneyline", ["Yes", "No"], ["s", "sn"], "Sevilla FC"), market("moneyline", ["Yes", "No"], ["d", "dn"], "Draw (Sevilla FC vs. Málaga CF)"),
        market("moneyline", ["Yes", "No"], ["m", "mn"], "Málaga CF"), market("totals", ["Over", "Under"], ["o", "u"])]}
    assert sorted(sides(e)) == [("draw", "d"), ("t0", "s"), ("t1", "m")]


def test_one_market_per_game():
    e = {"teams": [{"name": "Boston Celtics"}, {"name": "Miami Heat"}], "markets": [market("moneyline", ["Heat", "Celtics"], ["h", "c"])]}
    assert sides(e) == [("t1", "h"), ("t0", "c")]


def test_names():
    assert same_team("Sevilla", TEAMS[0]) and same_team("Malaga", TEAMS[1]) and not same_team("Sevilla", TEAMS[1])


def test_kalshi_match():
    e = {"startTime": "2026-12-07T20:00:00Z", "teams": TEAMS}
    k = {"markets": [{"ticker": "K-SEV", "yes_sub_title": "Sevilla", "occurrence_datetime": "2026-12-07T23:00:00Z"},
                     {"ticker": "K-MAL", "yes_sub_title": "Malaga", "occurrence_datetime": "2026-12-07T23:00:00Z"},
                     {"ticker": "K-TIE", "yes_sub_title": "Tie", "occurrence_datetime": "2026-12-07T23:00:00Z"}]}
    assert kalshi_match(e, [k]) == {"t0": "K-SEV", "t1": "K-MAL", "draw": "K-TIE"}
    assert kalshi_match({**e, "startTime": "2026-12-09T20:00:00Z"}, [k]) == {}
