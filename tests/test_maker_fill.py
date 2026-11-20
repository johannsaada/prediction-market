from scripts.maker_fill import fill

ORDER = {"taken_at": "2026-11-17T17:00:00+00:00", "start_time": "2026-11-18T00:00:00Z",
         "token_id": "yes", "other_token": "no", "price": 0.60, "contracts": 10.0, "queue": 50.0}


def trade(token, side, price, size, ts=1794938400 + 3600):  # 19:00 UTC on the 17th, between order and kick-off
    return {"token_id": token, "side": side, "price": price, "size": size, "timestamp": ts}


def test_queue_served_first():
    traded, filled = fill(ORDER, [trade("yes", "SELL", 0.60, 55)])
    assert traded == 55 and filled == 5


def test_other_side_buy_counts():
    traded, filled = fill(ORDER, [trade("no", "BUY", 0.40, 30), trade("yes", "SELL", 0.58, 40)])
    assert traded == 70 and filled == 10


def test_trades_not_reaching_our_price_or_outside_window_ignored():
    trades = [trade("yes", "SELL", 0.61, 500), trade("no", "BUY", 0.39, 500), trade("yes", "BUY", 0.60, 500),
              trade("yes", "SELL", 0.60, 500, ts=1794938400 + 9 * 3600)]  # 03:00 UTC, after kick-off
    assert fill(ORDER, trades) == (0, 0.0)
