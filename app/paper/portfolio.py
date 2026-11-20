"""Paper trading: simulated positions at executable prices, no real money.

Every position is bought as a taker at the prices of a fresh order book
(fees included) and held until the market resolves.
"""

import sqlite3
import uuid
from typing import Any

from app.connectors.polymarket.parser import parse_list

STARTING_CASH = 1000.0


def cash(conn: sqlite3.Connection, strategy: str) -> float:
    """Each strategy has its own virtual STARTING_CASH."""
    row = conn.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN status = 'open' THEN -cost ELSE pnl END), 0)
        FROM paper_positions WHERE strategy = ?
        """,
        (strategy,),
    ).fetchone()
    return STARTING_CASH + row[0]


def has_open_group(conn: sqlite3.Connection, strategy: str, event_id: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM paper_positions WHERE strategy = ? AND event_id = ? AND status = 'open'",
        (strategy, event_id),
    ).fetchone() is not None


def open_basket(
    conn: sqlite3.Connection, strategy: str, opportunity: dict[str, Any], opened_at: str
) -> bool:
    """Open every leg of an arbitrage basket. False if already held or no cash."""
    if has_open_group(conn, strategy, opportunity["event_id"]):
        return False
    if opportunity["cost"] > cash(conn, strategy):
        return False

    group_id = uuid.uuid4().hex
    conn.executemany(
        """
        INSERT INTO paper_positions (
            strategy, group_id, opened_at, event_id, market_id, question,
            token_id, outcome, contracts, cost, end_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                strategy, group_id, opened_at, opportunity["event_id"],
                leg["market_id"], leg["question"], leg["token_id"], leg["outcome"],
                leg["contracts"], leg["cost"], leg["end_date"],
            )
            for leg in opportunity["legs"]
        ],
    )
    conn.commit()
    return True


def open_market_ids(conn: sqlite3.Connection) -> list[str]:
    return [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT market_id FROM paper_positions WHERE status = 'open'"
        )
    ]


def settle(conn: sqlite3.Connection, closed_markets: list[dict[str, Any]], closed_at: str) -> int:
    """Pay out open positions whose market resolved. Returns positions settled."""
    settled = 0
    for m in closed_markets:
        prices = parse_list(m.get("outcomePrices"))
        if len(prices) != 2:
            continue
        final = {"YES": float(prices[0]), "NO": float(prices[1])}
        rows = conn.execute(
            "SELECT id, outcome, contracts, cost FROM paper_positions"
            " WHERE market_id = ? AND status = 'open'",
            (str(m["id"]),),
        ).fetchall()
        for r in rows:
            payout = r["contracts"] * final[r["outcome"]]
            conn.execute(
                "UPDATE paper_positions SET status = 'closed', closed_at = ?,"
                " payout = ?, pnl = ? WHERE id = ?",
                (closed_at, payout, payout - r["cost"], r["id"]),
            )
            settled += 1
    conn.commit()
    return settled
