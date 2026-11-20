"""Fit model v6: the v4 pool (bookmaker model + Polymarket mid), refitted per bet type.

v3/v4 use two weight sets fitted on one night (12-13 Nov). v6 refits, for
each bet type (winner, handicap, total, team total, period, exact score,
other), a logistic regression of the result of outcome 0 on:
- tight book (spread <= 0.10): logit(model), logit(mid)
- wide book: logit(model)
"model" is the v2-type probability on Pinnacle odds when there are some,
else on DraftKings (the v4 input). The weights are pulled toward the v3/v4
ones (ridge, strength RIDGE). A sum of weights below 1 fixes a model that is
too sure of itself.
Chosen on 18 Nov out of sample (fit on the first nights, scored on the
next ones, three splits): cells per sport and bet type, and an intercept
(home/over bias), both learnt noise and did worse than v4; per bet type
without intercept was better than v4 on all three splits.

Usage: python -m scripts.fit_v6 [first test night, default: the last 2 nights]
1. fits on the nights before the test nights and compares v4, v6 and the
   Polymarket mid on the test nights (Brier, lower = better), so that the
   gain is measured on nights the fit has not seen;
2. refits on every night and writes data/v6_weights.json, read by
   scripts.sports_predict.
One sample per market: its first prediction. Cancelled games are left out.
"""

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from app.database.sqlite import connect
from scripts.ranking import bet_type
from scripts.sports_predict import V3_MAX_SPREAD, V3_WEIGHTS, split_kind, v3

WEIGHTS = Path("data/v6_weights.json")
RIDGE = 30.0
FEATURES = ("model_tight", "mid_tight", "model_wide")


def logit(p: float) -> float:
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def prior(kind: str) -> list[float]:
    """The v3/v4 weights in the v6 form."""
    period, base = split_kind(kind or "")
    w_model, w_mid = V3_WEIGHTS["main" if period is None and base in ("moneyline", "spreads", "totals") else "other"]
    wide = (w_model + w_mid) if w_mid < 1 else 0.9
    return [w_model, w_mid, wide]


def features(p_model: float, ask: float | None, bid: float | None) -> list[float]:
    lm = logit(p_model)
    if ask is not None and bid is not None and ask - bid <= V3_MAX_SPREAD:
        return [lm, logit((ask + bid) / 2), 0.0]
    return [0.0, 0.0, lm]


def fit(rows: list[tuple[list[float], int]], theta0: list[float]) -> list[float]:
    """Ridge logistic regression toward theta0, by Newton steps."""
    k = len(theta0)
    theta = list(theta0)
    for _ in range(25):
        grad = [RIDGE * (theta[j] - theta0[j]) for j in range(k)]
        hess = [[RIDGE * (i == j) for j in range(k)] for i in range(k)]
        for x, y in rows:
            z = sum(t * v for t, v in zip(theta, x))
            p = 1 / (1 + math.exp(-max(min(z, 30), -30)))
            for i in range(k):
                grad[i] += (p - y) * x[i]
                for j in range(k):
                    hess[i][j] += p * (1 - p) * x[i] * x[j]
        step = solve(hess, grad)
        theta = [t - s for t, s in zip(theta, step)]
        if max(abs(s) for s in step) < 1e-7:
            break
    return theta


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[piv] = m[piv], m[c]
        for r in range(n):
            if r != c and m[c][c]:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] if m[i][i] else 0.0 for i in range(n)]


def cell(market_type: str | None) -> str:
    return bet_type(market_type)


