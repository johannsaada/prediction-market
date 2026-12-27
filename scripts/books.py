"""Bookmakers project (app.books): the soccer and tennis odds once a day, and the results of the bets.

  python -m scripts.books collect   evening run: Pinnacle and the French books on SOCCER and the tennis
                                    tournaments being played, winner of the match only (1 credit a competition)
  python -m scripts.books settle    every run: the bets whose game is over, on the ESPN final score
  python -m scripts.books settle --all   the morning run: also tennis and the competitions ESPN lacks
                                    (the-odds-api scores, 2 credits a competition: once a day)

The US sports need no call here: scripts.sports_predict gets their French odds with Pinnacle's.
"""

import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import httpx

from app import books
from app.database.sqlite import connect
from app.sports import espn, pinnacle
from web.live import espn_dates, find_game

API = pinnacle.ODDS_API
# the-odds-api soccer competitions -> the ESPN league of their scores (app.sports.espn.LEAGUES)
SOCCER = {"soccer_epl": "epl", "soccer_efl_champ": "elc", "soccer_england_league1": "el1", "soccer_spain_la_liga": "lal",
          "soccer_spain_segunda_division": "es2", "soccer_italy_serie_a": "sea", "soccer_italy_serie_b": "itsb",
          "soccer_germany_bundesliga": "bun", "soccer_germany_bundesliga2": "bl2", "soccer_france_ligue_one": "fl1",
          "soccer_france_ligue_two": "fr2", "soccer_netherlands_eredivisie": "ere", "soccer_turkey_super_league": "tur",
          "soccer_spl": "scop", "soccer_belgium_first_div": "bel", "soccer_uefa_champs_league": "ucl",
          "soccer_uefa_europa_league": "uel", "soccer_portugal_primeira_liga": None}
US = {v: k for k, v in pinnacle.ODDS_SPORTS.items()}  # basketball_nba -> nba ...
HORIZON = timedelta(hours=36)  # the games of tonight and tomorrow
# credits kept for the Polymarket runs until the 1st (about 45 a day for all keys, learnt on 23 Dec)
POLYMARKET_DAILY = 50


class Keys:
    """The-odds-api keys, the one with the most credits first, never below what the Polymarket runs need."""

    def __init__(self, client: httpx.Client):
        self.client, self.left, self.sports = client, {}, []
        for k in [v for name, v in pinnacle.env().items() if name.startswith("the_odds_api") and v]:
            r = client.get(f"{API}/sports", params={"apiKey": k})  # free: tells the credits left
            if r.status_code == 200 and r.headers.get("x-requests-remaining"):
                self.left[k] = float(r.headers["x-requests-remaining"])
                self.sports = self.sports or r.json()
        now = datetime.now(timezone.utc)
        days = ((now.replace(day=28) + timedelta(days=4)).replace(day=1) - now).days + 1
        self.spare = sum(self.left.values()) - POLYMARKET_DAILY * days - pinnacle.MIN_CREDITS * len(self.left)

    def get(self, path: str, cost: int, **params):
        if self.spare < cost or not self.left:
            return None
        key = max(self.left, key=self.left.get)
        r = self.client.get(f"{API}/{path}", params={"apiKey": key, **params})
        if r.headers.get("x-requests-remaining"):
            used = self.left[key] - float(r.headers["x-requests-remaining"])
            self.left[key] -= used
            self.spare -= used
        return r.json() if r.status_code == 200 else None


def collect() -> None:
    now = datetime.now(timezone.utc)
    with httpx.Client(timeout=30) as client:
        keys = Keys(client)
        tennis = [s["key"] for s in keys.sports if s["key"].startswith("tennis_") and s.get("active")]
        found, skipped = {}, []
        for sport in [*SOCCER, *tennis]:
            events = keys.get(f"sports/{sport}/odds", 1, bookmakers=books.BOOKMAKERS, markets="h2h", oddsFormat="american",
                              commenceTimeFrom=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                              commenceTimeTo=(now + HORIZON).strftime("%Y-%m-%dT%H:%M:%SZ"))
            if events is None:
                skipped.append(sport)
            elif events:
                found[sport] = events
    with connect() as conn:
        new = sum(books.record(conn, now, sport, events) for sport, events in found.items())
    print(f"{sum(map(len, found.values()))} games in {len(found)} competitions, {new} value bets"
          f" | credits spare {int(keys.spare)}" + (f" | skipped (no credits or error): {', '.join(skipped)}" if skipped else ""))


def espn_league(sport: str) -> str | None:
    lg = US.get(sport) or SOCCER.get(sport)
    return lg if lg in espn.LEAGUES else None  # the Euroleague and the NBL have no ESPN: the-odds-api scores


def settle(paid: bool = False) -> None:
    now = datetime.now(timezone.utc)
    with connect() as conn:
        conn.executescript(books.SCHEMA)
        conn.row_factory = None
        cols = [d[1] for d in conn.execute("PRAGMA table_info(book_bets)")]
        open_bets = [dict(zip(cols, r)) for r in conn.execute("SELECT * FROM book_bets WHERE status = 'en cours'")]
    due = [b for b in open_bets if datetime.fromisoformat(b["commence"].replace("Z", "+00:00")) < now - timedelta(hours=2)]
    scores = {}  # event id -> (home, away)
    by_league, other = defaultdict(set), defaultdict(list)
    for b in due:
        lg = espn_league(b["sport_key"])
        if lg:
            by_league[lg].update(espn_dates(datetime.fromisoformat(b["commence"].replace("Z", "+00:00"))))
        else:
            other[b["sport_key"]].append(b)
    with httpx.Client(timeout=30) as client:
        games = {lg: espn.scoreboard(client, lg, sorted(ds)) for lg, ds in by_league.items()}
        for b in due:
            lg = espn_league(b["sport_key"])
            if not lg or b["event_id"] in scores:
                continue
            hit = find_game(b["home"], b["away"], b["commence"], games.get(lg, []))
            if hit and hit[0].get("state") == "post" and hit[0]["home_score"] is not None:
                g, home_first = hit
                h, a = float(g["home_score"]), float(g["away_score"])
                scores[b["event_id"]] = (h, a) if home_first else (a, h)
        if other and paid:
            keys = Keys(client)
            for sport, bets in other.items():
                for e in keys.get(f"sports/{sport}/scores", 2, daysFrom=3) or []:
                    if e.get("completed") and e.get("scores"):
                        s = {x["name"]: float(x["score"]) for x in e["scores"]}
                        if e["home_team"] in s and e["away_team"] in s:
                            scores[e["id"]] = (s[e["home_team"]], s[e["away_team"]])
    done = []
    stamp = now.isoformat(timespec="seconds")
    for b in due:
        if b["event_id"] in scores:
            h, a = scores[b["event_id"]]
            status = books.outcome_of(b, h, a)
            done.append((status, books.pnl_of(b, status), f"{h:g}-{a:g}", stamp, b["id"]))
    with connect() as conn:
        conn.executemany("UPDATE book_bets SET status = ?, pnl = ?, score = ?, settled_at = ? WHERE id = ?", done)
    print(f"{len(open_bets)} open bets, {len(due)} games over, {len(done)} settled")


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect()
    else:
        settle(paid="--all" in sys.argv)
