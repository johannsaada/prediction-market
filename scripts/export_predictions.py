"""Export the sports picks to a readable Excel file: data/pronostics.xlsx.

One sheet "Résumé" (per competition) and one sheet "Pronostics" (one row per
bet, written in plain French, Israel time, filters on every column).
After the games, run sports_report first: results are added automatically.
"""

import asyncio
import re
from datetime import datetime, timedelta
from pathlib import Path

from app.connectors.polymarket.client import PolymarketClient
from app.database.sqlite import connect

OUTPUT = Path("data/pronostics.xlsx")
ISRAEL = timedelta(hours=2)  # Israel Standard Time in November


def night_of(opened_at: str) -> str:
    """Night of a bet, YYYY-MM-DD: a v8 bet taken at 01:00 UTC belongs to the night before."""
    return (datetime.fromisoformat(opened_at.replace("Z", "+00:00")) - timedelta(hours=6)).strftime("%Y-%m-%d")


LEAGUES = {
    "nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "Basket NCAA (H)",
    "cwbb": "Basket NCAA (F)", "cfb": "Football US NCAA", "unl": "Ligue des Nations UEFA",
    "conl": "Ligue des Nations CONCACAF", "afcq": "Qualifs CAN", "fif": "Match amical",
    "uwcl": "Ligue des champions (F)", "bra2": "Brésil D2", "col1": "Colombie D1",
    "uru1": "Uruguay D1", "mex2": "Mexique D2", "ven1": "Venezuela D1", "gtm": "Guatemala D1",
    "epl": "Angleterre D1 (Premier League)",
    "elc": "Angleterre D2",
    "el1": "Angleterre D3",
    "lal": "Espagne D1 (Liga)",
    "es2": "Espagne D2",
    "sea": "Italie D1 (Serie A)",
    "itsb": "Italie D2",
    "bun": "Allemagne D1 (Bundesliga)",
    "bl2": "Allemagne D2",
    "fl1": "France D1 (Ligue 1)",
    "fr2": "France D2",
    "ere": "Pays-Bas D1",
    "tur": "Turquie D1",
    "scop": "Écosse D1",
    "bel": "Belgique D1",
    "ucl": "Ligue des champions",
    "uel": "Ligue Europa",
    "mex": "Mexique D1",
    "mls": "MLS",
    "bra": "Brésil D1",
    "arg": "Argentine D1",
    "col": "Colombie D1",
    "chi1": "Chili D1",
    "jap": "Japon D1",
    # v8.3.1 (app.sports.espn.EXTRA)
    "spl": "Arabie saoudite D1", "por": "Portugal D1", "sui": "Suisse D1", "isp": "Inde D1",
    "cdr": "Coupe du Roi", "cze1": "Tchéquie D1", "cde": "Coupe de France", "bel1": "Belgique D1",
    "el2": "Angleterre D4", "efl": "Coupe de la Ligue anglaise", "gre1": "Grèce D1", "enl": "Angleterre D5",
    "tur2": "Turquie D2", "nor": "Norvège D1", "fpd": "Costa Rica D1", "itc": "Coupe d'Italie",
    "ptc": "Coupe du Portugal", "rou1": "Roumanie D1", "ned2": "Pays-Bas D2",
    "euroleague": "Euroligue", "bknbl": "Australie NBL",
    # v8.3.2 (scripts.sports_predict.FAVORITE_SERIES)
    "atp": "Tennis ATP", "wta": "Tennis WTA", "itf": "Tennis ITF", "cs2": "CS2", "dota2": "Dota 2",
    "val": "Valorant", "lol": "League of Legends", "mlbb": "Mobile Legends", "codmw": "Call of Duty",
    "r6siege": "Rainbow Six", "ow": "Overwatch",
}
GOAL_LEAGUES = {"nhl", "unl", "conl", "afcq", "fif", "uwcl", "bra2", "col1", "uru1", "mex2", "ven1", "gtm"}

