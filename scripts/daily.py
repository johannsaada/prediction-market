"""Daily experiment: a morning and an evening run, plus the v8 late runs (GitHub Actions, .github/workflows).

Usage: python -m scripts.daily morning|evening|late|extra
  morning (07:30 UTC): settle last night (v5 and its orders stopped on 29 Nov), write the sports and outsider
                       reports, the ranking (classement) and the CLV report to data/reports/,
                       the per-sport money page (data/bilan.html),
                       rebuild the HTML pages and Excel.
  evening (16:00 UTC): refresh markets, record the outsider snapshot, take
                       tonight's v4, v7, v9, v9.6 and v9.7 picks, the first v8 late run,
                       rebuild the HTML.
  late (every hour): v8 picks on the games starting within 75 minutes, then settle the bets whose market resolved.
  extra (by hand): only the bets of versions started after the evening run (see STEPS).
"""

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPORTS = Path("data/reports")
STEPS = {
    "morning": [("sports_report", "sport"), ("outsider_report", "outsiders"), ("ranking", None), ("bilan_sports", None), ("clv", None),
                ("report_html", None), ("export_predictions", None)],
    "evening": [("collect_markets", None), ("snapshot_tonight", None), ("sports_predict", None),
                ("sports_predict --late", None), ("settle", None), ("report_html", None), ("export_predictions", None)],
    "late": [("sports_predict --late", None), ("settle", None)],
    # new versions started after tonight's evening run: only their bets, at the current prices
    "extra": [("sports_predict --only=sports_v96,sports_v97", None), ("report_html", None)],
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
