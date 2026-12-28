// Site des paris: loads every bet once from /api/bets, then filters and groups them in the browser.
// Only "gagné" and "perdu" count in the results; "en cours" is shown apart; "annulé" and "carnet vide" stay out,
// as in the morning report. The bets without the whole $10 on sale ("pas 10 $") are left out by the filter
// "10 $ en vente" (S.full), which can also show them, alone or with the others, to compare.
"use strict";

const COUNTED = new Set(["gagné", "perdu"]);
const VIEWS = { soir: "Ce soir", versions: "Versions", pepites: "Pépites", matchs: "Matchs", tableau: "Tableau croisé" };
const DIMS = {
  version: "Version", night: "Nuit", sport: "Sport", league: "Ligue", market_type: "Type de pari", band: "Tranche de prix",
  delay: "Pris avant le match", depth: "10 $ en vente",
};
// S.full: which bets by the $10 rule ("10": only those a real $10 order would have got, as in the results)
const FULL = [["10", "10 $ en vente (comptés)"], ["all", "Tous les paris"], ["short", "Seulement sans les 10 $"]];
const TYPES = {
  moneyline: "Vainqueur", spreads: "Handicap", totals: "Total", team_totals: "Total d'une équipe",
  soccer_exact_score: "Score exact", soccer_team_totals: "Total d'une équipe (foot)",
  soccer_halftime_result: "Résultat à la mi-temps", soccer_second_half_result: "Résultat 2e mi-temps",
  soccer_first_to_score: "Premier à marquer", both_teams_to_score: "Les deux équipes marquent",
  both_teams_to_score_first_half: "Les deux marquent, 1re mi-temps", both_teams_to_score_second_half: "Les deux marquent, 2e mi-temps",
  first_half_totals: "Total 1re mi-temps", first_half_spreads: "Handicap 1re mi-temps", first_half_moneyline: "Vainqueur 1re mi-temps",
  first_half_team_totals: "Total d'une équipe, 1re mi-temps", second_half_totals: "Total 2e mi-temps",
  second_half_spreads: "Handicap 2e mi-temps", second_half_team_totals: "Total d'une équipe, 2e mi-temps",
  soccer_first_half_team_totals: "Total d'une équipe, 1re mi-temps (foot)", soccer_second_half_team_totals: "Total d'une équipe, 2e mi-temps (foot)",
  q1_totals: "Total 1er quart", q2_totals: "Total 2e quart", q3_totals: "Total 3e quart", q4_totals: "Total 4e quart",
  q1_spreads: "Handicap 1er quart", q2_spreads: "Handicap 2e quart", q3_spreads: "Handicap 3e quart", q4_spreads: "Handicap 4e quart",
  q1_moneyline: "Vainqueur 1er quart", q2_moneyline: "Vainqueur 2e quart", q3_moneyline: "Vainqueur 3e quart", q4_moneyline: "Vainqueur 4e quart",
};
// how long before the game the bet was taken (minutes_before), in the order shown
const DELAYS = [[60, "moins d'1 h"], [180, "1 à 3 h"], [360, "3 à 6 h"], [Infinity, "6 h et plus"]];
// one colour per version, never green or red (those are the gain and the loss); v4 is the reference, dashed
const VCOL = { v4: "#94a3b8", v7: "#a78bfa", "v7.1": "#e879f9", "v7.2": "#c4b5fd", v8: "#38bdf8", "v8.1": "#2dd4bf", v9: "#f472b6", "v9.6": "#fb923c",
  "v9.7": "#e8e26a", "v9.9": "#a3e635", "v9.9.1": "#bef264", "v8.2": "#f8fafc", "v8.3": "#5eead4", "v8.4": "#99f6e4", "v8.3.1": "#2dd4bf", "v8.3.2": "#0d9488", v11: "#f472b6", "v11.1": "#f9a8d4", "v8.3K": "#38bdf8", v10: "#d4a373", "v10.1": "#fcd34d", "v10.2": "#c2410c", "v10.3": "#818cf8" };
