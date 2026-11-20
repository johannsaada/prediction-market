"""Information only: buy at our price, sell a few cents higher before kick-off.

For every v3 pick: a buy order rests at the best bid of the pick (no fee).
It fills when the price later trades through it (mid <= bid - FILL_MARGIN).
Once filled, a sell order rests at bid + k cents; it fills when the price
later reaches bid + k + FILL_MARGIN before kick-off. Not sold: the bet is
held to the result. Queue position is ignored (a little optimistic).
Prices: Polymarket /prices-history, a point every ~10 minutes.
"""

import asyncio
from collections import defaultdict

from app.connectors.polymarket.clob import ClobClient
from scripts.clv import FILL_MARGIN, ratio_ci
from scripts.ranking import load
from scripts.sports_predict import STAKE, iso

STEPS = (0.01, 0.02, 0.03, 0.05)


async def series(pairs: list[tuple[str, str, str]]) -> dict[tuple[str, str], list[dict]]:
    out = {}

    async def one(cl: ClobClient, tok: str, taken: str, start: str) -> None:
        t0, t1 = int(iso(taken).timestamp()), int(iso(start).timestamp())
        async with cl.semaphore:
            for _ in range(3):
                try:
                    r = await cl.client.get("/prices-history", params={"market": tok, "startTs": t0, "endTs": t1, "fidelity": 1})
                    if r.status_code == 200:
                        out[(tok, taken)] = [x for x in r.json().get("history", []) if t0 <= x["t"] < t1]
                    return
                except Exception:
                    await asyncio.sleep(2)

    async with ClobClient(concurrency=16) as cl:
        await asyncio.gather(*(one(cl, *p) for p in pairs))
    return out


async def main() -> None:
    rows = [r for r in load() if r["strategy"] == "sports_v3" and r["best_bid"]]
    hist = await series(sorted({(r["token_id"], r["opened_at"], r["start_time"]) for r in rows}))
    results = {k: [] for k in ("hold", *STEPS)}
    for r in rows:
        h = hist.get((r["token_id"], r["opened_at"]))
        if not h:
            continue
        L = r["best_bid"]
        fill = next((i for i, x in enumerate(h) if x["p"] <= L - FILL_MARGIN), None)
        if fill is None:
            continue
        contracts = STAKE / L
        held = contracts * r["won"] - STAKE
        results["hold"].append({**r, "res": held, "sold": False})
        for k in STEPS:
            sold = any(x["p"] >= L + k + FILL_MARGIN for x in h[fill + 1:])
            results[k].append({**r, "res": contracts * (L + k) - STAKE if sold else held, "sold": sold})

    n_all = len(rows)
    print(f"v3 picks with a bid: {n_all} | buy orders filled: {len(results['hold'])}")
    print(f"{'stratégie':38s} revendus   gain total   rendement (intervalle 95%)")
    for k, res in results.items():
        roi, lo, hi = ratio_ci(res, lambda r: r["res"], lambda r: STAKE)
        name = "garder jusqu'au résultat" if k == "hold" else f"revendre à +{k * 100:.0f} ct(s), sinon garder"
        sold = sum(r["sold"] for r in res) / len(res)
        print(f"{name:38s} {sold:7.0%}   {sum(r['res'] for r in res):+9.0f} $   {roi:+6.1%} ({lo:+6.1%} à {hi:+6.1%})")
    by_night = defaultdict(list)
    for r in results[0.02]:
        by_night[r["opened_at"][:10]].append(r)
    for night, res in sorted(by_night.items()):
        roi, lo, hi = ratio_ci(res, lambda r: r["res"], lambda r: STAKE)
        print(f"  revendre à +2 cts, nuit {night}: {len(res)} ordres, revendus {sum(r['sold'] for r in res) / len(res):.0%},"
              f" rendement {roi:+.1%} ({lo:+.1%} à {hi:+.1%})")


if __name__ == "__main__":
    asyncio.run(main())
