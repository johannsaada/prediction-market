from app.sports.espn import parse_game
from scripts.game_details import detail

EVENT = {"id": "1", "date": "2026-12-12T15:00Z", "competitions": [{
    "status": {"type": {"name": "STATUS_FULL_TIME", "state": "post", "shortDetail": "FT"}},
    "competitors": [
        {"homeAway": "home", "score": "1", "team": {"id": "10", "displayName": "Ipswich Town"}},
        {"homeAway": "away", "score": "3", "team": {"id": "20", "displayName": "Newcastle United"},
         "linescores": [{"value": 2.0}, {"value": 1.0}]}],
    "details": [
        {"scoringPlay": True, "clock": {"displayValue": "7'"}, "team": {"id": "20"}, "athletesInvolved": [{"shortName": "A. Isak"}]},
        {"redCard": True, "clock": {"displayValue": "30'"}, "team": {"id": "10"}, "athletesInvolved": [{"shortName": "B. Red"}]},
        {"yellowCard": True, "clock": {"displayValue": "31'"}, "team": {"id": "10"}},
        {"scoringPlay": True, "ownGoal": True, "clock": {"displayValue": "45'+2'"}, "team": {"id": "20"}, "athletesInvolved": [{"shortName": "C. Own"}]},
        {"scoringPlay": True, "penaltyKick": True, "clock": {"displayValue": "80'"}, "team": {"id": "10"}, "athletesInvolved": [{"shortName": "D. Pen"}]},
        {"scoringPlay": True, "clock": {"displayValue": "90'"}, "team": {"id": "20"}, "athletesInvolved": []},
    ]}]}


def test_plays_and_title_order():
    g = parse_game(EVENT)
    assert [p["kind"] for p in g["plays"]] == ["goal", "red", "own", "pen", "goal"]  # no yellow card
    # title "Newcastle United vs. Ipswich Town": Newcastle (ESPN away) is a
    d = detail(g, first_is_home=False)
    assert (d["state"], d["a"], d["b"]) == ("post", 3.0, 1.0)
    assert d["plays"][0] == ["7'", "a", "goal", "A. Isak"] and d["plays"][1] == ["30'", "b", "red", "B. Red"]
    assert d["plays"][-1] == ["90'", "a", "goal", None]
    assert d["periods"] == []  # one side without its periods: none kept
