"""Show our sports predictions: one line per pick, grouped by game.

Usage: python -m scripts.show_predictions [filter]
  filter: optional text matched against the game slug, e.g. "nba" or "eng-hrv".
Also writes every pick to data/predictions.csv (opens in Excel, French format).
"""

import csv
import sys
from itertools import groupby
from pathlib import Path

from app.database.sqlite import connect

OUTPUT = Path("data/predictions.csv")
MAIN_TYPES = ("moneyline", "spreads", "totals")


def main(text: str = "") -> None:
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(
            """
            SELECT p.start_time, p.event_slug, p.market_type, pp.question, p.p_model,
                   p.p_book, p.p_own, p.best_ask, p.edge
            FROM paper_positions pp
            JOIN predictions p ON p.token_id = pp.token_id AND p.taken_at = pp.opened_at
            WHERE pp.strategy = 'sports_all' AND p.event_slug LIKE ?
            ORDER BY p.start_time, p.event_slug, p.market_type
            """, (f"%{text}%",))]

    with OUTPUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["debut (UTC)", "match", "type", "pronostic", "proba modele",
                    "proba bookmaker", "proba nos stats", "prix Polymarket", "avantage"])
        fmt = lambda x: "" if x is None else f"{x:.3f}".replace(".", ",")
        for r in rows:
            w.writerow([r["start_time"], r["event_slug"], r["market_type"], r["question"],
                        fmt(r["p_model"]), fmt(r["p_book"]), fmt(r["p_own"]), fmt(r["best_ask"]), fmt(r["edge"])])

    # Terminal: main markets only (winner, spread, total), the rest is in the CSV.
    main_rows = [r for r in rows if r["market_type"] in MAIN_TYPES]
    for slug, game in groupby(main_rows, key=lambda r: r["event_slug"]):
        game = list(game)
        print(f"\n{game[0]['start_time'][:16]}  {slug}")
        for r in game:
            ask = f"{r['best_ask']:.2f}" if r["best_ask"] else "  - "
            print(f"   {r['p_model']:5.1%} | paid {ask} | {r['question'][:80]}")

    print(f"\n{len(rows)} picks ({len(main_rows)} shown: winner/spread/total) -> all in {OUTPUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
