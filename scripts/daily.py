"""Daily experiment: a morning and an evening run, plus the v8 late runs (GitHub Actions, .github/workflows).

Usage: python -m scripts.daily morning|evening|late|extra
  morning (07:30 UTC): the last v8.1 orders (maker_fill), settle last night, write the sports and outsider
                       reports, the ranking (classement) and the CLV report to data/reports/,
                       the per-sport money page (data/bilan.html),
                       rebuild the HTML pages and Excel.
  evening (16:00 UTC): refresh markets, record the outsider snapshot, take
                       tonight's v4, v7, v9, v9.6, v9.7 and v9.9 picks, the first v8 / v8.1 late run,
                       rebuild the HTML.
  late (every hour): v8 picks and v8.1 orders on the games starting within 75 minutes, then the v8.1 orders whose
                     game has started (filled or not, from the real trades: maker_fill), then settle the bets
                     whose market resolved.
  Every run ends with game_details: the score, periods, goals and red cards of the games we bet on, then the
  Bookmakers project (scripts.books): its soccer and tennis odds in the evening, its results every run.
  extra (by hand): only the bets of versions started after the evening run (see STEPS).
"""

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPORTS = Path("data/reports")
STEPS = {
    "morning": [("maker_fill", None), ("kalshi_fill", None), ("sports_report", "sport"), ("outsider_report", "outsiders"), ("ranking", None), ("bilan_sports", None), ("clv", None),
                ("report_html", None), ("export_predictions", None), ("game_details", None), ("books settle --all", None)],
    "evening": [("collect_markets", None), ("snapshot_tonight", None), ("sports_predict", None),
                ("sports_predict --late", None), ("settle", None), ("report_html", None), ("export_predictions", None),
                ("game_details", None), ("books collect", None), ("books settle", None)],
    "late": [("sports_predict --late", None), ("maker_fill", None), ("kalshi_fill", None), ("settle", None), ("game_details", None),
             ("books settle", None)],
    # a new version started after tonight's evening run (here v7.1: a copy of the v7 bets it keeps)
    "extra": [("start_v71", None), ("settle", None), ("report_html", None)],
}


def main(mode: str) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for module, report in STEPS[mode]:
        print(f"--- {datetime.now(timezone.utc):%H:%M:%S} {module}", flush=True)
        name, *args = module.split()
        run = subprocess.run([sys.executable, "-m", f"scripts.{name}", *args], capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        print(run.stdout[-3000:] + run.stderr[-3000:], flush=True)
        if report:
            (REPORTS / f"{day}-{report}.txt").write_text(run.stdout + run.stderr, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
