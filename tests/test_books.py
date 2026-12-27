import sqlite3
from datetime import datetime, timezone

from app import books

AT = datetime(2026, 12, 24, 18, 0, tzinfo=timezone.utc)
FRESH = "2026-12-24T17:55:00Z"


def book(key, markets, update=FRESH):
    return {"key": key, "last_update": update, "markets": [
        {"key": k, "outcomes": [{"name": n, "price": p, **({"point": pt} if pt is not None else {})} for n, p, pt in outs]}
        for k, outs in markets.items()]}


def event(*bookmakers, start="2026-12-25T01:00:00Z"):
    return {"id": "e1", "commence_time": start, "home_team": "Lakers", "away_team": "Celtics", "bookmakers": list(bookmakers)}


def test_value_against_pinnacle_without_its_margin():
    # Pinnacle -110 / -110: 50 % each; Winamax pays 2.10 on the Lakers: 0.5 * 2.10 - 1 = +5 %
    pin = book("pinnacle", {"h2h": [("Lakers", -110, None), ("Celtics", -110, None)]})
    win = book("winamax_fr", {"h2h": [("Lakers", 110, None), ("Celtics", -150, None)]})
    bet = books.value_bets(event(pin, win), AT)
    assert [(b["outcome"], b["book"], round(b["odds"], 2), round(b["edge"], 3)) for b in bet] == [("Lakers", "winamax_fr", 2.1, 0.05)]


def test_the_best_french_odds_and_the_same_line_only():
    pin = book("pinnacle", {"spreads": [("Lakers", -110, -3.5), ("Celtics", -110, 3.5)]})
    betclic = book("betclic_fr", {"spreads": [("Lakers", 104, -3.5), ("Celtics", -140, 3.5)]})
    unibet = book("unibet_fr", {"spreads": [("Lakers", 108, -3.5), ("Celtics", -150, 3.5)]})
    other_line = book("pmu_fr", {"spreads": [("Lakers", 150, -5.5), ("Celtics", -200, 5.5)]})
    bet = books.value_bets(event(pin, betclic, unibet, other_line), AT)
    assert [(b["book"], b["point"]) for b in bet] == [("unibet_fr", -3.5)]


def test_no_bet_on_old_odds_a_started_game_or_a_three_way_market():
    pin = book("pinnacle", {"h2h": [("Lakers", -110, None), ("Celtics", -110, None)]})
    win = book("winamax_fr", {"h2h": [("Lakers", 110, None), ("Celtics", -150, None)]})
    old = book("winamax_fr", {"h2h": [("Lakers", 110, None), ("Celtics", -150, None)]}, update="2026-12-24T15:00:00Z")
    three = book("winamax_fr", {"h2h": [("Lakers", 130, None), ("Celtics", 150, None), ("Draw", 400, None)]})
    assert books.value_bets(event(pin, old), AT) == []
    assert books.value_bets(event(pin, win, start="2026-12-24T17:00:00Z"), AT) == []
    assert books.value_bets(event(pin, three), AT) == []


def test_record_stakes_a_bet_once():
    conn = sqlite3.connect(":memory:")
    pin = book("pinnacle", {"h2h": [("Lakers", -110, None), ("Celtics", -110, None)]})
    win = book("winamax_fr", {"h2h": [("Lakers", 110, None), ("Celtics", -150, None)]})
    assert books.record(conn, AT, "basketball_nba", [event(pin, win)]) == 1
    assert books.record(conn, AT.replace(hour=19), "basketball_nba", [event(pin, win)]) == 0
    assert conn.execute("SELECT count(*) FROM book_snapshots").fetchone()[0] == 2


def test_results():
    base = {"home": "Lakers", "away": "Celtics", "stake": 10.0, "odds": 2.1, "point": None}
    assert books.outcome_of({**base, "market": "h2h", "outcome": "Lakers"}, 110, 100) == "gagné"
    assert books.outcome_of({**base, "market": "h2h", "outcome": "Draw"}, 1, 1) == "gagné"
    assert books.outcome_of({**base, "market": "spreads", "outcome": "Celtics", "point": 3.5}, 110, 108) == "gagné"
    assert books.outcome_of({**base, "market": "spreads", "outcome": "Lakers", "point": -3.0}, 103, 100) == "remboursé"
    assert books.outcome_of({**base, "market": "totals", "outcome": "Under", "point": 220.5}, 110, 111) == "perdu"
    assert round(books.pnl_of(base, "gagné"), 2) == 11.0 and books.pnl_of(base, "perdu") == -10.0


def test_no_espn_scores_for_the_euroleague():
    from scripts.books import espn_league
    assert espn_league("basketball_euroleague") is None and espn_league("basketball_nba") == "nba"
