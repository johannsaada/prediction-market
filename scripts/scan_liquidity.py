"""Measure what a $BUDGET position costs to enter and exit on every token.

Run collect_markets first. Results replace the liquidity_snapshots table, then
the script prints the niche markets a small trader can actually trade.
"""

import asyncio
import sys
from datetime import datetime, timezone

from app.analysis.liquidity import analyze_book
from app.connectors.polymarket.clob import ClobClient
from app.database.sqlite import connect, replace_liquidity

# "Tradable" for a small trader: whole budget fills both ways, and a round
# trip costs at most 5% (fees included). "Niche": volume low enough that big
# firms ignore it.
MAX_ROUND_TRIP_COST = 0.05
NICHE_MAX_VOLUME = 100_000


async def scan(budget: float) -> None:
    with connect() as conn:
        fees = {
            r["token_id"]: r["fee_rate"] or 0.0
            for r in conn.execute(
                "SELECT t.token_id, m.fee_rate FROM tokens t JOIN markets m USING (market_id)"
            )
        }

    print(f"Fetching {len(fees)} order books...")
    async with ClobClient() as clob:
        books = await clob.get_books(list(fees))

    rows = [analyze_book(b, budget, fees.get(b["asset_id"], 0.0)) for b in books]
    taken_at = datetime.now(timezone.utc).isoformat()

    with connect() as conn:
        replace_liquidity(conn, rows, taken_at)
        summary = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(best_ask IS NOT NULL AND best_bid IS NOT NULL) AS two_sided,
                SUM(buy_filled >= 0.999 AND sell_filled >= 0.999) AS fills,
                SUM(buy_filled >= 0.999 AND sell_filled >= 0.999
                    AND round_trip_cost <= ?) AS tradable
            FROM liquidity_snapshots
            """,
            (MAX_ROUND_TRIP_COST,),
        ).fetchone()
        niche = conn.execute(
            """
            SELECT COUNT(*) FROM liquidity_snapshots l
            JOIN tokens t USING (token_id) JOIN markets m USING (market_id)
            WHERE l.buy_filled >= 0.999 AND l.sell_filled >= 0.999
              AND l.round_trip_cost <= ? AND m.volume < ?
              AND l.best_ask BETWEEN 0.05 AND 0.95
            """,
            (MAX_ROUND_TRIP_COST, NICHE_MAX_VOLUME),
        ).fetchone()[0]

    print(f"Books analysed:              {summary['total']}")
    print(f"With buyers and sellers:     {summary['two_sided']}")
    print(f"${budget:.0f} fills in and out:    {summary['fills']}")
    print(f"... round trip <= {MAX_ROUND_TRIP_COST:.0%} (fees incl.): {summary['tradable']}")
    print(f"... niche (volume < ${NICHE_MAX_VOLUME:,}, price 5-95c): {niche}")


if __name__ == "__main__":
    asyncio.run(scan(float(sys.argv[1]) if len(sys.argv) > 1 else 50.0))
