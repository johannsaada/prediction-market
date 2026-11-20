import pytest

from app.analysis.liquidity import analyze_book, simulate_buy, simulate_sell

# CLOB order: worst-to-best, best price last.
BOOK = {
    "asset_id": "111",
    "bids": [{"price": "0.38", "size": "100"}, {"price": "0.40", "size": "50"}],
    "asks": [{"price": "0.45", "size": "100"}, {"price": "0.42", "size": "50"}],
}


def test_buy_walks_asks_best_first():
    buy = simulate_buy(BOOK["asks"], budget=30)

    # 50 @ 0.42 = 21$, then 9$ / 0.45 = 20 contracts
    assert buy["contracts"] == pytest.approx(70)
    assert buy["filled"] == pytest.approx(1)


def test_buy_reports_partial_fill_when_book_is_thin():
    buy = simulate_buy(BOOK["asks"], budget=1000)

    assert buy["spent"] == pytest.approx(21 + 45)
    assert buy["filled"] == pytest.approx(0.066)


def test_sell_walks_bids_best_first():
    sell = simulate_sell(BOOK["bids"], contracts=70)

    assert sell["received"] == pytest.approx(50 * 0.40 + 20 * 0.38)


def test_analyze_book_round_trip_cost():
    r = analyze_book(BOOK, budget=30)

    assert r["best_bid"] == 0.40 and r["best_ask"] == 0.42
    assert r["spread"] == pytest.approx(0.02)
    assert r["round_trip_cost"] == pytest.approx(1 - 27.6 / 30)


def test_analyze_empty_book():
    r = analyze_book({"asset_id": "1", "bids": [], "asks": []}, budget=50)

    assert r["best_ask"] is None and r["buy_filled"] == 0 and r["round_trip_cost"] is None
