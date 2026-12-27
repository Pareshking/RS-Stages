"""Adds the latest sessions to data/nifty500_tri.csv, the Nifty 500 with dividends. Safe to run any number of times; recorded days never change."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_stages.prices import index_close, total_return_index  # noqa: E402

FILE = Path(__file__).resolve().parents[1] / "data" / "nifty500_tri.csv"
FIRST = pd.Timestamp("2021-10-29")      # the first day of the past test on the Track record page


def main() -> None:
    old = pd.read_csv(FILE, index_col="date", parse_dates=True)["tri"] if FILE.exists() else pd.Series(dtype=float)
    today = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).normalize()
    start, parts = old.index[-1] if len(old) else FIRST, []
    while start <= today:
        end = min(start + pd.Timedelta(days=360), today)
        parts.append(total_return_index(start, end))
        start = end + pd.Timedelta(days=1)
    got = pd.concat(parts)
    got = got[~got.index.duplicated()]
    if len(old) and not (old.index[-1] in got.index and abs(got[old.index[-1]] / old.iloc[-1] - 1) < 1e-6):
        raise SystemExit(f"The index site no longer gives the recorded value for {old.index[-1].date()}.")
    # Dividends add a little on each day; anything else means a wrong number. A day the price index does not have yet waits.
    price = index_close()
    both = pd.concat([old.iloc[-1:], got[got.index > old.index[-1]] if len(old) else got])
    both = both[both.index.isin(price.index)]
    odd = both.pct_change() - price.reindex(both.index).pct_change()
    if ((odd < -0.0005) | (odd > 0.005)).any():
        raise SystemExit(f"The TRI does not move with the Nifty 500 on {odd.abs().idxmax().date()}.")
    out = pd.concat([old, both.iloc[1:] if len(old) else both]).rename("tri").rename_axis("date")
    out.to_csv(FILE)
    print(f"{len(out) - len(old)} new sessions; Nifty 500 TRI {out.iloc[-1]:,.2f} on {out.index[-1].date()}")


if __name__ == "__main__":
    main()
