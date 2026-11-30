import gzip
import json

from scripts.export_bets import export
from scripts.export_site import build
from tests.test_bets import db


def test_site_has_the_page_and_the_bets(tmp_path):
    src = db(("sports_v8", 0.60, "closed", 1.0, 1000.0, 0.60, "nba-lal-bos-2026-11-28"),
             ("sports_v97", 0.05, "open", None, 500.0, 0.05, "epl-ars-che-2026-11-28"))
    src.commit()
    src.execute(f"VACUUM INTO '{tmp_path / 'markets.db'}'")
    export(tmp_path / "markets.db", tmp_path / "bets.db")
    out = tmp_path / "site"
    meta = build(tmp_path / "bets.db", out, live=False)
    for name in ("index.html", "app.js", "style.css", "fonts/inter-latin.woff2", "manifest.webmanifest", "icon-180.png"):
        assert (out / name).stat().st_size > 0, name
    bets = json.loads(gzip.decompress((out / "data" / "bets.json.gz").read_bytes()))
    assert bets["n"] == 2 and "market_id" not in bets["columns"] and "score" in bets["columns"]
    assert json.loads((out / "data" / "meta.json").read_text()) == meta and meta["data_at"].startswith("20")
