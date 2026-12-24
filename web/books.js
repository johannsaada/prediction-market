// The Bookmakers project (app/books.py): what the value bets against the French bookmakers would have made.
"use strict";

const ONLINE = !["127.0.0.1", "localhost"].includes(location.hostname);
const API = ONLINE ? { meta: "/data/meta.json", books: "/data/books.json" } : { meta: "/api/meta", books: "/api/books" };
const $ = (id) => document.getElementById(id);
const getJSON = (url) => fetch(url, { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const TZ = "Asia/Jerusalem";
const nf = (d) => new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const N0 = nf(0), N1 = nf(1), N2 = nf(2);
const euro = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${N2.format(Math.abs(v))} €`;
const tone = (v) => (v > 0.005 ? "pos" : v < -0.005 ? "neg" : "");
const when = new Intl.DateTimeFormat("fr-FR", { timeZone: TZ, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const BOOKS = { betclic_fr: "Betclic", winamax_fr: "Winamax", unibet_fr: "Unibet", pmu_fr: "PMU", netbet_fr: "NetBet" };
const SPORTS = [["basketball", "Basket"], ["americanfootball", "Football US"], ["icehockey", "Hockey"], ["soccer", "Foot"], ["tennis", "Tennis"]];
const sportOf = (key) => (SPORTS.find(([p]) => key.startsWith(p)) || [, "Autre"])[1];
const STATUS = { "gagné": "won", "perdu": "lost", "en cours": "open", "remboursé": "" };

function betText(b) {
  const pt = b.point == null ? "" : ` ${b.point > 0 && b.market === "spreads" ? "+" : ""}${N1.format(b.point)}`;
  if (b.market === "h2h") return b.outcome === "Draw" ? "Match nul" : `Vainqueur : ${b.outcome}`;
  if (b.market === "spreads") return `Handicap : ${b.outcome}${pt}`;
  return `${b.outcome === "Over" ? "Plus de" : "Moins de"}${pt} points`;
}

function totals(list) {
  const done = list.filter((b) => b.status === "gagné" || b.status === "perdu");
  const pnl = done.reduce((s, b) => s + b.pnl, 0), staked = done.reduce((s, b) => s + b.stake, 0);
  return { n: list.length, done: done.length, open: list.filter((b) => b.status === "en cours").length,
           won: done.filter((b) => b.status === "gagné").length, pnl, staked,
           odds: list.length ? list.reduce((s, b) => s + b.odds, 0) / list.length : 0,
           edge: list.length ? list.reduce((s, b) => s + b.edge, 0) / list.length : 0 };
}

const kpi = (label, value, sub = "", cls = "", lead = false) =>
  `<div class="kpi${lead ? " lead" : ""}"><div class="label">${label}</div><div class="value num ${cls}">${value}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;

function group(bets, keyOf, title) {
  const m = new Map();
  for (const b of bets) { const k = keyOf(b); if (!m.has(k)) m.set(k, []); m.get(k).push(b); }
  const rows = [...m].map(([k, list]) => [k, totals(list)]).sort((a, b) => b[1].pnl - a[1].pnl);
  if (!rows.length) return `<p class="empty">Aucun pari pour l'instant.</p>`;
  return `<table><thead><tr><th>${title}</th><th class="num">Paris</th><th class="num">Réglés</th><th class="num">Gain ou perte</th><th class="num">Pour 100 € misés</th></tr></thead><tbody>`
    + rows.map(([k, t]) => `<tr><td class="id">${esc(k)}</td><td class="num">${N0.format(t.n)}</td><td class="num">${N0.format(t.done)}</td>`
      + `<td class="num key ${tone(t.pnl)}">${t.done ? euro(t.pnl) : "—"}</td><td class="num ${tone(t.pnl)}">${t.staked ? euro(100 * t.pnl / t.staked) : "—"}</td></tr>`).join("")
    + `</tbody></table>`;
}

function list(bets) {
  if (!bets.length) return `<p class="empty">Aucun pari trouvé pour l'instant : les premiers arrivent avec les prochains passages.</p>`;
  const rows = [...bets].sort((a, b) => b.found_at.localeCompare(a.found_at)).slice(0, 300);
  return `<table class="bets"><thead><tr><th>Trouvé le</th><th>Match</th><th>Pari</th><th>Site</th><th class="num">Cote</th><th class="num">Cote juste</th>`
    + `<th class="num">Avance</th><th>Résultat</th><th class="num">Gain</th></tr></thead><tbody>`
    + rows.map((b) => `<tr><td>${when.format(new Date(b.found_at))}</td>`
      + `<td class="wide">${esc(b.home)} – ${esc(b.away)}<small>${esc(sportOf(b.sport_key))} · ${when.format(new Date(b.commence))}</small></td>`
      + `<td class="wide">${esc(betText(b))}</td><td>${esc(BOOKS[b.book] || b.book)}</td>`
      + `<td class="num key">${N2.format(b.odds)}</td><td class="num">${N2.format(1 / b.p_fair)}</td><td class="num pos">+${N1.format(100 * b.edge)} %</td>`
      + `<td><span class="pill ${STATUS[b.status] ?? ""}">${esc(b.status)}</span>${b.score ? ` <small>${esc(b.score)}</small>` : ""}</td>`
      + `<td class="num ${tone(b.pnl || 0)}">${b.status === "en cours" ? "—" : euro(b.pnl)}</td></tr>`).join("")
    + `</tbody></table>`;
}

function render(bets, meta) {
  const t = totals(bets);
  $("finding").innerHTML = t.done
    ? `Avec 10 € sur chaque erreur trouvée, on aurait <b class="${tone(t.pnl)}">${t.pnl >= 0 ? "gagné" : "perdu"} ${euro(Math.abs(t.pnl)).replace(/^[+−]/, "")}</b> sur ${N0.format(t.done)} paris réglés (${euro(100 * t.pnl / t.staked)} pour 100 € misés).`
    : t.n ? `${N0.format(t.n)} pari${t.n > 1 ? "s" : ""} trouvé${t.n > 1 ? "s" : ""}, aucun réglé pour l'instant.` : "Aucune erreur des bookmakers trouvée pour l'instant.";
  $("kpis").innerHTML = kpi("Gain ou perte", t.done ? euro(t.pnl) : "—", t.staked ? `${euro(100 * t.pnl / t.staked)} pour 100 €` : "", tone(t.pnl), true)
    + kpi("Paris trouvés", N0.format(t.n), `${N0.format(t.open)} en cours`)
    + kpi("Gagnés", t.done ? `${N1.format(100 * t.won / t.done)} %` : "—", `${N0.format(t.won)} sur ${N0.format(t.done)}`)
    + kpi("Cote moyenne", t.n ? N2.format(t.odds) : "—", "au meilleur site")
    + kpi("Avance moyenne", t.n ? `+${N1.format(100 * t.edge)} %` : "—", "sur la vraie chance")
    + kpi("Misé", `${N0.format(t.staked)} €`, "paris réglés");
  $("by-book").innerHTML = group(bets, (b) => BOOKS[b.book] || b.book, "Site");
  $("by-sport").innerHTML = group(bets, (b) => sportOf(b.sport_key), "Sport");
  $("list").innerHTML = list(bets);
  const at = meta && meta.data_at ? `Données du ${when.format(new Date(meta.data_at))}` : "Aucune donnée";
  $("fresh").textContent = at;
  $("fresh-top").textContent = at;
}

Promise.all([getJSON(API.books), getJSON(API.meta).catch(() => null)])
  .then(([data, meta]) => render(data.bets || [], meta))
  .catch(() => { $("finding").textContent = "Les paris des bookmakers ne sont pas encore disponibles."; });
