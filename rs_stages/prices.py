"""Every price this site uses: NSE's own daily file (the bhavcopy), adjusted to the closes the owner's Paresh repository publishes.

NSE prints each day as it traded. Paresh's closes are the same prices adjusted for splits, bonuses, demergers, rights issues and dividends
of 10% or more, and checked against Screener every night. So on any day Paresh's close / NSE's close is the adjustment, and it is applied
to that day's high, low and volume. Ordinary dividends are not adjusted for. Yahoo is not used: on 24 Dec 2026 it had left old prices
unadjusted for INDIAGLYCO, VEDL and TRENT, which showed falls that never happened.
"""
from __future__ import annotations

import io
import json
import time
import urllib.request
from collections.abc import Iterable

import numpy as np
import pandas as pd

RELEASE = "https://github.com/pareshking/paresh/releases/download/data-latest/"
NSE, SCREENER = RELEASE + "nse_long_close.parquet", RELEASE + "screener_prices.parquet"
PACK = RELEASE + "nse_raw_pack.parquet"           # NSE's daily files as printed, rebuilt on Saturdays; newer days come from NSE
REPORT = RELEASE + "nse_long_report.json"         # says which old symbols were joined to today's
BHAVCOPY = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{:%Y%m%d}_F_0000.csv.zip"
INDEX = "https://raw.githubusercontent.com/pareshking/paresh/main/data/benchmarks.csv"
TRI = "https://www.niftyindices.com/BackPage/getTotalReturnIndexString"          # what the index site's own Historical Data page asks
SERIES = {"EQ": 0, "BE": 1, "RR": 1, "IV": 1, "BZ": 2, "T0": 3, "SM": 4, "ST": 4, "SZ": 5}        # the first one traded that day is used
MAX_DAYS = 15       # days asked of NSE in one run; more means Paresh's Saturday file has stopped
MAX_UNLIKE = 0.02   # share of stocks whose NSE close may differ from Paresh's on the newest day
READY_HOUR = 10     # by this hour in India the morning's update has normally finished
CORPORATE_ACTION = 0.205    # NSE lets these stocks move at most 20% a day, so a printed price that moves more was split, or similar
MAX_MISSING = 1     # weekdays without prices; one may be a market holiday, more fails the job so that GitHub reports it


def fetch(url: str | urllib.request.Request) -> io.BytesIO:
    request = url if isinstance(url, urllib.request.Request) else urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as reply:
                return io.BytesIO(reply.read())
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5)


def index_close() -> pd.Series:
    """The Nifty 500's closes, without dividends."""
    return pd.read_csv(fetch(INDEX), index_col="date", parse_dates=True)["nifty500"].dropna()