PERIODS = [("first_half", "1re mi-temps"), ("second_half", "2e mi-temps"), ("q1", "1er quart-temps"),
           ("q2", "2e quart-temps"), ("q3", "3e quart-temps"), ("q4", "4e quart-temps")]
TYPES = {
    "moneyline": "Vainqueur", "spreads": "Handicap", "totals": "Total", "team_totals": "Total d'une équipe",
    "exact_score": "Score exact", "both_teams_to_score": "Les deux équipes marquent",
    "halftime_result": "Résultat à la mi-temps", "result": "Résultat de la période",
    "first_to_score": "Premier à marquer",
}


def split_kind(kind: str) -> tuple[str | None, str]:
    k = (kind or "").removeprefix("soccer_")
    if k == "halftime_result":
        return None, k
    for per, _ in PERIODS:
        if k.startswith(per + "_"):
            return per, k[len(per) + 1:]
        if k.endswith("_" + per):
            return per, k[: -len(per) - 1]
    return None, k


def num(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def describe(r: dict) -> tuple[str, str]:
    """(bet type, bet in plain French)."""
    period, base = split_kind(r["market_type"])
    per_label = dict(PERIODS).get(period)
    kind = TYPES.get(base, base) + (f" ({per_label})" if per_label else "")
    q, label = r["question"].split(" -> ")[0], r["label"] or ""
    unit = "buts" if r["league"] in GOAL_LEAGUES else "points"
    yes = label.lower() == "yes"
    line = r["line"]

    if base == "moneyline" and label.lower() not in ("yes", "no"):
        return kind, f"{label} gagne"
    if base == "moneyline":
        target = re.sub(r"^Will (.+?) win.*$", r"\1", q)
        if "draw" in q.lower():
            return kind, "Match nul" if yes else "Pas de match nul"
        return kind, f"{target} gagne" if yes else f"{target} ne gagne pas (nul ou défaite)"
    if base == "spreads" and line is not None:
        m = re.search(r"Spread: (.+?) \(", q)
        fav, L = (m.group(1) if m else "?"), abs(float(line))
        if label == fav:
            return kind, f"{fav} gagne de plus de {num(L)} {unit}"
        return kind, f"{label} gagne, ou perd de moins de {num(L)} {unit} (contre {fav})"
    if base == "totals" and line is not None:
        where = f"sur la {per_label}" if per_label and "mi-temps" in per_label else \
            f"sur le {per_label}" if per_label else "dans le match"
        return kind, f"{'Plus' if label.lower() == 'over' else 'Moins'} de {num(float(line))} {unit} {where}"
    if base == "team_totals" and line is not None:
        m = re.search(r"^(.+?) (?:1H |2H )?Team Total", q) or re.search(r": (.+?) (?:1st Half |2nd Half )?O/U", q)
        team = m.group(1) if m else "?"
        return kind, f"{team} : {'plus' if label.lower() == 'over' else 'moins'} de {num(float(line))} {unit}"
    if base == "exact_score":
        m = re.search(r"Exact Score: (.+)\?", q)
        return kind, f"Score final {m.group(1) if m else '?'} : {'OUI' if yes else 'NON'}"
    if base == "both_teams_to_score":
        return kind, "Les deux équipes marquent" if yes else "Au moins une équipe ne marque pas"
    if base in ("halftime_result", "result", "first_to_score"):
        text = q.rstrip("?").replace(" leading at halftime", " mène à la mi-temps") \
            .replace(" to win the second half", " gagne la 2e mi-temps") \
            .replace(" to score first vs.", " marque en premier contre") \
            .replace("Neither team to score first", "Aucun but dans le match")
        text = re.sub(r"^.+?: ", "", text)
        return kind, f"{text} : {'OUI' if yes else 'NON'}"
    return kind, f"{q} -> {label}"


async def load_rows(strategies: tuple[str, ...] = ("sports_all",)) -> list[dict]:
    """Every pick of these strategies with its prediction, match title and French wording.

    p_model is the probability of the model that made the pick (v3 for sports_v3, v4 for sports_v4 and sports_v5, v6 for sports_v6, sports_v7, sports_v71, sports_v8, sports_v72, sports_v81, sports_v82, sports_v83, sports_v84 and sports_v831, v2 for sports_all, sports_v9 to sports_v98 and sports_v991).
    """
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(
            f"""
            SELECT pp.strategy, pp.opened_at, pp.event_id, pp.question, pp.cost, pp.contracts, pp.status, pp.pnl, pp.payout,
                   p.start_time, p.event_slug, p.market_type, p.label, p.line,
                   CASE pp.strategy WHEN 'sports_v3' THEN p.p_v3 WHEN 'sports_v4' THEN p.p_v4 WHEN 'sports_v5' THEN p.p_v4 WHEN 'sports_v6' THEN p.p_v6 WHEN 'sports_v7' THEN p.p_v6 WHEN 'sports_v8' THEN p.p_v6 WHEN 'sports_v81' THEN p.p_v6 WHEN 'sports_v71' THEN p.p_v6 WHEN 'sports_v82' THEN p.p_v6 WHEN 'sports_v83' THEN p.p_v6 WHEN 'sports_v84' THEN p.p_v6 WHEN 'sports_v831' THEN p.p_v6 WHEN 'sports_v83k' THEN p.p_v6 WHEN 'sports_v72' THEN p.p_v6 ELSE p.p_model END AS p_model,
                   p.p_book, p.p_own, p.best_ask, p.ask_size,
                   CASE WHEN pp.strategy IN ('sports_v5', 'sports_v81', 'sports_v83', 'sports_v84', 'sports_v831', 'sports_v832', 'sports_v111', 'sports_v83k', 'sports_v72', 'sports_v991') THEN pp.cost / pp.contracts ELSE p.cost END AS unit_cost
            FROM paper_positions pp
            JOIN predictions p ON p.token_id = pp.token_id AND p.taken_at = pp.opened_at
            WHERE pp.strategy IN ({','.join('?' * len(strategies))})
            ORDER BY p.start_time, p.event_slug
            """, strategies)]
    for r in rows:
        r["edge"] = None if r["unit_cost"] is None else r["p_model"] - r["unit_cost"]

    async with PolymarketClient() as gamma:
        events = await gamma.get_events(sorted({r["event_id"] for r in rows}))
    titles = {str(e["id"]): e.get("title") for e in events}

    for r in rows:
        r["league"] = r["event_slug"].split("-")[0]
        r["kind"], r["bet"] = describe(r)
        r["title"] = re.sub(r" - .*$", "", titles.get(r["event_id"]) or r["event_slug"])
        # An ask far above our probability is an empty book, not a real price.
        r["no_seller"] = r["best_ask"] is not None and r["best_ask"] - r["p_model"] > 0.25
    return rows