const SPORT_ORDER = ["Basket", "Foot", "Football US", "Hockey"];
const MATCH_PAGE = 40;
const FEW = 30;  // under this many bets, a result is noise: shown in grey
const MINUS = "−";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const N0 = nf(0), N1 = nf(1), N2 = nf(2);
const sign = (v, s) => (v > 0 ? "+" : v < 0 ? MINUS : "") + s;
// to the cent everywhere; only the chart axes are rounded to the dollar
const money = (v, d = 2) => sign(Math.round(v * 10 ** d) === 0 ? 0 : v, `${(d ? N2 : N0).format(Math.abs(v))} $`);
const plain$ = (v) => `${N0.format(v)} $`;
const pct = (v) => `${N1.format(v * 100)} %`;
const spct = (v) => sign(Math.round(v * 1000) === 0 ? 0 : v, `${N1.format(Math.abs(v) * 100)} %`);
const cents = (v) => `${N1.format(v * 100)} c`;
const points = (v) => sign(Math.round(v * 1000) === 0 ? 0 : v, `${N1.format(Math.abs(v) * 100)} pt`);
const tone = (v) => (Math.abs(v) < 0.005 ? "" : v > 0 ? "pos" : "neg");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const TZ = "Asia/Jerusalem";
const dayFmt = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short" });
const longDay = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });
const stampFmt = new Intl.DateTimeFormat("fr-FR", { timeZone: TZ, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const hourFmt = new Intl.DateTimeFormat("fr-FR", { timeZone: TZ, hour: "2-digit", minute: "2-digit" });
const nightLabel = (n) => dayFmt.format(new Date(n + "T12:00:00Z"));
const typeLabel = (t) => TYPES[t] || String(t).replaceAll("_", " ");
const vcol = (v) => VCOL[v] || "#94a3b8";
const vchip = (v, extra = "") => `<span class="vchip" style="--vc:${vcol(v)}">${esc(v)}${extra}</span>`;
// versions by family (v8, v8.1, v8.2 -> v8), in the order of their number
const family = (v) => v.split(".")[0];
const famNum = (f) => parseFloat(f.slice(1)) || 0;
function families(versions) {
  const m = new Map();
  for (const v of [...versions].sort((a, b) => parseFloat(a.slice(1)) - parseFloat(b.slice(1)) || a.localeCompare(b))) {
    if (!m.has(family(v))) m.set(family(v), []);
    m.get(family(v)).push(v);
  }
  return [...m].sort((a, b) => famNum(a[0]) - famNum(b[0]));
}
// hidden until asked for (13 Dec): v4 and the v9 family lose the most and crush the scale of the charts
const HIDDEN_FIRST = ["v4", "v9", "v9.6", "v9.7", "v9.9"];
const defaultVersions = () => (D.values.version || []).filter((v) => !HIDDEN_FIRST.includes(v));
const sameSet = (a, b) => a.length === b.length && a.every((v) => b.includes(v));
// the night a bet belongs to, as in scripts/export_predictions.night_of: UTC minus 6 hours
const nightNow = () => new Date(Date.now() - 6 * 3600 * 1000).toISOString().slice(0, 10);

// the filters of the last visit; a browser that refuses storage just starts from the defaults
function stored() {
  try { return JSON.parse(localStorage.getItem("filters2") || "{}"); } catch { return {}; }
}

// on this PC the local server answers /api/...; online (Cloudflare) the same answers are files written by each run
const ONLINE = !["127.0.0.1", "localhost"].includes(location.hostname);
const API = ONLINE ? { meta: "/data/meta.json", bets: "/data/bets.json" } : { meta: "/api/meta", bets: "/api/bets" };
const getJSON = (url) => fetch(url, { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });

let D = null;          // { n, columns, values }
let dataAt = null, liveAt = null, lastMeta = null;
let leagueNames = new Map();
const open = new Set();  // matches unfolded on screen
const S = Object.assign({
  versions: null, period: "all", from: "", to: "", sport: "", league: "", type: "", band: "", delay: "", full: "10",
  g1: "version", g2: "", sort: null, same: false, search: "", status: "", page: 0, night: "", focus: "",
  ppSide: "win", ppDepth: 2, ppMin: 50, ppSort: "z",
}, stored());

/* ---------- data ---------- */
const col = (name) => D.columns[name];
const val = (name, i) => { const c = D.columns[name][i]; const v = D.values[name]; return v && c != null ? v[c] : c; };
const code = (name, value) => (D.values[name] || []).indexOf(value);

function label(dim, value) {
  if (dim === "night") return nightLabel(value);
  if (dim === "market_type") return typeLabel(value);
  if (dim === "league") return leagueNames.get(value) || value;
  return value;
}

async function load() {
  const [meta, bets] = await Promise.all([getJSON(API.meta), getJSON(API.bets)]);
  D = bets;
  dataAt = meta.data_at;
  liveAt = meta.live_at;
  followedAt = null;
  rowOf = new Map((D.columns.id || []).map((id, i) => [id, i]));
  leagueNames = new Map();
  if (D.n) {
    for (let i = 0; i < D.n; i++) leagueNames.set(val("league", i), val("league_name", i));
    // derived column: how long before the game the bet was taken
    const mb = D.columns.minutes_before;
    D.values.delay = [...DELAYS.map((d) => d[1]), "inconnu"];
    D.columns.delay = mb.map((m) => (m == null ? DELAYS.length : DELAYS.findIndex(([top]) => m < top)));
    // derived column: was the whole $10 on sale; a settled bet without it gets its real result back
    D.values.depth = ["10 $ en vente", "Moins de 10 $"];
    D.columns.depth = D.columns.full_10.map((f) => (f ? 0 : 1));
    for (let i = 0; i < D.n; i++) if (val("status", i) === "pas 10 $") setText("status", i, D.columns.pnl[i] > 0 ? "gagné" : "perdu");
  }
  showFresh(meta);
  buildControls();
  render();
  follow();
}

function showFresh(meta) {
  lastMeta = meta;
  const box = $("status");
  if (!meta.data_at) { $("fresh").textContent = "Aucune donnée"; return; }
  const at = new Date(meta.data_at);
  const old = Date.now() - at.getTime() > 2 * 3600 * 1000;
  // online, the phone's own look at ESPN and Polymarket (follow) is newer than the run's
  const liveTime = followedAt && (!meta.live_at || followedAt > meta.live_at) ? followedAt : meta.live_at;
  const live = liveTime ? `Direct à ${hourFmt.format(new Date(liveTime))}` : meta.live_error ? "Direct impossible" : "Pas de direct";
  $("fresh").innerHTML = `<b>${live}</b><br>Données du ${esc(stampFmt.format(at))}${meta.error ? "<br>mise à jour impossible" : ""}`;
  $("fresh-top").textContent = `${live} · données du ${stampFmt.format(at)}`;
  box.classList.toggle("stale", old || !!meta.error);
  box.title = meta.error || meta.live_error || "";
}

/* ---------- filters ---------- */
function options(select, items, all, current) {
  select.innerHTML = (all ? `<option value="">${all}</option>` : "") +
    items.map(([v, t]) => `<option value="${esc(v)}"${String(v) === String(current) ? " selected" : ""}>${esc(t)}</option>`).join("");
}
function seg(el, items, current) {
  el.innerHTML = items.map(([v, t]) => `<button type="button" data-v="${esc(v)}" aria-pressed="${String(v) === String(current)}">${esc(t)}</button>`).join("");
}

function buildControls() {
  const versions = D.values.version || [];
  if (!S.versions) S.versions = defaultVersions();
  if (!S.hidFirst) { S.versions = S.versions.filter((v) => !HIDDEN_FIRST.includes(v)); S.hidFirst = true; }  // once, on every phone
  // a version new since the last visit is shown, even if the saved choice predates it (v10 on 11 Dec)
  const known = S.known || versions;  // first visit: nothing is new
  S.versions = [...S.versions, ...versions.filter((v) => !known.includes(v) && !S.versions.includes(v))].filter((v) => versions.includes(v));
  S.known = [...versions];
  // one button per family (on, off or partly on), the versions one by one in the panel under "Choisir"
  const fams = families(versions);
  const famState = (list) => { const n = list.filter((v) => S.versions.includes(v)).length; return n === list.length ? "true" : n ? "mixed" : "false"; };
  $("versions").innerHTML = fams.map(([f, list]) =>
    `<button type="button" data-fam="${esc(f)}" aria-pressed="${famState(list)}" style="--vc:${vcol(list[0])}"><i></i>${esc(f)}${list.length > 1 ? `<small>${list.filter((v) => S.versions.includes(v)).length}/${list.length}</small>` : ""}</button>`).join("")
    + `<button type="button" class="vpick" id="vpick" aria-expanded="${!$("vpanel").hidden}" aria-controls="vpanel">Choisir…</button>`;
  $("vpanel").innerHTML = fams.map(([f, list]) => `<div class="vfam"><span class="muted small">Famille ${esc(f)}</span><div class="chips">`
    + list.map((v) => `<button type="button" data-v="${esc(v)}" aria-pressed="${S.versions.includes(v)}" style="--vc:${vcol(v)}"><i></i>${esc(v)}</button>`).join("")
    + `</div></div>`).join("");
  showRange();
  const sports = (D.values.sport || []).slice().sort((a, b) => SPORT_ORDER.indexOf(a) - SPORT_ORDER.indexOf(b));
  seg($("sports"), [["", "Tous sports"], ...sports.map((s) => [s, s])], S.sport);
  const nights = D.values.night || [];
  options($("league"), [...leagueNames].sort((a, b) => a[1].localeCompare(b[1], "fr")), "Toutes", S.league);
  options($("type"), (D.values.market_type || []).map((t) => [t, typeLabel(t)]).sort((a, b) => a[1].localeCompare(b[1], "fr")), "Tous", S.type);
  if (S.band && !(D.values.band || []).includes(S.band)) S.band = "";  // a band saved before the 10 c bands (13 Dec)
  options($("band"), (D.values.band || []).map((b) => [b, b]), "Toutes", S.band);
  options($("delay"), D.values.delay.map((b) => [b, b]), "Tous", S.delay);
  options($("full"), FULL, null, S.full);
  options($("g1"), Object.entries(DIMS), null, S.g1);
  options($("g2"), Object.entries(DIMS), "rien", S.g2);
  options($("status-filter"), (D.values.status || []).map((s) => [s, s]), "Tous", S.status);
  seg($("pp-side"), [["win", "Qui gagnent"], ["lose", "Qui perdent"]], S.ppSide);
  seg($("pp-depth"), [[1, "1 critère"], [2, "2 critères"]], S.ppDepth);
  options($("pp-min"), [30, 50, 100, 200, 500].map((n) => [n, `${n} paris`]), null, S.ppMin);
  options($("pp-sort"), [["z", "Fiabilité"], ["pnl", "Gain ou perte"], ["ret", "% du misé"]], null, S.ppSort);
  $("same").checked = S.same;
  $("search").value = S.search;
  const extra = ["league", "type", "band", "delay"].filter((k) => S[k]).length + (S.full !== "10");
  $("more-count").textContent = extra ? ` · ${extra}` : "";
}

function save() {
  const { page, ...keep } = S;
  try { localStorage.setItem("filters2", JSON.stringify(keep)); } catch { /* storage refused */ }
}

// night codes kept by the period: the last N nights with bets ("7", or any number typed), or the chosen range
function rangeOf(period) {
  const nights = D.values.night || [];
  const last = nights.length - 1;
  if (/^\d+$/.test(period)) return [Math.max(0, last - +period + 1), last];
  if (period === "custom") {
    const lo = S.from ? nights.findIndex((n) => n >= S.from) : 0, hi = S.to ? nights.findLastIndex((n) => n <= S.to) : last;
    return lo >= 0 && hi >= lo ? [lo, hi] : [0, last];
  }
  return [0, last];
}
function nightRange() { return rangeOf(S.period); }

// a row filter from the state; withPeriod false keeps every night (the "Ce soir" screen picks its own)
function matcher(withPeriod = true) {
  const vs = new Set(S.versions.map((v) => code("version", v)));
  const c = (name, v) => (v ? code(name, v) : null);
  const sp = c("sport", S.sport), lg = c("league", S.league), ty = c("market_type", S.type), bd = c("band", S.band), dl = c("delay", S.delay);
  const [lo, hi] = withPeriod ? nightRange() : [0, Infinity];
  const Dp = col("depth"), full = S.full === "all" ? null : S.full === "short" ? 1 : 0;
  const V = col("version"), Ni = col("night"), Sp = col("sport"), Lg = col("league"), Ty = col("market_type"), Bd = col("band"), Dl = col("delay");
  return (i) => vs.has(V[i]) && Ni[i] >= lo && Ni[i] <= hi && (sp == null || Sp[i] === sp) && (lg == null || Lg[i] === lg)
    && (ty == null || Ty[i] === ty) && (bd == null || Bd[i] === bd) && (dl == null || Dl[i] === dl) && (full == null || Dp[i] === full);
}

function blank() { return { n: 0, won: 0, stake: 0, pnl: 0, price: 0, open: 0, all: 0 }; }
function add(a, i) {
  const k = D.columns.status[i];
  a.all++;
  if (statusCounted[k]) { a.n++; a.won += statusWon[k]; a.stake += D.columns.stake[i]; a.pnl += D.columns.pnl[i]; a.price += D.columns.price[i]; }
  else if (k === openCode) a.open++;
}
function stats(a) {
  return a.n ? { ...a, rate: a.won / a.n, avg: a.price / a.n, edge: a.won / a.n - a.price / a.n, ret: a.pnl / a.stake } : { ...a };
}
function merge(into, a) { for (const f of ["n", "won", "stake", "pnl", "price", "open", "all"]) into[f] += a[f]; return into; }

let statusCounted = [], statusWon = [], openCode = -1;
function classify() {
  const v = D.values.status || [];
  statusCounted = v.map((s) => COUNTED.has(s));
  statusWon = v.map((s) => (s === "gagné" ? 1 : 0));
  openCode = v.indexOf("en cours");
}
const counted = (i) => statusCounted[D.columns.status[i]];

/* ---------- render ---------- */
function render() {
  save();
  const view = currentView();
  $("title").textContent = VIEWS[view];
  if (!D || !D.n) {
    $("finding").textContent = "Aucune donnée. Connecte-toi à internet, puis recharge.";
    $("kpis").innerHTML = "";
    return;
  }
  classify();
  document.body.dataset.view = view;
  showActive(view);
  // "Ce soir" shows one night, so the period does not apply there
  $("rp").hidden = view === "soir";
  if (view === "soir") { $("kpis").hidden = true; renderSoir(); return; }
  $("kpis").hidden = false;
  const match = matcher();
  const rows = [];
  for (let i = 0; i < D.n; i++) if (match(i)) rows.push(i);
  const total = blank(), byVersion = new Map();
  for (const i of rows) {
    add(total, i);
    const v = val("version", i);
    if (!byVersion.has(v)) byVersion.set(v, blank());
    add(byVersion.get(v), i);
  }
  renderKpis(stats(total));
  if (view === "pepites") renderPepites(rows); else renderFinding(byVersion);
  if (view === "versions") renderVersions(rows);
  if (view === "matchs") renderMatches(rows);
  if (view === "tableau") renderPivot(rows);
}

function renderFinding(byVersion) {
  const list = [...byVersion].map(([v, a]) => [v, stats(a)]).filter(([, a]) => a.n >= FEW);
  if (!list.length) { $("finding").textContent = `Pas assez de paris réglés pour ces filtres (${FEW} au moins par version).`; return; }
  list.sort((a, b) => b[1].ret - a[1].ret);
  const [v, a] = list[0];
  const winners = list.filter(([, x]) => x.pnl > 0).length;
  const end = winners === 0 ? " Aucune version ne gagne." : winners === list.length ? " Toutes les versions gagnent." :
    ` ${winners} version${winners > 1 ? "s gagnent" : " gagne"} sur ${list.length}.`;
  $("finding").innerHTML = `La meilleure version est <b>${esc(v)}</b> : <b class="${tone(a.pnl)}">${money(a.pnl)}</b>`
    + ` (${spct(a.ret)}) sur ${N0.format(a.n)} paris.${end}`;
}

function renderKpis(t) {
  const has = t.n > 0;
  const cell = (lbl, value, sub = "", cls = "", lead = false) =>
    `<div class="kpi${lead ? " lead" : ""}"><div class="label">${lbl}</div><div class="value num ${cls}">${value}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;
  $("kpis").innerHTML =
    cell("Gain ou perte", has ? money(t.pnl) : "—", has ? `${spct(t.ret)} du misé` : "", has ? tone(t.pnl) : "", true) +
    cell("Paris réglés", N0.format(t.n), t.open ? `${N0.format(t.open)} en cours` : "aucun en cours") +
    cell("Gagnés", has ? pct(t.rate) : "—", has ? `${N0.format(t.won)} paris` : "") +
    cell("Prix moyen payé", has ? cents(t.avg) : "—", "frais compris") +
    cell("Avance sur le marché", has ? points(t.edge) : "—", "gagnés moins prix", has ? tone(t.edge) : "") +
    cell("Misé", plain$(t.stake));
}

/* ---------- shared: games and their bets ---------- */
// "En cours · Q3 5:12 · 66-70", "Terminé · 2-2", "À venir": the score in the order of the match title
function parseScore(s) {
  if (!s) return null;
  const parts = s.split(" · ");
  const m = /^(\d+)-(\d+)$/.exec(parts.at(-1));
  const state = parts[0] === "En cours" ? "live" : parts[0] === "Terminé" ? "post" : "pre";
  return { state, detail: state === "live" && parts.length === 3 ? parts[1] : "", a: m ? +m[1] : null, b: m ? +m[2] : null };
}

// bets grouped by game: one entry per match title and kick-off
function games(rows) {
  const M = col("match"), T = col("start_time"), out = new Map();
  for (const i of rows) {
    const key = `${M[i]}|${T[i] ?? ""}`;
    let g = out.get(key);
    if (!g) {
      const start = val("start_time", i);
      out.set(key, g = { key, match: val("match", i), league: val("league_name", i), sport: val("sport", i),
        start: start ? new Date(start) : null, rows: [], a: blank(), score: null, versions: new Map() });
    }
    g.rows.push(i);
    add(g.a, i);
    const v = val("version", i);
    g.versions.set(v, (g.versions.get(v) || 0) + 1);
    const sc = D.columns.score ? val("score", i) : null;
    if (sc && !g.score) g.score = parseScore(sc);
    const dt = D.columns.detail ? val("detail", i) : null;
    if (dt && !g.detail) g.detail = JSON.parse(dt);
  }
  const now = Date.now();
  for (const g of out.values()) {
    g.stats = stats(g.a);
    // no live score (games older than 36 h): the one kept by the runs (scripts/game_details.py)
    const d = g.detail;
    if (d && d.a != null && (!g.score || g.score.a == null || d.state === "post")) g.score = { state: d.state === "post" ? "post" : d.state === "in" ? "started" : "pre", detail: "", a: d.a, b: d.b };
    // no ESPN score: guess the state from the clock and the bets
    g.state = g.score ? g.score.state : g.a.open === 0 ? "post" : g.start && g.start > now ? "pre" : "started";
  }
  return [...out.values()];
}

function stateTag(g) {
  if (g.state === "live") return `<span class="state live"><i aria-hidden="true"></i>En direct${g.score.detail ? ` · ${esc(g.score.detail)}` : ""}</span>`;
  if (g.state === "pre") return `<span class="state">${g.start ? hourFmt.format(g.start) : "À venir"}</span>`;
  if (g.state === "started") return `<span class="state">Commencé${g.start ? ` à ${hourFmt.format(g.start)}` : ""}</span>`;
  return `<span class="state done">Terminé</span>`;
}

function teams(g) {
  const [a, b = ""] = g.match.split(/ vs\.? /);
  const sc = g.score || {}, has = sc.a != null && g.state !== "pre";
  const lead = (x, y) => (g.state === "post" && x > y ? " lead" : "");
  return `<div class="teams"><div class="team${has ? lead(sc.a, sc.b) : ""}"><span>${esc(a)}</span><b class="num">${has ? sc.a : ""}</b></div>`
    + `<div class="team${has ? lead(sc.b, sc.a) : ""}"><span>${esc(b)}</span><b class="num">${has ? sc.b : ""}</b></div></div>`;
}

// what happened in the game, kept by the runs (scripts/game_details.py): the score of each period, or for
// soccer the goals and red cards with their minute and the score at half-time
const KINDS = { goal: "But", pen: "But (pén.)", own: "But contre son camp", red: "Carton rouge" };
function gameDetail(g) {
  const d = g.detail;
  if (!d) return "";
  const [a, b = ""] = g.match.split(/ vs\.? /);
  let out = "";
  if (d.periods && d.periods.length) {
    const head = d.periods.map((_, k) => `<th class="num">${k + 1}</th>`).join("") + `<th class="num">Total</th>`;
    const row = (name, j, tot) => `<tr><td class="wide">${esc(name)}</td>${d.periods.map((p) => `<td class="num">${p[j] ?? ""}</td>`).join("")}<td class="num key">${tot ?? ""}</td></tr>`;
    out += `<table class="periods"><thead><tr><th>Par période</th>${head}</tr></thead><tbody>${row(a, 0, d.a)}${row(b, 1, d.b)}</tbody></table>`;
  }
  if (g.sport === "Foot" && d.a != null) {
    const first = (p) => { const m = /^(\d+)'/.exec(p[0] || ""); return m && +m[1] <= 45; };
    const ht = d.plays.filter((p) => p[2] !== "red" && first(p));
    const half = `${ht.filter((p) => p[1] === "a").length} – ${ht.filter((p) => p[1] === "b").length}`;
    const items = d.plays.map((p) => `<li class="${p[2] === "red" ? "red" : ""}"><span class="num min">${esc(p[0] || "")}</span>`
      + `<span>${KINDS[p[2]] || esc(p[2])}${p[3] ? ` · ${esc(p[3])}` : ""}</span><span class="muted">${esc(p[1] === "a" ? a : p[1] === "b" ? b : "")}</span></li>`).join("");
    out += `<div class="plays"><p class="small muted">Mi-temps <b class="num">${half}</b></p>`
      + (items ? `<ol>${items}</ol>` : `<p class="small muted">Aucun but.</p>`) + `</div>`;
  }
  return out ? `<div class="game-detail">${out}</div>` : "";
}

const pill = (s) => `<span class="pill ${s === "gagné" ? "won" : s === "perdu" ? "lost" : s === "en cours" ? "open" : ""}">${esc(s)}</span>`;

function betsTable(rows) {
  const sorted = rows.slice().sort((x, y) => val("version", x).localeCompare(val("version", y)) || D.columns.price[y] - D.columns.price[x]);
  return `<table class="bets"><thead><tr><th>Version</th><th>Pari</th><th class="num">Prix</th><th class="num">Mise</th><th>Statut</th><th class="num">Gain ou perte</th></tr></thead><tbody>`
    + sorted.map((i) => {
      const s = val("status", i), pnl = D.columns.pnl[i];
      return `<tr><td>${vchip(val("version", i))}</td><td class="wide">${esc(val("market", i))}<small>${esc(typeLabel(val("market_type", i)))} · pris ${stampFmt.format(new Date(val("opened_at", i)))}</small></td>`
        + `<td class="num key">${cents(D.columns.price[i])}</td><td class="num">${N2.format(D.columns.stake[i])} $</td><td>${pill(s)}</td>`
        + `<td class="num key ${COUNTED.has(s) ? tone(pnl) : ""}">${COUNTED.has(s) ? money(pnl, 2) : "—"}</td></tr>`;
    }).join("") + "</tbody></table>";
}

function versionCounts(g) {
  return [...g.versions].sort((a, b) => a[0].localeCompare(b[0])).map(([v, n]) => vchip(v, ` <small>${n}</small>`)).join("");
}

/* ---------- screen 1: tonight ---------- */
function renderSoir() {
  const nights = D.values.night || [];
  const now = nightNow();
  let night = S.night && nights.includes(S.night) ? S.night : nights.includes(now) ? now : nights.at(-1);
  const k = nights.indexOf(night), match = matcher(false), Ni = col("night");
  const rows = [];
  for (let i = 0; i < D.n; i++) if (Ni[i] === k && match(i)) rows.push(i);
  const total = blank(), byVersion = new Map(S.versions.map((v) => [v, blank()]));
  for (const i of rows) { add(total, i); const v = val("version", i); if (byVersion.has(v)) add(byVersion.get(v), i); }
  const t = stats(total), list = games(rows);
  const live = list.filter((g) => g.state === "live").length;
  const ranked = [...byVersion].map(([v, a]) => [v, stats(a)]).filter(([, a]) => a.n).sort((a, b) => b[1].pnl - a[1].pnl);
  // in the morning no bet of the new night exists yet: the last night is the current one
  const tonight = night === now, current = night === (nights.includes(now) ? now : nights.at(-1));
  $("finding").innerHTML = !rows.length ? "Aucun pari cette nuit pour ces filtres."
    : ranked.length ? `Meilleure version ${tonight ? "ce soir" : "cette nuit"} : <b>${esc(ranked[0][0])}</b> <b class="${tone(ranked[0][1].pnl)}">${money(ranked[0][1].pnl)}</b>`
      + ` sur ${N0.format(ranked[0][1].n)} paris réglés.` : "Aucun pari réglé pour l'instant : les résultats arrivent à la fin des matchs.";

  const done = total.all ? (total.all - total.open) / total.all : 0;
  $("night").innerHTML = `
    <div class="night-nav">
      <button type="button" class="btn icon" data-step="-1" aria-label="Nuit précédente"${k <= 0 ? " disabled" : ""}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>
      <div><div class="night-name">${tonight ? "Ce soir · " : ""}${esc(longDay.format(new Date(night + "T12:00:00Z")))}</div>
      <div class="muted">${live ? `<span class="state live"><i aria-hidden="true"></i>${live} match${live > 1 ? "s" : ""} en direct</span> · ` : ""}${N0.format(list.length)} matchs · ${N0.format(total.all)} paris</div></div>
      <button type="button" class="btn icon" data-step="1" aria-label="Nuit suivante"${k >= nights.length - 1 ? " disabled" : ""}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>
      ${current ? "" : `<button type="button" class="btn ghost sm" data-step="now">${nights.includes(now) ? "Revenir à ce soir" : "Revenir à la dernière nuit"}</button>`}
    </div>
    <div class="night-total">
      <div class="big num ${t.n ? tone(t.pnl) : ""}">${t.n ? money(t.pnl) : "—"}</div>
      <div class="muted">${t.n ? `${spct(t.ret)} du misé · ${N0.format(t.won)} gagnés sur ${N0.format(t.n)} réglés` : "rien de réglé encore"}</div>
      <div class="progress" role="img" aria-label="${N0.format(total.all - total.open)} paris terminés sur ${N0.format(total.all)}"><span style="width:${(done * 100).toFixed(1)}%"></span></div>
      <div class="muted small">${N0.format(total.open)} en cours · ${N0.format(total.all - total.open)} terminés</div>
    </div>`;

  $("night-versions").innerHTML = [...byVersion].map(([v, a]) => {
    const s = stats(a), d = a.all ? (a.all - a.open) / a.all : 0;
    return `<article class="tile" style="--vc:${vcol(v)}"><div class="tile-head">${vchip(v)}<span class="muted small">${N0.format(a.all)} paris</span></div>`
      + `<div class="tile-value num ${s.n ? tone(s.pnl) : ""}">${s.n ? money(s.pnl) : "—"}</div>`
      + `<div class="muted small">${s.n ? `${N0.format(s.won)} / ${N0.format(s.n)} gagnés · ${spct(s.ret)}` : a.all ? "rien de réglé" : "aucun pari"}</div>`
      + `<div class="progress thin"><span style="width:${(d * 100).toFixed(1)}%"></span></div></article>`;
  }).join("");

  const order = { live: 0, started: 1, pre: 2, post: 3 };
  list.sort((x, y) => order[x.state] - order[y.state] || (x.start || 0) - (y.start || 0) || x.match.localeCompare(y.match));
  const groups = [["live", "En direct"], ["started", "Commencés"], ["pre", "À venir"], ["post", "Terminés"]];
  $("board").innerHTML = groups.map(([st, name]) => {
    const part = list.filter((g) => g.state === st);
    if (!part.length) return "";
    const sum = part.reduce((acc, g) => merge(acc, g.a), blank());
    return `<section class="board-group"><h2>${name} <span class="muted">${part.length}</span>${sum.n ? ` <b class="num ${tone(sum.pnl)}">${money(sum.pnl)}</b>` : ""}</h2>`
      + `<div class="game-grid">${part.map(gameCard).join("")}</div></section>`;
  }).join("") || `<p class="empty card">Aucun match pour ces filtres cette nuit.</p>`;
}

function gameCard(g) {
  const s = g.stats, unfolded = open.has(g.key);
  return `<article class="game${g.state === "live" ? " is-live" : ""}${unfolded ? " unfolded" : ""}">`
    + `<button type="button" class="game-main" data-game="${esc(g.key)}" aria-expanded="${unfolded}">`
    + `<div class="game-top"><span class="muted small">${esc(g.league)}</span>${stateTag(g)}</div>${teams(g)}`
    + `<div class="game-foot"><span class="vlist">${versionCounts(g)}</span>`
    + `<span class="num ${s.n ? tone(s.pnl) : "muted"}">${s.n ? money(s.pnl) : `${N0.format(g.a.open)} en cours`}</span></div></button>`
    + (unfolded ? `${gameDetail(g)}<div class="game-bets">${betsTable(g.rows)}</div>` : "") + `</article>`;
}

/* ---------- screen 2: versions ---------- */
function renderVersions(rows) {
  const V = col("version"), Ni = col("night");
  const per = new Map();  // version code -> Map(night code -> totals)
  // variance of the gain under "the price was right", as in Pépites: a bet at p with stake s, s²(1-p)/p
  const variance = new Map(), P = col("price"), St = col("stake");
  for (const i of rows) {
    if (counted(i)) variance.set(V[i], (variance.get(V[i]) || 0) + St[i] * St[i] * (1 - P[i]) / Math.max(P[i], 0.01));
    if (!per.has(V[i])) per.set(V[i], new Map());
    const m = per.get(V[i]);
    if (!m.has(Ni[i])) m.set(Ni[i], blank());
    add(m.get(Ni[i]), i);
  }
  renderCurve(per);
  renderBars(per);
  const [lo, hi] = nightRange();
  $("vcards").innerHTML = versionTable(per, lo, hi, variance);
  renderDetail(rows);
}

// one line per version, best result first: what it made, how often its nights win, and whether that can be luck
function versionRow(name, nights, lo, hi, variance) {
  const t = stats([...nights.values()].reduce((acc, a) => merge(acc, a), blank()));
  const settled = [...nights].filter(([, a]) => a.n).sort((a, b) => a[0] - b[0]);
  // the streak: same sign nights in a row, counted back from the last settled night
  let streak = 0;
  const lastSign = settled.length ? Math.sign(settled.at(-1)[1].pnl) : 0;
  for (let k = settled.length - 1; k >= 0 && Math.sign(settled[k][1].pnl) === lastSign && lastSign; k--) streak++;
  const plus = settled.filter(([, a]) => a.pnl > 0).length, minus = settled.filter(([, a]) => a.pnl < 0).length;
  const first = settled.length ? settled[0][0] : lo;
  let squares = "";
  for (let n = Math.max(lo, first); n <= hi; n++) {
    const a = nights.get(n), s = a && a.n ? stats(a) : null;
    const level = s ? Math.min(1, Math.abs(s.ret) / 0.15) : 0;
    const text = s ? `Nuit du ${nightLabel(D.values.night[n])} : ${money(s.pnl)} (${spct(s.ret)}) sur ${N0.format(s.n)} paris` : `Nuit du ${nightLabel(D.values.night[n])} : aucun pari réglé`;
    squares += `<span class="sq ${s ? tone(s.pnl) || "flat" : "none"}" style="--lv:${(0.35 + level * 0.65).toFixed(2)}" role="img" aria-label="${esc(text)}" data-tip="${esc(text)}"></span>`;
  }
  const z = variance ? t.pnl / Math.sqrt(variance) : 0, focus = S.focus === name;
  // a version that loses reliably is not "solid" in green: the same bar, in the colour of a loss
  let [cls, word] = reliability(z);
  if (z <= -2) [cls, word] = ["lose", cls === "solid" ? "perte solide" : "perte à surveiller"];
  return { pnl: t.n ? t.pnl : -Infinity, html: `<tr class="clickable${focus ? " focus" : ""}" tabindex="0" data-focus="${esc(name)}" aria-pressed="${focus}" style="--vc:${vcol(name)}">`
    + `<td>${vchip(name)}<small class="show-phone ${cls}-t">${t.n ? `z ${z.toFixed(1).replace(".", ",")} · ${word}` : ""}</small></td>`
    + `<td class="num key ${t.n ? tone(t.pnl) : ""}">${t.n ? money(t.pnl) : "—"}<small>${t.n ? `${spct(t.ret)} du misé` : "rien de réglé"}</small></td>`
    + `<td class="num hide-phone">${N0.format(t.n)}</td>`
    + `<td class="num"><span class="pos">${plus} +</span> · <span class="neg">${minus} ${MINUS}</span><small class="${lastSign > 0 ? "pos" : lastSign < 0 ? "neg" : ""}">${streak ? `série ${streak} ${lastSign > 0 ? "+" : MINUS}` : ""}</small></td>`
    + `<td class="hide-phone"><span class="rel ${cls}"><i style="width:${Math.min(100, (Math.abs(z) / 4) * 100).toFixed(0)}%"></i></span><span class="small ${cls}-t">${t.n ? `z ${z.toFixed(1).replace(".", ",")} · ${word}` : ""}</span></td>`
    + `<td class="hide-phone"><div class="cal" aria-label="Nuits de ${esc(name)}">${squares}</div></td></tr>` };
}

function versionTable(per, lo, hi, variance) {
  const list = [...per.keys()].map((v) => versionRow(D.values.version[v], per.get(v), lo, hi, variance.get(v) || 0)).sort((a, b) => b.pnl - a.pnl);
  if (!list.length) return `<p class="empty card">Aucun pari pour ces filtres.</p>`;
  return `<div class="card table-wrap"><table class="vtable"><thead><tr><th>Version</th><th class="num">Gain ou perte</th><th class="num hide-phone">Paris réglés</th>`
    + `<th class="num">Nuits</th><th class="hide-phone">Fiabilité</th><th class="hide-phone">Chaque nuit</th></tr></thead><tbody>${list.map((r) => r.html).join("")}</tbody></table></div>`
    + `<p class="note">Touche une version pour son détail. Fiabilité : « peut-être le hasard » sous 2, « à surveiller » de 2 à 3, « solide » au-dessus.</p>`;
}

// the version clicked: its result by price band, sport, type of bet and delay
function renderDetail(rows) {
  const el = $("vdetail"), vc = code("version", S.focus);
  if (!S.focus || vc < 0 || !S.versions.includes(S.focus)) { el.innerHTML = ""; return; }
  const V = col("version"), mine = rows.filter((i) => V[i] === vc);
  const block = (dim, title) => {
    const m = new Map(), C = col(dim);
    for (const i of mine) { if (!m.has(C[i])) m.set(C[i], blank()); add(m.get(C[i]), i); }
    const list = [...m].map(([c, a]) => [label(dim, D.values[dim][c]), stats(a), c])
      .sort((a, b) => (dim === "band" || dim === "delay" ? a[2] - b[2] : b[1].n - a[1].n)).slice(0, 12);
    const max = Math.max(1, ...list.map(([, s]) => Math.abs(s.pnl || 0)));
    return `<div class="card"><h3>${title}</h3>${list.map(([name, s]) => {
      const few = s.n < FEW, w = s.n ? (Math.abs(s.pnl) / max) * 50 : 0;
      return `<div class="bar-row${few ? " few" : ""}"><span class="bar-name">${esc(name)}<small>${N0.format(s.n)} paris${few ? " · trop peu" : ""}</small></span>`
        + `<span class="bar"><span class="${s.n ? tone(s.pnl) : ""}" style="${s.pnl >= 0 ? "left:50%" : `right:50%`};width:${w.toFixed(1)}%"></span></span>`
        + `<span class="num bar-value ${few ? "" : s.n ? tone(s.pnl) : ""}">${s.n ? money(s.pnl) : "—"}<small>${s.n ? `${pct(s.rate)} contre ${cents(s.avg)}` : ""}</small></span></div>`;
    }).join("")}</div>`;
  };
  el.innerHTML = `<div class="detail-head"><h2>Détail de ${vchip(S.focus)}</h2><p class="note">Barre à droite : gain, à gauche : perte. « 77 % contre 75 c » : part des paris gagnés contre le prix moyen payé. On gagne quand le premier dépasse le second.</p></div>`
    + `<div class="detail-grid">${block("band", "Par tranche de prix")}${block("sport", "Par sport")}${block("market_type", "Par type de pari")}${block("delay", "Pris avant le match")}</div>`;
}

// the nights with a settled bet of one of the versions (all of them with « Mêmes nuits seulement »)
function chartNights(per) {
  const versions = [...per.keys()].sort((a, b) => a - b);
  const settled = (v) => [...per.get(v)].filter(([, a]) => a.n).map(([n]) => n);
  let nights = [...new Set(versions.flatMap(settled))].sort((a, b) => a - b);
  if (S.same) nights = nights.filter((n) => versions.every((v) => per.get(v).get(n)?.n));
  return [versions, nights];
}

function noChart(versions) {
  return `<p class="empty">${versions.length > 1 && S.same ? "Ces versions n'ont aucune nuit en commun." : "Aucun pari réglé pour ces filtres."}</p>`;
}

function renderCurve(per) {
  const [versions, nights] = chartNights(per);
  const el = $("curve");
  if (!versions.length || !nights.length) {
    el.innerHTML = noChart(versions);
    $("curve-note").textContent = "";
    return;
  }
  $("curve-note").textContent = S.same
    ? `${nights.length} nuit${nights.length > 1 ? "s" : ""} où toutes les versions choisies ont parié : la comparaison est juste.`
    : "Chaque version part de sa première nuit. Pour comparer à égalité, coche « Mêmes nuits seulement ».";
  const series = versions.map((v) => {
    let sum = 0, started = false;
    const values = nights.map((n) => {
      const a = per.get(v).get(n);
      if (a && a.n) started = true;
      if (!started) return null;
      sum += a ? a.pnl : 0;
      return sum;
    });
    return { name: D.values.version[v], values };
  });
  drawCurve(el, nights.map((n) => D.values.night[n]), series);
}

// the result of each night on its own: one bar per version and night, above the line a gain, below a loss
function renderBars(per) {
  const [versions, nights] = chartNights(per);
  const el = $("bars");
  if (!versions.length || !nights.length) { el.innerHTML = noChart(versions); return; }
  const series = versions.map((v) => ({ name: D.values.version[v], values: nights.map((n) => { const a = per.get(v).get(n); return a && a.n ? stats(a) : null; }) }));
  const narrow = el.clientWidth < 640;
  const W = Math.max(280, el.clientWidth), H = narrow ? 240 : 300, padL = narrow ? 68 : 80, padR = 12, padT = 12, padB = 30;
  const all = series.flatMap((s) => s.values.filter(Boolean).map((t) => t.pnl)).concat(0);
  const yt = ticks(Math.min(...all), Math.max(...all), 5);
  const y = (v) => padT + (1 - (v - yt[0]) / (yt.at(-1) - yt[0])) * (H - padT - padB);
  const slot = (W - padL - padR) / nights.length, gap = Math.min(10, slot * 0.2);
  const bw = Math.max(1, (slot - gap) / series.length);
  const x0 = (k) => padL + k * slot + gap / 2;
  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Gain ou perte de chaque nuit par version">`;
  for (const v of yt) {
    svg += `<line class="grid" x1="${padL}" x2="${W - padR}" y1="${y(v)}" y2="${y(v)}" shape-rendering="crispEdges"/>`;
    svg += `<text x="${padL - 10}" y="${y(v) + 4}" text-anchor="end">${money(v, 0)}</text>`;
  }
  const step = Math.max(1, Math.ceil(nights.length / Math.floor((W - padL - padR) / 64)));
  let labels = "";
  nights.forEach((n, k) => {
    if (k % step === 0) svg += `<text x="${(x0(k) + (slot - gap) / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle">${nightLabel(D.values.night[n])}</text>`;
    series.forEach((s, j) => {
      const t = s.values[k];
      if (!t) return;
      const top = y(Math.max(0, t.pnl)), h = Math.max(1, Math.abs(y(t.pnl) - y(0))), cx = x0(k) + j * bw + bw / 2;
      svg += `<rect class="col" data-k="${k}" data-j="${j}" x="${(x0(k) + j * bw).toFixed(1)}" y="${top.toFixed(1)}" width="${Math.max(1, bw - (bw > 4 ? 1 : 0)).toFixed(1)}" height="${h.toFixed(1)}" fill="${vcol(s.name)}"${t.pnl < 0 ? ' fill-opacity="0.55"' : ""}/>`;
      // the amount of the bar, written along it, shown when its version is highlighted
      const ly = t.pnl >= 0 ? top - 5 : top + h + 5;
      labels += `<text class="vlab ${tone(t.pnl)}" data-j="${j}" x="${(cx + 4).toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${t.pnl >= 0 ? "start" : "end"}" transform="rotate(-90 ${(cx + 4).toFixed(1)} ${ly.toFixed(1)})">${money(t.pnl)}</text>`;
    });
  });
  svg += `<line class="zero" x1="${padL}" x2="${W - padR}" y1="${y(0)}" y2="${y(0)}" shape-rendering="crispEdges"/>`;
  svg += `<rect x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}" fill="transparent" id="bhit"/>${labels}</svg>`;
  el.innerHTML = svg + `<div class="legend">${series.map((s, j) => `<button type="button" data-j="${j}"><i style="background:${vcol(s.name)}"></i>${esc(s.name)}</button>`).join("")}</div>`;

  const svgEl = el.querySelector("svg"), hit = el.querySelector("#bhit"), tip = $("tip");
  const rects = [...el.querySelectorAll("rect.col")], texts = [...el.querySelectorAll("text.vlab")], keys = [...el.querySelectorAll(".legend button")];
  let locked = null;  // version kept highlighted by a click (or a tap on the phone)
  // highlight version j (null: none) and the bar of night k
  const light = (j, k = null) => {
    svgEl.classList.toggle("hl", j != null);
    for (const r of rects) {
      r.classList.toggle("on", j != null && +r.dataset.j === j);
      r.classList.toggle("cur", j != null && +r.dataset.j === j && +r.dataset.k === k);
    }
    for (const t of texts) t.classList.toggle("on", j != null && +t.dataset.j === j);
    for (const b of keys) b.setAttribute("aria-pressed", String(locked != null && +b.dataset.j === locked));
  };
  // the bar under the pointer: its night, then the nearest version that bet that night
  const at = (ev) => {
    const box = hit.getBoundingClientRect(), px = ((ev.clientX - box.left) / box.width) * (W - padL - padR);
    const k = Math.max(0, Math.min(nights.length - 1, Math.floor(px / slot)));
    const want = Math.max(0, Math.min(series.length - 1, Math.floor((px - k * slot - gap / 2) / bw)));
    if (locked != null) return [k, locked];
    const has = series.map((s, j) => (s.values[k] ? j : null)).filter((j) => j != null);
    return [k, has.length ? has.reduce((b, j) => (Math.abs(j - want) < Math.abs(b - want) ? j : b)) : null];
  };
  const show = (ev) => {
    const [k, j] = at(ev);
    light(j, k);
    if (j == null) { tip.hidden = true; return; }
    const s = series[j], t = s.values[k], whole = s.values.filter(Boolean);
    const sum = whole.reduce((a, x) => a + x.pnl, 0), staked = whole.reduce((a, x) => a + x.stake, 0);
    tip.innerHTML = `<b><span style="color:${vcol(s.name)}">${esc(s.name)}</span> · nuit du ${nightLabel(D.values.night[nights[k]])}</b><br>`
      + (t ? `<span class="${tone(t.pnl)}">${money(t.pnl, 2)}</span> (${spct(t.ret)}) sur ${N0.format(t.n)} paris, ${money(t.stake, 2).replace(/^\+/, "")} misés` : "aucun pari réglé cette nuit")
      + `<br><span class="muted">${whole.length} nuit${whole.length > 1 ? "s" : ""} affichée${whole.length > 1 ? "s" : ""} : <span class="${tone(sum)}">${money(sum, 2)}</span>${staked ? ` (${spct(sum / staked)})` : ""}</span>`;
    placeTip(ev);
  };
  hit.addEventListener("pointermove", show);
  hit.addEventListener("pointerdown", show);
  hit.addEventListener("click", (ev) => { const [, j] = at({ clientX: ev.clientX }); locked = locked != null ? null : j; show(ev); });
  hit.addEventListener("pointerleave", () => { tip.hidden = true; light(locked); });
  for (const b of keys) {
    const j = +b.dataset.j;
    b.addEventListener("pointerenter", () => locked == null && light(j));
    b.addEventListener("pointerleave", () => locked == null && light(null));
    b.addEventListener("click", () => { locked = locked === j ? null : j; light(locked); });
  }
}

function ticks(min, max, count = 4) {
  if (max === min) { max += 1; min -= 1; }
  const raw = (max - min) / count, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const lo = Math.floor(min / step) * step;
  let hi = Math.ceil(max / step) * step;
  if (hi <= max) hi += step;
  const out = [];
  for (let v = lo; v <= hi + step / 2; v += step) out.push(+v.toFixed(6));
  return out;
}

function drawCurve(el, nights, series) {
  const narrow = el.clientWidth < 640;
  const W = Math.max(280, el.clientWidth), H = narrow ? 260 : 320, padL = narrow ? 68 : 80, padR = narrow ? 92 : 128, padT = 12, padB = 30;
  const all = series.flatMap((s) => s.values.filter((v) => v != null)).concat(0);
  const yt = ticks(Math.min(...all), Math.max(...all), 5);
  const y = (v) => padT + (1 - (v - yt[0]) / (yt.at(-1) - yt[0])) * (H - padT - padB);
  const x = (k) => padL + (nights.length === 1 ? (W - padL - padR) / 2 : (k / (nights.length - 1)) * (W - padL - padR));
  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Gain ou perte cumulé par version">`;
  for (const v of yt) {
    svg += `<line class="${v === 0 ? "zero" : "grid"}" x1="${padL}" x2="${W - padR}" y1="${y(v)}" y2="${y(v)}" shape-rendering="crispEdges"/>`;
    svg += `<text x="${padL - 10}" y="${y(v) + 4}" text-anchor="end">${money(v, 0)}</text>`;
  }
  const step = Math.max(1, Math.ceil(nights.length / Math.floor((W - padL - padR) / 64)));
  nights.forEach((n, k) => { if (k % step === 0) svg += `<text x="${x(k)}" y="${H - 8}" text-anchor="middle">${nightLabel(n)}</text>`; });
  const ends = [];
  for (const s of series) {
    const pts = s.values.map((v, k) => (v == null ? null : `${x(k).toFixed(1)},${y(v).toFixed(1)}`)).filter(Boolean);
    svg += `<polyline class="line" points="${pts.join(" ")}" stroke="${vcol(s.name)}"${s.name === "v4" ? ' stroke-dasharray="6 5"' : ""}/>`;
    // a line of one point draws nothing (« Mêmes nuits seulement » with a version of one night, v8.4 on 24 Dec): a dot
    if (pts.length === 1) { const [cx, cy] = pts[0].split(","); svg += `<circle cx="${cx}" cy="${cy}" r="4" fill="${vcol(s.name)}"/>`; }
    const last = s.values.at(-1);
    if (last != null) ends.push({ y: y(last), name: s.name, value: last });
  }
  ends.sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) ends[k].y = Math.max(ends[k].y, ends[k - 1].y + 17);
  for (const e of ends) svg += `<text class="end" x="${W - padR + 10}" y="${e.y + 4}"><tspan style="fill:${vcol(e.name)}">${esc(e.name)}</tspan> <tspan class="${tone(e.value)}">${money(e.value)}</tspan></text>`;
  svg += `<line id="hover" class="zero" x1="0" x2="0" y1="${padT}" y2="${H - padB}" visibility="hidden"/>`;
  svg += `<rect x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}" fill="transparent" id="hit"/></svg>`;
  el.innerHTML = svg;
  const hit = el.querySelector("#hit"), line = el.querySelector("#hover"), tip = $("tip");
  const show = (ev) => {
    const box = hit.getBoundingClientRect();
    const k = nights.length === 1 ? 0 : Math.max(0, Math.min(nights.length - 1, Math.round(((ev.clientX - box.left) / box.width) * (nights.length - 1))));
    line.setAttribute("x1", x(k)); line.setAttribute("x2", x(k)); line.setAttribute("visibility", "visible");
    const items = series.filter((s) => s.values[k] != null).sort((a, b) => b.values[k] - a.values[k]);
    tip.innerHTML = `<b>Nuit du ${nightLabel(nights[k])}</b><br>` + items.map((s) => `<span style="color:${vcol(s.name)}">${esc(s.name)}</span> <span class="${tone(s.values[k])}">${money(s.values[k])}</span>`).join("<br>");
    placeTip(ev);
  };
  hit.addEventListener("pointermove", show);
  hit.addEventListener("pointerleave", () => { tip.hidden = true; line.setAttribute("visibility", "hidden"); });
}

function placeTip(ev) {
  const tip = $("tip");
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = `${Math.min(ev.clientX + 14, innerWidth - w - 8)}px`;
  tip.style.top = `${Math.min(ev.clientY + 14, innerHeight - h - 8)}px`;
}

/* ---------- screen 3: nuggets ---------- */
// every segment of one version (1 or 2 criteria), ranked; reliability is a z-score of the gain: under the
// hypothesis "the price was right", a bet bought at p with stake s gains on average 0 with variance s²(1-p)/p
const PP_DIMS = ["sport", "league", "market_type", "band", "delay"];
const PP_PAIRS = [];
for (let a = 0; a < PP_DIMS.length; a++) for (let b = a + 1; b < PP_DIMS.length; b++)
  if (!(PP_DIMS[a] === "sport" && PP_DIMS[b] === "league")) PP_PAIRS.push([PP_DIMS[a], PP_DIMS[b]]);
let ppCache = { key: null, list: null };

function segments(rows) {
  const key = JSON.stringify([D.n, liveAt, followedAt, S.versions, S.period, S.from, S.to, S.sport, S.league, S.type, S.band, S.delay, S.full, S.ppDepth]);
  if (ppCache.key === key) return ppCache.list;
  const combos = [...PP_DIMS.map((d) => [d]), ...(S.ppDepth === 2 ? PP_PAIRS : [])];
  const cols = combos.map((c) => c.map((d) => col(d)));
  const V = col("version"), Ni = col("night"), P = col("price"), St = col("stake"), Pn = col("pnl");
  const [lo, hi] = nightRange(), mid = (lo + hi) / 2;
  const out = new Map();
  for (const i of rows) {
    if (!counted(i)) continue;
    const p = P[i], s = St[i], pnl = Pn[i], half = Ni[i] <= mid ? 0 : 1, won = statusWon[D.columns.status[i]];
    for (let c = 0; c < combos.length; c++) {
      const cc = cols[c];
      const k = cc.length === 1 ? `${V[i]}|${c}|${cc[0][i]}` : `${V[i]}|${c}|${cc[0][i]}|${cc[1][i]}`;
      let g = out.get(k);
      if (!g) out.set(k, g = { v: V[i], c, codes: cc.map((x) => x[i]), n: 0, won: 0, stake: 0, pnl: 0, price: 0, var: 0, h: [0, 0], nights: new Set() });
      g.n++; g.won += won; g.stake += s; g.pnl += pnl; g.price += p; g.var += s * s * (1 - p) / Math.max(p, 0.01);
      g.h[half] += pnl; g.nights.add(Ni[i]);
    }
  }
  const singles = new Map();
  for (const g of out.values()) if (combos[g.c].length === 1) singles.set(`${g.v}|${combos[g.c][0]}|${g.codes[0]}`, g.n);
  const list = [];
  for (const g of out.values()) {
    const dims = combos[g.c];
    // a pair that keeps every bet of one of its criteria says nothing more than that criterion alone
    if (dims.length === 2 && dims.some((d, j) => singles.get(`${g.v}|${d}|${g.codes[j]}`) === g.n)) continue;
    g.dims = dims;
    g.z = g.var ? g.pnl / Math.sqrt(g.var) : 0;
    g.ret = g.pnl / g.stake;
    g.rate = g.won / g.n; g.avg = g.price / g.n; g.edge = g.rate - g.avg;
    list.push(g);
  }
  ppCache = { key, list };
  return list;
}

function reliability(z) {
  const a = Math.abs(z);
  if (a >= 3) return ["solid", "solide"];
  if (a >= 2) return ["watch", "à surveiller"];
  return ["luck", "peut-être le hasard"];
}

function renderPepites(rows) {
  const all = segments(rows), win = S.ppSide === "win";
  const sorters = { z: (g) => g.z, pnl: (g) => g.pnl, ret: (g) => g.ret };
  const f = sorters[S.ppSort] || sorters.z;
  const list = all.filter((g) => g.n >= S.ppMin && (win ? g.pnl > 0 : g.pnl < 0)).sort((a, b) => (win ? f(b) - f(a) : f(a) - f(b)));
  const solid = list.filter((g) => Math.abs(g.z) >= 3).length;
  $("finding").innerHTML = list.length
    ? `${N0.format(list.length)} combinaison${list.length > 1 ? "s" : ""} ${win ? "gagnent" : "perdent"} avec au moins ${S.ppMin} paris, dont <b>${solid}</b> solide${solid > 1 ? "s" : ""}.`
    : `Aucune combinaison ${win ? "gagnante" : "perdante"} avec au moins ${S.ppMin} paris sur ces filtres.`;
  $("pp-note").innerHTML = `On teste des milliers de combinaisons : certaines gagnent par pur hasard. « Solide » veut dire qu'un tel écart arrive rarement par chance.`
    + ` « Stable » : ${win ? "positive" : "négative"} sur la première <i>et</i> la deuxième moitié des nuits. Clique une ligne pour voir ses matchs.`;
  const shown = list.slice(0, 80);
  const head = `<thead><tr><th>Version</th><th>Combinaison</th><th class="num">Paris</th><th class="num">Nuits</th><th class="num">Gagnés / prix</th><th class="num">Avance</th><th class="num">Gain ou perte</th><th class="num">% du misé</th><th>Fiabilité</th><th>Stable</th></tr></thead>`;
  const body = shown.map((g) => {
    const v = D.values.version[g.v], [cls, word] = reliability(g.z);
    const stable = win ? g.h[0] > 0 && g.h[1] > 0 : g.h[0] < 0 && g.h[1] < 0;
    const what = g.dims.map((d, j) => `<span class="crit">${esc(label(d, D.values[d][g.codes[j]]))}</span>`).join(`<span class="muted"> · </span>`);
    const filt = Object.fromEntries(g.dims.map((d, j) => [d, D.values[d][g.codes[j]]]));
    return `<tr class="clickable" tabindex="0" data-seg="${esc(JSON.stringify({ v, ...filt }))}"><td>${vchip(v)}</td><td class="wide">${what}</td>`
      + `<td class="num key">${N0.format(g.n)}</td><td class="num">${g.nights.size}</td><td class="num">${pct(g.rate)} / ${cents(g.avg)}</td>`
      + `<td class="num ${tone(g.edge)}">${points(g.edge)}</td><td class="num key ${tone(g.pnl)}">${money(g.pnl)}</td><td class="num ${tone(g.ret)}">${spct(g.ret)}</td>`
      + `<td class="hide-phone"><span class="rel ${cls}"><i style="width:${Math.min(100, (Math.abs(g.z) / 4) * 100).toFixed(0)}%"></i></span><span class="small ${cls}-t">${word}</span></td>`
      + `<td>${stable ? `<span class="ok" aria-label="stable">oui</span>` : `<span class="muted">non</span>`}</td></tr>`;
  }).join("");
  $("pp").innerHTML = head + `<tbody>${body || `<tr><td class="empty" colspan="10">Rien à montrer.</td></tr>`}</tbody>`;
}

/* ---------- screen 4: matches ---------- */
function renderMatches(rows) {
  const q = S.search.trim().toLowerCase(), st = S.status ? code("status", S.status) : null, Stc = col("status");
  const keep = rows.filter((i) => (st == null || Stc[i] === st)
    && (!q || `${val("match", i)} ${val("market", i)} ${val("league_name", i)}`.toLowerCase().includes(q)));
  const list = games(keep).sort((a, b) => (b.start || 0) - (a.start || 0) || a.match.localeCompare(b.match));
  const pages = Math.max(1, Math.ceil(list.length / MATCH_PAGE));
  S.page = Math.min(S.page, pages - 1);
  const shown = list.slice(S.page * MATCH_PAGE, S.page * MATCH_PAGE + MATCH_PAGE);
  $("matches").innerHTML = shown.map((g) => {
    const s = g.stats, unfolded = open.has(g.key), sc = g.score;
    const score = sc && sc.a != null && g.state !== "pre" ? `<b class="num">${sc.a} – ${sc.b}</b>` : "";
    return `<article class="mrow card${unfolded ? " unfolded" : ""}"><button type="button" class="mrow-main" data-game="${esc(g.key)}" aria-expanded="${unfolded}">`
      + `<span class="mdate num">${g.start ? esc(stampFmt.format(g.start)) : "—"}</span>`
      + `<span class="mname"><span class="mtitle"><span>${esc(g.match)}</span>${score}</span><small>${esc(g.league)} · ${stateTag(g)}</small></span>`
      + `<span class="vlist">${versionCounts(g)}</span>`
      + `<span class="num mcount">${N0.format(g.a.all)} pari${g.a.all > 1 ? "s" : ""}<small>${g.a.open ? `${N0.format(g.a.open)} en cours` : `${N0.format(s.won)} gagnés`}</small></span>`
      + `<span class="num mpnl ${s.n ? tone(s.pnl) : "muted"}">${s.n ? money(s.pnl) : "—"}</span>`
      + `<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>`
      + (unfolded ? `${gameDetail(g)}<div class="game-bets">${betsTable(g.rows)}</div>` : "") + `</article>`;
  }).join("") || `<p class="empty card">Aucun match pour ces filtres.</p>`;
  $("range").textContent = list.length ? `${N0.format(S.page * MATCH_PAGE + 1)}-${N0.format(S.page * MATCH_PAGE + shown.length)} sur ${N0.format(list.length)} matchs` : "";
  $("prev").disabled = S.page === 0;
  $("next").disabled = S.page >= pages - 1;
}

/* ---------- screen 5: pivot ---------- */
function renderPivot(rows) {
  const dims = [S.g1, S.g2].filter((d, k) => d && (k === 0 || d !== S.g1));
  const groups = new Map();
  for (const i of rows) {
    const key = dims.map((d) => D.columns[d][i]).join("|");
    if (!groups.has(key)) groups.set(key, { codes: dims.map((d) => D.columns[d][i]), a: blank() });
    add(groups.get(key).a, i);
  }
  const cols = [
    ...dims.map((d, k) => ({ key: `d${k}`, name: DIMS[d], dim: true })),
    { key: "n", name: "Paris" }, { key: "rate", name: "Gagnés" }, { key: "avg", name: "Prix moyen" },
    { key: "edge", name: "Avance" }, { key: "stake", name: "Misé" }, { key: "pnl", name: "Gain ou perte" },
    { key: "ret", name: "En % du misé" }, { key: "open", name: "En cours" },
  ];
  const list = [...groups.values()].map((g) => ({ ...stats(g.a), codes: g.codes }));
  const sort = S.sort && cols.some((c) => c.key === S.sort.key) ? S.sort : null;
  list.sort((x, y) => {
    if (sort && !sort.key.startsWith("d")) return ((x[sort.key] ?? -Infinity) - (y[sort.key] ?? -Infinity)) * sort.dir;
    const k = sort ? +sort.key.slice(1) : 0, dir = sort ? sort.dir : 1;
    for (let j = k; j < dims.length + k; j++) { const d = j % dims.length; if (x.codes[d] !== y.codes[d]) return (x.codes[d] - y.codes[d]) * (d === k ? dir : 1); }
    return 0;
  });
  const t = [...groups.values()].reduce((acc, g) => merge(acc, g.a), blank());
  const head = `<thead><tr>${cols.map((c) => `<th data-key="${c.key}" class="sortable ${c.dim ? "" : "num"}"${sort && sort.key === c.key ? ` aria-sort="${sort.dir > 0 ? "ascending" : "descending"}"` : ""}>${c.name}</th>`).join("")}</tr></thead>`;
  const cell = (d, name, k) => `<td class="${k === 0 ? "id" : "key"}">${d === "version" ? vchip(name) : esc(name)}</td>`;
  const line = (r, names, cls = "") => `<tr class="${cls}">${names.map((n, k) => (cls ? `<td class="${k === 0 ? "id" : ""}">${esc(n)}</td>` : cell(dims[k], n, k))).join("")}${figures(r)}</tr>`;
  const body = list.length
    ? list.map((r) => line(r, dims.map((d, k) => label(d, D.values[d][r.codes[k]])))).join("") + line(stats(t), ["Total", ...dims.slice(1).map(() => "")], "total")
    : `<tr><td class="empty" colspan="${cols.length}">Aucun pari pour ces filtres.</td></tr>`;
  $("pivot").innerHTML = head + `<tbody>${body}</tbody>`;
}

function figures(r) {
  const has = r.n > 0;
  return `<td class="num key">${N0.format(r.n)}</td><td class="num">${has ? pct(r.rate) : "—"}</td><td class="num">${has ? cents(r.avg) : "—"}</td>`
    + `<td class="num ${has ? tone(r.edge) : ""}">${has ? points(r.edge) : "—"}</td><td class="num">${plain$(r.stake)}</td>`
    + `<td class="num key ${has ? tone(r.pnl) : ""}">${has ? money(r.pnl) : "—"}</td><td class="num ${has ? tone(r.ret) : ""}">${has ? spct(r.ret) : "—"}</td>`
    + `<td class="num">${r.open ? N0.format(r.open) : "0"}</td>`;
}

/* ---------- online: the phone follows the games and the open bets by itself ---------- */
// Between two runs (about an hour) the page asks ESPN for the score of its games and Polymarket for the open
// bets whose game has started, every FOLLOW_EVERY while it is on screen. Same rules as web/live.py
// (score_text, resolve): the next run settles the same bets in the database.
const FOLLOW_EVERY = 2 * 60 * 1000;
const ESPN = "/x/espn";  // through the site (web/cloud/functions/_middleware.js): browsers may block espn.com
const GAMMA = "https://gamma-api.polymarket.com/markets";
const GROUPS = { cbb: "50", cwbb: "50", cfb: "80" };  // as app/sports/espn.scoreboard: all teams, not only the ranked ones
let followedAt = null, following = false, rowOf = new Map();

// a string column is coded into D.values: a new text gets the next code
function setText(name, i, text) {
  const vals = D.values[name] || (D.values[name] = []);
  let c = vals.indexOf(text);
  if (c < 0) c = vals.push(text) - 1;
  D.columns[name][i] = c;
}

function scoreText(g, firstIsHome) {
  const [a, b] = firstIsHome ? [g.home, g.away] : [g.away, g.home];
  if (g.state === "pre") return "À venir";
  if (g.state === "post") return a != null ? `Terminé · ${a}-${b}` : "Terminé";
  return `En cours · ${g.detail || ""} · ${a}-${b}`.replace(" ·  · ", " · ");
}

async function pool(tasks, n = 6) {
  const out = [];
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(n, tasks.length) }, async () => {
    while (next < tasks.length) {
      const k = next++;
      try { out[k] = await tasks[k](); } catch { out[k] = null; }
    }
  }));
  return out;
}

