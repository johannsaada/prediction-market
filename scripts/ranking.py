"""Where are we good? Grade every sport, competition and bet type, all nights so far.

For each segment and each model (v2 "sports_all", v3 "sports_v3", v4 "sports_v4", v5 "sports_v5" = v4 picks bought with resting orders,
v6 "sports_v6" = v4 refitted per bet type, v7 "sports_v7" = v6 on books of 2c or less,
v8 "sports_v8" = v7 taken in the last 75 minutes before kick-off,
v9 "sports_v9" = side markets mispriced against the main market of the same game,
v9.5 "sports_v95" = v9 after fees, only if the ask holds $10,
v9.6 / v9.7 / v9.8 = v9 if the ask holds $10 / the same without 10-30 c / v9 without 10-30 c):
- picks, distinct games, win rate vs model expectation vs average price paid;
- P&L with a 95% interval computed game by game (bets of one game are
  linked, so the game is the unit, not the bet);
- skill = how much more precise the model is than the Polymarket mid
  (Brier score, in %; positive = better than the market), on tight books
  only (spread <= TIGHT): on a wider book the mid is not a price anyone
  trades at, and beating it says nothing.

Grade:
  A  P&L positive even at the low end of its 95% interval: proven edge
  B  P&L positive and more precise than the market: promising
  C  more precise than the market but P&L negative: model good, price too high
  D  less precise than the market, P&L above -5%
  E  less precise than the market, P&L at or below -5%
  ?  fewer than MIN_GAMES games: not enough data yet

Cancelled games (refunded 50/50) and empty books are left out, as in the
other reports. Writes data/reports/<date>-classement.txt and data/classement.html.
"""

import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.analysis.bets import FULL_10_ONLY, full_10
from app.database.sqlite import connect
from app.sports import espn
from scripts.export_predictions import ISRAEL, LEAGUES, night_of
from scripts.sports_predict import split_kind

MIN_GAMES = 10
NO_SELLER = 0.25
TIGHT = 0.10
# The versions shown (the others stopped on 29 Nov); each counts only the bets where the whole $10 was on sale.
MODELS = {"sports_v991": "v9.9.1", "sports_v99": "v9.9", "sports_v97": "v9.7", "sports_v96": "v9.6", "sports_v9": "v9", "sports_v82": "v8.2", "sports_v81": "v8.1", "sports_v83": "v8.3", "sports_v84": "v8.4", "sports_v831": "v8.3.1", "sports_v832": "v8.3.2", "sports_v11": "v11", "sports_v111": "v11.1", "sports_v83k": "v8.3K",
          "sports_v8": "v8", "sports_v72": "v7.2", "sports_v71": "v7.1", "sports_v7": "v7", "sports_v4": "v4"}
HTML = Path("data/classement.html")
REPORTS = Path("data/reports")
GROUPS = {"moneyline": "Vainqueur", "spreads": "Handicap", "totals": "Total",
          "team_totals": "Total d'une équipe", "exact_score": "Score exact"}


def sport(league: str) -> str:
    if league in espn.SOCCER:
        return "Football"
    return {"nba": "Basket", "cbb": "Basket", "cwbb": "Basket", "euroleague": "Basket", "bknbl": "Basket", "atp": "Tennis", "wta": "Tennis", "itf": "Tennis",
            "cs2": "E-sport", "dota2": "E-sport", "val": "E-sport", "lol": "E-sport", "mlbb": "E-sport",
            "codmw": "E-sport", "r6siege": "E-sport", "ow": "E-sport", "nfl": "Football US",
            "cfb": "Football US", "nhl": "Hockey"}.get(league, league)


def bet_type(market_type: str) -> str:
    period, base = split_kind(market_type or "")
    if period is not None or base in ("halftime_result", "result"):
        return "Période (mi-temps, quart-temps)"
    return GROUPS.get(base, "Autres (BTTS, 1er à marquer…)")


def absents(r: dict) -> str:
    if r["absents"] is None:
        return "non mesuré"
    n = sum(int(x) for x in r["absents"].split("-"))
    return "0 absent (ou pas de données)" if n == 0 else "1 à 2 absents" if n <= 2 else "3 absents ou plus"


