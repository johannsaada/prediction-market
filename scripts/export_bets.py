"""Small database of the bets shown on the site: data/bets.db (a few MB, instead of the whole markets.db).

Run by every GitHub run after the bets; the site downloads it from the release "db".
Usage: python -m scripts.export_bets [destination]
"""

import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.analysis.bets import load_bets
from app.books import SCHEMA as BOOK_SCHEMA
from app.database.sqlite import DB_PATH

OUTPUT = Path("data/bets.db")
COLUMNS = ("id INTEGER PRIMARY KEY, version TEXT, night TEXT, opened_at TEXT, sport TEXT, league TEXT,"
           " league_name TEXT, market_type TEXT, match TEXT, market TEXT, price REAL, band TEXT, stake REAL,"
           " pnl REAL, status TEXT, minutes_before INTEGER, full_10 INTEGER, rule TEXT, market_id TEXT, outcome TEXT,"
           " contracts REAL, start_time TEXT, pepite TEXT, detail TEXT")


def export(src: Path = DB_PATH, dst: Path = OUTPUT) -> int:
    conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    bets = load_bets(conn)
    # the Bookmakers project (app.books): its own table, its own page
    has = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'book_bets'").fetchone()
    book_rows = conn.execute("SELECT * FROM book_bets ORDER BY id").fetchall() if has else []
    conn.close()

    tmp = dst.with_name(dst.name + ".tmp")
    tmp.unlink(missing_ok=True)
    out = sqlite3.connect(tmp)
    out.execute(f"CREATE TABLE bets ({COLUMNS})")
    out.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    out.executescript(BOOK_SCHEMA)
    if book_rows:
        names = book_rows[0].keys()
        out.executemany(f"INSERT INTO book_bets ({','.join(names)}) VALUES ({','.join('?' * len(names))})",
                        [tuple(r) for r in book_rows])
    if bets:
        keys = list(bets[0])
        out.executemany(f"INSERT INTO bets ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                        [tuple(b[k] for k in keys) for b in bets])
    out.execute("INSERT INTO meta VALUES ('data_at', ?)", (datetime.now(timezone.utc).isoformat(timespec="seconds"),))
    out.commit()
    out.close()
    os.replace(tmp, dst)  # the site never sees a half-written file
    return len(bets)


if __name__ == "__main__":
    dst = Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT
    print(f"{export(dst=dst)} bets -> {dst}")
