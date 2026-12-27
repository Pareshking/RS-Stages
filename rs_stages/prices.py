"""Daily closes for the paper portfolios, from the files the owner's Paresh repository publishes each night.

Adjusted for splits, bonuses and demergers, not for dividends. Yahoo is not used: on 24 Dec 2026 it had left old prices unadjusted
for INDIAGLYCO, VEDL and TRENT, which showed falls that never happened.
"""
from __future__ import annotations

import io
import urllib.request

import numpy as np
import pandas as pd

RELEASE = "https://github.com/pareshking/paresh/releases/download/data-latest/"
NSE, SCREENER = RELEASE + "nse_long_close.parquet", RELEASE + "screener_prices.parquet"
INDEX = "https://raw.githubusercontent.com/pareshking/paresh/main/data/benchmarks.csv"
MAX_MISSING = 1     # weekdays without prices; one may be a market holiday, more fails the job so that GitHub reports it


def fetch(url: str) -> io.BytesIO:
    with urllib.request.urlopen(url, timeout=120) as reply:
        return io.BytesIO(reply.read())


def closes(symbols: list[str], start: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    """One column per symbol that has prices, plus NIFTY_500, for the sessions from `start` to `last`.

    NSE's closes come first. A stock that file does not carry is taken whole from Screener's closes; the two are never mixed within a stock.
    """
    nse = pd.read_parquet(fetch(NSE)).loc[start:last]
    index = pd.read_csv(fetch(INDEX), index_col="date", parse_dates=True)["nifty500"].dropna()
    day = pd.Timedelta(days=1)
    if nse.empty or np.busday_count((nse.index[-1] + day).date(), (last + day).date()) > MAX_MISSING:
        raise SystemExit(f"The NSE price file has nothing after {None if nse.empty else nse.index[-1].date()}.")
    out = nse[[s for s in symbols if s in nse and nse[s].notna().any()]]
    rest = [s for s in symbols if s not in out]
    if rest:
        other = pd.read_parquet(fetch(SCREENER))
        other = other.xs("Close", axis=1, level=1).reindex(index=out.index)
        out = out.join(other[[s for s in rest if s in other]])
    return out.assign(NIFTY_500=index.reindex(out.index)).dropna(subset="NIFTY_500")
