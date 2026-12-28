from scripts.kalshi_fill import cost, fill

ORDER = {"taken_at": "2026-12-28T23:40:00+00:00", "start_time": "2026-12-29T00:30:00Z", "side": "yes",
         "price": 0.58, "contracts": 10 / 0.58, "queue": 5.0}


def trade(at, taker, yes, count):
    return {"created_time": at, "taker_side": taker, "yes_price_dollars": f"{yes:.4f}",
            "no_price_dollars": f"{1 - yes:.4f}", "count_fp": f"{count:.2f}"}


def test_filled_by_takers_of_the_other_side_after_the_queue():
    trades = [trade("2026-12-28T23:50:00Z", "no", 0.58, 10),   # a NO buyer at 42 c meets our YES bid at 58 c
              trade("2026-12-28T23:55:00Z", "no", 0.57, 20),   # lower: our bid is served too
              trade("2026-12-28T23:56:00Z", "yes", 0.58, 50),  # a YES buyer: not us
              trade("2026-12-28T23:57:00Z", "no", 0.60, 50),   # above our price
              trade("2026-12-29T00:40:00Z", "no", 0.50, 50)]   # after the start
    traded, filled = fill(ORDER, trades)
    assert traded == 30 and round(filled, 4) == round(10 / 0.58, 4)


def test_queue_first():
    traded, filled = fill(ORDER, [trade("2026-12-28T23:50:00Z", "no", 0.58, 8)])
    assert traded == 8 and filled == 3


def test_a_no_order():
    order = {**ORDER, "side": "no", "price": 0.40, "contracts": 25.0, "queue": 0.0}
    traded, filled = fill(order, [trade("2026-12-28T23:50:00Z", "yes", 0.60, 30)])  # NO at 40 c
    assert (traded, filled) == (30, 25)


def test_cost_has_the_maker_fee():
    assert round(cost(10 / 0.5, 0.5), 4) == round(10 + 20 * 0.0175 * 0.25, 4)