async function followScores(events) {
  // one scoreboard per league and date: [league, ESPN path, event id, first is home, "YYYYMMDD,...", bet ids]
  const boards = new Map();
  for (const [league, path, , , dates] of events) for (const d of dates.split(",")) boards.set(`${league}|${d}`, [league, path, d]);
  const keys = [...boards.keys()];
  const found = await pool(keys.map((k) => async () => {
    const [league, path, d] = boards.get(k);
    const url = `${ESPN}/${path}/scoreboard?dates=${d}&limit=300${GROUPS[league] ? `&groups=${GROUPS[league]}` : ""}`;
    const r = await fetch(url, { cache: "no-store" });
    return r.ok ? (await r.json()).events || [] : [];
  }));
  const games = new Map();
  for (const list of found) for (const e of list || []) {
    const comp = e.competitions?.[0];
    if (!comp) continue;
    const side = (h) => comp.competitors.find((c) => c.homeAway === h)?.score ?? null;
    games.set(String(e.id), { state: comp.status?.type?.state, detail: comp.status?.type?.shortDetail, home: side("home"), away: side("away") });
  }
  let n = 0;
  for (const [, , id, firstIsHome, , bets] of events) {
    const g = games.get(String(id));
    if (!g) continue;
    const text = scoreText(g, firstIsHome);
    for (const bet of bets) { const i = rowOf.get(bet); if (i != null) { setText("score", i, text); n++; } }
  }
  return n;
}

