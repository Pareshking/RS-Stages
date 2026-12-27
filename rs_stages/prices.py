"""Every price this site uses, from the files the owner's Paresh repository publishes each night.

Adjusted for splits, bonuses, demergers, rights issues and dividends of 10% or more, not for ordinary dividends. Yahoo is not used: on 24 Dec 2026 it had left old prices unadjusted
for INDIAGLYCO, VEDL and TRENT, which showed falls that never happened.
"""
from __future__ import annotations

import io
import urllib.request

import numpy as np
import pandas as pd

RELEASE = "https://github.com/pareshking/paresh/releases/download/data-latest/"
NSE, SCREENER = RELEASE + "nse_long_close.parquet", RELEASE + "screener_prices.parquet"
BARS = RELEASE + "nse_daily_bars.parquet"         # close, high, low and volume on the same basis
INDEX = "https://raw.githubusercontent.com/pareshking/paresh/main/data/benchmarks.csv"
MAX_MISSING = 1     # weekdays without prices; one may be a market holiday, more fails the job so that GitHub reports it


def fetch(url: str) -> io.BytesIO:
    with urllib.request.urlopen(url, timeout=120) as reply:
        return io.BytesIO(reply.read())


def index_close() -> pd.Series:
    """The Nifty 500's closes, without dividends."""
    return pd.read_csv(fetch(INDEX), index_col="date", parse_dates=True)["nifty500"].dropna()


def check_fresh(newest: pd.Timestamp | None, last: pd.Timestamp) -> None:
    """Stop when the file ends too long before `last`, the newest session that should be in it."""
    day = pd.Timedelta(days=1)
    if newest is None or np.busday_count((newest + day).date(), (last + day).date()) > MAX_MISSING:
        raise SystemExit(f"Paresh's price file has nothing after {None if newest is None else newest.date()}.")


def histories(symbols: list[str], start: pd.Timestamp, end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Close, High, Low and Volume by session for each symbol that has any, from `start` up to but not including `end`."""
    yesterday = (pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(days=1)).tz_localize(None).normalize()
    bars = pd.read_parquet(fetch(BARS))
    bars["date"] = pd.to_datetime(bars["date"])
    bars = bars[(bars["date"] >= pd.Timestamp(start)) & (bars["date"] < pd.Timestamp(end)) & bars["symbol"].isin(symbols)]
    check_fresh(None if bars.empty else bars["date"].max(), min(yesterday, pd.Timestamp(end) - pd.Timedelta(days=1)))
    return {symbol: rows.set_index("date")[["close", "high", "low", "volume"]].rename(columns=str.capitalize).rename_axis(columns=None).sort_index()
            for symbol, rows in bars.groupby("symbol", observed=True)}


def closes(symbols: list[str], start: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    """One column per symbol that has prices, plus NIFTY_500, for the sessions from `start` to `last`.

    NSE's closes come first. A stock that file does not carry is taken whole from Screener's closes; the two are never mixed within a stock.
    """
    nse = pd.read_parquet(fetch(NSE)).loc[start:last]
    index = index_close()
    check_fresh(None if nse.empty else nse.index[-1], last)
    out = nse[[s for s in symbols if s in nse and nse[s].notna().any()]]
    rest = [s for s in symbols if s not in out]
    if rest:
        other = pd.read_parquet(fetch(SCREENER))
        other = other.xs("Close", axis=1, level=1).reindex(index=out.index)
        out = out.join(other[[s for s in rest if s in other]])
    return out.assign(NIFTY_500=index.reindex(out.index)).dropna(subset="NIFTY_500")
