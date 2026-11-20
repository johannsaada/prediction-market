import json
from typing import Any


def parse_list(value: Any) -> list:
    """Gamma returns arrays as JSON strings (e.g. '["Yes", "No"]')."""
    if isinstance(value, list):
        return value

    if isinstance(value, str):
        try:
            result = json.loads(value)
            return result if isinstance(result, list) else []
        except json.JSONDecodeError:
            return []

    return []


def to_float(value: Any) -> float | None:
    """Gamma returns volume/liquidity/prices as strings."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fee_rate(raw: dict) -> float:
    """Taker fee rate: fee = contracts * rate * p * (1 - p). Makers pay nothing."""
    if not raw.get("feesEnabled"):
        return 0.0
    return to_float((raw.get("feeSchedule") or {}).get("rate")) or 0.0


def normalize_market(raw: dict) -> dict:
    outcomes = parse_list(raw.get("outcomes"))
    prices = parse_list(raw.get("outcomePrices"))
    token_ids = parse_list(raw.get("clobTokenIds"))

    tokens = [
        {
            "outcome": str(outcome),
            "token_id": str(token_ids[i]) if i < len(token_ids) else None,
            "price": to_float(prices[i]) if i < len(prices) else None,
        }
        for i, outcome in enumerate(outcomes)
    ]
    # Markets of the same event are logically linked (combinatorial arbitrage).
    event = (raw.get("events") or [{}])[0]

    return {
        "fee_rate": fee_rate(raw),
        "source": "polymarket",
        "market_id": str(raw.get("id", "")),
        "condition_id": raw.get("conditionId"),
        "question": raw.get("question"),
        "slug": raw.get("slug"),
        "description": raw.get("description"),
        "event_id": str(event["id"]) if event.get("id") else None,
        "event_slug": event.get("slug"),
        "neg_risk": bool(raw.get("negRisk")),
        "active": raw.get("active"),
        "closed": raw.get("closed"),
        "end_date": raw.get("endDate"),
        "volume": to_float(raw.get("volume")),
        "liquidity": to_float(raw.get("liquidity")),
        # Indicative top of book from Gamma; executable depth needs the CLOB API.
        "best_bid": to_float(raw.get("bestBid")),
        "best_ask": to_float(raw.get("bestAsk")),
        "tokens": tokens,
    }
