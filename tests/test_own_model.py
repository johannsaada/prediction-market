import random

from scripts.own_model import League, markets, season_key


def test_markets_sum_to_one():
    m = markets(1.6, 1.1, -0.05)
    assert abs(m["H"] + m["D"] + m["A"] - 1) < 1e-9 and m["H"] > m["A"] and 0 < m["O"] < 1


def test_season_key():
    assert season_key("2012/2013", "2012-08-01") == "2012-13" and season_key("2024", "2024-04-01") == "2024"


def test_strong_team_gets_strong_rating():
    rng = random.Random(3)
    lg = League(0.05, 1.0, 0.0)
    lg.start("2020")
    for t in "ABCD":
        lg.rating(t)
    for _ in range(400):
        h, a = rng.sample("ABCD", 2)
        hg = rng.choice([3, 4, 2]) if h == "A" else rng.choice([0, 1, 1, 2])
        ag = rng.choice([3, 4, 2]) if a == "A" else rng.choice([0, 1, 1, 2])
        lg.update(h, a, hg, ag)
    assert lg.att["A"] == max(lg.att.values())
