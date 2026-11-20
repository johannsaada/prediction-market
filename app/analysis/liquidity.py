"""What a small trader can actually execute on an order book.

Polymarket CLOB books list levels worst-to-best: the best bid and the best
ask are the LAST elements of `bids` and `asks`.

Taker fees (official formula): fee = contracts * fee_rate * p * (1 - p),
paid in USDC on both buys and sells. We always assume we are the taker.
"""

from typing import Any


def _levels(side: list[dict[str, Any]]) -> list[tuple[float, float]]:
    """Return (price, size) pairs sorted best-first."""
    return [(float(l["price"]), float(l["size"])) for l in reversed(side)]


def taker_fee(contracts: float, price: float, fee_rate: float) -> float:
    return contracts * fee_rate * price * (1 - price)


def simulate_buy(
    asks: list[dict[str, Any]], budget: float, fee_rate: float = 0.0
) -> dict[str, float]:
    """Walk the asks spending up to `budget` dollars, fees included."""
    spent = contracts = 0.0
    for price, size in _levels(asks):
        unit_cost = price + fee_rate * price * (1 - price)
        take = min(size, (budget - spent) / unit_cost)
        spent += take * unit_cost
        contracts += take
        if spent >= budget - 1e-9:
            break
    return {
        "spent": spent,
        "contracts": contracts,
        "avg_price": spent / contracts if contracts else 0.0,
        "filled": spent / budget if budget else 0.0,
    }


def cost_to_buy(
    asks: list[dict[str, Any]], contracts: float, fee_rate: float = 0.0
) -> float | None:
    """Dollars (fees included) to buy exactly `contracts`, None if the book is too thin."""
    bought = cost = 0.0
    for price, size in _levels(asks):
        take = min(size, contracts - bought)
        bought += take
        cost += take * price + taker_fee(take, price, fee_rate)
        if bought >= contracts - 1e-9:
            return cost
    return None


def simulate_sell(
    bids: list[dict[str, Any]], contracts: float, fee_rate: float = 0.0
) -> dict[str, float]:
    """Walk the bids selling `contracts` (the exit of a position), net of fees."""
    sold = received = 0.0
    for price, size in _levels(bids):
        take = min(size, contracts - sold)
        sold += take
        received += take * price - taker_fee(take, price, fee_rate)
        if sold >= contracts - 1e-9:
            break
    return {
        "received": received,
        "avg_price": received / sold if sold else 0.0,
        "filled": sold / contracts if contracts else 0.0,
    }


def analyze_book(book: dict[str, Any], budget: float, fee_rate: float = 0.0) -> dict[str, Any]:
    """Cost of a round trip (buy then sell immediately) for `budget` dollars."""
    bids, asks = book.get("bids") or [], book.get("asks") or []
    best_bid = float(bids[-1]["price"]) if bids else None
    best_ask = float(asks[-1]["price"]) if asks else None

    buy = simulate_buy(asks, budget, fee_rate)
    sell = simulate_sell(bids, buy["contracts"], fee_rate)

    return {
        "token_id": book["asset_id"],
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread": best_ask - best_bid if best_bid is not None and best_ask is not None else None,
        "budget": budget,
        "buy_avg_price": buy["avg_price"],
        "buy_filled": buy["filled"],
        "sell_avg_price": sell["avg_price"],
        "sell_filled": sell["filled"],
        # Fraction of the budget lost by buying and selling back right away.
        "round_trip_cost": (
            1 - sell["received"] / buy["spent"] if buy["spent"] else None
        ),
    }