def load() -> list[dict]:
    with connect() as conn:
        columns = {r[1] for r in conn.execute("PRAGMA table_info(predictions)")}
        for col, kind in (("alert", "TEXT"), ("p_v3", "REAL"), ("p_pin", "REAL"), ("p_v4", "REAL"), ("absents", "TEXT"), ("p_v6", "REAL")):
            if col not in columns:
                conn.execute(f"ALTER TABLE predictions ADD COLUMN {col} {kind}")
        rows = [dict(r) for r in conn.execute(
            f"""
            SELECT pp.strategy, pp.opened_at, pp.token_id, pp.pnl, pp.payout, pp.contracts, pp.cost, p.ask_size,
                   p.event_slug, p.start_time, p.market_type, p.best_ask, p.best_bid, p.alert,
                   p.p_pin, p.absents,
                   CASE pp.strategy WHEN 'sports_v3' THEN p.p_v3 WHEN 'sports_v4' THEN p.p_v4 WHEN 'sports_v5' THEN p.p_v4 WHEN 'sports_v6' THEN p.p_v6 WHEN 'sports_v7' THEN p.p_v6 WHEN 'sports_v8' THEN p.p_v6 WHEN 'sports_v81' THEN p.p_v6 WHEN 'sports_v71' THEN p.p_v6 WHEN 'sports_v82' THEN p.p_v6 WHEN 'sports_v83' THEN p.p_v6 WHEN 'sports_v84' THEN p.p_v6 WHEN 'sports_v831' THEN p.p_v6 WHEN 'sports_v83k' THEN p.p_v6 WHEN 'sports_v72' THEN p.p_v6 ELSE p.p_model END AS p
            FROM paper_positions pp
            JOIN predictions p ON p.token_id = pp.token_id AND p.taken_at = pp.opened_at
            WHERE pp.strategy IN ({','.join('?' * len(MODELS))}) AND pp.status = 'closed'
            """, tuple(MODELS))]
    out = []
    for r in rows:
        if r["p"] is None or 0.001 < r["payout"] < r["contracts"] - 0.001:
            continue  # cancelled game
        if r["best_ask"] - r["p"] > NO_SELLER:
            continue  # empty book
        if r["strategy"] in FULL_10_ONLY and not full_10(r):
            continue  # the whole $10 was not on sale
        league = r["event_slug"].split("-")[0]
        r.update(league=league, sport=sport(league), type=bet_type(r["market_type"]), won=int(r["pnl"] > 0), night=night_of(r["opened_at"]),
                 game=r["event_slug"].replace("-more-markets", "").replace("-exact-score", "")
                 .replace("-halftime-result", ""))
        out.append(r)
    return out


def stats(rows: list[dict]) -> dict:
    n = len(rows)
    staked = sum(r["cost"] for r in rows)
    pnl = sum(r["pnl"] for r in rows)
    by_game = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        by_game[r["game"]][0] += r["pnl"]
        by_game[r["game"]][1] += r["cost"]
    g = len(by_game)
    # ROI interval, game by game: ratio estimator with its standard error.
    roi = pnl / staked
    if g > 1:
        mean_cost = staked / g
        var = sum((p - roi * c) ** 2 for p, c in by_game.values()) / (g - 1)
        half = 1.96 * math.sqrt(var / g) / mean_cost
    else:
        half = float("inf")
    priced = [r for r in rows if r["best_bid"] is not None and r["best_ask"] - r["best_bid"] <= TIGHT]
    brier_model = sum((r["p"] - r["won"]) ** 2 for r in priced) / len(priced) if priced else None
    brier_mkt = sum(((r["best_ask"] + r["best_bid"]) / 2 - r["won"]) ** 2 for r in priced) / len(priced) if priced else None
    skill = (brier_mkt - brier_model) / brier_mkt if priced and brier_mkt else None
    if g < MIN_GAMES:
        grade = "?"
    elif roi - half > 0:
        grade = "A"
    elif roi > 0 and (skill or 0) > 0:
        grade = "B"
    elif (skill or 0) > 0:
        grade = "C"
    else:
        grade = "D" if roi > -0.05 else "E"
    return {"n": n, "games": g, "won": sum(r["won"] for r in rows) / n, "expected": sum(r["p"] for r in rows) / n,
            "price": sum(r["best_ask"] for r in rows) / n, "pnl": pnl, "roi": roi,
            "roi_lo": roi - half, "roi_hi": roi + half, "skill": skill, "grade": grade}


