"""What happened in the games we bet on: score, score of each period, soccer goals and red cards with their minute.

Run after the bets of every run (scripts.daily). Each game of a bet that started within LOOKBACK and is not
finished in the table yet is read again on the ESPN scoreboard (no key) and written to game_details, in the
order of the match title of the site ("A vs. B": a then b). The first run, with an empty table, goes back
BACKFILL days. A game ESPN does not know stays out; the site then shows no detail for it.

  python -m scripts.game_details
"""

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import httpx

from app.analysis.bets import load_bets
from app.database.sqlite import connect
from app.sports import espn
from web.live import espn_dates, find_game

LOOKBACK = timedelta(days=3)
BACKFILL = timedelta(days=30)


def detail(game: dict, first_is_home: bool) -> dict:
    """The game in the order of the title: a = first team, b = second."""
    side = {"home": "a", "away": "b"} if first_is_home else {"home": "b", "away": "a"}
    hp, ap = game.get("home_periods") or [], game.get("away_periods") or []
    periods = [[h, w] if first_is_home else [w, h] for h, w in zip(hp, ap)]
    score = lambda k: None if game[k] is None else float(game[k])  # noqa: E731
    a, b = (score("home_score"), score("away_score")) if first_is_home else (score("away_score"), score("home_score"))
    return {"state": game.get("state"), "a": a, "b": b, "periods": periods,
            "plays": [[p["clock"], side.get(p["side"]), p["kind"], p["who"]] for p in game.get("plays") or []]}


def main() -> None:
    now = datetime.now(timezone.utc)
    with connect() as conn:
        done = {tuple(r) for r in conn.execute("SELECT league, match, start_time FROM game_details WHERE state = 'post'")}
        empty = not conn.execute("SELECT 1 FROM game_details LIMIT 1").fetchone()
        since = now - (BACKFILL if empty else LOOKBACK)
        todo = {}
        for b in load_bets(conn):
            if not b["start_time"] or b["league"] not in espn.LEAGUES or " vs. " not in b["match"]:
                continue
            start = datetime.fromisoformat(b["start_time"].replace("Z", "+00:00"))
            key = (b["league"], b["match"], b["start_time"])
            if since <= start <= now and key not in done:
                todo[key] = start
    dates = defaultdict(set)
    for (league, _, _), start in todo.items():
        dates[league].update(espn_dates(start))
    games, rows = {}, []
    with httpx.Client(timeout=20) as client:
        for league, ds in dates.items():
            try:
                games[league] = espn.scoreboard(client, league, sorted(ds))
            except httpx.HTTPError:
                games[league] = []
    stamp = now.isoformat(timespec="seconds")
    for (league, match, start), _ in todo.items():
        first, _, second = match.partition(" vs. ")
        found = find_game(first, second, start, games.get(league, []))
        if found:
            game, home = found
            rows.append((league, match, start, game["espn_id"], game.get("state"),
                         json.dumps(detail(game, home), ensure_ascii=False, separators=(",", ":")), stamp))
    with connect() as conn:
        conn.executemany("INSERT OR REPLACE INTO game_details VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    print(f"{len(todo)} games to read, {len(rows)} found on ESPN, {sum(r[4] == 'post' for r in rows)} finished")


if __name__ == "__main__":
    main()
