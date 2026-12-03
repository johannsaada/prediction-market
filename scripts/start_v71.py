"""Start v7.1 on the night v7 was already taken (3 Dec): copy the v7 bets of the last evening run it keeps.

v7.1 is the v7 pick without basketball and without the soccer exact score and half-time result markets
(scripts.sports_predict, CUT_LEAGUES / CUT_TYPES). Its bets of a night are the v7 bets of that night's evening
run that pass the filter: same price, same time. Copied as they are (open or already settled); run once,
a second run copies nothing.
"""

from app.database.sqlite import connect
from scripts.sports_predict import CUT_LEAGUES, CUT_TYPES, V71_STRATEGY, V7_STRATEGY


def main() -> None:
    with connect() as conn:
        run = conn.execute("SELECT MAX(opened_at) FROM paper_positions WHERE strategy = ?", (V7_STRATEGY,)).fetchone()[0]
        if conn.execute("SELECT 1 FROM paper_positions WHERE strategy = ? AND opened_at = ?", (V71_STRATEGY, run)).fetchone():
            print(f"v7.1 already has the bets of the run {run}: nothing copied")
            return
        rows = conn.execute(
            """SELECT pp.*, p.event_slug, p.market_type FROM paper_positions pp
               JOIN predictions p ON p.taken_at = pp.opened_at AND p.token_id = pp.token_id
               WHERE pp.strategy = ? AND pp.opened_at = ?""", (V7_STRATEGY, run)).fetchall()
        cols = [c for c in rows[0].keys() if c not in ("id", "strategy", "event_slug", "market_type")] if rows else []
        kept = [r for r in rows if r["event_slug"].split("-")[0] not in CUT_LEAGUES and r["market_type"] not in CUT_TYPES]
        conn.executemany(
            f"INSERT INTO paper_positions (strategy, {', '.join(cols)}) VALUES (?{', ?' * len(cols)})",
            [(V71_STRATEGY, *(r[c] for c in cols)) for r in kept])
        conn.commit()
    print(f"v7.1: {len(kept)} of the {len(rows)} v7 bets of the run {run} copied")


if __name__ == "__main__":
    main()