async function followBets(open) {
  // [bet id, market id, outcome, contracts, stake, rule, start]: only a game that has started can resolve
  const now = Date.now();
  const due = open.filter((b) => b[6] && new Date(b[6]).getTime() <= now);
  const ids = [...new Set(due.map((b) => b[1]))];
  const batches = [];
  for (let k = 0; k < ids.length; k += 50) batches.push(ids.slice(k, k + 50));
  const found = await pool(batches.map((part) => async () => {
    const r = await fetch(`${GAMMA}?closed=true&limit=100&${part.map((x) => `id=${encodeURIComponent(x)}`).join("&")}`, { cache: "no-store" });
    return r.ok ? r.json() : [];
  }));
  const markets = new Map();
  for (const list of found) for (const m of list || []) markets.set(String(m.id), m);
  const settledNow = new Set();
  for (const [id, market, outcome, contracts, stake, rule] of due) {
    const m = markets.get(String(market));
    let prices;
    try { prices = typeof m?.outcomePrices === "string" ? JSON.parse(m.outcomePrices) : m?.outcomePrices; } catch { prices = null; }
    if (!prices || prices.length !== 2) continue;
    const final = { YES: +prices[0], NO: +prices[1] };
    const payout = contracts * final[outcome], pnl = payout - stake;
    // "pas 10 $" keeps its real result: the filter "10 $ en vente" leaves it out (web/app.js, S.full)
    const status = payout > 0.001 && payout < contracts - 0.001 ? "annulé"
      : rule && rule !== "pas 10 $" ? rule : (pnl > 0 ? "gagné" : "perdu");
    const i = rowOf.get(id);
    if (i == null) continue;
    setText("status", i, status);
    D.columns.pnl[i] = pnl;
    settledNow.add(id);
  }
  D.live.open = open.filter((b) => !settledNow.has(b[0]));
  return settledNow.size;
}

