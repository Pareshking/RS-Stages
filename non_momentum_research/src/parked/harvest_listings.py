"""Index of every results filing on NSE (legacy endpoint to 2025, Integrated Filing after), by calendar month."""
import calendar, datetime as dt, sys
from pathlib import Path
import fetch

OUT = Path(sys.argv[1]) / "listings"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://www.nseindia.in/api"


def jobs():
    for y in range(2005, 2026):
        for m in range(1, 13):
            last = calendar.monthrange(y, m)[1]
            for k, (a, b) in enumerate(((1, 15), (16, last))):
                for per in ("Annual", "Quarterly"):
                    yield (f"{API}/corporates-financial-results?index=equities&from_date={a:02d}-{m:02d}-{y}"
                           f"&to_date={b:02d}-{m:02d}-{y}&period={per}", OUT / f"{per}_{y}_{m:02d}_{k}.json.gz")


fetch.run(jobs(), workers=3, gap=0.7, every=100)
