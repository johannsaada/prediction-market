import gzip
import json
import threading
import urllib.error
import urllib.request

import pytest

from scripts.export_bets import export
from tests.test_bets import db
from web import server


@pytest.fixture
def site(tmp_path, monkeypatch):
    src = db(("sports_v8", 0.60, "closed", 1.0, 1000.0, 0.60, "nba-lal-bos-2026-11-28"),
             ("sports_v97", 0.05, "open", None, 500.0, 0.05, "epl-ars-che-2026-11-28"))
    src.commit()
    src.execute(f"VACUUM INTO '{tmp_path / 'markets.db'}'")
    export(tmp_path / "markets.db", tmp_path / "bets.db")
    monkeypatch.setattr(server, "DATA", tmp_path / "bets.db")
    monkeypatch.setattr(server, "cache", {"key": None, "body": None})
    httpd = server.serve(port=0, auto_refresh=False)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def get(url):
    with urllib.request.urlopen(url) as r:
        body = r.read()
        return gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body


def test_meta_and_bets(site):
    assert json.loads(get(site + "/api/meta"))["data_at"].startswith("20")
    bets = json.loads(get(site + "/api/bets"))
    assert bets["n"] == 2 and all(len(col) == 2 for col in bets["columns"].values())
    versions = [bets["values"]["version"][c] for c in bets["columns"]["version"]]
    assert versions == ["v8", "v9.7"]
    assert b"<html" in get(site + "/")


def test_read_only(site):
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(urllib.request.Request(site + "/api/bets", data=b"x", method="POST"))
    assert e.value.code == 405


def test_refresh_only_asks_the_thread(site):
    server.wanted.clear()
    with urllib.request.urlopen(site + "/api/refresh") as r:
        assert r.status == 202
    assert server.wanted.is_set()


def test_every_file_the_page_links_is_served(site):
    import re
    page = get(site + "/").decode() + get(site + "/style.css").decode()
    links = set(re.findall(r'(?:href|src)="(/[^"#]*)"|url\((/[^)]+)\)', page))
    paths = {a or b for a, b in links} - {"/"}
    assert {"/style.css", "/app.js", "/fonts/inter-latin.woff2"} <= paths
    for path in paths:
        assert get(site + path), path
