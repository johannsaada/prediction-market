"""Local site of the bets: http://127.0.0.1:8765 (this PC only, read only).

Serves web/index.html and two JSON answers:
  /api/meta  time of the data, last refresh, error if the refresh failed
  /api/bets  every bet of data/bets.db, in columns (strings coded as numbers into a list of values)
Keeps data/bets.db up to date: at start, then every REFRESH, downloads bets.db.gz from the release "db"
when it is newer. While the release has no bets.db.gz, builds data/bets.db from data/markets.db.
Usage: python -m web.server [--no-refresh]
"""

import gzip
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST, PORT = "127.0.0.1", 8765
ROOT = Path(__file__).parent
DATA = Path("data/bets.db")
STAMP = Path("data/bets.db.stamp")  # updatedAt of the release asset we have
MARKETS = Path("data/markets.db")
REPO, ACCOUNT, ASSET = "johannsaada/prediction-market", "johannsaada", "bets.db.gz"
REFRESH = 15 * 60
LIVE = 5 * 60  # results of the open bets and scores (web/live.py)
HIDDEN = {"market_id", "outcome", "contracts", "rule"}  # used by the live layer, not by the page
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/books.html": ("books.html", "text/html"), "/books.js": ("books.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"),
          "/fonts/inter-latin.woff2": ("fonts/inter-latin.woff2", "font/woff2"),
          "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
          **{f"/icon-{n}.png": (f"icon-{n}.png", "image/png") for n in (180, 192, 512)}}

state = {"checked_at": None, "error": None}
wanted = threading.Event()  # set by /api/refresh: check the release now
live = {"results": {}, "scores": {}, "at": None, "error": None}
cache = {"key": None, "body": None}
lock = threading.Lock()


def gh(*args: str, timeout: int = 120) -> str:
    token = subprocess.run(["gh", "auth", "token", "-u", ACCOUNT], capture_output=True, text=True, check=True, timeout=30)
    env = {**os.environ, "GH_TOKEN": token.stdout.strip()}
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True, env=env, timeout=timeout).stdout


def refresh() -> None:
    """Download the newest bets.db.gz of the release; on any failure keep the file we have."""
    try:
        assets = json.loads(gh("release", "view", "db", "-R", REPO, "--json", "assets"))["assets"]
        released = next((a["updatedAt"] for a in assets if a["name"] == ASSET), None)
        if released is None:
            if not DATA.exists() and MARKETS.exists():
                from scripts.export_bets import export
                export(MARKETS, DATA)
        elif not DATA.exists() or not STAMP.exists() or STAMP.read_text() != released:
            with tempfile.TemporaryDirectory() as tmp:
                gh("release", "download", "db", "-R", REPO, "-p", ASSET, "-D", tmp, "--clobber", timeout=300)
                part = DATA.with_name(DATA.name + ".part")
                with gzip.open(Path(tmp) / ASSET) as src, open(part, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                with lock:
                    os.replace(part, DATA)
            STAMP.write_text(released)
        state["error"] = None
    except Exception as e:  # no internet, GitHub down, gh missing: the site goes on with the old data
        state["error"] = f"{type(e).__name__}: {e}"[:300]
    state["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")


def refresh_loop() -> None:
    """Checks the release every REFRESH by the wall clock, or at once when asked (button "Recharger").

    Short waits on the wall clock, not one long sleep: after the PC wakes from sleep, a long sleep or a
    subprocess timeout can be off by hours (on 30 Nov the site stayed on the 23:02 data all night).
    """
    last = 0.0
    while True:
        if wanted.is_set() or time.time() - last >= REFRESH:
            wanted.clear()
            refresh()
            last = time.time()
        wanted.wait(30)


def live_loop() -> None:
    """Every LIVE by the wall clock: which open bets Polymarket resolved, and the score of each game."""
    last = 0.0
    while True:
        if time.time() - last >= LIVE and DATA.exists():
            try:
                from web import live as layer  # in the try: a missing module shows on the page, not a silent stop
                with lock:
                    conn = connect()
                try:
                    found = layer.update(conn)
                finally:
                    conn.close()
                live.update(found, error=None)
            except Exception as e:  # no internet, an older bets.db without the live columns: keep what we have
                live["error"] = f"{type(e).__name__}: {e}"[:300]
            last = time.time()
        time.sleep(20)


def connect() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DATA.resolve().as_posix()}?mode=ro", uri=True)


