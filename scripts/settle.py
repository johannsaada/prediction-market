"""Settle the open bets whose market has resolved, without writing any report.

Run by every hourly and evening run, so the bets of the day count within the hour (on Sunday 29 Nov the
v8 bets of the day waited for Monday's morning run). The morning run still settles in sports_report.
"""

import asyncio
from datetime import datetime, timezone

from app.analysis.bets import VERSIONS
from app.connectors.polymarket.client import PolymarketClient
from app.database.sqlite import connect
from app.paper.portfolio import settle


async def main() -> None:
    with connect() as conn:
        ids = [r[0] for r in conn.execute(
            f"SELECT DISTINCT market_id FROM paper_positions WHERE status = 'open' AND strategy IN ({','.join('?' * len(VERSIONS))})",
            tuple(VERSIONS))]
    async with PolymarketClient() as gamma:
        closed = await gamma.get_closed_markets(ids) if ids else []
    with connect() as conn:
        n = settle(conn, closed, datetime.now(timezone.utc).isoformat())
    print(f"{len(ids)} markets with open bets, {len(closed)} closed, {n} bets settled")


if __name__ == "__main__":
    asyncio.run(main())
