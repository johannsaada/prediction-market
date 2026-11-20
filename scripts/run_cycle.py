"""One full cycle: collect, scan liquidity, scan arbitrage, settle paper trades.

Meant to run on a schedule (see README). Output is appended to data/cycle.log.
"""

import asyncio
import sys
import traceback
from datetime import datetime, timezone

from scripts import collect_markets, paper_report, scan_arbitrage, scan_liquidity

BUDGET = 50.0


async def main() -> None:
    print(f"\n===== cycle {datetime.now(timezone.utc).isoformat()} =====", flush=True)
    for name, step in [
        ("collect", collect_markets.collect),
        ("liquidity", lambda: scan_liquidity.scan(BUDGET)),
        ("arbitrage", lambda: scan_arbitrage.scan(BUDGET)),
        ("paper", paper_report.report),
    ]:
        print(f"--- {name}", flush=True)
        try:
            await step()
        except Exception:
            # One failing API must not stop the other steps.
            traceback.print_exc(file=sys.stdout)


if __name__ == "__main__":
    asyncio.run(main())