async function follow() {
  if (!ONLINE || following || !D || !D.live || document.hidden) return;
  following = true;
  try {
    const [scores, bets] = await Promise.all([followScores(D.live.events || []), followBets(D.live.open || [])]);
    followedAt = new Date().toISOString();
    if (scores || bets) render();
    if (lastMeta) showFresh(lastMeta);
  } finally {
    following = false;
  }
}
if (ONLINE) {
  setInterval(follow, FOLLOW_EVERY);
  // back on the phone: iOS gives back the page left open (last night's data, timers asleep), so look at once
  // for a newer run, then at the games
  const resume = async () => {
    if (document.hidden) return;
    await checkData();
    if (!followedAt || Date.now() - new Date(followedAt) > 60 * 1000) follow();
  };
  document.addEventListener("visibilitychange", resume);
  window.addEventListener("pageshow", (e) => { if (e.persisted) resume(); });
}

/* ---------- period picker (as in Datadog: one field with a badge, shortcuts, typed ranges, a calendar) ---------- */
// [key, badge, name, number of last nights with bets]; "all" has no count. Any number typed ("5j") is a key too.
const PRESETS = [["1", "1j", "Dernière nuit", 1], ["2", "2j", "2 dernières nuits", 2], ["3", "3j", "3 dernières nuits", 3],
  ["7", "1s", "7 dernières nuits", 7], ["14", "2s", "14 dernières nuits", 14], ["30", "1m", "30 dernières nuits", 30],
  ["all", "Tout", "Depuis le début", 0]];
