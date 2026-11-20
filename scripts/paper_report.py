"""Settle resolved paper positions and print the portfolio."""

import asyncio
from datetime import datetime, timezone

from app.connectors.polymarket.client import PolymarketClient
from app.database.sqlite import connect
from app.paper.portfolio import STARTING_CASH, cash, open_market_ids, settle


async def report() -> None:
    with connect() as conn:
        market_ids = open_market_ids(conn)

    if market_ids:
        async with PolymarketClient() as gamma:
            closed = await gamma.get_closed_markets(market_ids)
        with connect() as conn:
            settled = settle(conn, closed, datetime.now(timezone.utc).isoformat())
        print(f"Positions settled this run: {settled}")

    with connect() as conn:
        groups = conn.execute(
            """
            SELECT strategy, group_id, MIN(opened_at) AS opened_at, event_id,
                   COUNT(*) AS legs, SUM(cost) AS cost,
                   SUM(status = 'open') AS still_open,
                   MIN(contracts) * (CASE WHEN MIN(outcome) = 'YES' THEN 1 ELSE COUNT(*) - 1 END) AS expected_payout,
                   SUM(COALESCE(pnl, 0)) AS realized,
                   MAX(end_date) AS end_date
            FROM paper_positions WHERE strategy = 'negrisk_arb' GROUP BY group_id ORDER BY opened_at
            """
        ).fetchall()
        current_cash = cash(conn, "negrisk_arb")

    open_groups = [g for g in groups if g["still_open"]]
    locked = sum(g["expected_payout"] - g["cost"] for g in open_groups)
    realized = sum(g["realized"] for g in groups if not g["still_open"])

    print(f"Starting cash:           ${STARTING_CASH:,.2f}")
    print(f"Cash now:                ${current_cash:,.2f}")
    print(f"Open baskets:            {len(open_groups)} (locked-in profit ${locked:,.2f})")
    print(f"Closed baskets:          {len(groups) - len(open_groups)} (realized P&L ${realized:,.2f})")
    for g in open_groups[-15:]:
        print(
            f"- {g['strategy']} event {g['event_id']} | {g['legs']} legs"
            f" | cost ${g['cost']:.2f} -> ${g['expected_payout']:.2f} | ends {(g['end_date'] or '?')[:10]}"
        )


if __name__ == "__main__":
    asyncio.run(report())
