from typing import Any

import httpx


class PolymarketClient:
    """Read-only client for the Polymarket Gamma API (market discovery)."""

    BASE_URL = "https://gamma-api.polymarket.com"

    def __init__(self, timeout: float = 20.0):
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=timeout,
            headers={
                "Accept": "application/json",
                "User-Agent": "PredictionMarketIntelligence/0.1",
            },
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def get_active_markets(
        self, min_volume: float = 1, max_pages: int | None = None
    ) -> list[dict[str, Any]]:
        """Fetch active markets with cursor pagination.

        Gamma caps pages at 100 markets and rejects offset > 2100 on /markets,
        so /markets/keyset is the only way to get the full list (100k+).
        min_volume is filtered server-side: ~90% of markets have never traded.
        """
        markets: list[dict[str, Any]] = []
        cursor: str | None = None
        page = 0

        while max_pages is None or page < max_pages:
            params: dict[str, Any] = {
                "active": "true",
                "closed": "false",
                "limit": 100,
                "volume_num_min": min_volume,
            }
            if cursor:
                params["after_cursor"] = cursor

            response = await self.client.get("/markets/keyset", params=params)
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, dict) or not isinstance(data.get("markets"), list):
                raise ValueError("Unexpected Gamma API response")

            markets.extend(data["markets"])
            page += 1
            cursor = data.get("next_cursor")

            if not cursor or not data["markets"]:
                break

        return markets

    async def _get_by_ids(
        self, path: str, ids: list[str], extra: list[tuple[str, str]], batch: int = 50
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for i in range(0, len(ids), batch):
            params = [("id", x) for x in ids[i : i + batch]] + extra
            params.append(("limit", str(batch * 2)))
            response = await self.client.get(path, params=params)
            response.raise_for_status()
            results.extend(response.json())
        return results

    async def get_events_ending(self, start: str, end: str) -> list[dict[str, Any]]:
        """Open events whose end date is between start and end (ISO, UTC).

        For a sports game the end date is the kick-off: this finds the games of
        the next hours in a few calls, without collecting every market first.
        """
        events: list[dict[str, Any]] = []
        while True:
            response = await self.client.get("/events", params={
                "closed": "false", "end_date_min": start, "end_date_max": end,
                "limit": 100, "offset": len(events)})
            response.raise_for_status()
            page = response.json()
            events.extend(page)
            if len(page) < 100:
                return events

    async def get_events(self, event_ids: list[str]) -> list[dict[str, Any]]:
        """Full events, including every outcome market (even never traded)."""
        return await self._get_by_ids("/events", event_ids, [])

    async def get_closed_markets(self, market_ids: list[str]) -> list[dict[str, Any]]:
        """Only the given markets that are closed (Gamma hides closed by default)."""
        return await self._get_by_ids("/markets", market_ids, [("closed", "true")])

    async def get_resolved_markets(
        self, min_volume: float = 1000, max_pages: int = 30
    ) -> list[dict[str, Any]]:
        """Most recently closed markets, newest first."""
        markets: list[dict[str, Any]] = []
        cursor: str | None = None
        for _ in range(max_pages):
            params: dict[str, Any] = {
                "closed": "true",
                "limit": 100,
                "volume_num_min": min_volume,
                "order": "closedTime",
                "ascending": "false",
            }
            if cursor:
                params["after_cursor"] = cursor
            response = await self.client.get("/markets/keyset", params=params)
            response.raise_for_status()
            data = response.json()
            markets.extend(data["markets"])
            cursor = data.get("next_cursor")
            if not cursor:
                break
        return markets

    async def get_market(self, market_id: str) -> dict[str, Any]:
        response = await self.client.get(f"/markets/{market_id}")
        response.raise_for_status()
        return response.json()

    async def __aenter__(self) -> "PolymarketClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()
