from datetime import datetime, timezone

from web import live

BET = {"id": 7, "contracts": 20.0, "stake": 10.0, "outcome": "NO", "rule": None, "league": "nba",
       "match": "Miami Heat vs. Cleveland Cavaliers", "start_time": "2026-11-29T20:30:00Z"}
GAME = {"start": "2026-11-29T20:30Z", "state": "post", "detail": "Final", "home_score": "119", "away_score": "124",
        "home": {"name": "Cleveland Cavaliers", "short": "Cavaliers", "abbr": "CLE"},
        "away": {"name": "Miami Heat", "short": "Heat", "abbr": "MIA"}}


def test_resolve_pays_like_the_runs():
    assert live.resolve(BET, {"outcomePrices": '["0", "1"]'}) == {"status": "gagné", "pnl": 10.0}
    assert live.resolve(BET, {"outcomePrices": '["1", "0"]'}) == {"status": "perdu", "pnl": -10.0}
    assert live.resolve(BET, {"outcomePrices": '["0.5", "0.5"]'})["status"] == "annulé"
    assert live.resolve({**BET, "rule": "pas 10 $"}, {"outcomePrices": '["0", "1"]'})["status"] == "pas 10 $"


def test_score_in_the_order_of_the_title(monkeypatch):
    monkeypatch.setattr(live.espn, "scoreboard", lambda client, league, dates: [GAME])
    now = datetime(2026, 11, 30, 8, tzinfo=timezone.utc)
    assert live.scores([BET], now, None) == {7: "Terminé · 124-119"}
    playing = {**GAME, "state": "in", "detail": "Q3 5:12", "home_score": "70", "away_score": "66"}
    monkeypatch.setattr(live.espn, "scoreboard", lambda client, league, dates: [playing])
    assert live.scores([BET], now, None) == {7: "En cours · Q3 5:12 · 66-70"}


def test_old_games_and_unknown_leagues_have_no_score(monkeypatch):
    monkeypatch.setattr(live.espn, "scoreboard", lambda client, league, dates: [GAME])
    later = datetime(2026, 12, 3, tzinfo=timezone.utc)
    assert live.scores([BET], later, None) == {}
    assert live.scores([{**BET, "league": "xyz"}], datetime(2026, 11, 30, tzinfo=timezone.utc), None) == {}
