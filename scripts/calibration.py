"""Are Polymarket prices right? Test on markets that already resolved.

For recently resolved markets, take the YES price HOURS_BEFORE closing and
compare it with what actually happened. If, say, 10c contracts win only 5%
of the time, buying NO on them is a positive-expectancy strategy (to be
confirmed after fees).
"""

import asyncio
import csv
import sys
from datetime import datetime
from pathlib import Path

from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.clob import ClobClient
from app.connectors.polymarket.parser import fee_rate, parse_list

BUCKETS = [0, 0.02, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95, 0.98, 1.0001]
OUTPUT = Path("data/calibration.csv")


def price_at(history: list[dict], ts: float) -> float | None:
    """Last price at or before `ts`; None if the market did not exist yet."""
    before = [h for h in history if h["t"] <= ts]
    return float(before[-1]["p"]) if before else None


async def run(hours_before: float, pages: int) -> None:
    async with PolymarketClient() as gamma:
        markets = await gamma.get_resolved_markets(min_volume=1000, max_pages=pages)

    samples = []
    for m in markets:
        prices = parse_list(m.get("outcomePrices"))
        tokens = parse_list(m.get("clobTokenIds"))
        if len(prices) != 2 or len(tokens) != 2 or str(prices[0]) not in ("0", "1") or not m.get("closedTime"):
            continue  # skip unresolved, voided or 50/50 resolutions
        closed = datetime.fromisoformat(m["closedTime"].replace(" ", "T").replace("+00", "+00:00"))
        try:
            end = datetime.fromisoformat(m["endDate"].replace("Z", "+00:00"))
        except (KeyError, AttributeError, ValueError):
            continue
        # Time from the SCHEDULED end date: the actual closing time is only known
        # afterwards (YES markets often close early), so using it is look-ahead bias.
        target = end.timestamp() - hours_before * 3600
        if closed.timestamp() <= target:
            continue  # already over at the time we would have traded
        samples.append({
            "market_id": m["id"],
            "event_id": str((m.get("events") or [{}])[0].get("id")),
            "question": m["question"],
            "yes_token": str(tokens[0]),
            "won": int(str(prices[0]) == "1"),
            "target_ts": target,
            "fee_rate": fee_rate(m),
        })

    print(f"Resolved markets: {len(samples)}. Fetching price histories...")
    async with ClobClient(concurrency=8) as clob:
        histories = await asyncio.gather(
            *(clob.get_price_history(s["yes_token"]) for s in samples), return_exceptions=True
        )

    rows = []
    for s, h in zip(samples, histories):
        if isinstance(h, Exception):
            continue
        p = price_at(h, s["target_ts"])
        if p is not None:
            rows.append({**s, "price": p})

    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["market_id", "question", "price", "won", "fee_rate"])
        writer.writeheader()
        writer.writerows({k: r[k] for k in writer.fieldnames} for r in rows)

    print(f"Markets with a price {hours_before:.0f}h before closing: {len(rows)} -> {OUTPUT}\n")
    print("Markets of one event are correlated: 'events' is the honest sample size.")
    print("YES price    | markets | events | avg price | won YES | edge buy YES | edge buy NO  (per $1, fees incl.)")
    for lo, hi in zip(BUCKETS, BUCKETS[1:]):
        b = [r for r in rows if lo <= r["price"] < hi]
        if not b:
            continue
        n = len(b)
        events = len({r["event_id"] for r in b})
        avg_p = sum(r["price"] for r in b) / n
        won = sum(r["won"] for r in b) / n
        fee = sum(r["fee_rate"] * r["price"] * (1 - r["price"]) for r in b) / n
        # Expected profit per contract, as a fraction of the dollars spent.
        edge_yes = (won - avg_p - fee) / (avg_p + fee)
        edge_no = ((1 - won) - (1 - avg_p) - fee) / ((1 - avg_p) + fee)
        print(
            f"{lo:4.2f}-{min(hi, 1):4.2f}    | {n:7d} | {events:6d} | {avg_p:9.3f} | {won:7.1%} |"
            f" {edge_yes:+11.1%} | {edge_no:+11.1%}"
        )


if __name__ == "__main__":
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 24
    pages = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    asyncio.run(run(hours, pages))
