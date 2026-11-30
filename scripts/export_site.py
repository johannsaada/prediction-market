"""Build the online site (Cloudflare Pages) in a folder: the page and its files, plus the bets as data files.

The page reads /data/meta.json and /data/bets.json instead of the local server's /api/meta and /api/bets;
web/cloud/functions/_middleware.js asks for the password and serves data/bets.json.gz as /data/bets.json.
The live layer (web/live.py) runs here once, so the scores of the games are those of the run.
Usage: python -m scripts.export_site <bets.db> <out dir>
"""

import gzip
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from web.server import STATIC, encode, read_bets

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
        data_at = conn.execute("SELECT value FROM meta WHERE key = 'data_at'").fetchone()[0]
    finally:
        conn.close()
    body = json.dumps(encode(names, rows, found["results"], found["scores"]), separators=(",", ":"))
    (out / "data" / "bets.json.gz").write_bytes(gzip.compress(body.encode(), 9))
    meta = {"data_at": data_at, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "error": None,
            "live_at": found["at"], "live_error": error}
    (out / "data" / "meta.json").write_text(json.dumps(meta))
    return meta


if __name__ == "__main__":
    print(build(Path(sys.argv[1]), Path(sys.argv[2])))