def tables(rows: list[dict]) -> dict:
    """{model: {dimension: [(segment, stats), ...]}}, best grade first."""
    dims = {
        "Sport": lambda r: r["sport"],
        "Compétition": lambda r: LEAGUES.get(r["league"], r["league"]),
        "Type de pari": lambda r: r["type"],
        "Sport × type de pari": lambda r: f"{r['sport']} · {r['type']}",
        "Contrôle avant pari": lambda r: (r["alert"] or "aucune alerte").split(":")[0],
        "Source des cotes": lambda r: "Pinnacle" if r["p_pin"] is not None else "DraftKings seul",
        "Absents (foot, api-football)": absents,
        "Nuit": lambda r: r["night"],
    }
    order = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4, "?": 5}
    out = {}
    for strategy, name in MODELS.items():
        mine = [r for r in rows if r["strategy"] == strategy]
        if not mine:
            continue
        out[name] = {"Tout": [("Tous les paris", stats(mine))]}
        for dim, key in dims.items():
            seg = defaultdict(list)
            for r in mine:
                seg[key(r)].append(r)
            res = [(k, stats(v)) for k, v in seg.items()]
            if dim == "Nuit":
                res.sort(key=lambda kv: kv[0])
            else:
                res.sort(key=lambda kv: (order[kv[1]["grade"]], -kv[1]["roi"]))
            out[name][dim] = res
    return out


