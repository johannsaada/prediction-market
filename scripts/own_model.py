"""Our own soccer model, from the scores only (no bookmaker odds), checked against the Pinnacle closing price.

Each team has an attack and a defence rating (log goals), each league a base rate and a home advantage.
Expected goals: home exp(base + home + att_h - def_a), away exp(base + att_a - def_h). The game is predicted
BEFORE its score is read (walk forward: a prediction only uses the games before it), then every rating takes
a step toward the score (gradient of the Poisson likelihood, step K). At each new season the ratings shrink
toward 0 (SHRINK) and a team new in the league starts at NEW. Goals: two Poisson laws with the Dixon-Coles
correction of the low scores (RHO). Probabilities of 1X2 and over/under 2.5 come from the score grid.

Shots (MIX < 1, "--shots"): the ratings step toward a mix of the goals and of the shots on target turned
into goals at the league's rate (MIX * goals + (1 - MIX) * conv * shots on target). Shots on target say more
about the strength of a team than its goals (fewer, luckier); a poor man's xG, in the files of the main leagues.

The settings are chosen on the seasons up to TRAIN_END only; the test seasons (TEST) are read once.
Rule set before the test (6 Dec): the model "beats Pinnacle" in a league only if its log loss on the 1X2 is
lower than that of the Pinnacle closing price (margin removed) on BOTH test seasons. The second question:
does the model add anything to Pinnacle? A blend log-odds(Pinnacle) + w * (log-odds(model) - log-odds(Pinnacle)),
w fitted on the training seasons, must lower the log loss on the test seasons.

  python -m scripts.own_model [path to games.db]
"""

import json
import math
import sqlite3
import sys
from collections import defaultdict

TRAIN_END = "2022-23"
TEST = ("2023-24", "2024-25")
MAX_GOALS = 10


def season_key(season: str, date: str) -> str:
    """'2024-25' (split season) or '2024' (calendar season); the files also write '2024/2025'."""
    if "/" in season:
        a, b = season.split("/")
        return f"{a}-{b[-2:]}"
    return season or date[:4]


def dc_grid(lh: float, la: float, rho: float) -> list[list[float]]:
    ph = [math.exp(-lh) * lh ** i / math.factorial(i) for i in range(MAX_GOALS + 1)]
    pa = [math.exp(-la) * la ** j / math.factorial(j) for j in range(MAX_GOALS + 1)]
    g = [[ph[i] * pa[j] for j in range(MAX_GOALS + 1)] for i in range(MAX_GOALS + 1)]
    g[0][0] *= 1 - lh * la * rho
    g[0][1] *= 1 + lh * rho
    g[1][0] *= 1 + la * rho
    g[1][1] *= 1 - rho
    s = sum(map(sum, g))
    return [[x / s for x in row] for row in g]


def markets(lh: float, la: float, rho: float) -> dict[str, float]:
    g = dc_grid(lh, la, rho)
    n = range(MAX_GOALS + 1)
    return {"H": sum(g[i][j] for i in n for j in n if i > j), "D": sum(g[i][i] for i in n),
            "A": sum(g[i][j] for i in n for j in n if i < j), "O": sum(g[i][j] for i in n for j in n if i + j > 2)}


class League:
    def __init__(self, k: float, shrink: float, new: float, mix: float = 1.0):
        self.k, self.shrink, self.new, self.mix = k, shrink, new, mix
        self.goals, self.on_target = 300.0, 1000.0  # running totals: goals per shot on target
        self.att, self.dfn = {}, {}
        self.base, self.home = math.log(1.35), 0.25
        self.season, self.teams_last, self.teams_now = None, set(), set()

    def start(self, season: str) -> None:
        if season != self.season:
            if self.season is not None:
                for t in self.att:
                    self.att[t] *= self.shrink
                    self.dfn[t] *= self.shrink
                self.teams_last = self.teams_now
            self.season, self.teams_now = season, set()

    def rating(self, team: str) -> None:
        if team not in self.att or (self.teams_last and team not in self.teams_last and team not in self.teams_now):
            self.att[team], self.dfn[team] = self.new, self.new  # new in the league (promoted) or first season
        self.teams_now.add(team)

    def expect(self, h: str, a: str) -> tuple[float, float]:
        return (math.exp(self.base + self.home + self.att[h] - self.dfn[a]),
                math.exp(self.base + self.att[a] - self.dfn[h]))

    def update(self, h: str, a: str, hg: int, ag: int, hst: int | None = None, ast: int | None = None) -> None:
        if self.mix < 1 and hst is not None and ast is not None:
            conv = self.goals / self.on_target
            self.goals, self.on_target = self.goals + hg + ag, self.on_target + hst + ast
            hg, ag = self.mix * hg + (1 - self.mix) * conv * hst, self.mix * ag + (1 - self.mix) * conv * ast
        lh, la = self.expect(h, a)
        eh, ea = hg - lh, ag - la
        k = self.k
        self.att[h] += k * eh
        self.dfn[a] -= k * eh
        self.att[a] += k * ea
        self.dfn[h] -= k * ea
        self.base += k * 0.05 * (eh + ea)
        self.home += k * 0.05 * eh


