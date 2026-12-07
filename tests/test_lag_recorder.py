import json

from scripts.lag_recorder import sides

HOME, AWAY = {"name": "Burgos", "short": "Burgos", "abbr": "BUR"}, {"name": "Cadiz", "short": "Cadiz", "abbr": "CAD"}


def market(kind, outcomes, toks, title=None):
    return {"sportsMarketType": kind, "outcomes": json.dumps(outcomes), "clobTokenIds": json.dumps(toks), "groupItemTitle": title}


def test_soccer_yes_no_markets():
    e = {"teams": [{"name": "Burgos"}, {"name": "Cadiz"}], "markets": [
        market("moneyline", ["Yes", "No"], ["h", "hn"], "Burgos"), market("moneyline", ["Yes", "No"], ["d", "dn"], "Draw (Burgos vs. Cadiz)"),
        market("moneyline", ["Yes", "No"], ["a", "an"], "Cadiz"), market("totals", ["Over", "Under"], ["o", "u"])]}
    assert sorted(sides(e, {"home": HOME, "away": AWAY}, True)) == [("away", "a"), ("draw", "d"), ("home", "h")]


def test_one_market_per_game_with_away_team_first():
    e = {"teams": [{"name": "Cadiz"}, {"name": "Burgos"}], "markets": [market("moneyline", ["Cadiz", "Burgos"], ["c", "b"])]}
    assert sides(e, {"home": HOME, "away": AWAY}, False) == [("away", "c"), ("home", "b")]