const WEEKDAYS = ["lu", "ma", "me", "je", "ve", "sa", "di"];
const MONTHS = ["jan", "fev", "mar", "avr", "mai", "juin", "juil", "aou", "sep", "oct", "nov", "dec"];
const monthFmt = new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric" });
const CAL_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M3.5 10h17M8 3v4M16 3v4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>';
let pick = null, active = -1, shown = [];  // first night clicked in the calendar; the row lit by the arrow keys; the rows listed

function rangeText(lo, hi) {
  const nights = D.values.night;
  return lo === hi ? nightLabel(nights[lo]) : `${nightLabel(nights[lo])} – ${nightLabel(nights[hi])}`;
}
function badgeOf(period, lo, hi) {
  const preset = PRESETS.find(([k]) => k === period);
  return preset ? preset[1] : `${hi - lo + 1}j`;
}

function showRange() {
  if (!D || !D.n) return;
  const [lo, hi] = nightRange(), last = D.values.night.length - 1;
  $("rp-badge").textContent = badgeOf(S.period, lo, hi);
  if (document.activeElement !== $("rp-input")) $("rp-input").value = rangeText(lo, hi);
  $("rp-prev").disabled = lo <= 0;
  $("rp-next").disabled = hi >= last;
}

// "30/11", "30.11.2026", "1er déc", "24 nov" -> "YYYY-MM-DD"; without a year, the last one that is not after the last night
function parseDay(t) {
  const lastNight = D.values.night.at(-1);
  let d, m, y;
  let x = /^(\d{1,2})(?:er)?[/.](\d{1,2})(?:[/.](\d{2,4}))?$/.exec(t);
  if (x) [d, m, y] = [+x[1], +x[2], x[3]];
  else if ((x = /^(\d{1,2})(?:er)?\s*([a-z]+)\.?(?:\s+(\d{4}))?$/.exec(t.normalize("NFD").replace(/[\u0300-\u036f]/g, "")))) {
    m = MONTHS.findIndex((p) => x[2].startsWith(p.slice(0, 3))) + 1;
    [d, y] = [+x[1], x[3]];
  } else return null;
  if (m < 1 || m > 12 || d < 1 || d > 31) return null;
  y = y ? (+y < 100 ? 2000 + +y : +y) : +lastNight.slice(0, 4);
  const day = `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  return !x[3] && day > lastNight ? `${y - 1}${day.slice(4)}` : day;
}
// "5j", "5", "2s", "1m", "tout", "30/11", "24/11 – 30/11", "24 nov au 1er déc" -> {period} or {lo, hi}; null if not understood
function parseRange(text) {
  const t = text.trim().toLowerCase();
  if (!t) return null;
  if (t === "tout") return { period: "all" };
  const n = /^(\d+)\s*(j|n|s|m)?$/.exec(t);
  if (n) {
    const count = +n[1] * ({ s: 7, m: 30 }[n[2]] || 1);
    return count > 0 ? { period: String(count) } : null;
  }
  const parts = t.split(/\s*(?:–|—|-|\bau\b|\bà\b)\s*/).filter(Boolean);
  if (parts.length < 1 || parts.length > 2) return null;
  const days = parts.map(parseDay);
  // "24/11 - 28": the end in the same month
  if (days[0] && days[1] === null && /^\d{1,2}$/.test(parts[1])) days[1] = days[0].slice(0, 8) + parts[1].padStart(2, "0");
  if (days.includes(null)) return null;
  const [from, to] = [days[0], days.at(-1)].sort();
  const nights = D.values.night;
  const lo = nights.findIndex((x) => x >= from), hi = nights.findLastIndex((x) => x <= to);
  return lo >= 0 && hi >= lo ? { lo, hi } : { empty: true };
}

function rows() {
  // the typed text first when it is not the range already shown, then the shortcuts, then the calendar
  const text = $("rp-input").value, [lo, hi] = nightRange();
  const out = [];
  if (text.trim() && text !== rangeText(lo, hi)) {
    const r = parseRange(text);
    if (!r) out.push({ kind: "bad", badge: "?", name: "Pas compris : tape 5j, 2s, 1m ou 24/11 – 30/11" });
    else if (r.empty) out.push({ kind: "bad", badge: "0j", name: "Aucune nuit de paris dans ces dates" });
    else {
      const [a, b] = r.period ? rangeOf(r.period) : [r.lo, r.hi];
      out.push({ kind: "typed", r, badge: badgeOf(r.period, a, b), name: `Appliquer : ${rangeText(a, b)}` });
    }
  }
  for (const [k, badge, name] of PRESETS) out.push({ kind: "preset", k, badge, name, on: S.period === k });
  out.push({ kind: "cal", badge: CAL_ICON, name: "Choisir dans le calendrier…" });
  return out;
}
function drawList() {
  shown = rows();
  active = Math.min(active, shown.length - 1);
  $("rp-list").innerHTML = shown.map((r, k) => `<li role="option" id="rp-o${k}" data-row="${k}" class="${r.kind}${k === active ? " lit" : ""}"
    aria-selected="${!!r.on}"><span class="rp-badge">${r.kind === "cal" ? r.badge : esc(r.badge)}</span><span>${esc(r.name)}</span></li>`).join("");
  if (active >= 0) $("rp-input").setAttribute("aria-activedescendant", `rp-o${active}`);
  else $("rp-input").removeAttribute("aria-activedescendant");
}

function drawCal() {
  const nights = D.values.night, [lo, hi] = nightRange();
  const index = new Map(nights.map((n, k) => [n, k]));
  const first = new Date(nights[0] + "T12:00:00Z"), end = new Date(nights.at(-1) + "T12:00:00Z");
  let html = "";
  for (let m = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), 1, 12)); m <= end;
    m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1, 12))) {
    const pad = (m.getUTCDay() + 6) % 7, days = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 0)).getUTCDate();
    let cells = "<span></span>".repeat(pad);
    for (let d = 1; d <= days; d++) {
      const day = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth(), d, 12)).toISOString().slice(0, 10);
      const k = index.get(day);
      cells += k == null ? `<span class="off">${d}</span>`
        : `<button type="button" data-k="${k}" aria-label="${esc(longDay.format(new Date(day + "T12:00:00Z")))}">${d}</button>`;
    }
    html += `<div class="rp-month"><div class="rp-mname">${esc(monthFmt.format(m))}</div><div class="rp-grid">`
      + WEEKDAYS.map((w) => `<span class="wd">${w}</span>`).join("") + cells + "</div></div>";
  }
  $("rp-months").innerHTML = html;
  paintCal(lo, hi);
}
// only the classes change while the pointer moves: redrawing the days under it lost the second click
function paintCal(a, b) {
  const nights = D.values.night;
  for (const el of $("rp-months").querySelectorAll("[data-k]")) {
    const k = +el.dataset.k;
    el.classList.toggle("in", k >= a && k <= b);
    el.classList.toggle("start", k === a);
    el.classList.toggle("end", k === b);
    el.setAttribute("aria-pressed", String(k >= a && k <= b));
  }
  $("rp-hint").textContent = pick == null ? "Clique la première nuit, puis la dernière." : `Du ${nightLabel(nights[pick])} : clique la dernière nuit.`;
}

function openPicker(show, cal = false) {
  $("rp-pop").hidden = !show;
  $("rp-input").setAttribute("aria-expanded", String(show));
  $("rp-list").hidden = cal;
  $("rp-cal").hidden = !cal;
  pick = null;
  active = -1;
  if (show && cal) drawCal();
  else if (show) drawList();
}
function closePicker() {
  openPicker(false);
  $("rp-input").blur();
  showRange();
}

function setPeriod(period) {
  S.period = period; S.from = ""; S.to = ""; S.page = 0;
  closePicker();
  buildControls();
  render();
}
function setRange(lo, hi) {
  const nights = D.values.night;
  S.period = "custom"; S.from = nights[lo]; S.to = nights[hi]; S.page = 0;
  closePicker();
  buildControls();
  render();
}
function choose(r) {
  if (!r || r.kind === "bad") return;
  if (r.kind === "cal") openPicker(true, true);
  else if (r.kind === "preset") setPeriod(r.k);
  else if (r.r.period) setPeriod(r.r.period);
  else setRange(r.r.lo, r.r.hi);
}

const field = $("rp-input");
field.addEventListener("focus", () => { field.select(); if ($("rp-pop").hidden) openPicker(true); });
field.addEventListener("click", () => { if ($("rp-pop").hidden) openPicker(true); });
field.addEventListener("input", () => {
  if ($("rp-pop").hidden || !$("rp-cal").hidden) openPicker(true);
  active = 0;
  drawList();
});
field.addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    if ($("rp-pop").hidden || !$("rp-cal").hidden) openPicker(true);
    active = (active + (e.key === "ArrowDown" ? 1 : shown.length - 1)) % shown.length;
    drawList();
    $(`rp-o${active}`).scrollIntoView({ block: "nearest" });
  } else if (e.key === "Enter") {
    e.preventDefault();
    choose(active >= 0 ? shown[active] : shown.find((r) => r.kind === "typed" || r.kind === "bad"));
  } else if (e.key === "Escape") {
    e.preventDefault();
    closePicker();
  }
});
$("rp-badge").addEventListener("click", () => field.focus());
// the field keeps the focus while the pointer is in the panel
$("rp-pop").addEventListener("pointerdown", (e) => e.preventDefault());
$("rp-list").addEventListener("click", (e) => {
  const li = e.target.closest("[data-row]");
  if (li) choose(shown[+li.dataset.row]);
});
$("rp-back").addEventListener("click", () => openPicker(true));
$("rp-months").addEventListener("click", (e) => {
  const b = e.target.closest("[data-k]");
  if (!b) return;
  const k = +b.dataset.k;
  if (pick == null) { pick = k; paintCal(k, k); return; }
  setRange(Math.min(pick, k), Math.max(pick, k));
});
$("rp-months").addEventListener("pointerover", (e) => {
  const b = e.target.closest("[data-k]");
  if (b && pick != null) paintCal(Math.min(pick, +b.dataset.k), Math.max(pick, +b.dataset.k));
});
// the arrows move the range by its own length: 7 nights back, 7 nights forward
for (const [id, dir] of [["rp-prev", -1], ["rp-next", 1]]) {
  $(id).addEventListener("click", () => {
    const [lo, hi] = nightRange(), len = hi - lo + 1, last = D.values.night.length - 1;
    const nlo = Math.max(0, Math.min(last - len + 1, lo + dir * len));
    setRange(nlo, Math.min(last, nlo + len - 1));
  });
}
document.addEventListener("pointerdown", (e) => { if (!$("rp-pop").hidden && !e.target.closest("#rp")) closePicker(); });

/* ---------- views and events ---------- */
function currentView() {
  const v = location.hash.slice(1);
  return v in VIEWS ? v : "soir";
}
function showView() {
  const v = currentView();
  for (const name of Object.keys(VIEWS)) $(`view-${name}`).hidden = name !== v;
  for (const a of document.querySelectorAll(".nav a")) {
    if (a.dataset.view === v) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  $("tip").hidden = true;
  render();
  window.scrollTo({ top: 0 });
}

function onSeg(id, apply) {
  $(id).addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    apply(b.dataset.v);
    S.page = 0;
    buildControls();
    render();
  });
}
function pickVersions(e) {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.id === "vpick") { const p = $("vpanel"); p.hidden = !p.hidden; b.setAttribute("aria-expanded", String(!p.hidden)); return; }
  if (b.dataset.fam) {
    const list = families(D.values.version || []).find(([f]) => f === b.dataset.fam)[1];
    const all = list.every((v) => S.versions.includes(v));
    S.versions = all ? S.versions.filter((v) => !list.includes(v)) : [...new Set([...S.versions, ...list])];
  } else if (b.dataset.v) {
    const v = b.dataset.v;
    S.versions = S.versions.includes(v) ? S.versions.filter((x) => x !== v) : [...S.versions, v];
  } else return;
  S.page = 0;
  buildControls();
  render();
}
$("versions").addEventListener("click", pickVersions);
$("vpanel").addEventListener("click", pickVersions);
onSeg("sports", (v) => { S.sport = v; });
onSeg("pp-side", (v) => { S.ppSide = v; });
onSeg("pp-depth", (v) => { S.ppDepth = +v; });
for (const [id, key] of [["league", "league"], ["type", "type"], ["band", "band"], ["delay", "delay"], ["full", "full"], ["g1", "g1"], ["g2", "g2"], ["status-filter", "status"], ["pp-sort", "ppSort"]]) {
  $(id).addEventListener("change", (e) => { S[key] = e.target.value; S.page = 0; if (key === "g1" || key === "g2") S.sort = null; buildControls(); render(); });
}
$("pp-min").addEventListener("change", (e) => { S.ppMin = +e.target.value; render(); });
$("more").addEventListener("click", () => {
  const p = $("more-panel"), show = p.hidden;
  p.hidden = !show;
  $("more").setAttribute("aria-expanded", String(show));
});
$("same").addEventListener("change", (e) => { S.same = e.target.checked; render(); });
let typing;
$("search").addEventListener("input", (e) => { clearTimeout(typing); typing = setTimeout(() => { S.search = e.target.value; S.page = 0; render(); }, 150); });
// the filters that hide bets, always in sight with a way out: on 1 Dec a click in Pépites left only v8 and
// "moins d'1 h" on the home screen, and the night looked wrong
function showActive(view) {
  const all = D.values.version || [];
  const items = [];
  if (!sameSet(S.versions, defaultVersions())) items.push(["versions", S.versions.length ? `Versions : ${S.versions.length} sur ${all.length}` : "Aucune version"]);
  if (S.sport) items.push(["sport", S.sport]);
  if (S.league) items.push(["league", label("league", S.league)]);
  if (S.type) items.push(["type", typeLabel(S.type)]);
  if (S.band) items.push(["band", `Prix ${S.band}`]);
  if (S.delay) items.push(["delay", `Pris ${S.delay} avant`]);
  if (S.full !== "10") items.push(["full", FULL.find(([k]) => k === S.full)[1]]);
  const el = $("active");
  el.hidden = !items.length;
  el.innerHTML = items.length ? `<span class="muted">Filtres actifs${view === "soir" ? " sur cette nuit" : ""} :</span>`
    + items.map(([k, t]) => `<button type="button" class="fchip" data-drop="${k}" aria-label="Retirer le filtre ${esc(t)}">${esc(t)}<span aria-hidden="true">×</span></button>`).join("")
    + `<button type="button" class="btn text sm" data-drop="all">Tout effacer</button>` : "";
}
$("active").addEventListener("click", (e) => {
  const b = e.target.closest("[data-drop]");
  if (!b) return;
  const k = b.dataset.drop;
  if (k === "all") { $("clear").click(); return; }
  if (k === "versions") S.versions = defaultVersions(); else S[k] = k === "full" ? "10" : "";
  S.page = 0;
  buildControls();
  render();
});
$("clear").addEventListener("click", () => {
  Object.assign(S, { versions: defaultVersions(), period: "all", from: "", to: "", sport: "", league: "", type: "", band: "", delay: "", full: "10", search: "", status: "", page: 0 });
  buildControls();
  render();
});
// a match card or row unfolds its bets
document.addEventListener("click", (e) => {
  const g = e.target.closest("[data-game]");
  if (!g) return;
  const key = g.dataset.game;
  if (open.has(key)) open.delete(key); else open.add(key);
  render();
});
$("night").addEventListener("click", (e) => {
  const b = e.target.closest("[data-step]");
  if (!b) return;
  const nights = D.values.night, now = nightNow();
  const cur = S.night && nights.includes(S.night) ? S.night : nights.includes(now) ? now : nights.at(-1);
  if (b.dataset.step === "now") S.night = "";
  else {
    const k = Math.max(0, Math.min(nights.length - 1, nights.indexOf(cur) + +b.dataset.step));
    S.night = nights[k] === now ? "" : nights[k];
  }
  render();
});
$("vcards").addEventListener("click", (e) => {
  const b = e.target.closest("[data-focus]");
  if (!b) return;
  S.focus = S.focus === b.dataset.focus ? "" : b.dataset.focus;
  render();
  if (S.focus) $("vdetail").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
});
// a nugget opens its matches with its filters
function openSegment(tr) {
  const seg = JSON.parse(tr.dataset.seg);
  Object.assign(S, { versions: [seg.v], sport: seg.sport || "", league: seg.league || "", type: seg.market_type || "", band: seg.band || "", delay: seg.delay || "", page: 0, search: "", status: "" });
  buildControls();
  location.hash = "#matchs";
}
$("pp").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-seg]"); if (tr) openSegment(tr); });
$("vcards").addEventListener("keydown", (e) => { const tr = e.target.closest("tr[data-focus]"); if (tr && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tr.click(); } });
$("pp").addEventListener("keydown", (e) => { const tr = e.target.closest("tr[data-seg]"); if (tr && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); openSegment(tr); } });
$("pivot").addEventListener("click", (e) => {
  const th = e.target.closest("th");
  if (!th) return;
  const key = th.dataset.key;
  S.sort = S.sort && S.sort.key === key ? { key, dir: -S.sort.dir } : { key, dir: key.startsWith("d") ? 1 : -1 };
  render();
});
$("prev").addEventListener("click", () => { S.page--; render(); });
$("next").addEventListener("click", () => { S.page++; render(); });
document.addEventListener("pointermove", (e) => {
  const r = e.target.closest && e.target.closest("[data-tip]");
  if (r) { $("tip").textContent = r.dataset.tip; placeTip(e); }
  else if (!e.target.closest || !e.target.closest("#curve")) $("tip").hidden = true;
});
// asks the server to look for newer data now, then reloads once it has looked (or after 60 s)
$("reload").addEventListener("click", async () => {
  const b = $("reload");
  b.disabled = true; b.textContent = "Mise à jour…";
  if (ONLINE) {  // online, the runs publish the data: nothing to ask, just read it again
    await load().catch(() => {});
    b.disabled = false; b.textContent = "Recharger";
    return;
  }
  const before = (await getJSON(API.meta)).checked_at;
  await fetch("/api/refresh");
  for (let k = 0; k < 30; k++) {
    await new Promise((ok) => setTimeout(ok, 2000));
    const meta = await getJSON(API.meta);
    if (meta.checked_at !== before) break;
  }
  b.disabled = false; b.textContent = "Recharger";
  await load();
});
window.addEventListener("hashchange", showView);
let resizing;
window.addEventListener("resize", () => { clearTimeout(resizing); resizing = setTimeout(() => currentView() === "versions" && render(), 150); });

// new data: the server refreshes data/bets.db every 15 minutes and the live results every 5; the page looks every minute
async function checkData() {
  try {
    const meta = await getJSON(API.meta);
    if (meta.data_at !== dataAt || meta.live_at !== liveAt) await load(); else showFresh(meta);
  } catch { /* server stopped or no network: keep what is on screen */ }
}
setInterval(checkData, 60 * 1000);

load().then(showView).catch(() => {
  $("finding").textContent = ONLINE ? "Les données ne se chargent pas. Vérifie la connexion, puis recharge la page."
    : "Le serveur ne répond pas. Relance le site depuis le raccourci du bureau.";
});
