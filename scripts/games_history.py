"""Soccer history: every game of football-data.co.uk with its score, its match stats and its odds -> data/games.db.

Our own model needs years of raw games, not the probabilities of a bookmaker. football-data.co.uk gives, for
free, ~40 leagues: the main European leagues one file per season since 2005-06 (score, half-time score, shots,
corners, fouls, cards, referee in England; odds before the game and at close: Pinnacle, Bet365, average and
best of the market, for 1X2, over/under 2.5 and Asian handicap) and 16 other leagues (Brazil, MLS, Japan,
Scandinavia...) one file each since 2012 (score, closing odds 1X2).

Table games: one row per game. Table odds: one row per game, bookmaker, market and moment ("pre" = when
football-data took them, on the Friday for the weekend and the Tuesday for midweek; "close" = at kick-off).
market "1x2": o1 home, ox draw, o2 away; "ou": line 2.5, o1 over, o2 under; "ah": line = home handicap,
o1 home, o2 away. Decimal odds as in the files.

The raw CSV files are kept in data/games_raw/ so the import can be run again without downloading.
football-data.co.uk is blocked on the home network (an ISP filter on betting sites): it runs in GitHub Actions
(.github/workflows/history.yml), which puts games.db.gz in the release "db".

  python -m scripts.games_history            download what is missing, then import everything
  python -m scripts.games_history --offline  import data/games_raw/ only
"""

import csv
import io
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

GAMES_DB = Path("data/games.db")
RAW = Path("data/games_raw")
BASE = "https://www.football-data.co.uk"

MAIN = {  # one file per season: mmz4281/<season>/<code>.csv
    "E0": "Angleterre D1", "E1": "Angleterre D2", "E2": "Angleterre D3", "E3": "Angleterre D4", "EC": "Angleterre D5",
    "SC0": "Écosse D1", "SC1": "Écosse D2", "SC2": "Écosse D3", "SC3": "Écosse D4",
    "D1": "Allemagne D1", "D2": "Allemagne D2", "I1": "Italie D1", "I2": "Italie D2", "SP1": "Espagne D1",
    "SP2": "Espagne D2", "F1": "France D1", "F2": "France D2", "N1": "Pays-Bas D1", "B1": "Belgique D1",
    "P1": "Portugal D1", "T1": "Turquie D1", "G1": "Grèce D1",
}
OTHER = {  # one file for all seasons: new/<code>.csv
    "ARG": "Argentine D1", "AUT": "Autriche D1", "BRA": "Brésil D1", "CHN": "Chine D1", "DNK": "Danemark D1",
    "FIN": "Finlande D1", "IRL": "Irlande D1", "JPN": "Japon D1", "MEX": "Mexique D1", "NOR": "Norvège D1",
    "POL": "Pologne D1", "ROU": "Roumanie D1", "RUS": "Russie D1", "SWE": "Suède D1", "SWZ": "Suisse D1",
    "USA": "MLS",
}
FIRST_SEASON = 2005  # seasons 2005-06 .. the current one (from July)
LAST_SEASON = datetime.now().year - (datetime.now().month < 7)

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    game_id TEXT PRIMARY KEY,        -- league:date:home:away
    sport TEXT NOT NULL, league TEXT NOT NULL, league_name TEXT, season TEXT, date TEXT NOT NULL, time TEXT,
    home TEXT NOT NULL, away TEXT NOT NULL,
    hg INTEGER, ag INTEGER,          -- full-time goals
    hthg INTEGER, htag INTEGER,      -- half-time goals
    referee TEXT,
    stats TEXT,                      -- JSON: shots HS/AS, on target HST/AST, fouls HF/AF, corners HC/AC, cards HY/AY/HR/AR
    source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS games_league_date ON games (league, date);
