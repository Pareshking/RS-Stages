"""Corporate actions (dividends, splits, bonuses, rights) by month, plus symbol changes and the Integrated Filing index."""
import calendar, sys
from pathlib import Path
import fetch

R = Path(sys.argv[1]); API = "https://www.nseindia.in/api"; A = "https://nsearchives.nseindia.in/content/equities"
for d in ("actions", "ref", "integrated"):
    (R / d).mkdir(parents=True, exist_ok=True)
jobs = [(f"{A}/{n}.csv", R / "ref" / f"{n}.csv.gz") for n in ("symbolchange", "namechange", "EQUITY_L")]
for y in range(2007, 2027):
    for m in range(1, 13):
        last = calendar.monthrange(y, m)[1]
        jobs.append((f"{API}/corporates-corporateActions?index=equities&from_date=01-{m:02d}-{y}&to_date={last}-{m:02d}-{y}",
                     R / "actions" / f"{y}_{m:02d}.json.gz"))
fetch.run(jobs, workers=2, gap=0.7, every=100)
