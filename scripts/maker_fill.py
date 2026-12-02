"""Models v5 and v8.1: were our resting orders really filled?

Every v5 / v8.1 order (table maker_orders, posted by scripts.sports_predict) is a
buy order (v5: at the best bid at 18h; v8.1: one tick under the ask, in the last
75 minutes), kept until kick-off. It is filled only by real
trades, read from the Polymarket Data API (/v2/trades, taker side of every
fill), between the moment we posted it and kick-off:
- a taker selling our outcome at our price or lower, or
- a taker buying the other outcome at 1 - our price or higher (Polymarket
  matches the two: it is our order seen from the other side of the book).
The contracts that were already waiting at our price when we posted (the
queue) are served first; we get what trades beyond them. Orders that join
the queue after us come after us. People in the queue who cancel are not
seen, so the fill is a little pessimistic.

Filled contracts become a normal paper position (same strategy, no
fee: the maker pays none; only a whole $10 fill counts, app.analysis.bets), settled with the others by scripts.sports_report.
Run it before sports_report.
"""

import asyncio
import uuid
from collections import defaultdict
from datetime import datetime, timezone

import httpx

from app.database.sqlite import connect
from scripts.sports_predict import MAKER_ORDERS, iso

TRADES = "https://data-api.polymarket.com/v2/trades"
MAX_PAGES = 300  # 1000 trades a page, newest first
EPS = 1e-9


async def trades(client: httpx.AsyncClient, sem: asyncio.Semaphore, condition: str, since: float) -> list[dict] | None:
    """Every trade of the market newer than `since` (epoch seconds), or None if the API failed."""
    out, cursor = [], None
    async with sem:
        for _ in range(MAX_PAGES):
            params = {"condition": condition, "limit": 1000}
            if cursor:
                params["cursor"] = cursor
            for attempt in range(3):
                try:
                    r = await client.get(TRADES, params=params)
                    if r.status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(2 * (attempt + 1))
            else:
                return None
            j = r.json()
            page = j.get("data") or []
            out += page
            cursor = (j.get("pagination") or {}).get("next_cursor")
            if not cursor or not page or page[-1]["timestamp"] < since:
                return out
    return out


def fill(order: dict, market_trades: list[dict]) -> tuple[float, float]:
    """(contracts traded at our price or better before kick-off, contracts we got)."""
    t0, t1 = iso(order["taken_at"]).timestamp(), iso(order["start_time"]).timestamp()
    price = order["price"]
    traded = sum(
        t["size"] for t in market_trades if t0 <= t["timestamp"] < t1 and (
            (t["token_id"] == order["token_id"] and t["side"] == "SELL" and t["price"] <= price + EPS)
            or (t["token_id"] == order["other_token"] and t["side"] == "BUY" and t["price"] >= 1 - price - EPS)))
    return traded, min(order["contracts"], max(0.0, traded - order["queue"]))


async def main() -> None:
    now = datetime.now(timezone.utc)
    with connect() as conn:
        conn.executescript(MAKER_ORDERS)
        orders = [dict(r) for r in conn.execute(
            """SELECT o.*, COALESCE(o.condition_id, m.condition_id) AS cid FROM maker_orders o
               LEFT JOIN markets m ON m.market_id = o.market_id WHERE o.status = 'resting'""")]
    due = [o for o in orders if iso(o["start_time"]) < now and o["cid"]]
    by_market = defaultdict(list)
    for o in due:
        by_market[o["cid"]].append(o)

    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=30) as client:
        cids = list(by_market)
        got = await asyncio.gather(*(trades(client, sem, c, min(iso(o["taken_at"]).timestamp() for o in by_market[c]))
                                     for c in cids))

    checked, failed = [], 0
    with connect() as conn:
        for cid, market_trades in zip(cids, got):
            if market_trades is None:
                failed += len(by_market[cid])
                continue  # retried on the next run
            for o in by_market[cid]:
                traded, filled = fill(o, market_trades)
                status = "filled" if filled >= o["contracts"] - EPS else "partial" if filled > EPS else "unfilled"
                conn.execute("UPDATE maker_orders SET status = ?, filled = ?, traded = ?, checked_at = ?"
                             " WHERE strategy = ? AND market_id = ?",
                             (status, filled, traded, now.isoformat(), o["strategy"], o["market_id"]))
                if filled > EPS:
                    conn.execute(
                        """INSERT INTO paper_positions (strategy, group_id, opened_at, event_id, market_id, question,
                           token_id, outcome, contracts, cost, end_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (o["strategy"], uuid.uuid4().hex, o["taken_at"], o["event_id"], o["market_id"], o["question"],
                         o["token_id"], o["outcome"], filled, filled * o["price"], o["end_date"]))
                checked.append({**o, "status": status, "filled": filled})
        conn.commit()
        history = [dict(r) for r in conn.execute(
            "SELECT substr(taken_at, 1, 10) night, status, contracts, filled, price FROM maker_orders WHERE status != 'resting'")]

    print(f"maker orders (v5, v8.1) checked now: {len(checked)} | API failures (retried next run): {failed}"
          f" | still before kick-off: {len(orders) - len(due)}")
    nights = defaultdict(list)
    for h in history:
        nights[h["night"]].append(h)
    print("night       orders  filled  partial  unfilled  contracts filled  $ engaged")
    for night, hs in sorted(nights.items()):
        n = len(hs)
        count = lambda s: sum(h["status"] == s for h in hs)
        share = sum(h["filled"] or 0 for h in hs) / sum(h["contracts"] for h in hs)
        print(f"{night}  {n:6d}  {count('filled'):6d}  {count('partial'):7d}  {count('unfilled'):8d}"
              f"  {share:16.0%}  {sum((h['filled'] or 0) * h['price'] for h in hs):9.0f}")


if __name__ == "__main__":
    asyncio.run(main())
