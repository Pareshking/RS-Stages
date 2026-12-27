"""Index of Integrated Filings (results for periods from March 2025), one call a month."""
import calendar, sys
from pathlib import Path
import fetch

OUT = Path(sys.argv[1]) / "integrated"; OUT.mkdir(parents=True, exist_ok=True)
jobs = []
for y in (2025, 2026):
    for m in range(1, 13):
        last = calendar.monthrange(y, m)[1]
        jobs.append((f"https://www.nseindia.in/api/integrated-filing-results?index=equities&from_date=01-{m:02d}-{y}"
                     f"&to_date={last}-{m:02d}-{y}&page=1&size=10000", OUT / f"{y}_{m:02d}.json.gz"))
fetch.run(jobs, workers=1, gap=1.0, every=10)
