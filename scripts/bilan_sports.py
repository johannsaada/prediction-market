"""Money won or lost per sport and per competition since the first night.

One page, data/bilan.html: for each model, every sport with its competitions
underneath, the total won or lost, per $100 staked, and night by night.
Same picks as the ranking: cancelled games and empty books left out.
"""

import json
from collections import defaultdict
from datetime import datetime, timezone

from scripts.export_predictions import LEAGUES
from scripts.ranking import HTML, ISRAEL, MODELS, load

PAGE_FILE = HTML.with_name("bilan.html")

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Bilan par sport</title>
<style>
body{margin:0;font:14px/1.45 system-ui,"Segoe UI",sans-serif;background:#f4f5f7;color:#1b1f24}
header{background:#1f4e78;color:#fff;padding:20px 28px}header h1{margin:0 0 4px;font-size:20px}header p{margin:0;opacity:.8}
.bar{padding:14px 28px;display:flex;gap:10px;align-items:center}select{padding:7px 10px;border:1px solid #cbd5e1;border-radius:8px;font:inherit}
.legend{padding:0 28px;color:#6b7280;font-size:12px;max-width:1100px}
.total{margin:0 28px;font-size:18px}
section{margin:14px 28px;background:#fff;border:1px solid #e5e7eb;border-radius:12px;overflow:hidden}
table{width:100%;border-collapse:collapse}th{text-align:left;font-size:11px;text-transform:uppercase;color:#6b7280;padding:8px 12px}
td{padding:6px 12px;border-top:1px solid #e5e7eb;font-variant-numeric:tabular-nums;white-space:nowrap}
tr.sport td{font-weight:700;background:#f8fafc}tr.grand td{font-weight:700;background:#e0e7ef;border-top:2px solid #1f4e78}tr.comp td:first-child{padding-left:32px}
.pos{color:#16a34a}.neg{color:#dc2626}
</style></head><body>
<header><h1>Bilan par sport — gagné ou perdu depuis le début</h1><p>Paris de 10 $. Mis à jour le __GENERATED__.</p></header>
<p class="legend">Chaque ligne en gras est un sport, les lignes en dessous sont ses compétitions.
<b>Pour 100 $</b> : ce qu'on gagne ou perd en moyenne pour 100 $ misés. Les colonnes de droite donnent le résultat de chaque nuit
(— = pas de pari ce soir-là). Matchs annulés et carnets vides exclus. Les modèles n'ont pas tous commencé la même nuit.</p>
<div class="bar"><select id="model"></select></div><p class="total" id="total"></p><div id="out"></div>
<script>
const DATA = __DATA__;
const $ = s => document.querySelector(s);
const money = x => x == null ? '—' : `<span class="${x >= 0 ? 'pos' : 'neg'}">${(x >= 0 ? '+' : '') + Math.round(x)} $</span>`;
const per100 = s => { const x = 100 * s.pnl / s.staked;
  return `<span class="${x >= 0 ? 'pos' : 'neg'}">${(x >= 0 ? '+' : '−') + Math.abs(x).toFixed(2).replace('.', ',')} $</span>`; };
Object.keys(DATA).forEach(m => $('#model').insertAdjacentHTML('beforeend', `<option value="${m}">Modèle ${m}</option>`));
function row(cls, name, s, nights) {
  return `<tr class="${cls}"><td>${name}</td><td>${s.n}</td><td>${Math.round(s.staked)} $</td><td>${money(s.pnl)}</td>
    <td>${per100(s)}</td>${nights.map(n => `<td>${money(s.nights[n])}</td>`).join('')}</tr>`;
}
function render() {
  const d = DATA[$('#model').value];
  $('#total').innerHTML = `Total depuis la nuit du ${d.first} : ${money(d.all.pnl)} sur ${d.all.n} paris (${per100(d.all)} pour 100 $ misés)`;
  $('#out').innerHTML = `<section><table><tr><th>Sport / compétition</th><th>Paris</th><th>Misé</th><th>Gain / perte</th><th>Pour 100 $</th>
    ${d.nights.map(n => `<th>Nuit du ${n}</th>`).join('')}</tr>
    ${d.sports.map(([name, s, comps]) => row('sport', name, s, d.nights)
      + comps.map(([c, cs]) => row('comp', c, cs, d.nights)).join('')).join('')}
    ${row('grand', 'TOTAL GÉNÉRAL (tous les sports)', d.all, d.nights)}
    <tr class="grand"><td>Total cumulé à la fin de la nuit</td><td></td><td></td><td></td><td></td>
      ${d.nights.map((n, i) => `<td>${money(d.nights.slice(0, i + 1).reduce((a, m) => a + (d.all.nights[m] || 0), 0))}</td>`).join('')}</tr>
    </table></section>`;
}
$('#model').addEventListener('change', render); render();
</script></body></html>"""


def totals(rows: list[dict]) -> dict:
    nights = defaultdict(float)
    for r in rows:
        nights[night(r)] += r["pnl"]
    return {"n": len(rows), "staked": sum(r["cost"] for r in rows), "pnl": sum(r["pnl"] for r in rows),
            "nights": dict(nights)}


def night(r: dict) -> str:
    return f"{r['night'][8:10]}/{r['night'][5:7]}"


def main() -> None:
    rows = load()
    data = {}
    for strategy, name in MODELS.items():
        mine = [r for r in rows if r["strategy"] == strategy]
        if not mine:
            continue
        by_sport = defaultdict(list)
        for r in mine:
            by_sport[r["sport"]].append(r)
        sports = []
        for sport, srows in by_sport.items():
            by_comp = defaultdict(list)
            for r in srows:
                by_comp[LEAGUES.get(r["league"], r["league"])].append(r)
            comps = sorted(((c, totals(v)) for c, v in by_comp.items()), key=lambda kv: -kv[1]["pnl"])
            sports.append((sport, totals(srows), comps))
        sports.sort(key=lambda s: -s[1]["pnl"])
        first = min(mine, key=lambda r: r["opened_at"])
        data[name] = {"first": night(first), "nights": sorted({night(r) for r in mine}, key=lambda n: n[3:] + n[:2]),
                      "all": totals(mine), "sports": sports}
        print(f"{name}: {data[name]['all']['n']} picks, {data[name]['all']['pnl']:+.0f} $ since {data[name]['first']}")
    now = datetime.now(timezone.utc) + ISRAEL
    PAGE_FILE.write_text(PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
                             .replace("__GENERATED__", now.strftime("%d/%m/%Y à %H:%M")), encoding="utf-8")
    print(f"-> {PAGE_FILE.resolve()}")


if __name__ == "__main__":
    main()
