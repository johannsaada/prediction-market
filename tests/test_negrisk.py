import sqlite3

import pytest

from app.analysis.negrisk import event_legs, find_arbitrage
from app.database.sqlite import SCHEMA
from app.paper.portfolio import STARTING_CASH, cash, open_basket, settle


def market(i, closed=False, prices='["0.3", "0.7"]', fee=False):
    return {
        "id": str(i),
        "question": f"Outcome {i}?",
        "closed": closed,
        "acceptingOrders": not closed,
        "outcomePrices": prices,
        "clobTokenIds": f'["y{i}", "n{i}"]',
        "feesEnabled": fee,
        "feeSchedule": {"rate": 0.05},
        "endDate": "2026-12-31T00:00:00Z",
    }


def book(token, asks, min_size="5"):
    # asks given best-first, stored worst-first like the CLOB
    return {
        "asset_id": token,
        "min_order_size": min_size,
        "bids": [],
        "asks": [{"price": str(p), "size": str(s)} for p, s in reversed(asks)],
    }


EVENT = {"id": "e1", "slug": "who-wins", "negRisk": True, "markets": [market(1), market(2), market(3)]}


def test_unsafe_events_are_skipped():
    assert event_legs({**EVENT, "negRiskAugmented": True}) is None
    assert event_legs({**EVENT, "negRisk": False}) is None
    decided = {**EVENT, "markets": EVENT["markets"] + [market(4, closed=True, prices='["1", "0"]')]}
    assert event_legs(decided) is None


def test_resolved_no_outcomes_are_dropped():
    lost = {**EVENT, "markets": EVENT["markets"] + [market(4, closed=True, prices='["0", "1"]')]}
    assert len(event_legs(lost)) == 3


def test_yes_basket_under_one_dollar_is_an_arbitrage():
    books = {
        "y1": book("y1", [(0.30, 100)]),
        "y2": book("y2", [(0.30, 100)]),
        "y3": book("y3", [(0.30, 20), (0.50, 100)]),
    }
    [arb] = find_arbitrage(EVENT, books, budget=1000)

    # 20 baskets at 0.90 profit 0.10 each; beyond that leg 3 costs 0.50 -> loss
    assert arb["side"] == "YES"
    assert arb["baskets"] == pytest.approx(20)
    assert arb["profit"] == pytest.approx(2.0)


def test_budget_caps_the_basket():
    books = {t: book(t, [(0.30, 1000)]) for t in ("y1", "y2", "y3")}
    [arb] = find_arbitrage(EVENT, books, budget=45)

    assert arb["cost"] == pytest.approx(45)
    assert arb["baskets"] == pytest.approx(50)


def test_fees_can_kill_the_arbitrage():
    fee_event = {**EVENT, "markets": [market(i, fee=True) for i in (1, 2, 3)]}
    # 3 * (0.33 + 0.05 * 0.33 * 0.67) = 1.023 > 1
    books = {t: book(t, [(0.33, 100)]) for t in ("y1", "y2", "y3")}
    assert find_arbitrage(fee_event, books, budget=50) == []


def test_missing_book_means_no_arbitrage():
    books = {"y1": book("y1", [(0.1, 100)]), "y2": book("y2", [(0.1, 100)])}
    assert find_arbitrage(EVENT, books, budget=50) == []


def test_paper_basket_settles_to_locked_profit():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    books = {t: book(t, [(0.30, 1000)]) for t in ("y1", "y2", "y3")}
    [arb] = find_arbitrage(EVENT, books, budget=45)

    assert open_basket(conn, "negrisk_arb", arb, "t0")
    assert not open_basket(conn, "negrisk_arb", arb, "t1")  # no duplicate basket
    assert cash(conn, "negrisk_arb") == pytest.approx(STARTING_CASH - 45)

    closed = [market(1, closed=True, prices='["1", "0"]'),
              market(2, closed=True, prices='["0", "1"]'),
              market(3, closed=True, prices='["0", "1"]')]
    assert settle(conn, closed, "t2") == 3
    assert cash(conn, "negrisk_arb") == pytest.approx(STARTING_CASH + 5)