def text(result: dict) -> str:
    pct = lambda x: "  n/a" if x is None else f"{x:+6.1%}"
    lines = []
    for model, dims in result.items():
        lines.append(f"\n################ MODEL {model} ################")
        for dim, segs in dims.items():
            lines.append(f"\n{dim}")
            lines.append(f"  {'segment':40s} note  paris matchs  gagnés  prévu   prix   gain/perte (intervalle 95%)    précision vs marché")
            for k, s in segs:
                lines.append(
                    f"  {k[:40]:40s}  {s['grade']}  {s['n']:6d} {s['games']:5d}  {s['won']:6.1%} {s['expected']:6.1%} {s['price']:6.1%}"
                    f"  {s['pnl']:+8.0f}$ {s['roi']:+6.1%} ({s['roi_lo']:+6.1%} à {s['roi_hi']:+6.1%})   {pct(s['skill'])}")
    return "\n".join(lines)


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Classement — où le modèle est-il bon ?</title>
<style>
body{margin:0;font:14px/1.45 system-ui,"Segoe UI",sans-serif;background:#f4f5f7;color:#1b1f24}
header{background:#1f4e78;color:#fff;padding:20px 28px}header h1{margin:0 0 4px;font-size:20px}header p{margin:0;opacity:.8}
.bar{padding:14px 28px;display:flex;gap:10px;align-items:center}select{padding:7px 10px;border:1px solid #cbd5e1;border-radius:8px;font:inherit}
.legend{padding:0 28px;color:#6b7280;font-size:12px;max-width:1100px}
section{margin:14px 28px;background:#fff;border:1px solid #e5e7eb;border-radius:12px;overflow:hidden}
h2{margin:0;padding:10px 16px;font-size:15px;border-bottom:1px solid #e5e7eb}
table{width:100%;border-collapse:collapse}th{text-align:left;font-size:11px;text-transform:uppercase;color:#6b7280;padding:8px 12px}
td{padding:6px 12px;border-top:1px solid #e5e7eb;font-variant-numeric:tabular-nums;white-space:nowrap}td:first-child{white-space:normal}
.g{display:inline-block;width:24px;text-align:center;border-radius:6px;font-weight:700}
.gA{background:#16a34a;color:#fff}.gB{background:#bbf7d0;color:#166534}.gC{background:#fef3c7;color:#92400e}
.gD{background:#fee2e2;color:#991b1b}.gE{background:#dc2626;color:#fff}.gQ{background:#e5e7eb;color:#6b7280}
.pos{color:#16a34a}.neg{color:#dc2626}
</style></head><body>
<header><h1>Classement — où le modèle est-il le plus performant ?</h1><p>Toutes les nuits cumulées. Mis à jour le __GENERATED__.</p></header>
<p class="legend"><b>Note</b> : A = gain positif même au bas de l'intervalle (avantage prouvé) · B = gain positif et plus précis que le marché (prometteur) ·
C = plus précis que le marché mais gain négatif (bon modèle, prix trop cher) · D = moins précis que le marché, perte inférieure à 5 % · E = moins précis, perte de 5 % ou plus ·
? = moins de __MIN__ matchs, pas assez de données. <b>Intervalle</b> calculé match par match (les paris d'un même match sont liés).
<b>Précision vs marché</b> : de combien le modèle se trompe moins que le prix Polymarket (positif = meilleur que le marché),
mesurée seulement sur les carnets bien remplis (écart achat/vente ≤ 10 cts) : ailleurs, le milieu du carnet n'est pas un vrai prix.
Matchs annulés et carnets vides exclus.</p>
<div class="bar"><select id="model"></select></div><div id="out"></div>
<script>
const DATA = __DATA__;
const $ = s => document.querySelector(s);
const pct = (x, sign) => x == null ? '—' : (sign && x >= 0 ? '+' : '') + (x * 100).toFixed(1).replace('.', ',') + ' %';
Object.keys(DATA).forEach(m => $('#model').insertAdjacentHTML('beforeend', `<option value="${m}">Modèle ${m}</option>`));
function render() {
  const dims = DATA[$('#model').value];
  $('#out').innerHTML = Object.entries(dims).map(([dim, segs]) => `<section><h2>${dim}</h2><table>
    <tr><th>Segment</th><th>Note</th><th>Paris</th><th>Matchs</th><th>Gagnés</th><th>Prévu</th><th>Prix moyen</th><th>Gain / perte</th><th>Intervalle 95 %</th><th>Précision vs marché</th></tr>
    ${segs.map(([k, s]) => `<tr><td>${k}</td><td><span class="g g${s.grade === '?' ? 'Q' : s.grade}">${s.grade}</span></td>
      <td>${s.n}</td><td>${s.games}</td><td>${pct(s.won)}</td><td>${pct(s.expected)}</td><td>${pct(s.price)}</td>
      <td class="${s.pnl >= 0 ? 'pos' : 'neg'}">${(s.pnl >= 0 ? '+' : '') + Math.round(s.pnl)} $ (${pct(s.roi, 1)})</td>
      <td>${isFinite(s.roi_lo) ? pct(s.roi_lo, 1) + ' à ' + pct(s.roi_hi, 1) : '—'}</td>
      <td class="${(s.skill || 0) >= 0 ? 'pos' : 'neg'}">${pct(s.skill, 1)}</td></tr>`).join('')}</table></section>`).join('');
}
$('#model').addEventListener('change', render); render();
</script></body></html>"""


def main() -> None:
    result = tables(load())
    now = datetime.now(timezone.utc)
    REPORTS.mkdir(parents=True, exist_ok=True)
    report = text(result)
    (REPORTS / f"{now:%Y-%m-%d}-classement.txt").write_text(report, encoding="utf-8")
    finite = lambda x: x if not isinstance(x, float) or math.isfinite(x) else None
    safe = {m: {d: [(k, {f: finite(v) for f, v in st.items()}) for k, st in segs] for d, segs in dims.items()}
            for m, dims in result.items()}
    HTML.write_text(PAGE.replace("__DATA__", json.dumps(safe, ensure_ascii=False))
                        .replace("__MIN__", str(MIN_GAMES))
                        .replace("__GENERATED__", (now + ISRAEL).strftime("%d/%m/%Y à %H:%M")),
                    encoding="utf-8")
    print(report)
    print(f"\n-> {HTML.resolve()}")


if __name__ == "__main__":
    main()
