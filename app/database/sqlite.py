import sqlite3
from pathlib import Path

DB_PATH = Path("data/markets.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS markets (
    market_id      TEXT PRIMARY KEY,
    source         TEXT NOT NULL,
    condition_id   TEXT,
    question       TEXT,
    slug           TEXT,
    description    TEXT,
    event_id       TEXT,
    event_slug     TEXT,
    end_date       TEXT,
    volume         REAL,
    liquidity      REAL,
    neg_risk       INTEGER,
    fee_rate       REAL,
    collected_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tokens (
    token_id   TEXT PRIMARY KEY,
    market_id  TEXT NOT NULL REFERENCES markets(market_id),
    outcome    TEXT,
    price      REAL
);

-- Latest scan only: Polymarket serves price history itself (/prices-history).
CREATE TABLE IF NOT EXISTS liquidity_snapshots (
    token_id         TEXT PRIMARY KEY REFERENCES tokens(token_id),
    taken_at         TEXT NOT NULL,
    best_bid         REAL,
    best_ask         REAL,
    spread           REAL,
    budget           REAL,
    buy_avg_price    REAL,
    buy_filled       REAL,
    sell_avg_price   REAL,
    sell_filled      REAL,
    round_trip_cost  REAL
);

-- Every arbitrage ever detected, kept to measure how often and how long they last.
CREATE TABLE IF NOT EXISTS arb_opportunities (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    found_at    TEXT NOT NULL,
    strategy    TEXT NOT NULL,
    event_id    TEXT NOT NULL,
    event_slug  TEXT,
    side        TEXT,
    legs        INTEGER,
    baskets     REAL,
    cost        REAL,
    profit      REAL,
    roi         REAL,
    end_date    TEXT
);

CREATE TABLE IF NOT EXISTS paper_positions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy    TEXT NOT NULL,
    group_id    TEXT NOT NULL,  -- legs of one arbitrage basket share a group_id
    opened_at   TEXT NOT NULL,
    event_id    TEXT,
    market_id   TEXT NOT NULL,
    question    TEXT,
    token_id    TEXT NOT NULL,
    outcome     TEXT NOT NULL,  -- "YES" / "NO"
    contracts   REAL NOT NULL,
    cost        REAL NOT NULL,  -- dollars paid, fees included
    end_date    TEXT,
    status      TEXT NOT NULL DEFAULT 'open',
    closed_at   TEXT,
    payout      REAL,
    pnl         REAL
);

-- what happened in the games we bet on (scripts.game_details): the ESPN score, the score of each period and
-- the soccer goals and red cards with their minute, in the order of the match title ("A vs. B": a then b)
CREATE TABLE IF NOT EXISTS game_details (
    league      TEXT NOT NULL,
    match       TEXT NOT NULL,  -- the title of the site ("Heat vs. Cavaliers")
    start_time  TEXT NOT NULL,
    espn_id     TEXT,
    state       TEXT,           -- pre / in / post
    detail      TEXT,           -- JSON: {"state", "a", "b", "periods": [[a, b], ...], "plays": [[minute, "a"/"b", kind, player], ...]}
    updated_at  TEXT NOT NULL,
    PRIMARY KEY (league, match, start_time)
);

CREATE INDEX IF NOT EXISTS idx_tokens_market ON tokens(market_id);
CREATE INDEX IF NOT EXISTS idx_markets_event ON markets(event_id);
CREATE INDEX IF NOT EXISTS idx_paper_status ON paper_positions(status);
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert_markets(conn: sqlite3.Connection, markets: list[dict], collected_at: str) -> None:
    conn.executemany(
        """
        INSERT INTO markets VALUES (
            :market_id, :source, :condition_id, :question, :slug, :description,
            :event_id, :event_slug, :end_date, :volume, :liquidity, :neg_risk,
            :fee_rate, :collected_at
        )
        ON CONFLICT(market_id) DO UPDATE SET
            volume = excluded.volume,
            liquidity = excluded.liquidity,
            end_date = excluded.end_date,
            fee_rate = excluded.fee_rate,
            collected_at = excluded.collected_at
        """,
        [{**m, "collected_at": collected_at} for m in markets],
    )
    conn.executemany(
        """
        INSERT INTO tokens VALUES (:token_id, :market_id, :outcome, :price)
        ON CONFLICT(token_id) DO UPDATE SET price = excluded.price
        """,
        [
            {**t, "market_id": m["market_id"]}
            for m in markets
            for t in m["tokens"]
            if t["token_id"]
        ],
    )
    conn.commit()


def replace_liquidity(conn: sqlite3.Connection, rows: list[dict], taken_at: str) -> None:
    conn.execute("DELETE FROM liquidity_snapshots")
    conn.executemany(
        """
        INSERT OR REPLACE INTO liquidity_snapshots VALUES (
            :token_id, :taken_at, :best_bid, :best_ask, :spread, :budget,
            :buy_avg_price, :buy_filled, :sell_avg_price, :sell_filled,
            :round_trip_cost
        )
        """,
        [{**r, "taken_at": taken_at} for r in rows],
    )
    conn.commit()
