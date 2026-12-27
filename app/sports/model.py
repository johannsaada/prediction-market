"""Sports prediction model v1: bookmaker consensus blended with our own stats.

- Bookmaker: DraftKings closing odds (via ESPN) with the margin removed.
- Own stats, US sports: expected margin from season points for/against,
  shrunk toward average early in the season, plus home advantage.
- Own stats, national-team soccer: World Football Elo -> Poisson score model.
- Blend: BOOK_WEIGHT on the bookmaker (much sharper than any simple model),
  the rest on our stats. Weights are priors, to be fitted on Brier score.

Margins/totals are modelled as normal distributions (basketball, football)
or Poisson (hockey, soccer goals).
"""

import math
from statistics import NormalDist

N = NormalDist()
BOOK_WEIGHT = 0.7

# Standard deviation of the final margin / total, and home advantage (points).
SPORT = {
    "nba": {"margin_sd": 12.5, "total_sd": 19.0, "hfa": 2.0, "shrink": 10},
    "nfl": {"margin_sd": 13.5, "total_sd": 13.5, "hfa": 1.5, "shrink": 6},
    "cbb": {"margin_sd": 11.0, "total_sd": 17.0, "hfa": 3.0, "shrink": 8},
    "nhl": {"margin_sd": 2.4, "total_sd": None, "hfa": 0.15, "shrink": 15},
    "cfb": {"margin_sd": 15.5, "total_sd": 16.0, "hfa": 2.5, "shrink": 6},
    "cwbb": {"margin_sd": 11.0, "total_sd": 15.0, "hfa": 3.0, "shrink": 8},
    # v8.3.1 (Pinnacle's odds only, no standings): 40-minute FIBA games, close to college basketball
    "euroleague": {"margin_sd": 11.5, "total_sd": 16.0, "hfa": 2.5, "shrink": 8},
    "bknbl": {"margin_sd": 11.5, "total_sd": 17.0, "hfa": 2.5, "shrink": 8},
}


def implied(american: float | None) -> float | None:
    if american is None:
        return None
    return 100 / (american + 100) if american > 0 else -american / (-american + 100)


def devig(*americans: float | None) -> list[float] | None:
    """Remove the bookmaker margin (multiplicative normalisation)."""
    probs = [implied(a) for a in americans]
    if any(p is None for p in probs):
        return None
    total = sum(probs)
    return [p / total for p in probs]


def logit_pool(probs: list[tuple[float, float]]) -> float:
    """Weighted average in log-odds space: [(prob, weight), ...]."""
    z = sum(w * math.log(p / (1 - p)) for p, w in probs) / sum(w for _, w in probs)
    return 1 / (1 + math.exp(-z))


def clamp(p: float) -> float:
    return min(max(p, 0.005), 0.995)


# ---------- US sports: normal margin / total ----------

def own_margin_total(league: str, home: dict, away: dict, league_avg: float) -> tuple[float, float]:
    """Expected home margin and total from season stats, shrunk to the league average."""
    cfg = SPORT[league]

    def rating(t):  # points above average, offence and defence
        w = t["games"] / (t["games"] + cfg["shrink"])
        return w * (t["pf"] - league_avg), w * (league_avg - t["pa"])

    h_off, h_def = rating(home)
    a_off, a_def = rating(away)
    home_pts = league_avg + h_off - a_def + cfg["hfa"] / 2
    away_pts = league_avg + a_off - h_def - cfg["hfa"] / 2
    return home_pts - away_pts, home_pts + away_pts


def book_margin(game: dict, sd: float) -> float | None:
    """Home margin implied by the bookmaker spread and its (devigged) prices."""
    if game["spread_home"] is None:
        return None
    q = devig(game["spread_home_odds"], game["spread_away_odds"])
    p_cover = q[0] if q else 0.5
    return -game["spread_home"] + sd * N.inv_cdf(clamp(p_cover))


def book_total(game: dict, sd: float) -> float | None:
    if game["total"] is None:
        return None
    q = devig(game["over_odds"], game["under_odds"])
    p_over = q[0] if q else 0.5
    return game["total"] + sd * N.inv_cdf(clamp(p_over))


# ---------- Poisson (hockey totals, soccer) ----------

def poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * lam**k / math.factorial(k)


def poisson_over(line: float, lam: float) -> float:
    return 1 - sum(poisson_pmf(k, lam) for k in range(int(math.floor(line)) + 1))


def fit_lambda(line: float, p_over: float) -> float:
    lo, hi = 0.1, 15.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if poisson_over(line, mid) < p_over else (lo, mid)
    return (lo + hi) / 2


def soccer_1x2(lam_home: float, lam_away: float) -> tuple[float, float, float]:
    win = draw = loss = 0.0
    for h in range(11):
        for a in range(11):
            p = poisson_pmf(h, lam_home) * poisson_pmf(a, lam_away)
            if h > a:
                win += p
            elif h == a:
                draw += p
            else:
                loss += p
    s = win + draw + loss
    return win / s, draw / s, loss / s


def soccer_elo_1x2(elo_home: float, elo_away: float, total_goals: float = 2.5,
                   home_adv: float = 100) -> tuple[float, float, float]:
    """World Football Elo expectation -> 1X2 via a Poisson score model.

    Elo gives the expected result We = P(win) + P(draw) / 2. We pick the goal
    supremacy whose Poisson 1X2 reproduces We, at a typical total of goals.
    """
    we = 1 / (10 ** (-(elo_home + home_adv - elo_away) / 400) + 1)
    lo, hi = -4.0, 4.0
    for _ in range(60):
        s = (lo + hi) / 2
        w, d, _ = soccer_1x2(max(total_goals / 2 + s / 2, 0.05), max(total_goals / 2 - s / 2, 0.05))
        lo, hi = (s, hi) if w + d / 2 < we else (lo, s)
    s = (lo + hi) / 2
    return soccer_1x2(max(total_goals / 2 + s / 2, 0.05), max(total_goals / 2 - s / 2, 0.05))