def load() -> list[dict]:
    """First prediction of every resolved market, outcome 0's side, with its result."""
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(
            """
            SELECT p.taken_at, p.event_slug, p.market_type, p.p_model, p.p_pin, p.best_ask, p.best_bid,
                   pk.token_index AS pick, pp.payout, pp.contracts
            FROM paper_positions pp
            JOIN predictions pk ON pk.token_id = pp.token_id AND pk.taken_at = pp.opened_at
            JOIN predictions p ON p.market_id = pk.market_id AND p.taken_at = pk.taken_at AND p.token_index = 0
            JOIN (SELECT market_id, MIN(taken_at) t FROM predictions GROUP BY market_id) f
              ON f.market_id = p.market_id AND f.t = p.taken_at
            WHERE pp.strategy = 'sports_all' AND pp.status = 'closed' AND p.p_model IS NOT NULL
            """)]
    out = []
    for r in rows:
        share = r["payout"] / r["contracts"]
        if 0.001 < share < 0.999:
            continue  # cancelled game, refunded 50/50
        won_pick = int(share > 0.5)
        r["y"] = won_pick if r["pick"] == 0 else 1 - won_pick
        r["base"] = r["p_pin"] if r["p_pin"] is not None else r["p_model"]
        r["x"] = features(r["base"], r["best_ask"], r["best_bid"])
        r["cell"] = cell(r["market_type"])
        r["night"] = r["taken_at"][:10]
        out.append(r)
    return out


def fit_all(rows: list[dict]) -> dict[str, list[float]]:
    by_cell = defaultdict(list)
    for r in rows:
        by_cell[r["cell"]].append(r)
    return {c: fit([(r["x"], r["y"]) for r in rs], prior(rs[0]["market_type"])) for c, rs in by_cell.items()}


def p_v6(weights: dict, c: str, kind: str, x: list[float]) -> float:
    theta = weights.get(c) or prior(kind)
    return 1 / (1 + math.exp(-sum(t * v for t, v in zip(theta, x))))


def main() -> None:
    rows = load()
    nights = sorted({r["night"] for r in rows})
    first_test = sys.argv[1] if len(sys.argv) > 1 else nights[-2]
    train = [r for r in rows if r["night"] < first_test]
    test = [r for r in rows if r["night"] >= first_test]
    w = fit_all(train)
    print(f"{len(rows)} resolved markets, nights {nights[0]}..{nights[-1]} | fit on {len(train)} (before {first_test}),"
          f" test on {len(test)}")

    def brier(sample, f):
        return sum((f(r) - r["y"]) ** 2 for r in sample) / len(sample) if sample else float("nan")

    v4 = lambda r: v3(r["base"], r["market_type"], r["best_ask"], r["best_bid"])
    v6 = lambda r: p_v6(w, r["cell"], r["market_type"], r["x"])
    mid = lambda r: (r["best_ask"] + r["best_bid"]) / 2
    tight = [r for r in test if r["x"][2] == 0.0]
    print("\nTEST NIGHTS (Brier, lower = better)")
    print(f"  all markets  ({len(test):5d}): v4 {brier(test, v4):.4f} | v6 {brier(test, v6):.4f}")
    print(f"  tight books  ({len(tight):5d}): v4 {brier(tight, v4):.4f} | v6 {brier(tight, v6):.4f} | Polymarket mid {brier(tight, mid):.4f}")
    by_cell = defaultdict(list)
    for r in test:
        by_cell[r["cell"]].append(r)
    print(f"\n  {'bet type':52s} {'n':>5s}   v4      v6     better?")
    for c, rs in sorted(by_cell.items(), key=lambda kv: -len(kv[1])):
        b4, b6 = brier(rs, v4), brier(rs, v6)
        print(f"  {c:52s} {len(rs):5d}  {b4:.4f}  {b6:.4f}  {'yes' if b6 < b4 else 'no'}")

    final = fit_all(rows)
    WEIGHTS.write_text(json.dumps({"features": FEATURES, "ridge": RIDGE, "nights": [nights[0], nights[-1]],
                                   "markets": len(rows), "weights": final}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
    print(f"\nWeights fitted on all {len(rows)} markets -> {WEIGHTS}")
    for c, t in sorted(final.items()):
        print(f"  {c:52s} " + " ".join(f"{n}={v:+.2f}" for n, v in zip(FEATURES, t)))


if __name__ == "__main__":
    main()