async def export() -> None:
    # imported here: the site (web.server, through app.analysis.bets) reads night_of and LEAGUES from this module
    # and must start without openpyxl (on 17-20 Dec its live layer never ran under a Python without it)
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    rows = await load_rows(("sports_v4",))  # v2 stopped on 29 Nov; v4 also bets every game market
    wb = Workbook()
    head_font, head_fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")

    # ---- Pronostics ----
    ws = wb.active
    ws.title = "Pronostics"
    headers = ["Heure (Israël)", "Compétition", "Match", "Type de pari", "Notre pronostic",
               "Proba du modèle", "Prix payé", "Avantage", "Mise ($)", "Gain si gagné ($)", "Résultat", "Gain / perte ($)"]
    ws.append(headers)
    for r in rows:
        start = datetime.fromisoformat(r["start_time"].replace("Z", "+00:00")) + ISRAEL
        result = {"open": "En attente"}.get(r["status"], "Gagné" if (r["pnl"] or 0) > 0 else "Perdu")
        ws.append([
            start.replace(tzinfo=None), LEAGUES.get(r["league"], r["league"]),
            r["title"], r["kind"], r["bet"],
            r["p_model"], r["best_ask"], r["edge"], r["cost"], r["contracts"] - r["cost"],
            result, r["pnl"],
        ])
    widths = [16, 26, 42, 30, 62, 15, 11, 10, 9, 15, 11, 15]
    formats = {1: "dd/mm hh:mm", 6: "0.0%", 7: "0.00", 8: "+0.00;-0.00", 9: "0.00", 10: "0.00", 12: "+0.00;-0.00"}
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in ws[1]:
        c.font, c.fill, c.alignment = head_font, head_fill, Alignment(horizontal="center", wrap_text=True)
    for col, fmt in formats.items():
        for cell in ws.iter_cols(min_col=col, max_col=col, min_row=2):
            for c in cell:
                c.number_format = fmt
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    last = ws.max_row
    green, red = PatternFill("solid", fgColor="C6EFCE"), PatternFill("solid", fgColor="FFC7CE")
    ws.conditional_formatting.add(f"H2:H{last}", CellIsRule(operator="greaterThanOrEqual", formula=["0.03"], fill=green))
    ws.conditional_formatting.add(f"H2:H{last}", CellIsRule(operator="lessThan", formula=["0"], fill=red))
    ws.conditional_formatting.add(f"L2:L{last}", CellIsRule(operator="greaterThan", formula=["0"], fill=green))
    ws.conditional_formatting.add(f"L2:L{last}", CellIsRule(operator="lessThan", formula=["0"], fill=red))

    # ---- Résumé ----
    rs = wb.create_sheet("Résumé", 0)
    rs.append(["Compétition", "Matchs", "Paris", "Mise totale ($)", "Proba moyenne du modèle",
               "Paris avec avantage >= 3 cts", "Gagnés", "Perdus", "En attente", "Gain / perte ($)"])
    by = {}
    for r in rows:
        by.setdefault(LEAGUES.get(r["league"], r["league"]), []).append(r)
    for name, rs_rows in sorted(by.items(), key=lambda kv: -len(kv[1])):
        rs.append([name, len({r["event_id"] for r in rs_rows}), len(rs_rows), sum(r["cost"] for r in rs_rows),
                   sum(r["p_model"] for r in rs_rows) / len(rs_rows),
                   sum(1 for r in rs_rows if (r["edge"] or 0) >= 0.03),
                   sum(1 for r in rs_rows if r["status"] == "closed" and (r["pnl"] or 0) > 0),
                   sum(1 for r in rs_rows if r["status"] == "closed" and (r["pnl"] or 0) <= 0),
                   sum(1 for r in rs_rows if r["status"] == "open"),
                   sum(r["pnl"] or 0 for r in rs_rows)])
    n = rs.max_row
    rs.append(["TOTAL", f"=SUM(B2:B{n})", f"=SUM(C2:C{n})", f"=SUM(D2:D{n})", None,
               f"=SUM(F2:F{n})", f"=SUM(G2:G{n})", f"=SUM(H2:H{n})", f"=SUM(I2:I{n})", f"=SUM(J2:J{n})"])
    for c in rs[rs.max_row]:
        c.font = Font(bold=True)
    for i, w in enumerate([28, 9, 9, 15, 15, 16, 9, 9, 11, 16], 1):
        rs.column_dimensions[get_column_letter(i)].width = w
    for c in rs[1]:
        c.font, c.fill, c.alignment = head_font, head_fill, Alignment(horizontal="center", wrap_text=True)
    for row in rs.iter_rows(min_row=2):
        row[3].number_format, row[4].number_format, row[9].number_format = "0", "0.0%", "+0.00;-0.00"
    rs.freeze_panes = "A2"
    rs["A" + str(rs.max_row + 2)] = ("Lecture : 'Proba du modèle' = chance que notre pronostic gagne selon le modèle. "
                                     "'Prix payé' = coût d'un contrat qui rapporte 1 $ s'il gagne. "
                                     "'Avantage' = proba - prix (vert si >= 3 cts).")

    OUTPUT.parent.mkdir(exist_ok=True)
    wb.save(OUTPUT)
    print(f"{len(rows)} pronostics -> {OUTPUT}")


if __name__ == "__main__":
    asyncio.run(export())