CREATE TABLE IF NOT EXISTS odds (
    game_id TEXT NOT NULL, book TEXT NOT NULL, market TEXT NOT NULL, moment TEXT NOT NULL,
    line REAL, o1 REAL, ox REAL, o2 REAL,
    PRIMARY KEY (game_id, book, market, moment)
);
"""

STATS = ("HS", "AS", "HST", "AST", "HF", "AF", "HC", "AC", "HY", "AY", "HR", "AR")
# (book, market, moment, line column or fixed line, columns o1 / ox / o2): the first set found in a file wins,
# the older names (Bb...) come after the new ones.
ODDS = [
    ("pinnacle", "1x2", "pre", None, ("PSH", "PSD", "PSA")),
    ("pinnacle", "1x2", "close", None, ("PSCH", "PSCD", "PSCA")),
    ("b365", "1x2", "pre", None, ("B365H", "B365D", "B365A")),
    ("b365", "1x2", "close", None, ("B365CH", "B365CD", "B365CA")),
    ("avg", "1x2", "pre", None, ("AvgH", "AvgD", "AvgA")),
    ("avg", "1x2", "pre", None, ("BbAvH", "BbAvD", "BbAvA")),
    ("avg", "1x2", "close", None, ("AvgCH", "AvgCD", "AvgCA")),
    ("max", "1x2", "pre", None, ("MaxH", "MaxD", "MaxA")),
    ("max", "1x2", "pre", None, ("BbMxH", "BbMxD", "BbMxA")),
    ("max", "1x2", "close", None, ("MaxCH", "MaxCD", "MaxCA")),
    ("pinnacle", "ou", "pre", 2.5, ("P>2.5", None, "P<2.5")),
    ("pinnacle", "ou", "close", 2.5, ("PC>2.5", None, "PC<2.5")),
    ("b365", "ou", "pre", 2.5, ("B365>2.5", None, "B365<2.5")),
    ("b365", "ou", "close", 2.5, ("B365C>2.5", None, "B365C<2.5")),
    ("avg", "ou", "pre", 2.5, ("Avg>2.5", None, "Avg<2.5")),
    ("avg", "ou", "pre", 2.5, ("BbAv>2.5", None, "BbAv<2.5")),
    ("avg", "ou", "close", 2.5, ("AvgC>2.5", None, "AvgC<2.5")),
    ("max", "ou", "pre", 2.5, ("Max>2.5", None, "Max<2.5")),
    ("max", "ou", "pre", 2.5, ("BbMx>2.5", None, "BbMx<2.5")),
    ("max", "ou", "close", 2.5, ("MaxC>2.5", None, "MaxC<2.5")),
    ("pinnacle", "ah", "pre", "AHh", ("PAHH", None, "PAHA")),
    ("pinnacle", "ah", "close", "AHCh", ("PCAHH", None, "PCAHA")),
    ("b365", "ah", "pre", "AHh", ("B365AHH", None, "B365AHA")),
    ("b365", "ah", "close", "AHCh", ("B365CAHH", None, "B365CAHA")),
    ("avg", "ah", "pre", "AHh", ("AvgAHH", None, "AvgAHA")),
    ("avg", "ah", "pre", "BbAHh", ("BbAvAHH", None, "BbAvAHA")),
    ("avg", "ah", "close", "AHCh", ("AvgCAHH", None, "AvgCAHA")),
    ("max", "ah", "pre", "AHh", ("MaxAHH", None, "MaxAHA")),
    ("max", "ah", "pre", "BbAHh", ("BbMxAHH", None, "BbMxAHA")),
    ("max", "ah", "close", "AHCh", ("MaxCAHH", None, "MaxCAHA")),
]


def num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def goals(v) -> int | None:
    x = num(v)
    return int(x) if x is not None else None


def day(v: str) -> str | None:
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(v.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def parse(text: str, league: str, season: str | None = None) -> tuple[list[tuple], list[tuple]]:
    """(games rows, odds rows) of one football-data CSV. season=None: taken from the column Season (other leagues)."""
    games, odds = [], []
    reader = csv.DictReader(io.StringIO(text))
    cols = set(reader.fieldnames or [])
    sets, seen = [], set()
    for book, market, moment, line, three in ODDS:
        if (book, market, moment) not in seen and all(c in cols for c in three if c) and (not isinstance(line, str) or line in cols):
            sets.append((book, market, moment, line, three))
            seen.add((book, market, moment))
    name = MAIN.get(league) or OTHER.get(league)
    for r in reader:
        home, away = (r.get("HomeTeam") or r.get("Home") or "").strip(), (r.get("AwayTeam") or r.get("Away") or "").strip()
        date = day(r.get("Date") or "")
        if not (home and away and date):
            continue  # empty lines at the end of some files
        gid = f"{league}:{date}:{home}:{away}"
        stats = {k: goals(r[k]) for k in STATS if r.get(k) not in (None, "")}
        games.append((gid, "soccer", league, name, season or (r.get("Season") or "").strip(), date,
                      (r.get("Time") or "").strip() or None, home, away,
                      goals(r.get("FTHG", r.get("HG"))), goals(r.get("FTAG", r.get("AG"))),
                      goals(r.get("HTHG")), goals(r.get("HTAG")), (r.get("Referee") or "").strip() or None,
                      json.dumps(stats) if stats else None, "football-data"))
        for book, market, moment, line, (c1, cx, c2) in sets:
            o1, ox, o2 = num(r.get(c1)), num(r.get(cx)) if cx else None, num(r.get(c2))
            ln = num(r.get(line)) if isinstance(line, str) else line
            if o1 and o2 and (ox or not cx) and (ln is not None or line is None):
                odds.append((gid, book, market, moment, ln, o1, ox, o2))
    return games, odds


def files() -> list[tuple[str, str, str | None]]:
    """(url path, league, season) of every file."""
    out = [(f"mmz4281/{y % 100:02d}{(y + 1) % 100:02d}/{code}.csv", code, f"{y}-{(y + 1) % 100:02d}")
           for y in range(FIRST_SEASON, LAST_SEASON + 1) for code in MAIN]
    return out + [(f"new/{code}.csv", code, None) for code in OTHER]


def download(todo: list[str]) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    current = f"mmz4281/{LAST_SEASON % 100:02d}{(LAST_SEASON + 1) % 100:02d}/"
    with httpx.Client(base_url=BASE, timeout=60, follow_redirects=True) as client:
        for path in todo:
            target = RAW / path.replace("/", "_")
            if target.exists() and path.startswith("mmz4281/") and not path.startswith(current):
                continue  # past seasons do not change; the current season and the other leagues are taken again
            for attempt in range(3):
                try:
                    r = client.get(path)
                    break
                except httpx.HTTPError:
                    time.sleep(5)
            else:
                print(f"  {path}: no answer")
                continue
            if r.status_code == 200 and r.content[:200].lstrip()[:1] not in (b"<", b""):
                target.write_bytes(r.content)
            else:
                print(f"  {path}: {r.status_code}, not a CSV")  # leagues that did not exist that season
            time.sleep(0.3)


def main() -> None:
    todo = files()
    if "--offline" not in sys.argv:
        download([p for p, _, _ in todo])
    GAMES_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(GAMES_DB)
    conn.executescript(SCHEMA)
    total_g = total_o = 0
    for path, league, season in todo:
        f = RAW / path.replace("/", "_")
        if not f.exists():
            continue
        games, odds = parse(decode(f.read_bytes()), league, season)
        conn.executemany(f"INSERT OR REPLACE INTO games VALUES ({', '.join('?' * 16)})", games)
        conn.executemany("INSERT OR REPLACE INTO odds VALUES (?, ?, ?, ?, ?, ?, ?, ?)", odds)
        total_g, total_o = total_g + len(games), total_o + len(odds)
    conn.commit()
    print(f"{total_g} games, {total_o} odds rows read")
    for league, n, first, last, scored, pin in conn.execute(
            """SELECT league, COUNT(*), MIN(date), MAX(date), SUM(hg IS NOT NULL),
                      (SELECT COUNT(DISTINCT o.game_id) FROM odds o JOIN games g2 ON g2.game_id = o.game_id
                       WHERE g2.league = g.league AND o.book = 'pinnacle' AND o.moment = 'close')
               FROM games g GROUP BY league ORDER BY league"""):
        print(f"  {league:4} {n:6} games {first} .. {last}  score {scored:6}  Pinnacle close {pin:6}")
    conn.close()


if __name__ == "__main__":
    main()
