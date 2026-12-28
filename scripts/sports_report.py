"""Results of "sports_all": one pick per game market, $10 flat, model quality.

- Pick accuracy: how often the outcome our model found more likely won,
  overall, by sport and by market type.
- P&L of the flat $10 picks, and of the "value" subset (picks bought at least
  3c below our probability).
- Brier score (lower = better) of our model vs the Polymarket price, on
  the first pre-game prediction of every market.
Every section is printed for models v2 ("sports_all"), v3 ("sports_v3"), v4 ("sports_v4"), v5 ("sports_v5", v4 picks bought with resting orders)
v6 ("sports_v6", v4 refitted per bet type) and v7 ("sports_v7", v6 on books of 2c or less), v8 ("sports_v8", v7 in the last 75 minutes before kick-off), v9 ("sports_v9", side markets mispriced against the main market), v9.5 ("sports_v95", v9 after fees, only if the ask holds $10), v9.6 / v9.7 / v9.8 ("sports_v96" / "sports_v97" / "sports_v98", v9 if the ask holds $10 / the same without 10-30 c / v9 without 10-30 c),
for all nights together and night by night. Empty books (ask more than
NO_SELLER above our probability) are left out of the P&L, as in the HTML.
The Brier score is also given on tight books only (spread <= TIGHT): on a
wider book the mid is not a price anyone trades at, so beating it means little.
"""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone

from app.connectors.polymarket.client import PolymarketClient
from app.connectors.polymarket.parser import parse_list
from app.database.sqlite import connect
from app.analysis.bets import FULL_10_ONLY, full_10
from app.paper.portfolio import settle
from scripts.export_predictions import night_of

# The versions shown (the others stopped on 29 Nov); each counts only the bets where the whole $10 was on sale.
STRATEGIES = {"sports_v4": "p_v4", "sports_v7": "p_v6", "sports_v8": "p_v6", "sports_v81": "p_v6", "sports_v71": "p_v6", "sports_v82": "p_v6", "sports_v83": "p_v6", "sports_v84": "p_v6", "sports_v831": "p_v6", "sports_v832": "p_model", "sports_v11": "p_model", "sports_v111": "p_model", "sports_v83k": "p_v6", "sports_v72": "p_v6", "sports_v9": "p_model",
              "sports_v96": "p_model", "sports_v97": "p_model", "sports_v99": "p_model", "sports_v991": "p_model"}
VALUE_EDGE = 0.03
NO_SELLER = 0.25
TIGHT = 0.10


def line(name: str, rows: list[dict]) -> str:
    n = len(rows)
    won = sum(r["won"] for r in rows)
    staked = sum(r["cost"] for r in rows)
    pnl = sum(r["pnl"] for r in rows)
    exp = sum(r["p_model"] for r in rows) / n
    return (f"{name:28s} {n:5d} | won {won / n:6.1%} (model expected {exp:6.1%})"
            f" | P&L ${pnl:+9.2f} ({pnl / staked:+6.1%})")


