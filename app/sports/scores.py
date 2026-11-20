"""Score models: one probability distribution of the final score per game.

Every game-level market (winner, spreads, totals, team totals, halves,
quarters, exact score, both teams to score...) is read off the same
distribution, so all our predictions for a game are consistent.

- Goals (soccer, hockey): independent Poisson goals per team.
- Points (basketball, football): normal home/away points, built from the
  margin and total distributions.
"""

import math
from statistics import NormalDist

N = NormalDist()
MAX_GOALS = 12


def _pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * lam**k / math.factorial(k)


class GoalsGame:
    """Poisson goals. `ot` (hockey): a regulation tie is decided 50/50 and adds one goal."""

    def __init__(self, lam_home: float, lam_away: float, ot: bool = False):
        self.lh, self.la, self.ot = max(lam_home, 0.02), max(lam_away, 0.02), ot

    def scaled(self, f: float) -> "GoalsGame":
        """Same game over a fraction f of the time (first half ~ 0.45 of goals)."""
        return GoalsGame(self.lh * f, self.la * f, ot=False)

    def scores(self):
        for h in range(MAX_GOALS):
            for a in range(MAX_GOALS):
                yield h, a, _pmf(h, self.lh) * _pmf(a, self.la)

    def prob(self, event) -> float:
        """P(event(home, away, ot_winner)). ot_winner is 'home'/'away'/None."""
        p = 0.0
        for h, a, q in self.scores():
            if self.ot and h == a:
                p += q * 0.5 * (event(h + 1, a, "home") + event(h, a + 1, "away"))
            else:
                p += q * event(h, a, None)
        return p

    def p_first_to_score(self, home: bool) -> float:
        share = self.lh / (self.lh + self.la) if home else self.la / (self.lh + self.la)
        return share * (1 - math.exp(-(self.lh + self.la)))

    @staticmethod
    def fit(p_home: float, p_away: float, total: float, ot: bool = False) -> "GoalsGame":
        """Split `total` expected goals so P(home win) - P(away win) matches."""
        target = p_home - p_away
        lo, hi = -total, total
        for _ in range(60):
            s = (lo + hi) / 2
            g = GoalsGame(total / 2 + s / 2, total / 2 - s / 2, ot)
            diff = g.prob(lambda h, a, _: h > a) - g.prob(lambda h, a, _: a > h)
            lo, hi = (s, hi) if diff < target else (lo, s)
        s = (lo + hi) / 2
        return GoalsGame(total / 2 + s / 2, total / 2 - s / 2, ot)


def fit_1x2(p_home: float, p_draw: float, p_away: float) -> GoalsGame:
    """Both goal rates from 1X2 alone: the draw probability pins the total."""
    best = None
    for i in range(10, 160):
        total = i * 0.05
        g = GoalsGame.fit(p_home, p_away, total)
        err = abs(g.prob(lambda h, a, _: h == a) - p_draw)
        if best is None or err < best[0]:
            best = (err, g)
    return best[1]


def fit_total_goals(line: float, p_over: float) -> float:
    """Expected total goals whose Poisson P(total > line) is p_over."""
    lo, hi = 0.1, 15.0
    for _ in range(60):
        lam = (lo + hi) / 2
        over = 1 - sum(_pmf(k, lam) for k in range(int(math.floor(line)) + 1))
        lo, hi = (lam, hi) if over < p_over else (lo, lam)
    return (lo + hi) / 2


class PointsGame:
    """Normal home/away points with given margin and total distributions."""

    def __init__(self, mu: float, total: float, sd_margin: float, sd_total: float):
        self.mu, self.total, self.sdm, self.sdt = mu, total, sd_margin, sd_total

    def scaled(self, f: float) -> "PointsGame":
        """A period worth a fraction f of the game (half 0.5, quarter 0.25)."""
        r = math.sqrt(f)
        return PointsGame(self.mu * f, self.total * f, self.sdm * r, self.sdt * r)

    def p_margin_over(self, x: float, home: bool = True) -> float:
        """P(team margin > x)."""
        mu = self.mu if home else -self.mu
        return 1 - N.cdf((x - mu) / self.sdm)

    def p_total_over(self, line: float) -> float:
        return 1 - N.cdf((line - self.total) / self.sdt)

    def p_team_over(self, line: float, home: bool) -> float:
        mean = (self.total + (self.mu if home else -self.mu)) / 2
        sd = math.sqrt(self.sdm**2 + self.sdt**2) / 2
        return 1 - N.cdf((line - mean) / sd)