def total_return_index(start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """The Nifty 500 TRI, NSE's index with dividends put back in. The site answers at most about a year at a time."""
    asked = "{'name':'NIFTY 500','startDate':'%s','endDate':'%s','indexName':'NIFTY 500'}" % (f"{start:%d-%b-%Y}", f"{end:%d-%b-%Y}")
    request = urllib.request.Request(TRI, json.dumps({"cinfo": asked}).encode(), {
        "Content-Type": "application/json; charset=UTF-8", "User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest"})
    got = json.load(fetch(request))
    got = got["d"] if isinstance(got, dict) else got
    rows = pd.DataFrame(json.loads(got) if isinstance(got, str) else got)
    if rows.empty:
        return pd.Series(dtype=float, name="tri")
    if set(rows["Index Name"].str.upper()) != {"NIFTY 500"}:
        raise SystemExit(f"Asked for the Nifty 500 TRI and got {rows['Index Name'].unique()}.")
    value = rows["TotalReturnsIndex"].astype(str).str.replace(",", "").astype(float)
    return pd.Series(value.to_numpy(), pd.DatetimeIndex(pd.to_datetime(rows["Date"], format="%d %b %Y"), name="date"), name="tri").sort_index()


def weekdays_after(newest: pd.Timestamp, last: pd.Timestamp) -> int:
    """Weekdays after `newest`, up to and including `last`."""
    day = pd.Timedelta(days=1)
    return int(np.busday_count((newest + day).date(), (last + day).date()))


def is_old(newest: pd.Timestamp, now: pd.Timestamp | None = None) -> bool:
    """Whether the site should warn that its prices are old: more than one weekday's close is missing.

    One missing weekday may be a market holiday. Yesterday's close counts from READY_HOUR in India, when the morning's update is done.
    """
    now = pd.Timestamp.now(tz="Asia/Kolkata") if now is None else now
    due = now.tz_localize(None).normalize() - pd.Timedelta(days=1 if now.hour >= READY_HOUR else 2)
    return weekdays_after(pd.Timestamp(newest), due) > MAX_MISSING


def check_fresh(newest: pd.Timestamp | None, last: pd.Timestamp) -> None:
    """Stop when the file ends too long before `last`, the newest session that should be in it."""
    if newest is None or weekdays_after(newest, last) > MAX_MISSING:
        raise SystemExit(f"Paresh's price file has nothing after {None if newest is None else newest.date()}.")


def bhavcopy(day: pd.Timestamp) -> pd.DataFrame:
    """One day of NSE's file, as printed."""
    names = {"SctySrs": "series", "TckrSymb": "symbol", "ClsPric": "close", "HghPric": "high", "LwPric": "low", "TtlTradgVol": "volume"}
    raw = pd.read_csv(fetch(BHAVCOPY.format(day)), compression="zip", usecols=["TradDt", *names])
    if set(pd.to_datetime(raw["TradDt"])) != {day}:
        raise ValueError(f"NSE's file for {day.date()} holds another day")
    return raw.rename(columns=names).drop(columns="TradDt").assign(date=day)


def as_printed(days: pd.DatetimeIndex) -> pd.DataFrame:
    """NSE's rows for `days`: from Paresh's copy where it has them, the newer ones from NSE."""
    columns = ["date", "series", "symbol", "close", "high", "low", "volume"]
    old = pd.read_parquet(fetch(PACK), columns=columns, filters=[("date", ">=", days[0])])
    old["date"] = pd.to_datetime(old["date"])
    newer = days[days > old["date"].max()] if len(old) else days
    if len(newer) > MAX_DAYS:
        raise SystemExit(f"Paresh's copy of NSE's files has nothing after {old['date'].max() if len(old) else None}.")
    rows = [old]
    for day in newer:
        rows.append(bhavcopy(day)[columns])
        time.sleep(1)
    rows = pd.concat(rows, ignore_index=True)
    return rows[rows["date"].isin(days) & rows["series"].isin(list(SERIES))]


def renames() -> dict[str, str]:
    """Every symbol NSE has retired, with the one that company has now."""
    joined = json.load(fetch(REPORT))["renames_landed"]

    def today(symbol: str) -> str:
        for _ in range(9):
            symbol = joined.get(symbol, symbol)
        return symbol

    return {s: today(s) for s in joined}


def renamed(symbols: Iterable[str], members: Iterable[str] = ()) -> dict[str, str]:
    """{old: new} for the `symbols` whose company has a new symbol. A symbol still in the index (`members`) keeps its name, and so does one
    whose new symbol is already among `symbols`: two holdings must not become one."""
    symbols, now = set(symbols), renames()
    new = {s: now[s] for s in sorted(symbols - set(members)) if now.get(s, s) != s and now[s] not in symbols}
    return {s: n for s, n in new.items() if list(new.values()).count(n) == 1}


def histories(symbols: list[str], start: pd.Timestamp, end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Close, High, Low and Volume by session for each symbol that has any, from `start` up to but not including `end`."""
    last = pd.Timestamp(end) - pd.Timedelta(days=1)
    yesterday = (pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(days=1)).tz_localize(None).normalize()
    adjusted = pd.read_parquet(fetch(NSE)).loc[pd.Timestamp(start):last]
    check_fresh(None if adjusted.empty else adjusted.index[-1], min(yesterday, last))
    adjusted = adjusted[[s for s in symbols if s in adjusted]]
    now = renames()
    rows = as_printed(adjusted.index)
    rows["name"] = rows["symbol"].map({s: now.get(s, s) for s in rows["symbol"].unique()})
    # On a day both symbols traded, today's own row is the one to use.
    rows = rows.assign(rank=rows["series"].map(SERIES), other=rows["name"] != rows["symbol"]).sort_values(["other", "rank"], kind="stable")
    rows = rows[rows["name"].isin(adjusted.columns)].drop_duplicates(["date", "name"])
    printed = {k: rows.pivot(index="date", columns="name", values=k).reindex(index=adjusted.index, columns=adjusted.columns).astype(float)
               for k in ("close", "high", "low", "volume")}
    factor = adjusted / printed["close"]
    unlike = ((factor.iloc[-1].dropna() - 1).abs() > 0.001).mean()
    if not unlike <= MAX_UNLIKE:
        raise SystemExit(f"NSE's closes and Paresh's differ for {unlike:.0%} of stocks on {adjusted.index[-1].date()}.")
    out = {}
    for s in adjusted:
        frame = pd.DataFrame({"Close": adjusted[s], "High": printed["high"][s] * factor[s], "Low": printed["low"][s] * factor[s],
                              "Volume": printed["volume"][s] / factor[s]}).dropna(subset="Close").rename_axis(None)
        if len(frame):
            out[s] = frame
    return out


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


def fill_from_nse(close: pd.DataFrame, symbols: list[str], since: pd.Timestamp) -> pd.DataFrame:
    """`close` with NSE's own closes from `since` on for the stocks that traded on days it has no price for.

    These are the smallest stocks, which Paresh's files leave out or stop updating. NSE's prices are as printed, so a day that moves
    more than a day can is taken as a split and counted as no move. A bonus smaller than one for four would be missed.
    """
    days = close.index[close.index >= since]
    short = [s for s in symbols if s not in close or close.loc[days, s].isna().any()]
    if not short or not len(days):
        return close
    rows, now = as_printed(days), renames()
    rows["symbol"] = [s if s in short else now.get(s, s) for s in rows["symbol"]]            # days printed under an old symbol
    rows = rows[rows["symbol"].isin(short)]
    rows = rows.assign(rank=rows["series"].map(SERIES)).sort_values("rank", kind="stable").drop_duplicates(["date", "symbol"])
    printed = rows.pivot(index="date", columns="symbol", values="close").reindex(days).astype(float)
    out = close.copy()
    for s in printed:
        if s in close and not (printed[s].notna() & close.loc[days, s].isna()).any():
            continue            # it did not trade on the missing days
        move = printed[s].ffill().pct_change(fill_method=None).fillna(0.0)
        value = printed[s].dropna().iloc[0] * (1 + move.where(move.abs() <= CORPORATE_ACTION, 0.0)).cumprod()
        out[s] = value.where(printed[s].notna()).reindex(close.index)
    return out
