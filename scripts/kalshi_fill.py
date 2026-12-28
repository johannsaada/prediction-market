"""v8.3K: were our resting orders on Kalshi really filled?

Every v8.3K order (table kalshi_orders, posted by scripts.sports_predict) is a buy order on one side (YES or NO) of a
Kalshi game market, 2 c under the Kalshi ask, kept until the start. Kalshi matches a buyer of one side with a
resting buyer of the other: our YES bid at P is filled by a taker buying NO at 1 - P or more, that is a trade whose
taker side is "no" at a YES price of P or less (and the other way round for a NO order). The contracts already
waiting at our price when we posted (the queue) are served first; we get what trades beyond them.

Filled contracts become a paper position of the same outcome on its Polymarket token (the same game: it settles with
the others in scripts.sports_report), at our price plus Kalshi's maker fee; only a whole $10 fill counts
(app.analysis.bets). Run it after scripts.sports_predict --late.
"""

from collections import defaultdict
from datetime import datetime, timezone
import uuid

import httpx

from app.connectors import kalshi
from app.database.sqlite import connect
from scripts.sports_predict import KALSHI_MAKER_FEE, KALSHI_ORDERS, iso

EPS = 1e-9


def fill(order: dict, market_trades: list[dict]) -> tuple[float, float]:
    """(contracts traded at our price or better before the start, contracts we got)."""
    t0, t1 = iso(order["taken_at"]), iso(order["start_time"])
    traded = sum(
        float(t["count_fp"]) for t in market_trades
        if t0 <= iso(t["created_time"]) < t1 and t["taker_side"] != order["side"]
        and float(t[f"{order['side']}_price_dollars"]) <= order["price"] + EPS)
    return traded, min(order["contracts"], max(0.0, traded - order["queue"]))


def cost(contracts: float, price: float) -> float:
    return contracts * (price + KALSHI_MAKER_FEE * price * (1 - price))


def main() -> None:
    now = datetime.now(timezone.utc)
    with connect() as conn:
        conn.executescript(KALSHI_ORDERS)
        orders = [dict(r) for r in conn.execute("SELECT * FROM kalshi_orders WHERE status = 'resting'")]
    due = [o for o in orders if iso(o["start_time"]) < now]
    by_ticker = defaultdict(list)
    for o in due:
        by_ticker[o["ticker"]].append(o)
    got = {}
    with httpx.Client(timeout=30) as http:
        for ticker, os_ in by_ticker.items():
            try:
                got[ticker] = kalshi.trades(http, ticker, min(iso(o["taken_at"]).timestamp() for o in os_))
            except httpx.HTTPError:
                got[ticker] = None
    checked = failed = 0
    with connect() as conn:
        for ticker, os_ in by_ticker.items():
            if got[ticker] is None:
                failed += len(os_)
                continue  # retried on the next run
            for o in os_:
                traded, filled = fill(o, got[ticker])
                status = "filled" if filled >= o["contracts"] - EPS else "partial" if filled > EPS else "unfilled"
                conn.execute("UPDATE kalshi_orders SET status = ?, filled = ?, traded = ?, checked_at = ?"
                             " WHERE strategy = ? AND market_id = ?",
                             (status, filled, traded, now.isoformat(), o["strategy"], o["market_id"]))
                if filled > EPS:
                    conn.execute(
                        """INSERT INTO paper_positions (strategy, group_id, opened_at, event_id, market_id, question,
                           token_id, outcome, contracts, cost, end_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (o["strategy"], uuid.uuid4().hex, o["taken_at"], o["event_id"], o["market_id"], o["question"],
                         o["token_id"], o["outcome"], filled, cost(filled, o["price"]), o["end_date"]))
                checked += 1
        conn.commit()
        done = conn.execute("SELECT status, COUNT(*) FROM kalshi_orders GROUP BY status").fetchall()
    print(f"kalshi orders (v8.3K) checked now: {checked} | API failures (retried next run): {failed}"
          f" | still before the start: {len(orders) - len(due)} | all: {dict(map(tuple, done))}")


if __name__ == "__main__":
    main()
