import asyncio
from datetime import datetime, timezone

from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.parser import normalize_market
from app.database.sqlite import DB_PATH, connect, upsert_markets


async def collect() -> None:
    async with PolymarketClient() as client:
        print("Connecting to Polymarket...")
        raw_markets = await client.get_active_markets(min_volume=1)

    markets = [normalize_market(m) for m in raw_markets]
    collected_at = datetime.now(timezone.utc).isoformat()

    with connect() as conn:
        upsert_markets(conn, markets, collected_at)

    print(f"Markets collected (volume > 0): {len(markets)} -> {DB_PATH}")


if __name__ == "__main__":
    asyncio.run(collect())
