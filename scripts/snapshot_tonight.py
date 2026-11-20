"""Strategy C: record every token of the markets closing before CUTOFF.

Every run stores one snapshot (a "cohort") of executable prices from fresh
order books. outsider_report.py settles them once the markets resolve.
Each token is a virtual 1-contract bet bought at its best ask, so no money
limit: the goal is the win rate of outsiders, not P&L management.
"""

import asyncio
import sys
from datetime import datetime, timezone

from app.connectors.polymarket.clob import ClobClient
from app.database.sqlite import connect

from scripts.sports_predict import next_morning

CUTOFF = sys.argv[1] if len(sys.argv) > 1 else next_morning(datetime.now(timezone.utc))

SCHEMA = """
CREATE TABLE IF NOT EXISTS outsider_snapshots (
    taken_at      TEXT NOT NULL,
    token_id      TEXT NOT NULL,
    market_id     TEXT NOT NULL,
    event_id      TEXT,
    event_slug    TEXT,
    question      TEXT,
    outcome       TEXT,
    best_ask      REAL,
    best_bid      REAL,
    ask_size      REAL,
    end_date      TEXT,
    hours_to_end  REAL,  -- negative: the game had already started (in-play)
    fee_rate      REAL,
    volume        REAL,
    PRIMARY KEY (taken_at, token_id)
);
"""


async def snapshot() -> None:
    now = datetime.now(timezone.utc)
    with connect() as conn:
        conn.executescript(SCHEMA)
        tokens = conn.execute(
            """
            SELECT t.token_id, t.outcome, m.market_id, m.event_id, m.event_slug,
                   m.question, m.end_date, m.fee_rate, m.volume
            FROM tokens t JOIN markets m USING (market_id)
            WHERE m.end_date <= ? AND m.end_date >= ?
            """,
            (CUTOFF, now.strftime("%Y-%m-%dT%H:%M:%SZ")),
        ).fetchall()

    print(f"{len(tokens)} tokens closing before {CUTOFF}. Fetching books...")
    async with ClobClient() as clob:
        books = {b["asset_id"]: b for b in await clob.get_books([t["token_id"] for t in tokens])}

    taken_at = now.isoformat()
    rows = []
    for t in tokens:
        book = books.get(t["token_id"]) or {}
        asks, bids = book.get("asks") or [], book.get("bids") or []
        end = datetime.fromisoformat(t["end_date"].replace("Z", "+00:00"))
        rows.append((
            taken_at, t["token_id"], t["market_id"], t["event_id"], t["event_slug"],
            t["question"], t["outcome"],
            float(asks[-1]["price"]) if asks else None,
            float(bids[-1]["price"]) if bids else None,
            float(asks[-1]["size"]) if asks else None,
            t["end_date"], (end - now).total_seconds() / 3600, t["fee_rate"], t["volume"],
        ))

    with connect() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO outsider_snapshots VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows
        )
        conn.commit()

    outsiders = [r for r in rows if r[7] is not None and 0.05 <= r[7] < 0.20 and r[11] > 0]
    print(f"Snapshot {taken_at}: {len(rows)} tokens, {len(outsiders)} pre-game outsiders (ask 5-20c)")


if __name__ == "__main__":
    asyncio.run(snapshot())
