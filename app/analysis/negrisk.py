"""Arbitrage inside a Polymarket multi-outcome ("neg risk") event.

In a neg-risk event exactly one outcome market resolves YES. So:
- buying 1 YES of every outcome pays exactly $1;
- buying 1 NO of every outcome pays exactly $(N - 1).
If the basket costs less than its payout (taker fees included), the profit is
locked in whatever happens, provided every outcome is in the basket.
"""

from typing import Any

from app.analysis.liquidity import _levels, cost_to_buy
from app.connectors.polymarket.parser import fee_rate, parse_list


def event_legs(event: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Tradable outcome markets of an event, or None if it is unsafe to arbitrage.

    Unsafe: not neg-risk, "augmented" (Polymarket can add outcomes later),
    already decided (an outcome resolved YES), or an outcome is not tradable.
    """
    if not event.get("negRisk") or event.get("negRiskAugmented"):
        return None

    legs = []
    for m in event.get("markets") or []:
        prices = parse_list(m.get("outcomePrices"))
        if m.get("closed"):
            if prices and str(prices[0]) == "1":
                return None  # an outcome already won: the event is over
            continue  # resolved NO: the remaining outcomes still cover everything
        tokens = parse_list(m.get("clobTokenIds"))
        if len(tokens) != 2 or not m.get("acceptingOrders"):
            return None  # an open outcome we cannot buy: the basket would be incomplete
        legs.append(
            {
                "market_id": str(m["id"]),
                "question": m.get("question"),
                "yes_token": str(tokens[0]),
                "no_token": str(tokens[1]),
                "fee_rate": fee_rate(m),
                "end_date": m.get("endDate"),
            }
        )
    return legs if len(legs) >= 2 else None


def best_basket(
    legs: list[dict[str, Any]],
    books: dict[str, dict[str, Any]],
    side: str,
    budget: float,
) -> dict[str, Any] | None:
    """Most profitable number of baskets for `side` ("YES" or "NO") within `budget`."""
    token_key = "yes_token" if side == "YES" else "no_token"
    payout = 1.0 if side == "YES" else float(len(legs) - 1)

    leg_books = []
    for leg in legs:
        book = books.get(leg[token_key])
        if not book or not book.get("asks"):
            return None
        leg_books.append((leg, book))

    min_size = max(float(b.get("min_order_size") or 0) for _, b in leg_books)

    # Profit is piecewise linear in the basket count: it can only change slope
    # at a book level boundary, so those are the only counts worth testing.
    candidates = {min_size}
    for _, book in leg_books:
        depth = 0.0
        for _, size in _levels(book["asks"]):
            depth += size
            candidates.add(depth)

    def basket_costs(k: float) -> list[float | None]:
        return [cost_to_buy(b["asks"], k, leg["fee_rate"]) for leg, b in leg_books]

    best = None
    prev_k = 0.0
    for k in sorted(c for c in candidates if c >= min_size and c > 0):
        costs = basket_costs(k)
        if any(c is None for c in costs):
            break
        total = sum(costs)
        if total > budget:
            # Largest basket count between prev_k and k that fits the budget.
            lo, hi = max(prev_k, min_size), k
            if sum(basket_costs(lo)) > budget:
                break
            for _ in range(50):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if sum(basket_costs(mid)) <= budget else (lo, mid)
            k, costs = lo, basket_costs(lo)
            total = sum(costs)
        prev_k = k
        profit = payout * k - total
        if best is None or profit > best["profit"]:
            best = {
                "side": side,
                "baskets": k,
                "cost": total,
                "payout": payout * k,
                "profit": profit,
                "roi": profit / total,
                "legs": [
                    {**leg, "token_id": leg[token_key], "outcome": side,
                     "contracts": k, "cost": c}
                    for (leg, _), c in zip(leg_books, costs)
                ],
            }
        if total >= budget - 1e-6:
            break
    return best


def find_arbitrage(
    event: dict[str, Any], books: dict[str, dict[str, Any]], budget: float
) -> list[dict[str, Any]]:
    legs = event_legs(event)
    if not legs:
        return []
    found = []
    for side in ("YES", "NO"):
        basket = best_basket(legs, books, side, budget)
        if basket and basket["profit"] > 0:
            found.append(
                {
                    **basket,
                    "event_id": str(event["id"]),
                    "event_slug": event.get("slug"),
                    "end_date": max((l["end_date"] or "" for l in legs), default=None),
                }
            )
    return found


def event_tokens(event: dict[str, Any]) -> list[str]:
    tokens = []
    for m in event.get("markets") or []:
        if not m.get("closed"):
            tokens.extend(str(t) for t in parse_list(m.get("clobTokenIds")))
    return tokens