def meta() -> dict:
    out = {"data_at": None, "checked_at": state["checked_at"], "error": state["error"], "live_at": live["at"],
           "live_error": live["error"]}
    if DATA.exists():
        with lock:
            conn = connect()
            row = conn.execute("SELECT value FROM meta WHERE key = 'data_at'").fetchone()
            conn.close()
        out["data_at"] = row and row[0]
    return out


def encode(names: list[str], rows: list[list], results: dict, scores: dict) -> dict:
    """The bets as the page reads them: the live layer applied, then one list per column, strings coded as
    numbers into a sorted list of values. Shared by this server and the online site (scripts/export_site.py)."""
    ids, st, pnl = names.index("id"), names.index("status"), names.index("pnl")
    for row in rows:
        found = results.get(row[ids])
        if found and row[st] == "en cours":
            row[st], row[pnl] = found["status"], found["pnl"]
        row.append(scores.get(row[ids]))
    names = names + ["score"]
    columns, values = {}, {}
    for i, name in enumerate(names):
        if name in HIDDEN:
            continue
        col = [r[i] for r in rows]
        if any(isinstance(v, str) for v in col):
            uniq = sorted({v for v in col if v is not None})
            code = {v: n for n, v in enumerate(uniq)}
            values[name] = uniq
            col = [None if v is None else code[v] for v in col]
        columns[name] = col
    return {"n": len(rows), "columns": columns, "values": values}


def read_bets(conn: sqlite3.Connection) -> tuple[list[str], list[list]]:
    cur = conn.execute("SELECT * FROM bets ORDER BY id")
    return [d[0] for d in cur.description], [list(r) for r in cur.fetchall()]


def read_books(conn: sqlite3.Connection) -> list[dict]:
    """The bets of the Bookmakers project (app.books), for web/books.html. Shared with scripts/export_site.py."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'book_bets'").fetchone():
        return []
    cur = conn.execute("SELECT * FROM book_bets ORDER BY id")
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def books_body() -> bytes:
    if not DATA.exists():
        return json.dumps({"bets": []}).encode()
    with lock:
        conn = connect()
        try:
            return json.dumps({"bets": read_books(conn)}, separators=(",", ":")).encode()
        finally:
            conn.close()


def bets_body() -> bytes:
    """All bets in columns, gzipped; computed again only when data/bets.db or the live layer changes."""
    if not DATA.exists():
        return gzip.compress(b'{"n": 0, "columns": {}, "values": {}}')
    key = (DATA.stat().st_mtime_ns, live["at"])
    if cache["key"] != key:
        with lock:
            conn = connect()
            names, rows = read_bets(conn)
            conn.close()
        body = json.dumps(encode(names, rows, live["results"], live["scores"]), separators=(",", ":"))
        cache["key"], cache["body"] = key, gzip.compress(body.encode(), 5)
    return cache["body"]


class Handler(BaseHTTPRequestHandler):
    def send(self, code: int, body: bytes, kind: str, zipped: bool = False) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if path == "/api/meta":
            self.send(200, json.dumps(meta()).encode(), "application/json")
        elif path == "/api/refresh":  # only asks the refresh thread to look now; changes nothing itself
            wanted.set()
            self.send(202, b"{}", "application/json")
        elif path == "/api/books":
            self.send(200, books_body(), "application/json")
        elif path == "/api/bets":
            self.send(200, bets_body(), "application/json", zipped=True)
        elif path in STATIC:
            name, kind = STATIC[path]
            self.send(200, (ROOT / name).read_bytes(), kind)
        else:
            self.send(404, b"not found", "text/plain")

    def refuse(self) -> None:
        self.send(405, b"read only", "text/plain")

    do_POST = do_PUT = do_DELETE = do_PATCH = refuse

    def log_message(self, *args) -> None:
        pass


def serve(port: int = PORT, auto_refresh: bool = True) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((HOST, port), Handler)
    if auto_refresh:
        threading.Thread(target=refresh_loop, daemon=True).start()
        threading.Thread(target=live_loop, daemon=True).start()
    return server


if __name__ == "__main__":
    os.chdir(ROOT.parent)
    print(f"http://{HOST}:{PORT}")
    serve(auto_refresh="--no-refresh" not in sys.argv).serve_forever()
