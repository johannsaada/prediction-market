"""CLV and resting orders: did the market move our way after the pick?

CLV (closing line value) of a pick = the Polymarket price of our outcome just
before kick-off ("closing price") minus the price at the pick. Beating the
closing price again and again is the best sign of a real edge, and it is far
less noisy than the P&L: it does not wait for the result.
- CLV vs price paid: closing price - ask paid (fees included). Positive = we
  bought below where the market ended.
- CLV vs mid: closing price - mid at the pick. Positive = the market moved
  toward our pick (information), whatever the spread we paid.

Resting order (simulation): instead of buying at the ask, post a buy order
at the best bid of the pick, no fee for the maker. Counted as filled if the
price later trades through it (mid at or below bid - FILL_MARGIN) before
kick-off. Queue position is ignored, so the fill rate is a little optimistic;
filled orders are the ones the market went against, which the P&L shows.

Prices come from Polymarket /prices-history (a point every ~10 minutes),
cached in the table clv_prices. Same exclusions as the ranking: cancelled
games and empty books are left out.
"""

import asyncio
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.connectors.polymarket.clob import ClobClient
from app.database.sqlite import connect
from scripts.export_predictions import LEAGUES
from scripts.ranking import MODELS, load
from scripts.sports_predict import STAKE, iso

FILL_MARGIN = 0.005
TIGHT = 0.10  # CLV measured on books with spread <= 10c
MAX_CLOSE_AGE = 3600  # the closing price must be less than 1 h before kick-off
REPORTS = Path("data/reports")
CACHE = """
CREATE TABLE IF NOT EXISTS clv_prices (
    token_id TEXT NOT NULL, taken_at TEXT NOT NULL, close REAL, low REAL, points INTEGER,
    PRIMARY KEY (token_id, taken_at)
);
"""


async def fetch(pairs: list[tuple[str, str, str]]) -> dict[tuple[str, str], tuple]:
    """{(token, taken_at): (closing price, lowest price, points)} between the pick and kick-off."""
    out = {}

    async def one(cl: ClobClient, tok: str, taken: str, start: str) -> None:
        t0, t1 = int(iso(taken).timestamp()), int(iso(start).timestamp())
        async with cl.semaphore:
            for _ in range(3):
                try:
                    r = await cl.client.get("/prices-history", params={"market": tok, "startTs": t0, "endTs": t1, "fidelity": 1})
                    break
                except Exception:
                    await asyncio.sleep(2)
            else:
                return
        if r.status_code != 200:
            return
        h = [x for x in r.json().get("history", []) if t0 <= x["t"] < t1]
        close = h[-1]["p"] if h and t1 - h[-1]["t"] <= MAX_CLOSE_AGE else None
        out[(tok, taken)] = (close, min(x["p"] for x in h) if h else None, len(h))

    async with ClobClient(concurrency=16) as cl:
        await asyncio.gather(*(one(cl, *p) for p in pairs))
    return out


def ratio_ci(rows: list[dict], num, den) -> tuple[float | None, float | None, float | None]:
    """sum(num) / sum(den) with its 95% interval, game by game (bets of one game are linked)."""
    if not rows:
        return None, None, None
    by_game = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        by_game[r["game"]][0] += num(r)
        by_game[r["game"]][1] += den(r)
    total = sum(d for _, d in by_game.values())
    ratio = sum(n for n, _ in by_game.values()) / total
    g = len(by_game)
    if g < 2:
        return ratio, None, None
    var = sum((n - ratio * d) ** 2 for n, d in by_game.values()) / (g - 1)
    half = 1.96 * math.sqrt(var / g) / (total / g)
    return ratio, ratio - half, ratio + half


def summary(rows: list[dict]) -> dict:
    # CLV on tight books only: on a wide book the mid is not a price.
    tight = [r for r in rows if r["close"] is not None and r["best_bid"] is not None and r["best_ask"] - r["best_bid"] <= TIGHT]
    orders = [r for r in rows if r["best_bid"] and r["low"] is not None]
    filled = [r for r in orders if r["low"] <= r["best_bid"] - FILL_MARGIN]
    clv, clv_lo, clv_hi = ratio_ci(tight, lambda r: r["close"] - r["mid0"], lambda r: 1)
    maker, maker_lo, maker_hi = ratio_ci(filled, lambda r: STAKE / r["best_bid"] * r["won"] - STAKE, lambda r: STAKE)
    return {
        "n": len(rows), "games": len({r["game"] for r in rows}), "tight": len(tight),
        "clv_paid": sum(r["close"] - r["unit_cost"] for r in tight) / len(tight) if tight else None,
        "clv_mid": clv, "clv_mid_lo": clv_lo, "clv_mid_hi": clv_hi,
        "beat": sum(r["close"] > r["mid0"] for r in tight) / len(tight) if tight else None,
        "lost": sum(r["close"] < r["mid0"] for r in tight) / len(tight) if tight else None,
        "fill": len(filled) / len(orders) if orders else None, "filled": len(filled),
        "maker_roi": maker, "maker_lo": maker_lo, "maker_hi": maker_hi,
        "taker_roi": sum(r["pnl"] for r in rows) / sum(r["cost"] for r in rows),
    }