def load(path: str) -> list[dict]:
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    rows = c.execute("""SELECT g.game_id, g.league, g.season, g.date, g.home, g.away, g.hg, g.ag,
                               p.o1, p.ox, p.o2, ou.o1, ou.o2, g.stats
                        FROM games g
                        LEFT JOIN odds p ON p.game_id = g.game_id AND p.book = 'pinnacle' AND p.market = '1x2' AND p.moment = 'close'
                        LEFT JOIN odds ou ON ou.game_id = g.game_id AND ou.book = 'pinnacle' AND ou.market = 'ou' AND ou.moment = 'close'
                        WHERE g.hg IS NOT NULL AND g.ag IS NOT NULL
                        ORDER BY g.date, g.game_id""").fetchall()
    return [dict(id=r[0], league=r[1], season=season_key(r[2], r[3]), date=r[3], home=r[4], away=r[5], hg=r[6],
                 ag=r[7], pin=(r[8], r[9], r[10]) if r[8] else None, pou=(r[11], r[12]) if r[11] else None,
                 hst=(st := json.loads(r[13]) if r[13] else {}).get("HST"), ast=st.get("AST")) for r in rows]


def walk(games: list[dict], k: float, shrink: float, new: float, rho: float, mix: float = 1.0):
    """Predict every game before reading it. Yields (game, (lh, la)) for the games after each league's first season."""
    leagues, first = {}, {}
    for g in games:
        lg = leagues.get(g["league"]) or leagues.setdefault(g["league"], League(k, shrink, new, mix))
        first.setdefault(g["league"], g["season"])
        lg.start(g["season"])
        lg.rating(g["home"])
        lg.rating(g["away"])
        if g["season"] != first[g["league"]]:
            yield g, lg.expect(g["home"], g["away"])
        lg.update(g["home"], g["away"], g["hg"], g["ag"], g["hst"], g["ast"])


def is_train(season: str) -> bool:
    return season <= TRAIN_END if "-" in season else season <= TRAIN_END[:4]


def is_test(season: str) -> str | None:
    """'2023-24' / '2024-25' for the main leagues; calendar seasons 2023 / 2024 for the other ones."""
    for t in TEST:
        if season == t or season == t[:4]:
            return t
    return None


def outcome(g: dict) -> int:
    return 0 if g["hg"] > g["ag"] else 1 if g["hg"] == g["ag"] else 2


def fair(odds: tuple) -> list[float]:
    inv = [1 / o for o in odds]
    s = sum(inv)
    return [x / s for x in inv]


def logloss(games: list[dict], k: float, shrink: float, new: float, rho: float, mix: float = 1.0) -> float:
    tot = n = 0
    for g, (lh, la) in walk(games, k, shrink, new, rho, mix):
        if is_train(g["season"]):
            m = markets(lh, la, rho)
            tot -= math.log(max(1e-9, (m["H"], m["D"], m["A"])[outcome(g)]))
            n += 1
    return tot / n


def tune(games: list[dict]) -> tuple:
    """Coordinate search on the training seasons only."""
    best = [0.04, 0.8, -0.15, -0.05]
    grids = ([0.02, 0.03, 0.04, 0.06, 0.08], [0.5, 0.65, 0.8, 0.9, 1.0], [-0.4, -0.25, -0.15, -0.05, 0.0], [-0.12, -0.08, -0.05, 0.0])
    score = logloss(games, *best)
    for _ in range(2):
        for i, grid in enumerate(grids):
            for v in grid:
                trial = list(best)
                trial[i] = v
                s = logloss(games, *trial)
                if s < score - 1e-6:
                    score, best = s, trial
        print(f"  settings k={best[0]} shrink={best[1]} new={best[2]} rho={best[3]}: train log loss {score:.4f}", flush=True)
    return tuple(best)


