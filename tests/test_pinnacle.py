from app.sports.pinnacle import _odds_api_game, american
from scripts.sports_predict import align


def test_american_from_decimal():
    assert american(2.5) == 150
    assert round(american(1.5)) == -200


def test_odds_api_game_reads_pinnacle_only():
    e = {"commence_time": "2026-11-15T00:00:00Z", "home_team": "Boston Celtics", "away_team": "Miami Heat",
         "bookmakers": [{"key": "pinnacle", "markets": [
             {"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": -150}, {"name": "Miami Heat", "price": 130}]},
             {"key": "spreads", "outcomes": [{"name": "Boston Celtics", "price": -110, "point": -3.5},
                                             {"name": "Miami Heat", "price": -110, "point": 3.5}]},
             {"key": "totals", "outcomes": [{"name": "Over", "price": -105, "point": 220.5},
                                            {"name": "Under", "price": -115, "point": 220.5}]}]}]}
    g = _odds_api_game(e)
    assert (g["ml_home"], g["spread_home"], g["total"], g["under_odds"]) == (-150, -3.5, 220.5, -115)
    assert _odds_api_game({**e, "bookmakers": [{**e["bookmakers"][0], "key": "draftkings"}]}) is None


def test_align_flips_swapped_home_away():
    espn = {"start": "2026-11-15T00:10:00Z", "home": {"name": "Miami Heat"}, "away": {"name": "Boston Celtics"}}
    pin = {"start": "2026-11-15T00:00:00Z", "home": {"name": "Boston Celtics"}, "away": {"name": "Miami Heat"},
           "ml_home": -150, "ml_away": 130, "spread_home": -3.5, "spread_home_odds": -110, "spread_away_odds": -105}
    a = align(pin, espn)
    assert (a["ml_home"], a["ml_away"], a["spread_home"], a["spread_home_odds"]) == (130, -150, 3.5, -105)
    assert align({**pin, "start": "2026-11-16T00:00:00Z"}, espn) is None


class _Response:
    def __init__(self, left):
        self.status_code, self.headers = 200, {"x-ratelimit-requests-remaining": str(left)}

    def json(self):
        return {"response": [1]}


class _Client:
    def __init__(self, left):
        self.left, self.calls = left, 0

    def get(self, *args, **kwargs):
        self.calls += 1
        self.left -= 1
        return _Response(self.left)


def test_football_stops_at_the_daily_reserve(monkeypatch):
    from app.sports import pinnacle
    monkeypatch.setattr(pinnacle, "FOOTBALL_RESERVE", 75)
    monkeypatch.setattr(pinnacle, "env", lambda: {"api_football": "test"})
    client = _Client(left=77)
    api = pinnacle.Football(client, [])
    assert [api.get("odds") for _ in range(4)] == [[1], [1], [], []]
    assert client.calls == 2


def test_keys_from_environment(monkeypatch, tmp_path):
    from app.sports import pinnacle
    monkeypatch.setenv("the_odds_api_3", "k3")
    assert pinnacle.env(str(tmp_path / "missing.env"))["the_odds_api_3"] == "k3"


def test_night_of_late_bets():
    from scripts.export_predictions import night_of
    assert night_of("2026-11-20T16:01:23.5+00:00") == "2026-11-20"
    assert night_of("2026-11-21T04:10:00+00:00") == "2026-11-20"


def test_football_moves_to_the_next_key(monkeypatch):
    from app.sports import pinnacle
    monkeypatch.setattr(pinnacle, "FOOTBALL_RESERVE", 75)
    monkeypatch.setattr(pinnacle, "env", lambda: {"api_football": "a", "api_football_2": "b"})
    client = _Client(left=77)
    api = pinnacle.Football(client, [])
    assert [api.get("odds") for _ in range(3)] == [[1], [1], [1]]
    assert api.key == "b"


def test_odds_api_spent_key_moves_to_the_next(monkeypatch):
    from datetime import datetime, timezone
    from app.sports import pinnacle

    class R:
        def __init__(self, code, left):
            self.status_code, self.headers = code, {"x-requests-remaining": str(left)}

        def json(self):
            return []

    calls = []

    class C:
        def get(self, url, params):
            calls.append(params["apiKey"])
            return R(401, 2) if params["apiKey"] == "spent" else R(200, 300)

    monkeypatch.setattr(pinnacle, "env", lambda: {"the_odds_api": "spent", "the_odds_api_2": "good"})
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    out = pinnacle.us_games(C(), {"nba", "nhl"}, now, now, [])
    assert set(out) == {"nba", "nhl"} and calls.count("spent") == 1
