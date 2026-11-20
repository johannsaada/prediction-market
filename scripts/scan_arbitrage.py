"""Find neg-risk arbitrages and open them in the paper portfolio.

Candidates are the neg-risk events in the database. Each one is re-fetched
in full from Gamma (so outcomes that never traded are not missed), then
priced on fresh CLOB order books.
"""

import asyncio
import sys
from datetime import datetime, timezone

from app.analysis.negrisk import event_tokens, find_arbitrage
from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.clob import ClobClient
from app.database.sqlite import connect
from app.paper.portfolio import cash, open_basket

STRATEGY = "negrisk_arb"
# Below this, the profit does not justify the execution risk of N orders.
MIN_PROFIT = 0.10
MIN_ROI = 0.005


def annualized(opportunity: dict) -> float:
    """Capital is locked until resolution: 3% over 2 years is worse than a bank."""
    try:
        end = datetime.fromisoformat(opportunity["end_date"].replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return float("nan")
    days = max((end - datetime.now(timezone.utc)).days, 1)
    return (1 + opportunity["roi"]) ** (365 / days) - 1


async def scan(budget: float) -> None:
    with connect() as conn:
        event_ids = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT event_id FROM markets WHERE neg_risk = 1 AND event_id IS NOT NULL"
            )
        ]

    print(f"Fetching {len(event_ids)} neg-risk events...")
    async with PolymarketClient() as gamma:
        events = await gamma.get_events(event_ids)

    tokens = sorted({t for e in events for t in event_tokens(e)})
    print(f"Fetching {len(tokens)} order books...")
    async with ClobClient() as clob:
        books = {b["asset_id"]: b for b in await clob.get_books(tokens)}

    found_at = datetime.now(timezone.utc).isoformat()
    opportunities = [
        o
        for e in events
        for o in find_arbitrage(e, books, budget)
        if o["profit"] >= MIN_PROFIT and o["roi"] >= MIN_ROI
    ]
    opportunities.sort(key=lambda o: o["roi"], reverse=True)

    opened = 0
    with connect() as conn:
        conn.executemany(
            """
            INSERT INTO arb_opportunities (
                found_at, strategy, event_id, event_slug, side, legs, baskets,
                cost, profit, roi, end_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (found_at, STRATEGY, o["event_id"], o["event_slug"], o["side"],
                 len(o["legs"]), o["baskets"], o["cost"], o["profit"], o["roi"],
                 o["end_date"])
                for o in opportunities
            ],
        )
        conn.commit()
        for o in opportunities:
            opened += open_basket(conn, STRATEGY, o, found_at)
        remaining = cash(conn, STRATEGY)

    print(f"Arbitrages (profit >= ${MIN_PROFIT}, ROI >= {MIN_ROI:.1%}): {len(opportunities)}")
    for o in opportunities[:15]:
        print(
            f"- {o['event_slug'][:60]} | {o['side']} x{len(o['legs'])}"
            f" | cost ${o['cost']:.2f} -> payout ${o['payout']:.2f}"
            f" | profit ${o['profit']:.2f} ({o['roi']:.1%}, {annualized(o):.1%}/yr)"
            f" | ends {(o['end_date'] or '?')[:10]}"
        )
    print(f"Paper baskets opened: {opened} | paper cash left: ${remaining:.2f}")


if __name__ == "__main__":
    asyncio.run(scan(float(sys.argv[1]) if len(sys.argv) > 1 else 50.0))