async def report() -> None:
    with connect() as conn:
        market_ids = [r[0] for r in conn.execute(
            f"SELECT DISTINCT market_id FROM paper_positions WHERE strategy IN ({','.join('?' * len(STRATEGIES))})",
            tuple(STRATEGIES))]

    async with PolymarketClient() as gamma:
        closed = await gamma.get_closed_markets(market_ids)

    final = {}
    for m in closed:
        prices = parse_list(m.get("outcomePrices"))
        if {str(p) for p in prices} == {"0", "1"}:
            final[str(m["id"])] = [int(str(p) == "1") for p in prices]

    with connect() as conn:
        columns = {r[1] for r in conn.execute("PRAGMA table_info(predictions)")}
        for col in ("p_v3", "p_pin", "p_v4", "p_v6"):
            if col not in columns:
                conn.execute(f"ALTER TABLE predictions ADD COLUMN {col} REAL")
        # Without it the "first prediction of every market" query below takes over 30 minutes.
        conn.execute("CREATE INDEX IF NOT EXISTS idx_predictions_market ON predictions(market_id, taken_at)")
        settle(conn, closed, datetime.now(timezone.utc).isoformat())
        picks = [dict(r) for r in conn.execute(
            f"""
            SELECT pp.*, pr.p_model, pr.p_v3, pr.p_v4, pr.p_v6, pr.market_type, pr.event_slug, pr.best_ask, pr.best_bid, pr.ask_size,
                   CASE pp.strategy WHEN 'sports_v5' THEN pp.cost / pp.contracts ELSE pr.cost END AS unit_cost
            FROM paper_positions pp
            JOIN predictions pr ON pr.token_id = pp.token_id AND pr.taken_at = pp.opened_at
            WHERE pp.strategy IN ({','.join('?' * len(STRATEGIES))})
            """, tuple(STRATEGIES))]
        first = [dict(r) for r in conn.execute(
            """
            SELECT p.* FROM predictions p
            JOIN (SELECT market_id, MIN(taken_at) t FROM predictions GROUP BY market_id) f
              ON f.market_id = p.market_id AND f.t = p.taken_at
            WHERE p.token_index = 0
            """)]

    nights = sorted({night_of(p["opened_at"]) for p in picks})
    for strategy, col in STRATEGIES.items():
        for night in [None] + (nights if len(nights) > 1 else []):
            rows = [{**p, "p_model": p[col]} for p in picks if p["strategy"] == strategy and p[col] is not None
                    and (night is None or night_of(p["opened_at"]) == night)]
            print(f"\n========== {strategy} | {'all nights' if night is None else 'night of ' + night} ==========")
            section(rows)

    scored = [(r, final[r["market_id"]][0]) for r in first
              if r["market_id"] in final and r["best_ask"] is not None and r["best_bid"] is not None]
    for night in [None] + nights:
        for books, keep in (("all books", lambda r: True), (f"tight books (spread <= {TIGHT:.2f})",
                                                             lambda r: r["best_ask"] - r["best_bid"] <= TIGHT)):
            sc = [(r, y) for r, y in scored if (night is None or r["taken_at"][:10] == night) and keep(r)]
            if not sc:
                continue
            brier = lambda col: sum((r[col] - y) ** 2 for r, y in sc) / len(sc)
            mid = sum(((r["best_ask"] + r["best_bid"]) / 2 - y) ** 2 for r, y in sc) / len(sc)
            extra = ""
            for name, col in (("v3", "p_v3"), ("v4", "p_v4"), ("v6", "p_v6")):
                sub = [(r, y) for r, y in sc if r[col] is not None]
                if sub:
                    extra += f" | {name} {sum((r[col] - y) ** 2 for r, y in sub) / len(sub):.4f} ({len(sub)} markets)"
            print(f"\nBrier, {'all nights' if night is None else night}, {books}, {len(sc)} markets (lower = better):"
                  f" v2 {brier('p_model'):.4f} | Polymarket mid {mid:.4f}" + extra)


def section(picks: list[dict]) -> None:
    done = [{**p, "won": int(p["pnl"] > 0), "edge": p["p_model"] - p["unit_cost"]} for p in picks if p["status"] == "closed"]
    # Cancelled games resolve 50/50: neither a win nor a loss for the model.
    void = [p for p in done if 0.001 < p["payout"] < p["contracts"] - 0.001]
    real = [p for p in done if p["best_ask"] - p["p_model"] <= NO_SELLER and p not in void]
    full = [p for p in real if p["strategy"] not in FULL_10_ONLY or full_10(p)]
    print(f"Picks: {len(picks)} | settled: {len(done)} | still open: {len(picks) - len(done)}"
          f" | voided (refunded 50/50): {len(void)} (${sum(p['pnl'] for p in void):+.2f})"
          f" | empty books left out: {len(done) - len(real) - len(void)}"
          + (f" | without the whole $10 on sale, left out: {len(real) - len(full)}" if len(full) < len(real) else ""))
    done = full
    if not done:
        return

    print(line("ALL PICKS", done))
    value = [p for p in done if p["edge"] >= VALUE_EDGE]
    if value:
        print(line(f"VALUE (edge >= {VALUE_EDGE:.0%})", value))

    by_sport, by_type = defaultdict(list), defaultdict(list)
    for p in done:
        by_sport[(p["event_slug"] or "?").split("-")[0]].append(p)
        by_type[p["market_type"] or "?"].append(p)
    print("BY LEAGUE")
    for k, rows in sorted(by_sport.items(), key=lambda kv: -len(kv[1])):
        print("  " + line(k, rows))
    print("BY MARKET TYPE")
    for k, rows in sorted(by_type.items(), key=lambda kv: -len(kv[1])):
        if len(rows) >= 5:
            print("  " + line(k, rows))


if __name__ == "__main__":
    asyncio.run(report())
