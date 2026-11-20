import asyncio
from typing import Any

import httpx


class ClobClient:
    """Read-only client for the Polymarket CLOB API (order books)."""

    BASE_URL = "https://clob.polymarket.com"
    BATCH_SIZE = 500  # POST /books rejects 1000 with "Payload exceeds the limit"

    def __init__(self, timeout: float = 60.0, concurrency: int = 4):
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=timeout,
            headers={"User-Agent": "PredictionMarketIntelligence/0.1"},
        )
        self.semaphore = asyncio.Semaphore(concurrency)

    async def close(self) -> None:
        await self.client.aclose()

    async def _get_batch(self, token_ids: list[str]) -> list[dict[str, Any]]:
        async with self.semaphore:
            response = await self.client.post(
                "/books", json=[{"token_id": t} for t in token_ids]
            )
            response.raise_for_status()
            return response.json()

    async def get_books(self, token_ids: list[str]) -> list[dict[str, Any]]:
        batches = [
            token_ids[i : i + self.BATCH_SIZE]
            for i in range(0, len(token_ids), self.BATCH_SIZE)
        ]
        results = await asyncio.gather(*(self._get_batch(b) for b in batches))
        return [book for batch in results for book in batch]

    async def get_price_history(self, token_id: str, fidelity: int = 60) -> list[dict]:
        """[{t: unix seconds, p: price}], one point per `fidelity` minutes."""
        async with self.semaphore:
            response = await self.client.get(
                "/prices-history",
                params={"market": token_id, "interval": "max", "fidelity": fidelity},
            )
            response.raise_for_status()
            return response.json().get("history", [])

    async def __aenter__(self) -> "ClobClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()
