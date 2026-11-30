// Site des paris: loads every bet once from /api/bets, then filters and groups them in the browser.
// Only "gagné" and "perdu" count in the results; "en cours" is shown apart; "annulé", "carnet vide"
// and "pas 10 $" (v8 without the whole $10 on sale) stay out, as in the morning report.
"use strict";

const COUNTED = new Set(["gagné", "perdu"]);
const DIMS = {
  version: "Version", night: "Nuit", sport: "Sport", league: "Ligue", market_type: "Type de pari", band: "Tranche de prix",
};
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
const PAGE = 100;
const FEW = 30;  // under this many bets, a band's edge is noise: shown in grey
const MINUS = "−";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const N0 = nf(0), N1 = nf(1), N2 = nf(2);
const sign = (v, s) => (v > 0 ? "+" : v < 0 ? MINUS : "") + s;
const money = (v, d = 0) => sign(Math.round(v * 10 ** d) === 0 ? 0 : v, `${(d ? N2 : N0).format(Math.abs(v))} $`);
const plain$ = (v) => `${N0.format(v)} $`;
const pct = (v) => `${N1.format(v * 100)} %`;
const spct = (v) => sign(Math.round(v * 1000) === 0 ? 0 : v, `${N1.format(Math.abs(v) * 100)} %`);
const cents = (v) => `${N1.format(v * 100)} c`;
const points = (v) => sign(Math.round(v * 1000) === 0 ? 0 : v, `${N1.format(Math.abs(v) * 100)} pt`);
const tone = (v) => (Math.abs(v) < 0.005 ? "" : v > 0 ? "pos" : "neg");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const dayFmt = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short" });
const stampFmt = new Intl.DateTimeFormat("fr-FR", { timeZone: "Asia/Jerusalem", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const nightLabel = (n) => dayFmt.format(new Date(n + "T12:00:00Z"));
const typeLabel = (t) => TYPES[t] || t.replaceAll("_", " ");

let D = null;          // { n, columns, values }
let dataAt = null, liveAt = null;
const S = Object.assign({
  versions: null, from: "", to: "", sport: "", league: "", type: "", band: "",
  g1: "version", g2: "", sort: null, same: true, search: "", status: "", page: 0, listSort: { key: "id", dir: -1 },
}, JSON.parse(localStorage.getItem("filters") || "{}"));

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
let leagueNames = new Map();

async function load() {
  const [meta, bets] = await Promise.all([fetch("/api/meta").then((r) => r.json()), fetch("/api/bets").then((r) => r.json())]);
  D = bets;
  dataAt = meta.data_at;
  liveAt = meta.live_at;
  leagueNames = new Map();
  if (D.n) for (let i = 0; i < D.n; i++) leagueNames.set(val("league", i), val("league_name", i));
  showFresh(meta);
  buildControls();
  render();
}

function showFresh(meta) {
  const box = $("fresh").parentElement;
  if (!meta.data_at) { $("fresh").textContent = "Aucune donnée"; return; }
  const at = new Date(meta.data_at);
  const old = Date.now() - at.getTime() > 2 * 3600 * 1000;
  const liveAt = meta.live_at ? ` · résultats en direct de ${stampFmt.format(new Date(meta.live_at)).split(" ").pop()}` : "";
  $("fresh").textContent = `Données du ${stampFmt.format(at)}${meta.error ? " · mise à jour impossible" : ""}${liveAt}`;
  box.classList.toggle("stale", old || !!meta.error);
  $("fresh").title = meta.error || "";
}

/* ---------- filters ---------- */
function options(select, items, all, current) {
  select.innerHTML = (all ? `<option value="">${all}</option>` : "") +
    items.map(([v, t]) => `<option value="${esc(v)}"${v === current ? " selected" : ""}>${esc(t)}</option>`).join("");
}

function buildControls() {
  const versions = D.values.version || [];
  if (!S.versions) S.versions = [...versions];
  S.versions = S.versions.filter((v) => versions.includes(v));
  $("versions").innerHTML = versions.map((v) =>
    `<button type="button" data-v="${esc(v)}" aria-pressed="${S.versions.includes(v)}">${esc(v)}</button>`).join("");
  const nights = D.values.night || [];
  options($("from"), nights.map((n) => [n, nightLabel(n)]), "le début", S.from);
  options($("to"), nights.map((n) => [n, nightLabel(n)]), "aujourd'hui", S.to);
  options($("sport"), (D.values.sport || []).map((s) => [s, s]), "Tous", S.sport);
  options($("league"), [...leagueNames].sort((a, b) => a[1].localeCompare(b[1], "fr")), "Toutes", S.league);
  options($("type"), (D.values.market_type || []).map((t) => [t, typeLabel(t)]).sort((a, b) => a[1].localeCompare(b[1], "fr")), "Tous", S.type);
  options($("band"), (D.values.band || []).map((b) => [b, b]), "Toutes", S.band);
  options($("g1"), Object.entries(DIMS), null, S.g1);
  options($("g2"), Object.entries(DIMS), "rien", S.g2);
  options($("status"), (D.values.status || []).map((s) => [s, s]), "Tous", S.status);
  $("same").checked = S.same;
  $("search").value = S.search;
}

function save() {
  const { page, ...keep } = S;
  localStorage.setItem("filters", JSON.stringify(keep));
}

// a row filter from the state; skipVersion keeps every version (for the per-version finding)
function matcher() {
  const vs = new Set(S.versions.map((v) => code("version", v)));
  const c = (name, v) => (v ? code(name, v) : null);
  const sp = c("sport", S.sport), lg = c("league", S.league), ty = c("market_type", S.type), bd = c("band", S.band);
  const nights = D.values.night || [];
  const lo = S.from ? nights.indexOf(S.from) : 0, hi = S.to ? nights.indexOf(S.to) : nights.length - 1;
  const V = col("version"), Ni = col("night"), Sp = col("sport"), Lg = col("league"), Ty = col("market_type"), Bd = col("band");
  return (i) => vs.has(V[i]) && Ni[i] >= lo && Ni[i] <= hi && (sp == null || Sp[i] === sp) && (lg == null || Lg[i] === lg)
    && (ty == null || Ty[i] === ty) && (bd == null || Bd[i] === bd);
}

function blank() { return { n: 0, won: 0, stake: 0, pnl: 0, price: 0, open: 0 }; }
function add(a, i, counted, won) {
  if (counted) { a.n++; a.won += won; a.stake += D.columns.stake[i]; a.pnl += D.columns.pnl[i]; a.price += D.columns.price[i]; }
  else if (val("status", i) === "en cours") a.open++;
}
function stats(a) {
  return a.n ? { ...a, rate: a.won / a.n, avg: a.price / a.n, edge: a.won / a.n - a.price / a.n, ret: a.pnl / a.stake } : { ...a };
}

let statusCounted = [], statusWon = [];
function classify() {
  const v = D.values.status || [];
  statusCounted = v.map((s) => COUNTED.has(s));
  statusWon = v.map((s) => (s === "gagné" ? 1 : 0));
}

/* ---------- render ---------- */
function render() {
  save();
  if (!D || !D.n) {
    $("finding").textContent = "Aucune donnée. Connecte-toi à internet, puis recharge.";
    $("kpis").innerHTML = "";
    return;
  }
  classify();
  const match = matcher(), St = col("status");
  const rows = [];
  for (let i = 0; i < D.n; i++) if (match(i)) rows.push(i);
  const total = blank(), byVersion = new Map();
  for (const i of rows) {
    const k = St[i], counted = statusCounted[k], won = statusWon[k];
    add(total, i, counted, won);
    const v = val("version", i);
    if (!byVersion.has(v)) byVersion.set(v, blank());
    add(byVersion.get(v), i, counted, won);
  }
  renderFinding(byVersion);
  renderKpis(stats(total));
  const view = currentView();
  if (view === "tableau") renderPivot(rows);
  if (view === "courbe") renderCurve(rows);
  if (view === "prix") renderLadders(rows);
  if (view === "liste") renderList(rows);
}

function renderFinding(byVersion) {
  const list = [...byVersion].map(([v, a]) => [v, stats(a)]).filter(([, a]) => a.n >= 30);
  if (!list.length) { $("finding").textContent = "Pas assez de paris réglés pour ces filtres (30 au moins par version)."; return; }
  list.sort((a, b) => b[1].ret - a[1].ret);
  const [v, a] = list[0];
  const winners = list.filter(([, x]) => x.pnl > 0).length;
  const end = winners === 0 ? " Aucune version ne gagne." : winners === list.length ? " Toutes les versions gagnent." :
    ` ${winners} version${winners > 1 ? "s gagnent" : " gagne"} sur ${list.length}.`;
  $("finding").innerHTML = `Sur ces filtres, la meilleure version est <b>${esc(v)}</b> : <b class="${tone(a.pnl)}">${money(a.pnl)}</b>`
    + ` (${spct(a.ret)}) sur ${N0.format(a.n)} paris.${end}`;
}

function renderKpis(t) {
  const has = t.n > 0;
  const cell = (lbl, value, sub = "", cls = "", lead = false) =>
    `<div class="kpi${lead ? " lead" : ""}"><div class="label">${lbl}</div><div class="value ${cls}">${value}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;
  $("kpis").innerHTML =
    cell("Paris réglés", N0.format(t.n), t.open ? `${N0.format(t.open)} en cours` : "") +
    cell("Gagnés", has ? pct(t.rate) : "—", has ? `${N0.format(t.won)} paris` : "") +
    cell("Prix moyen payé", has ? cents(t.avg) : "—", "frais compris") +
    cell("Avance sur le marché", has ? points(t.edge) : "—", "gagnés moins prix", has ? tone(t.edge) : "") +
    cell("Misé", plain$(t.stake)) +
    cell("Gain ou perte", has ? money(t.pnl) : "—", has ? `${spct(t.ret)} du misé` : "", has ? tone(t.pnl) : "", true);
}

/* tab 1: pivot */
function renderPivot(rows) {
  const dims = [S.g1, S.g2].filter((d, k) => d && (k === 0 || d !== S.g1));
  const groups = new Map(), St = col("status");
  for (const i of rows) {
    const key = dims.map((d) => D.columns[d][i]).join("|");
    if (!groups.has(key)) groups.set(key, { codes: dims.map((d) => D.columns[d][i]), a: blank() });
    const k = St[i];
    add(groups.get(key).a, i, statusCounted[k], statusWon[k]);
  }
  const cols = [
    ...dims.map((d, k) => ({ key: `d${k}`, name: DIMS[d], dim: true })),
    { key: "n", name: "Paris" }, { key: "rate", name: "Gagnés" }, { key: "avg", name: "Prix moyen" },
    { key: "edge", name: "Avance" }, { key: "stake", name: "Misé" }, { key: "pnl", name: "Gain ou perte" },
    { key: "ret", name: "En % du misé" }, { key: "open", name: "En cours" },
  ];
  let list = [...groups.values()].map((g) => ({ ...stats(g.a), codes: g.codes }));
  const sort = S.sort && cols.some((c) => c.key === S.sort.key) ? S.sort : null;
  list.sort((x, y) => {
    if (sort && !sort.key.startsWith("d")) return ((x[sort.key] ?? -Infinity) - (y[sort.key] ?? -Infinity)) * sort.dir;
    const k = sort ? +sort.key.slice(1) : 0, dir = sort ? sort.dir : 1;
    for (let j = k; j < dims.length + k; j++) { const d = j % dims.length; if (x.codes[d] !== y.codes[d]) return (x.codes[d] - y.codes[d]) * (d === k ? dir : 1); }
    return 0;
  });
  const t = blank();
  for (const g of groups.values()) for (const f of ["n", "won", "stake", "pnl", "price", "open"]) t[f] += g.a[f];
  const head = `<thead><tr>${cols.map((c) => `<th data-key="${c.key}" class="${c.dim ? "" : "num"}"${sort && sort.key === c.key ? ` aria-sort="${sort.dir > 0 ? "ascending" : "descending"}"` : ""}>${c.name}</th>`).join("")}</tr></thead>`;
  const line = (r, names, cls = "") => `<tr class="${cls}">${names.map((n, k) => `<td class="${k === 0 ? "id" : "key"}">${esc(n)}</td>`).join("")}${figures(r)}</tr>`;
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

/* tab 2: cumulative curve, one line per version, labelled at its end */
function renderCurve(rows) {
  const St = col("status"), Ni = col("night"), V = col("version");
  const per = new Map(); // version code -> Map(night code -> pnl)
  for (const i of rows) {
    if (!statusCounted[St[i]]) continue;
    if (!per.has(V[i])) per.set(V[i], new Map());
    const m = per.get(V[i]);
    m.set(Ni[i], (m.get(Ni[i]) || 0) + D.columns.pnl[i]);
  }
  const versions = [...per.keys()].sort((a, b) => a - b);
  let nights = [...new Set(versions.flatMap((v) => [...per.get(v).keys()]))].sort((a, b) => a - b);
  if (S.same) nights = nights.filter((n) => versions.every((v) => per.get(v).has(n)));
  const el = $("curve");
  if (!versions.length || !nights.length) {
    el.innerHTML = `<p class="empty">${versions.length > 1 && S.same ? "Ces versions n'ont aucune nuit en commun." : "Aucun pari réglé pour ces filtres."}</p>`;
    $("curve-note").textContent = "";
    return;
  }
  $("curve-note").textContent = S.same
    ? `${nights.length} nuit${nights.length > 1 ? "s" : ""} où toutes les versions choisies ont parié : la comparaison est juste.`
    : "Toutes les nuits : les versions n'ont pas commencé le même jour, la comparaison n'est pas juste.";
  const series = versions.map((v) => {
    let sum = 0, started = false;
    const values = nights.map((n) => {
      const x = per.get(v).get(n);
      if (x != null) started = true;
      if (!started) return null;
      sum += x || 0;
      return sum;
    });
    return { name: D.values.version[v], values };
  });
  drawCurve(el, nights.map((n) => D.values.night[n]), series);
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
  const W = Math.max(480, el.clientWidth - 48), H = 340, padL = 72, padR = 120, padT = 12, padB = 30;
  const all = series.flatMap((s) => s.values.filter((v) => v != null)).concat(0);
  const yt = ticks(Math.min(...all), Math.max(...all), 5);
  const y = (v) => padT + (1 - (v - yt[0]) / (yt.at(-1) - yt[0])) * (H - padT - padB);
  const x = (k) => padL + (nights.length === 1 ? (W - padL - padR) / 2 : (k / (nights.length - 1)) * (W - padL - padR));
  const best = series.reduce((b, s) => ((s.values.at(-1) ?? -Infinity) > (b.values.at(-1) ?? -Infinity) ? s : b));
  const css = getComputedStyle(document.documentElement);
  const grid = css.getPropertyValue("--grid"), muted = css.getPropertyValue("--line-muted"), accent = css.getPropertyValue("--accent");
  const ink = css.getPropertyValue("--text");
  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Gain ou perte cumulé par version">`;
  for (const v of yt) {
    svg += `<line x1="${padL}" x2="${W - padR}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 0 ? muted : grid}" stroke-width="1" shape-rendering="crispEdges"/>`;
    svg += `<text x="${padL - 10}" y="${y(v) + 4}" text-anchor="end">${money(v)}</text>`;
  }
  const step = Math.max(1, Math.ceil(nights.length / Math.floor((W - padL - padR) / 70)));
  nights.forEach((n, k) => { if (k % step === 0) svg += `<text x="${x(k)}" y="${H - 8}" text-anchor="middle">${nightLabel(n)}</text>`; });
  const ends = [];
  for (const s of [...series].sort((a) => (a === best ? 1 : -1))) {
    const pts = s.values.map((v, k) => (v == null ? null : `${x(k).toFixed(1)},${y(v).toFixed(1)}`)).filter(Boolean);
    const colour = s === best ? accent : muted;
    svg += `<polyline points="${pts.join(" ")}" fill="none" stroke="${colour}" stroke-width="${s === best ? 2.5 : 2}" stroke-linejoin="round"/>`;
    const last = s.values.at(-1);
    if (last != null) ends.push({ y: y(last), text: `${s.name} ${money(last)}`, best: s === best, value: last });
  }
  ends.sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) ends[k].y = Math.max(ends[k].y, ends[k - 1].y + 17);
  for (const e of ends) svg += `<text class="end" x="${W - padR + 10}" y="${e.y + 4}" style="fill:${e.best ? accent : ink}">${esc(e.text)}</text>`;
  svg += `<line id="hover" x1="0" x2="0" y1="${padT}" y2="${H - padB}" stroke="${muted}" stroke-width="1" visibility="hidden"/>`;
  svg += `<rect x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}" fill="transparent" id="hit"/></svg>`;
  el.innerHTML = svg;
  const hit = el.querySelector("#hit"), line = el.querySelector("#hover"), tip = $("tip");
  hit.addEventListener("mousemove", (ev) => {
    const box = hit.getBoundingClientRect();
    const k = nights.length === 1 ? 0 : Math.round(((ev.clientX - box.left) / box.width) * (nights.length - 1));
    line.setAttribute("x1", x(k)); line.setAttribute("x2", x(k)); line.setAttribute("visibility", "visible");
    const items = series.filter((s) => s.values[k] != null).sort((a, b) => b.values[k] - a.values[k]);
    tip.innerHTML = `<b>Nuit du ${nightLabel(nights[k])}</b><br>` + items.map((s) => `${esc(s.name)} <span class="${tone(s.values[k])}">${money(s.values[k])}</span>`).join("<br>");
    tip.hidden = false;
    tip.style.left = `${ev.clientX + 14}px`; tip.style.top = `${ev.clientY + 14}px`;
  });
  hit.addEventListener("mouseleave", () => { tip.hidden = true; line.setAttribute("visibility", "hidden"); });
}

/* tab 3: won against price, per price band */
function renderLadders(rows) {
  const St = col("status"), V = col("version"), B = col("band");
  const per = new Map();
  for (const i of rows) {
    const key = V[i];
    if (!per.has(key)) per.set(key, new Map());
    const m = per.get(key);
    if (!m.has(B[i])) m.set(B[i], blank());
    add(m.get(B[i]), i, statusCounted[St[i]], statusWon[St[i]]);
  }
  const bands = D.values.band;
  const html = [...per.keys()].sort((a, b) => a - b).map((v) => {
    const m = per.get(v), t = blank();
    for (const a of m.values()) for (const f of ["n", "won", "stake", "pnl", "price"]) t[f] += a[f];
    const tt = stats(t);
    const rungs = bands.map((b, k) => {
      const a = stats(m.get(k) || blank());
      if (!a.n) return `<div class="rung"><span class="band">${esc(b)}<span class="count">0 pari</span></span><span class="track"></span><span class="edge">—</span></div>`;
      const few = a.n < FEW;
      return `<div class="rung${few ? " few" : ""}" data-tip="${esc(`${b} : ${N0.format(a.won)} gagnés sur ${N0.format(a.n)} · gain ou perte ${money(a.pnl)} (${spct(a.ret)})`)}">`
        + `<span class="band">${esc(b)}<span class="count">${N0.format(a.n)} paris</span></span>`
        + `<span class="track"><span class="won" style="width:${(a.rate * 100).toFixed(2)}%"></span><span class="price" style="left:${(a.avg * 100).toFixed(2)}%"></span></span>`
        + `<span class="edge num"><span class="${few ? "" : tone(a.edge)}">${points(a.edge)}</span><small>${few ? "trop peu de paris" : `${pct(a.rate)} contre ${cents(a.avg)}`}</small></span></div>`;
    }).join("");
    return `<article class="ladder"><h3>${esc(D.values.version[v])}<span>${N0.format(tt.n)} paris · <b class="${tone(tt.pnl)}">${tt.n ? money(tt.pnl) : "—"}</b></span></h3>${rungs}</article>`;
  }).join("");
  $("ladders").innerHTML = html || `<p class="empty">Aucun pari pour ces filtres.</p>`;
}

/* tab 4: the bets one by one */
function renderList(rows) {
  const q = S.search.trim().toLowerCase(), st = S.status ? code("status", S.status) : null, St = col("status");
  let list = rows.filter((i) => (st == null || St[i] === st)
    && (!q || `${val("match", i)} ${val("market", i)} ${val("league_name", i)}`.toLowerCase().includes(q)));
  const { key, dir } = S.listSort;
  const get = key === "id" ? (i) => D.columns.id[i] : (i) => (D.values[key] ? val(key, i) : D.columns[key][i]);
  list.sort((a, b) => { const x = get(a), y = get(b); return (x == null) - (y == null) || (x < y ? -1 : x > y ? 1 : 0) * dir; });
  const pages = Math.max(1, Math.ceil(list.length / PAGE));
  S.page = Math.min(S.page, pages - 1);
  const shown = list.slice(S.page * PAGE, S.page * PAGE + PAGE);
  const cols = [["id", "Pris le", ""], ["version", "Version", ""], ["match", "Match et pari", ""], ["league_name", "Ligue", ""],
    ["price", "Prix", "num"], ["stake", "Mise", "num"], ["status", "Statut", ""], ["pnl", "Gain ou perte", "num"]];
  const head = `<thead><tr>${cols.map(([k, n, c]) => `<th data-key="${k}" class="${c}"${k === key ? ` aria-sort="${dir > 0 ? "ascending" : "descending"}"` : ""}>${n}</th>`).join("")}</tr></thead>`;
  const pill = (s) => `<span class="pill ${s === "gagné" ? "won" : s === "perdu" ? "lost" : ""}">${esc(s)}</span>`;
  const body = shown.map((i) => {
    const at = new Date(val("opened_at", i)), s = val("status", i), pnl = D.columns.pnl[i];
    return `<tr><td class="num">${stampFmt.format(at)}</td><td class="id">${esc(val("version", i))}</td>`
      + `<td class="wide">${esc(val("match", i))}${scoreTag(i)}<small>${esc(typeLabel(val("market_type", i)))} · ${esc(val("market", i))}</small></td>`
      + `<td>${esc(val("league_name", i))}</td><td class="num key">${cents(D.columns.price[i])}</td><td class="num">${N2.format(D.columns.stake[i])} $</td>`
      + `<td>${pill(s)}</td><td class="num key ${COUNTED.has(s) ? tone(pnl) : ""}">${COUNTED.has(s) ? money(pnl, 2) : "—"}</td></tr>`;
  }).join("");
  $("list").innerHTML = head + `<tbody>${body || `<tr><td class="empty" colspan="8">Aucun pari pour ces filtres.</td></tr>`}</tbody>`;
  $("range").textContent = list.length ? `${N0.format(S.page * PAGE + 1)}-${N0.format(S.page * PAGE + shown.length)} sur ${N0.format(list.length)}` : "0 pari";
  $("prev").disabled = S.page === 0;
  $("next").disabled = S.page >= pages - 1;
}

// the game's score from the live layer (ESPN), or its kick-off time while nothing is known
function scoreTag(i) {
  const sc = D.columns.score ? val("score", i) : null;
  if (sc && sc !== "À venir") return ` <span class="score${sc.startsWith("En cours") ? " live" : ""}">${esc(sc)}</span>`;
  const start = val("start_time", i);
  if (start && val("status", i) === "en cours" && new Date(start) > Date.now()) return ` <span class="score">À venir · ${stampFmt.format(new Date(start))}</span>`;
  return "";
}

/* ---------- views and events ---------- */
function currentView() {
  const v = location.hash.slice(1);
  return ["tableau", "courbe", "prix", "liste"].includes(v) ? v : "tableau";
}
function showView() {
  const v = currentView();
  for (const name of ["tableau", "courbe", "prix", "liste"]) $(`view-${name}`).hidden = name !== v;
  for (const a of document.querySelectorAll(".rail .nav[data-view]")) {
    if (a.dataset.view === v) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  render();
}

$("versions").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const v = b.dataset.v, on = S.versions.includes(v);
  S.versions = on ? S.versions.filter((x) => x !== v) : [...S.versions, v];
  b.setAttribute("aria-pressed", String(!on));
  S.page = 0;
  render();
});
for (const [id, key] of [["from", "from"], ["to", "to"], ["sport", "sport"], ["league", "league"], ["type", "type"], ["band", "band"], ["g1", "g1"], ["g2", "g2"], ["status", "status"]]) {
  $(id).addEventListener("change", (e) => { S[key] = e.target.value; S.page = 0; if (key === "g1" || key === "g2") S.sort = null; render(); });
}
$("same").addEventListener("change", (e) => { S.same = e.target.checked; render(); });
let typing;
$("search").addEventListener("input", (e) => { clearTimeout(typing); typing = setTimeout(() => { S.search = e.target.value; S.page = 0; render(); }, 150); });
$("clear").addEventListener("click", () => {
  Object.assign(S, { versions: [...(D.values.version || [])], from: "", to: "", sport: "", league: "", type: "", band: "", search: "", status: "", page: 0 });
  buildControls();
  render();
});
$("pivot").addEventListener("click", (e) => {
  const th = e.target.closest("th");
  if (!th) return;
  const key = th.dataset.key;
  S.sort = S.sort && S.sort.key === key ? { key, dir: -S.sort.dir } : { key, dir: key.startsWith("d") ? 1 : -1 };
  render();
});
$("list").addEventListener("click", (e) => {
  const th = e.target.closest("th");
  if (!th) return;
  const key = th.dataset.key;
  S.listSort = S.listSort.key === key ? { key, dir: -S.listSort.dir } : { key, dir: ["pnl", "price", "stake", "id"].includes(key) ? -1 : 1 };
  S.page = 0;
  render();
});
$("prev").addEventListener("click", () => { S.page--; render(); });
$("next").addEventListener("click", () => { S.page++; render(); });
$("ladders").addEventListener("mousemove", (e) => {
  const r = e.target.closest("[data-tip]"), tip = $("tip");
  if (!r) { tip.hidden = true; return; }
  tip.textContent = r.dataset.tip; tip.hidden = false;
  tip.style.left = `${e.clientX + 14}px`; tip.style.top = `${e.clientY + 14}px`;
});
$("ladders").addEventListener("mouseleave", () => { $("tip").hidden = true; });
$("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  localStorage.setItem("theme", next);
  render();
});
// asks the server to look for newer data now, then reloads once it has looked (or after 60 s)
$("reload").addEventListener("click", async () => {
  const b = $("reload"), before = (await fetch("/api/meta").then((r) => r.json())).checked_at;
  b.disabled = true; b.textContent = "Mise à jour…";
  await fetch("/api/refresh");
  for (let k = 0; k < 30; k++) {
    await new Promise((ok) => setTimeout(ok, 2000));
    const meta = await fetch("/api/meta").then((r) => r.json());
    if (meta.checked_at !== before) break;
  }
  b.disabled = false; b.textContent = "Recharger";
  await load();
});
window.addEventListener("hashchange", showView);
let resizing;
window.addEventListener("resize", () => { clearTimeout(resizing); resizing = setTimeout(() => currentView() === "courbe" && render(), 150); });

// new data: the server refreshes data/bets.db every 15 minutes and the live results every 5; the page looks every minute
setInterval(async () => {
  try {
    const meta = await fetch("/api/meta").then((r) => r.json());
    if (meta.data_at !== dataAt || meta.live_at !== liveAt) await load(); else showFresh(meta);
  } catch { /* server stopped: keep what is on screen */ }
}, 60 * 1000);

load().then(showView).catch(() => { $("finding").textContent = "Le serveur ne répond pas. Relance site.cmd."; });
