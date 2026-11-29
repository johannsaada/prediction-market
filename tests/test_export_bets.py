import sqlite3

from app.analysis.bets import load_bets
from scripts.export_bets import export
from tests.test_bets import db


def test_export_writes_the_bets_and_the_time(tmp_path):
    src = db(("sports_v8", 0.60, "closed", 1.0, 1000.0, 0.60, "nba-lal-bos-2026-11-28"),
             ("sports_v97", 0.05, "open", None, 500.0, 0.05, "epl-ars-che-2026-11-28"),
             ("sports_all", 0.60, "closed", 1.0, None, 0.60, "nba-lal-bos-2026-11-28"))
    path = tmp_path / "markets.db"
    src.commit()
    src.execute(f"VACUUM INTO '{path}'")
    dst = tmp_path / "bets.db"
    export(path, dst)

    out = sqlite3.connect(dst)
    out.row_factory = sqlite3.Row
    assert [dict(r) for r in out.execute("SELECT * FROM bets ORDER BY id")] == load_bets(src)
    assert out.execute("SELECT value FROM meta WHERE key = 'data_at'").fetchone()[0].startswith("20")
    assert not (tmp_path / "bets.db.tmp").exists()
