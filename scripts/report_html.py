"""Readable HTML page of the sports picks: data/pronostics.html.

One card per game (Israel time), main bets first (winner, spread, total),
other bets folded. Filters: night, model (v4 / v7 / v8 / v9 / v9.6 / v9.7, the versions kept on 29 Nov), competition, bet type,
search, edge only.
Run again after sports_report to show results.
"""

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.analysis.bets import FULL_10_ONLY, full_10
from scripts.export_predictions import ISRAEL, LEAGUES, load_rows, night_of

OUTPUT = Path("data/pronostics.html")
MAIN = ("Vainqueur", "Handicap", "Total")

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pronostics sport</title>
<style>
  :root { --bg:#f4f5f7; --card:#fff; --ink:#1b1f24; --muted:#6b7280; --line:#e5e7eb;
          --blue:#1f4e78; --green:#16a34a; --green-bg:#dcfce7; --red:#dc2626; --red-bg:#fee2e2; --amber:#b45309; --amber-bg:#fef3c7; }
  * { box-sizing:border-box }
  body { margin:0; font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--ink) }
  header { background:var(--blue); color:#fff; padding:22px 28px }
  header h1 { margin:0 0 4px; font-size:20px; font-weight:650 }
  header p { margin:0; opacity:.8 }
  .tiles { display:flex; gap:12px; flex-wrap:wrap; padding:18px 28px 0 }
  .tile { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:12px 16px; min-width:150px }
  .tile b { display:block; font-size:22px; font-variant-numeric:tabular-nums }
  .tile span { color:var(--muted); font-size:12px }
  .bar { position:sticky; top:0; z-index:5; display:flex; gap:10px; flex-wrap:wrap; align-items:center;
         padding:14px 28px; background:var(--bg); border-bottom:1px solid var(--line) }
  select, input[type=search] { padding:7px 10px; border:1px solid #cbd5e1; border-radius:8px; background:#fff; font:inherit }
  input[type=search] { min-width:220px }
  label.chk { display:flex; gap:6px; align-items:center; color:var(--muted) }
  #count { margin-left:auto; color:var(--muted) }
  main { padding:18px 28px 60px; display:grid; gap:14px }
  .game { background:var(--card); border:1px solid var(--line); border-radius:12px; overflow:hidden }
  .game > h2 { margin:0; padding:12px 16px; font-size:15px; display:flex; gap:12px; align-items:baseline; border-bottom:1px solid var(--line) }
  .game > h2 .time { font-variant-numeric:tabular-nums; color:var(--blue); font-weight:700 }
  .game > h2 .comp { margin-left:auto; color:var(--muted); font-weight:500; font-size:12px }
  table { width:100%; border-collapse:collapse }
  th { text-align:left; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); font-weight:600; padding:8px 16px }
  td { padding:7px 16px; border-top:1px solid var(--line); vertical-align:middle }
  td.num { font-variant-numeric:tabular-nums; white-space:nowrap }
  .kind { color:var(--muted); white-space:nowrap }
  .prob { display:flex; align-items:center; gap:8px; min-width:130px }
  .prob i { display:block; height:6px; border-radius:3px; background:var(--blue); opacity:.75 }
  .tag { display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; white-space:nowrap }
  .up { background:var(--green-bg); color:var(--green) } .down { background:var(--red-bg); color:var(--red) }
  .flat { background:#f1f5f9; color:var(--muted) } .warn { background:var(--amber-bg); color:var(--amber) }
  details summary { cursor:pointer; padding:9px 16px; color:var(--blue); border-top:1px solid var(--line); user-select:none }
  .legend { color:var(--muted); font-size:12px; padding:0 28px }
  .hidden { display:none }
</style></head>
<body>
<header><h1>Pronostics sport</h1>
<p>Un pari virtuel de 10 $ sur l'issue que le modèle juge la plus probable. Heures d'Israël. Généré le __GENERATED__.</p></header>
<div class="tiles" id="tiles"></div>
<p class="legend">Proba = chance que notre pronostic gagne selon le modèle. v2 : 70 % cotes DraftKings, 30 % nos stats.
v3 : v2 mélangée au prix Polymarket (poids recalés sur les résultats ; périodes et totaux d'équipe = prix Polymarket).
v4 : comme la v3, mais avec les cotes Pinnacle (plus précises) à la place de DraftKings quand elles existent.
v5 : mêmes paris que la v4, mais achetés avec un ordre posé à notre prix (le meilleur prix d'achat du carnet) au lieu du prix affiché ; seuls les ordres réellement servis par de vraies ventes avant le match comptent.
v6 : comme la v4, mais le mélange cotes / prix Polymarket est recalé pour chaque type de pari sur tous les résultats déjà connus.
v7 : les mêmes paris que la v6, mais seulement quand l'écart entre prix de vente et prix d'achat est de 2 cents ou moins (paris pas chers) ; les autres marchés sont sautés.
v8 : la règle de la v7, mais le pari est pris dans les 75 minutes avant le match (une prise toutes les heures) au lieu de 18h.
v9 : seulement les matchs où le modèle et Polymarket sont d'accord sur le vainqueur ; on parie les autres marchés (handicap, total, score exact…) quand le carnet est pas cher et que le modèle voit 0 à 6 cents d'avance.
v9.5 : la règle de la v9, mais l'avance est comptée après les frais Polymarket, et on ne parie que si les 10 $ sont vraiment en vente au prix affiché.
v9.6 : la v9, seulement si les 10 $ sont en vente (l'avance reste comptée avant frais, comme la v9).
v9.7 : la v9.6, sans les paris à 10-30 cents.
v9.8 : la v9, sans les paris à 10-30 cents (pas de vérification des 10 $).
Prix = coût d'un contrat Polymarket qui rapporte 1 $. Avantage = proba − prix : vert si ≥ 3 cts.
« Pas de vendeur réel » = prix affiché bien au-dessus de notre proba : carnet vide, exclu du gain/perte.
« Annulé » = match remboursé 50/50, exclu aussi.</p>
<div class="bar">
  <select id="night"></select>
  <select id="model"><option value="sports_v4">Modèle v4</option><option value="sports_v7">Modèle v7</option><option value="sports_v8">Modèle v8</option><option value="sports_v71">Modèle v7.1</option><option value="sports_v72">Modèle v7.2</option><option value="sports_v81">Modèle v8.1</option><option value="sports_v82">Modèle v8.2</option><option value="sports_v83">Modèle v8.3</option><option value="sports_v84">Modèle v8.4</option><option value="sports_v831">Modèle v8.3.1</option><option value="sports_v832">Modèle v8.3.2</option><option value="sports_v11">Modèle v11</option><option value="sports_v111">Modèle v11.1</option><option value="sports_v83k">Modèle v8.3K</option><option value="sports_v9">Modèle v9</option><option value="sports_v96">Modèle v9.6</option><option value="sports_v97">Modèle v9.7</option><option value="sports_v99">Modèle v9.9</option><option value="sports_v991">Modèle v9.9.1</option></select>
  <select id="comp"><option value="">Toutes les compétitions</option></select>
  <select id="type"><option value="main">Vainqueur, handicap, total</option><option value="">Tous les types de paris</option></select>
  <input type="search" id="q" placeholder="Rechercher une équipe…">
  <label class="chk"><input type="checkbox" id="edge"> Avantage ≥ 3 cts seulement</label>
  <span id="count"></span>
</div>
<main id="games"></main>
<script>
const DATA = __DATA__;
const MAIN = __MAIN__;
const $ = s => document.querySelector(s);
const pct = p => (p * 100).toFixed(1).replace('.', ',') + ' %';
const money = x => (x >= 0 ? '+' : '') + x.toFixed(2).replace('.', ',') + ' $';

function tiles(rows) {
  const done = rows.filter(r => r.status !== 'open' && !r.no_seller && !r.void && !r.short);
  const won = done.filter(r => r.pnl > 0).length;
  const games = new Set(rows.map(r => r.game)).size;
  const avg = rows.reduce((s, r) => s + r.p, 0) / (rows.length || 1);
  const pnl = done.reduce((s, r) => s + r.pnl, 0);
  const t = [[games, 'matchs'], [rows.length, 'paris'], [pct(avg), 'proba moyenne'],
             [rows.filter(r => r.edge >= 0.03).length, 'avec avantage ≥ 3 cts']];
  if (done.length) t.push([pct(won / done.length), `réussite (${won}/${done.length})`], [money(pnl), 'gain / perte']);
  else t.push(['—', 'résultats demain']);
  $('#tiles').innerHTML = t.map(([b, s]) => `<div class="tile"><b>${b}</b><span>${s}</span></div>`).join('');
}

function row(r) {
  const edge = r.edge == null ? '<span class="tag flat">—</span>'
    : `<span class="tag ${r.edge >= 0.03 ? 'up' : r.edge <= -0.01 ? 'down' : 'flat'}">${(r.edge >= 0 ? '+' : '') + Math.round(r.edge * 100)} cts</span>`;
  let res = '<span class="tag flat">En attente</span>';
  if (r.void) res = `<span class="tag flat">Annulé, remboursé ${money(r.pnl)}</span>`;
  else if (r.short && r.status !== 'open') res = `<span class="tag flat">Pas 10 $ en vente, non compté</span>`;
  else if (r.status !== 'open') res = r.pnl > 0 ? `<span class="tag up">Gagné ${money(r.pnl)}</span>` : `<span class="tag down">Perdu ${money(r.pnl)}</span>`;
  const price = r.no_seller ? `<span class="tag warn">Pas de vendeur réel</span>` : (r.ask == null ? '—' : r.ask.toFixed(2).replace('.', ','));
  return `<tr><td class="kind">${r.kind}</td><td>${r.bet}</td>
    <td><div class="prob"><i style="width:${Math.round(r.p * 80)}px"></i><span class="num">${pct(r.p)}</span></div></td>
    <td class="num">${price}</td><td>${edge}</td><td>${res}</td></tr>`;
}

function render() {
  const night = $('#night').value, model = $('#model').value;
  const comp = $('#comp').value, type = $('#type').value, q = $('#q').value.trim().toLowerCase(), onlyEdge = $('#edge').checked;
  const rows = DATA.filter(r => r.night === night && r.strategy === model && (!comp || r.comp === comp) && (!q || (r.game + ' ' + r.bet).toLowerCase().includes(q))
                              && (!onlyEdge || r.edge >= 0.03));
  tiles(rows);
  const byGame = new Map();
  rows.forEach(r => { if (!byGame.has(r.game_key)) byGame.set(r.game_key, []); byGame.get(r.game_key).push(r); });
  const head = '<tr><th>Type</th><th>Notre pronostic</th><th>Proba</th><th>Prix</th><th>Avantage</th><th>Résultat</th></tr>';
  let shown = 0;
  $('#games').innerHTML = [...byGame.values()].map(g => {
    const main = g.filter(r => MAIN.includes(r.kind)), other = g.filter(r => !MAIN.includes(r.kind));
    const first = type === 'main' ? main : g, rest = type === 'main' ? other : [];
    if (!first.length && !rest.length) return '';
    shown += g.length;
    const more = rest.length ? `<details><summary>Voir les ${rest.length} autres paris de ce match</summary><table>${head}${rest.map(row).join('')}</table></details>` : '';
    return `<section class="game"><h2><span class="time">${g[0].time}</span>${g[0].game}<span class="comp">${g[0].comp} · ${g.length} paris</span></h2>
      ${first.length ? `<table>${head}${first.map(row).join('')}</table>` : ''}${more}</section>`;
  }).join('') || '<p>Aucun pari ne correspond aux filtres.</p>';
  $('#count').textContent = `${byGame.size} matchs · ${shown} paris`;
}

const NIGHTS = [...new Set(DATA.map(r => r.night))].sort().reverse();
NIGHTS.forEach(n => $('#night').insertAdjacentHTML('beforeend', `<option value="${n}">Nuit du ${n.slice(8, 10)}/${n.slice(5, 7)}</option>`));
[...new Set(DATA.map(r => r.comp))].sort().forEach(c => $('#comp').insertAdjacentHTML('beforeend', `<option>${c}</option>`));
['#night', '#model', '#comp', '#type', '#edge'].forEach(s => $(s).addEventListener('change', render));
$('#q').addEventListener('input', render);
render();
</script></body></html>
"""


async def build() -> None:
    rows = await load_rows(("sports_v4", "sports_v7", "sports_v8", "sports_v81", "sports_v71", "sports_v82", "sports_v83", "sports_v84", "sports_v831", "sports_v832", "sports_v11", "sports_v111", "sports_v83k", "sports_v72", "sports_v9", "sports_v96", "sports_v97",
                            "sports_v99", "sports_v991"))
    data = []
    for r in rows:
        start = datetime.fromisoformat(r["start_time"].replace("Z", "+00:00")) + ISRAEL
        data.append({
            "strategy": r["strategy"], "night": night_of(r["opened_at"]),
            "game_key": f"{r['start_time']}|{r['title']}",
            "time": start.strftime("%d/%m %H:%M"), "game": r["title"],
            "comp": LEAGUES.get(r["league"], r["league"]), "kind": r["kind"], "bet": r["bet"],
            "p": r["p_model"], "ask": r["best_ask"], "edge": None if r["no_seller"] else r["edge"],
            "no_seller": r["no_seller"], "status": r["status"], "pnl": r["pnl"] or 0,
            "void": r["status"] == "closed" and 0.001 < (r["payout"] or 0) < r["contracts"] - 0.001,
            # only the bets where the whole $10 was on sale count (same rule as the site and the report)
            "short": r["strategy"] in FULL_10_ONLY and not full_10(r),
        })
    # Main bets first inside each game, then by our confidence.
    order = {k: i for i, k in enumerate(MAIN)}
    data.sort(key=lambda d: (d["game_key"], order.get(d["kind"], len(MAIN)), -d["p"]))
    html = (PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
                .replace("__MAIN__", json.dumps(MAIN, ensure_ascii=False))
                .replace("__GENERATED__", (datetime.now(timezone.utc) + ISRAEL).strftime("%d/%m/%Y à %H:%M")))
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"{len(data)} pronostics -> {OUTPUT.resolve()}")


if __name__ == "__main__":
    asyncio.run(build())
