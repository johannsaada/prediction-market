# Site des paris : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a local site (http://127.0.0.1:8765) showing every bet of v4, v7, v8, v9, v9.6, v9.7 with free filters and four views.

**Architecture:** `app/analysis/bets.py` is the one source of settled bets (report, site, Telegram). `scripts/export_bets.py` writes a small `bets.db` from `markets.db`. `web/server.py` (stdlib only) serves the page and one JSON payload of all bets in columns. The browser filters and groups the bets itself.

**Tech Stack:** Python 3.12 stdlib (`sqlite3`, `http.server`), pytest, vanilla JS, hand-made SVG charts, CSS.

Spec: `docs/superpowers/specs/2026-11-29-app-paris-design.md`. One change from the spec: `/api/bets` returns all bets (no server-side filters), because the browser filters them instantly.

## Files

| File | Role |
|---|---|
| `app/analysis/bets.py` | `VERSIONS`, `band()`, `sport()`, `load_bets(conn)`: one dict per bet with its status |
| `scripts/export_bets.py` | `export(src, dst)`: writes `bets.db` (tables `bets`, `meta`) |
| `web/server.py` | local server (folder `web`, not `site`: `site` is a Python stdlib module): refresh `data/bets.db` from the release, `/api/meta`, `/api/bets`, static files |
| `web/index.html`, `web/app.js`, `web/style.css` | the page |
| `site.cmd` | start the server and open the browser |
| `tests/test_bets.py`, `tests/test_export_bets.py`, `tests/test_web_server.py` | tests |

## Task 1: `app/analysis/bets.py`

- [ ] Test first (`tests/test_bets.py`), on an in-memory DB built with `app.database.sqlite.SCHEMA` plus a minimal `predictions` table:
  - a won v8 bet with `ask_size` large enough: status `gagné`, band `50-70`, sport `Basket` for `nba-...`;
  - a v8 bet with `ask_size` below the contracts: status `pas 10 $`;
  - a void bet (payout 5 of 10 contracts): status `annulé`;
  - a bet whose best ask is 0.30 above the model probability: status `carnet vide`;
  - an open bet: status `en cours`; a `sports_v2` bet: not returned.
- [ ] Run `pytest tests/test_bets.py -v`: fails (module missing).
- [ ] Write the module. Rules copied from `scripts/sports_report.py` (`NO_SELLER = 0.25`, void = `0.001 < payout < contracts - 0.001`, model column per strategy), night from `scripts.export_predictions.night_of`, league names from `LEAGUES`.
- [ ] Tests pass. Check against the real DB: per version, settled P&L of the counted bets equals `sports_report` for the night of 28 Nov (except v8, now without the bets lacking $10).
- [ ] Commit.

## Task 2: `scripts/export_bets.py`

- [ ] Test (`tests/test_export_bets.py`): export of the Task 1 DB gives a `bets` table with the same rows as `load_bets`, and `meta.data_at`.
- [ ] Write `export(src: Path, dst: Path)`: write to `dst.tmp`, then `os.replace`. CLI: `python -m scripts.export_bets [dst]`, default `data/bets.db`.
- [ ] Tests pass, commit.

## Task 3: `web/server.py`

- [ ] Test (`tests/test_web_server.py`): server on a free port over a test `bets.db`: `/api/meta` lists versions and `data_at`; `/api/bets` gives columns of equal length; `POST` answers 405.
- [ ] Write the server: `ThreadingHTTPServer` on 127.0.0.1, DB opened `mode=ro`, gzip of the JSON, refresh thread (every 15 min: `gh release view db` with the `johannsaada` token, download `bets.db.gz` when newer, `os.replace`). Without `data/bets.db`, build it once from `data/markets.db` if present.
- [ ] Tests pass, commit.

## Task 4: the page

- [ ] Load the design-taste-frontend skill (app screens). Build `index.html`, `app.js`, `style.css`: filter bar (versions, nights, sport, league, type, band), freshness badge, tabs Tableau croisé / Courbe cumulée / Gagnés vs prix / Liste des paris, light and dark themes, filters kept in `localStorage`.
- [ ] Open in a real browser, screenshot the four tabs, check numbers against Task 1 totals, fix what looks wrong.
- [ ] Commit, show screenshots to the user.

## Task 5: `site.cmd` and desktop shortcut

- [ ] `site.cmd`: if port 8765 answers, open the browser only; otherwise start `.venv\Scripts\pythonw.exe -m web.server` and open the browser.
- [ ] Desktop shortcut to `site.cmd`. Commit.

## Task 6 (runs, evening of 29 Nov, before 16:00 UTC)

- [ ] Stop the bets of v2, v3, v5, v6, v9.5, v9.8 (probabilities still computed).
- [ ] `sports_report`, `ranking`, `report_html`, `bilan`: only the six versions; `sports_report` uses `load_bets`.
- [ ] Workflow: `python -m scripts.export_bets bets.db`, gzip, upload `bets.db.gz` with retries; an upload failure of this file does not fail the run.
- [ ] Telegram summary once the user gives the bot token.