def text(model: str, dims: dict) -> str:
    c = lambda x: "  n/a" if x is None else f"{x * 100:+5.2f}"
    p = lambda x: "   n/a" if x is None else f"{x:+6.1%}"
    q = lambda x: "  n/a" if x is None else f"{x:5.0%}"
    lines = [f"\n################ MODEL {model} ################"]
    for dim, segs in dims.items():
        lines.append(f"\n{dim}")
        lines.append(f"  {'segment':34s}  paris matchs | carnets  CLV vs milieu, cts (interv. 95%)  mieux/pire | vs payé |"
                     f" ordre à notre prix: rempli  gain (interv. 95%)       | prix affiché")
        for k, s in segs:
            ci = f"({c(s['clv_mid_lo'])} à {c(s['clv_mid_hi'])})" if s["clv_mid_lo"] is not None else " " * 16
            mci = f"({p(s['maker_lo'])} à {p(s['maker_hi'])})" if s["maker_lo"] is not None else " " * 19
            lines.append(f"  {k[:34]:34s} {s['n']:6d} {s['games']:5d} | {s['tight']:6d}   {c(s['clv_mid'])} {ci}"
                         f"   {q(s['beat'])}/{q(s['lost'])} |  {c(s['clv_paid'])} |"
                         f"   {q(s['fill'])} {s['filled']:5d}  {p(s['maker_roi'])} {mci} |  {p(s['taker_roi'])}")
    return "\n".join(lines)


async def main() -> None:
    now = datetime.now(timezone.utc)
    rows = [r for r in load() if iso(r["start_time"]) < now]
    with connect() as conn:
        conn.executescript(CACHE)
        cached = {(r[0], r[1]): (r[2], r[3], r[4]) for r in conn.execute("SELECT * FROM clv_prices")}
    todo = sorted({(r["token_id"], r["opened_at"], r["start_time"]) for r in rows
                   if (r["token_id"], r["opened_at"]) not in cached})
    print(f"{len(rows)} settled picks, {len(todo)} price histories to fetch ({len(cached)} cached)", flush=True)
    new = await fetch(todo)
    with connect() as conn:
        conn.executemany("INSERT OR REPLACE INTO clv_prices VALUES (?, ?, ?, ?, ?)", [(*k, *v) for k, v in new.items()])
        conn.commit()
    cached.update(new)
    for r in rows:
        r["close"], r["low"], _ = cached.get((r["token_id"], r["opened_at"]), (None, None, 0))
        r["mid0"] = (r["best_ask"] + r["best_bid"]) / 2 if r["best_bid"] is not None else r["best_ask"]
        r["unit_cost"] = r["cost"] / r["contracts"]

    dims = {"Tout": lambda r: "Tous les paris", "Sport": lambda r: r["sport"],
            "Compétition": lambda r: LEAGUES.get(r["league"], r["league"]), "Type de pari": lambda r: r["type"],
            "Nuit": lambda r: r["night"]}
    report = []
    for strategy, name in MODELS.items():
        if strategy == "sports_v5":
            continue  # already bought with resting orders: scripts.maker_fill measures it with real trades
        mine = [r for r in rows if r["strategy"] == strategy]
        if not mine:
            continue
        out = {}
        for dim, key in dims.items():
            seg = defaultdict(list)
            for r in mine:
                seg[key(r)].append(r)
            res = [(k, summary(v)) for k, v in seg.items()]
            res.sort(key=lambda kv: kv[0] if dim == "Nuit" else -(kv[1]["clv_mid"] or -1))
            out[dim] = res
        report.append(text(name, out))
    REPORTS.mkdir(parents=True, exist_ok=True)
    body = "\n".join(report)
    (REPORTS / f"{now:%Y-%m-%d}-clv.txt").write_text(body, encoding="utf-8")
    print(body)


if __name__ == "__main__":
    asyncio.run(main())