def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def blend(pin: list[float], mod: list[float], w: float) -> list[float]:
    """Pinnacle moved toward the model by w in log space (multinomial: on the log of each probability)."""
    z = [math.log(max(p, 1e-9)) + w * (math.log(max(m, 1e-9)) - math.log(max(p, 1e-9))) for p, m in zip(pin, mod)]
    e = [math.exp(x) for x in z]
    s = sum(e)
    return [x / s for x in e]


def evaluate(games: list[dict], k: float, shrink: float, new: float, rho: float, mix: float = 1.0) -> None:
    rows = []  # (league, test season or None, train?, model probs, pinnacle fair, outcome, pinnacle odds, ou)
    for g, (lh, la) in walk(games, k, shrink, new, rho, mix):
        if not g["pin"]:
            continue
        m = markets(lh, la, rho)
        rows.append((g["league"], is_test(g["season"]), is_train(g["season"]), [m["H"], m["D"], m["A"]], fair(g["pin"]),
                     outcome(g), g["pin"], g, m["O"]))

    # blend weight fitted on the training seasons
    train = [r for r in rows if r[2]]
    best_w, best_ll = 0.0, None
    for w in [i / 20 for i in range(0, 11)]:
        ll = -sum(math.log(blend(r[4], r[3], w)[r[5]]) for r in train) / len(train)
        if best_ll is None or ll < best_ll:
            best_w, best_ll = w, ll
    print(f"\nblend weight fitted on training seasons: w = {best_w} (0 = Pinnacle alone)")

    print("\n1X2 log loss on the test seasons (lower = better). model / Pinnacle close / blend; beats = model < Pinnacle both seasons")
    by = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0.0]))
    for lg, t, _, mod, pin, y, *_ in rows:
        if t:
            for key in (lg, "ALL"):
                b = by[key][t]
                b[0] += 1
                b[1] -= math.log(max(mod[y], 1e-9))
                b[2] -= math.log(pin[y])
                b[3] -= math.log(blend(pin, mod, best_w)[y])
    for lg in sorted(by, key=lambda x: (x != "ALL", x)):
        parts, beats, helps = [], True, True
        for t in TEST:
            n, a, p, bl = by[lg][t]
            if not n:
                beats = helps = False
                parts.append(f"{t}: -")
                continue
            beats &= a < p
            helps &= bl < p
            parts.append(f"{t}: {n:5} games {a / n:.4f} / {p / n:.4f} / {bl / n:.4f}")
        print(f"  {lg:4} " + " | ".join(parts) + f"  {'BEATS' if beats else 'no'}{' | blend helps' if helps else ''}")

    print("\nBets at the Pinnacle closing odds where model value p*odds - 1 > edge (test seasons, 1X2, $1 each)")
    for edge in (0.0, 0.05, 0.10, 0.20):
        for t in TEST:
            n = pnl = 0.0
            for lg, tt, _, mod, pin, y, odds, *_ in rows:
                if tt != t:
                    continue
                for i in range(3):
                    if mod[i] * odds[i] - 1 > edge:
                        n += 1
                        pnl += odds[i] - 1 if i == y else -1
            print(f"  edge > {edge:.2f} {t}: {int(n):6} bets  ROI {100 * pnl / n if n else 0:+.2f}%")

    ou = [(r[8], r[7]) for r in rows if r[1] and r[7]["pou"]]
    if ou:
        ll_m = ll_p = 0.0
        for po, g in ou:
            over = g["hg"] + g["ag"] > 2
            fo = fair(g["pou"])[0]
            ll_m -= math.log(po if over else 1 - po)
            ll_p -= math.log(fo if over else 1 - fo)
        print(f"\nover/under 2.5, test seasons: {len(ou)} games, log loss model {ll_m / len(ou):.4f} / Pinnacle {ll_p / len(ou):.4f}")


def main() -> None:
    path = next((a for a in sys.argv[1:] if not a.startswith("--")), "data/games.db")
    games = load(path)
    print(f"{len(games)} games with a score")
    if "--shots" in sys.argv:  # only the leagues whose files give the shots on target
        leagues = {g["league"] for g in games if g["hst"] is not None}
        games = [g for g in games if g["league"] in leagues]
        print(f"{len(games)} games in the {len(leagues)} leagues with shots")
        settings = tune(games)
        print("\n######## goals only")
        evaluate(games, *settings)
        best = min((logloss(games, *settings, m), m) for m in (0.8, 0.6, 0.4, 0.2, 0.0))
        print(f"\n######## goals + shots on target: mix {best[1]} (train log loss {best[0]:.4f})")
        evaluate(games, *settings, best[1])
        return
    settings = tune(games)
    evaluate(games, *settings)


if __name__ == "__main__":
    main()
