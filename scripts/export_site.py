"""Build the online site (Cloudflare Pages) in a folder: the page and its files, plus the bets as data files.

The page reads /data/meta.json and /data/bets.json instead of the local server's /api/meta and /api/bets;
web/cloud/functions/_middleware.js asks for the password and serves data/bets.json.gz as /data/bets.json.
The live layer (web/live.py) runs here once; the page then follows the scores (ESPN) and the open bets
(Polymarket) by itself, from the plan it writes.
Usage: python -m scripts.export_site <bets.db> <out dir>
"""

import gzip
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from web.server import STATIC, encode, read_bets, read_books

WEB = Path(__file__).parent.parent / "web"


def build(db: Path, out: Path, live: bool = True) -> dict:
    if out.exists():
        shutil.rmtree(out)
    (out / "data").mkdir(parents=True)
    for name, _ in STATIC.values():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(WEB / name, out / name)
    conn = sqlite3.connect(f"file:{Path(db).resolve().as_posix()}?mode=ro", uri=True)
    try:
        found, error = {"results": {}, "scores": {}, "at": None}, None
        if live:
            try:
                from web import live as layer
                found = layer.update(conn)
            except Exception as e:  # no ESPN or Polymarket: the site goes out without the scores
                error = f"{type(e).__name__}: {e}"[:300]
        conn.row_factory = None
        names, rows = read_bets(conn)
        book_bets = read_books(conn)
        data_at = conn.execute("SELECT value FROM meta WHERE key = 'data_at'").fetchone()[0]
    finally:
        conn.close()
    data = encode(names, rows, found["results"], found["scores"])
    # the games and open bets the phone follows by itself between two runs (web/app.js, followLive)
    data["live"] = found.get("plan") or {"events": [], "open": []}
    body = json.dumps(data, separators=(",", ":"))
    (out / "data" / "bets.json.gz").write_bytes(gzip.compress(body.encode(), 9))
    meta = {"data_at": data_at, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "error": None,
            "live_at": found["at"], "live_error": error}
    (out / "data" / "meta.json").write_text(json.dumps(meta))
    # the Bookmakers project (web/books.html)
    (out / "data" / "books.json").write_text(json.dumps({"bets": book_bets}, separators=(",", ":")))
    return meta


if __name__ == "__main__":
    print(build(Path(sys.argv[1]), Path(sys.argv[2])))
