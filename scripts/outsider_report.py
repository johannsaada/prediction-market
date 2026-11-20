"""Strategy C results: how often did tonight's outsiders win?

Settles the markets recorded by snapshot_tonight.py and compares the win
rate of each price bucket with the price paid. One virtual contract per
token, bought at the best ask of its FIRST pre-game snapshot (the price we
would actually have paid), fees included.

Empty books are dropped: an ask more than MAX_SPREAD above the bid (or no
bid at all) is not a price anyone would trade at. Results are given for
all nights together, then night by night (UTC date of the snapshot).
"""

import asyncio
import math
from collections import defaultdict

from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.parser import parse_list
from app.database.sqlite import connect

MAX_SPREAD = 0.10
BUCKETS = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 0.50), (0.50, 0.80), (0.80, 0.95), (0.95, 1.0)]


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% confidence interval of a win rate (works with few bets)."""
    if n == 0:
        return (0.0, 0.0)
    p = wins / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def table(title: str, bets: list[dict]) -> None:
    print(f"\n{title}")
    print("ask (price paid) | bets | events | avg price | won    | 95% interval   | P&L/contract | ROI")
    for lo, hi in BUCKETS:
        b = [x for x in bets if lo <= x["best_ask"] < hi]
        if not b:
            continue
        n, wins = len(b), sum(x["won"] for x in b)
        cost = sum(x["best_ask"] + x["fee_rate"] * x["best_ask"] * (1 - x["best_ask"]) for x in b)
        lo_ci, hi_ci = wilson(wins, n)
        print(
            f"{lo:4.2f}-{hi:4.2f}        | {n:4d} | {len({x['event_id'] for x in b}):6d} |"
            f" {sum(x['best_ask'] for x in b) / n:9.3f} | {wins / n:6.1%} |"
            f" {lo_ci:5.1%} - {hi_ci:5.1%} | {(wins - cost) / n:+12.3f} | {(wins - cost) / cost:+.1%}"
        )


async def report() -> None:
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(
            """
            SELECT s.* FROM outsider_snapshots s
            JOIN (SELECT token_id, MIN(taken_at) AS first FROM outsider_snapshots
                  WHERE hours_to_end > 0 AND best_ask IS NOT NULL GROUP BY token_id) f
              ON f.token_id = s.token_id AND f.first = s.taken_at
            """
        )]
        in_play = [dict(r) for r in conn.execute(
            """
            SELECT s.* FROM outsider_snapshots s
            JOIN (SELECT token_id, MIN(taken_at) AS first FROM outsider_snapshots
                  WHERE hours_to_end <= 0 AND best_ask IS NOT NULL GROUP BY token_id) f
              ON f.token_id = s.token_id AND f.first = s.taken_at
            WHERE s.token_id NOT IN (SELECT token_id FROM outsider_snapshots WHERE hours_to_end > 0)
            """
        )]

    market_ids = sorted({r["market_id"] for r in rows + in_play})
    async with PolymarketClient() as gamma:
        closed = await gamma.get_closed_markets(market_ids)

    # Final payout per (market, outcome); markets voided at 50/50 are dropped.
    final: dict[tuple[str, str], int] = {}
    for m in closed:
        prices = parse_list(m.get("outcomePrices"))
        outcomes = parse_list(m.get("outcomes"))
        if {str(p) for p in prices} != {"0", "1"}:
            continue
        for outcome, price in zip(outcomes, prices):
            final[(str(m["id"]), str(outcome))] = int(str(price) == "1")

    def settled(bets: list[dict]) -> list[dict]:
        return [{**b, "won": final[(b["market_id"], b["outcome"])], "fee_rate": b["fee_rate"] or 0.0}
                for b in bets if (b["market_id"], b["outcome"]) in final]

    real = lambda b: b["best_bid"] is not None and b["best_ask"] - b["best_bid"] <= MAX_SPREAD
    empty = sum(1 for b in rows + in_play if not real(b))
    pre, live = settled([b for b in rows if real(b)]), settled([b for b in in_play if real(b)])
    print(f"Pre-game bets recorded: {len(rows)} | empty books dropped: {empty} | resolved: {len(pre)}")
    table("PRE-GAME, ALL NIGHTS (first snapshot before the end date)", pre)
    for night in sorted({b["taken_at"][:10] for b in pre}):
        table(f"PRE-GAME, night of {night}", [b for b in pre if b["taken_at"][:10] == night])
    table("IN-PLAY / AFTER END DATE (first seen after the end date)", live)

    by_league: dict[str, list[dict]] = defaultdict(list)
    for b in pre:
        if 0.05 <= b["best_ask"] < 0.20:
            by_league[(b["event_slug"] or "?").split("-")[0]].append(b)
    print("\nOUTSIDERS 5-20c BY LEAGUE (pre-game)")
    for league, b in sorted(by_league.items(), key=lambda kv: -len(kv[1])):
        wins = sum(x["won"] for x in b)
        print(f"  {league:10s} {len(b):4d} bets | won {wins / len(b):6.1%} | avg price {sum(x['best_ask'] for x in b) / len(b):.3f}")


if __name__ == "__main__":
    asyncio.run(report())
