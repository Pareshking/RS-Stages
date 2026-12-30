"""Surge (first called Clean Climb, which the module and data folder still use): how much a stock rose in a year, scaled by how straight the path was, and the paper portfolios that follow it.

Not an input to any RS-Stages calculation. Closes are adjusted for splits, not for dividends.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "clean_climb"
START = pd.Timestamp("2026-12-30")              # every live portfolio is ranked at this close and bought at the next one, the year's last
BACKTEST_END = pd.Timestamp("2026-12-24")       # the last day of every backtest on the site
HOLIDAYS = ROOT.parent / "data" / "nse_holidays.csv"        # NSE's list, by year; a year it lacks counts every weekday
WEEKS, SIZE, COST, CAP = 52, 20, 0.0015, 0.15
STAY = 90                                       # monthly book: sell below this place
TREND, HIGH, NEAR = 200, 247, 0.80              # above the 200-day EMA and within 20% of the year's high
STALE, MIN_COVERAGE = 5, 0.95
ZONES = {"Strong surge": "#1E8E5A", "Steady surge": "#2D6CDF", "Weak surge": "#B5781A", "No surge": "#9aa1ac"}
BOOKS = {"monthly": "Surge 20", "weekly": "Surge weekly rebalance", "all": "Equal-weight universe"}      # these buy stocks
HALF = "half"                                   # follows `monthly`, with half its money in cash while the Nifty 500 is weak
FUND = "(monthly)"                              # what `half` holds: a share of the monthly portfolio
CASH = "(cash)"
COSTS = "(costs)"


def zone(score: float) -> str:
    """Above 0.25 strong, 0.15 to 0.25 steady, 0.05 to 0.15 weak, below that none."""
    return "Strong surge" if score > 0.25 else "Steady surge" if score >= 0.15 else "Weak surge" if score >= 0.05 else "No surge"


def friday(day: pd.Timestamp) -> pd.Timestamp:
    return day.to_period("W-FRI").end_time.normalize()


@lru_cache(maxsize=1)
def _closed() -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.read_csv(HOLIDAYS, parse_dates=["date"])["date"])


def month_end(day: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The last two sessions of the month of `day`, by NSE's calendar: the first is ranked, the second is traded."""
    month = pd.Timestamp(day).to_period("M")
    ranked, traded = pd.bdate_range(month.start_time, month.end_time.normalize()).difference(_closed())[-2:]
    return ranked, traded


def is_review(before: pd.Timestamp, day: pd.Timestamp) -> bool:
    """Whether the monthly portfolio trades on `day`, the session after `before`. If NSE closes on the planned day, the next session trades."""
    return before <= month_end(before)[0] < day


def next_review(day: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The days of the next ranking and trade that still lie ahead at the close of `day`."""
    here = month_end(day)
    return here if here[1] > day else month_end(day + pd.offsets.MonthBegin())


def complete(close: pd.DataFrame, members: list[str]) -> pd.DataFrame:
    """Sessions with a close for nearly every member already listed by then. New listings do not make old days incomplete."""
    have = close.reindex(columns=members).notna()
    return close[have.sum(axis=1) >= MIN_COVERAGE * have.cummax().sum(axis=1).clip(lower=1)]


def scores(close: pd.DataFrame, day: pd.Timestamp) -> pd.DataFrame:
    """Every stock's score on `day`, from closes up to that day only: 53 weekly closes, of which `day` is the last even in mid-week."""
    raw = close.loc[:day]
    px = raw.ffill()
    week = px.groupby(px.index.to_period("W-FRI")).tail(1).iloc[-(WEEKS + 1):]
    if len(week) < WEEKS + 1:
        raise ValueError("needs 53 weekly closes")
    whole = week.notna().all()
    gain = (week.iloc[-1] / week.iloc[0] - 1).where(whole)
    walked = week.diff().iloc[1:].abs().sum()
    straight = ((week.iloc[-1] - week.iloc[0]).abs() / walked.where(walked > 0)).where(whole)
    last = px.iloc[-1]
    trend = px.ewm(span=TREND, adjust=False, min_periods=TREND).mean().iloc[-1]
    out = pd.DataFrame({"score": (gain * straight).clip(lower=0), "gain": gain, "straight": straight, "close": last})
    fresh = raw.iloc[-(STALE + 1):].notna().any()
    out["score"] = out["score"].where(fresh)
    out["trend_ok"] = (last > trend) & (last >= NEAR * px.iloc[-HIGH:].max())
    return out


def choose(table: pd.DataFrame, book: str, held: set[str]) -> tuple[set[str], list[str]]:
    """(stocks to keep, buying order) for one review."""
    if book == "all":
        return held, [] if held else list(table.index)
    ok = table[(table["score"] > 0) & (table["trend_ok"] | (book == "weekly"))].sort_values("score", ascending=False, kind="stable")
    stay = SIZE if book == "weekly" else STAY
    return held & set(ok.index[:stay]), list(ok.index)


def earned(diary: pd.DataFrame, book: str) -> pd.Series:
    """What each stock added to the 100 put in, all days together, largest first."""
    return diary[diary["book"] == book].groupby("symbol")["gain"].sum().drop(CASH, errors="ignore").sort_values(ascending=False)


def begin() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Holdings, closed trades and daily values before the first purchase: 100 in cash each."""
    held = pd.DataFrame([dict(book=b, symbol=CASH, bought=START, amount=100.0, value=100.0) for b in BOOKS]
                        + [dict(book=HALF, symbol=FUND, bought=START, amount=100.0, value=100.0)])
    trades = pd.DataFrame(columns=["book", "symbol", "bought", "sold", "gain"])
    return held, trades, pd.DataFrame({b: 100.0 for b in (*BOOKS, HALF)} | {"nifty500": 100.0}, index=pd.DatetimeIndex([START], name="date"))


def _trade(rows: dict, cash: float, book: str, table: pd.DataFrame, price: pd.Series, day: pd.Timestamp, sold: list) -> float:
    """Sell, trim and buy at `price`, the close of `day`. rows: symbol -> [bought, amount, value]."""
    keep, order = choose(table, book, set(rows))
    for s in sorted(set(rows) - keep):
        bought, amount, value = rows.pop(s)
        cash += value * (1 - COST)
        sold.append(dict(book=book, symbol=s, bought=bought, sold=day, gain=value * (1 - COST) / (amount * (1 + COST)) - 1))
    total = cash + sum(r[2] for r in rows.values())
    size = len(order) if book == "all" else SIZE
    if book != "all":
        for r in rows.values():
            if r[2] > CAP * total:
                extra = r[2] - CAP * total
                r[1] *= 1 - extra / r[2]
                r[2] -= extra
                cash += extra * (1 - COST)
    gone = {t["symbol"] for t in sold if t["sold"] == day and t["book"] == book}
    buys = [s for s in order if s not in rows and s not in gone and pd.notna(price.get(s))][:max(size - len(rows), 0)]
    if buys:
        each = min(total / size, cash / (len(buys) * (1 + COST)))
        for s in buys:
            rows[s] = [day, each, each]
        cash -= each * (1 + COST) * len(buys)
    return cash


def weak(index: pd.Series) -> pd.Series:
    """Days on which the Nifty 500 closed at or below its 200-day average. Give it the whole history: a short one bends the average."""
    index = index.dropna()
    return index <= index.ewm(span=TREND, adjust=False).mean()


def half_step(fund: float, cash: float, move: float, is_weak: bool | None) -> tuple[float, float]:
    """One day of `half`: the fund moves with the monthly portfolio, then changes size if the market turned. None: not a day for changes.

    Cash is held only while the market is weak, so an empty cash box means fully invested. Between changes the two are left alone."""
    fund *= move
    if is_weak and not cash:
        fund, cash = fund / 2, fund / 2 * (1 - COST)
    elif is_weak is False and cash:
        fund, cash = fund + cash / (1 + COST), 0.0
    return fund, cash


def advance(held: pd.DataFrame, trades: pd.DataFrame, track: pd.DataFrame, close: pd.DataFrame, index: pd.Series,
            members: list[str], diary: list | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Add every session after the last recorded one. Recorded days are never changed.

    `index` is the Nifty 500 with its whole history.

    `diary` collects what the picking portfolios held each evening and what each stock earned that day, in the same rupees as
    the track (100 put in). A day's gains, with the costs line, add up to that day's change.

    A stock's value is recomputed from its purchase day each time, so a split the provider corrects later heals itself."""
    close = complete(close, members)
    px = close.ffill()
    soft = weak(index).reindex(close.index, method="ffill")
    index = index.reindex(close.index).ffill()
    half = {r.symbol: r.value for r in held[held.book == HALF].itertuples()}
    fund, spare = half.get(FUND, 0.0), half.get(CASH, 0.0)
    books = {b: {r.symbol: [r.bought, r.amount, r.value] for r in held[held.book == b].itertuples()} for b in BOOKS}
    cash = {b: rows.pop(CASH)[2] for b, rows in books.items()}
    sold, days = [], []
    buying = next((d for d in close.index if d > START), None)                     # everything is bought then, and the index starts there
    for day in close.index[close.index > track.index[-1]]:
        before = close.index[close.index < day][-1]
        weekly, monthly = day == buying or friday(before) < friday(day), day == buying or is_review(before, day)
        table = scores(close, before).reindex(members) if weekly or monthly else None
        now = {}
        for b, rows in books.items():
            opened = {s: r[2] for s, r in rows.items()} | {CASH: cash[b]}
            for s, r in rows.items():
                if s in px and r[0] in px.index and pd.notna(px.at[day, s]) and pd.notna(px.at[r[0], s]):
                    r[2] = r[1] * px.at[day, s] / px.at[r[0], s]
            gain = {s: r[2] - opened[s] for s, r in rows.items()}
            if weekly if b == "weekly" else monthly:
                cash[b] = _trade(rows, cash[b], b, table, close.loc[day], day, sold)
            now[b] = cash[b] + sum(r[2] for r in rows.values())
            if diary is not None and b != "all":
                gain[COSTS] = now[b] - sum(opened.values()) - sum(gain.values())
                value = {s: r[2] for s, r in rows.items()} | {CASH: cash[b]}
                diary += [dict(date=day, book=b, symbol=s, value=value.get(s, 0.0), gain=gain.get(s, 0.0)) for s in [*dict.fromkeys([*value, *gain])]]
        fund, spare = half_step(fund, spare, now["monthly"] / (days[-1] if days else track.iloc[-1])["monthly"], bool(soft[before]) if weekly else None)
        now[HALF] = fund + spare
        now["nifty500"] = 100.0 if buying is None or day <= buying else 100 * index[day] / index[buying]
        days.append(pd.Series(now, name=day))
    if not days:
        return held, trades, track
    held = pd.DataFrame([dict(book=b, symbol=s, bought=r[0], amount=r[1], value=r[2]) for b, rows in books.items() for s, r in rows.items()]
                        + [dict(book=b, symbol=CASH, bought=START, amount=cash[b], value=cash[b]) for b in BOOKS]
                        + [dict(book=HALF, symbol=s, bought=START, amount=v, value=v) for s, v in ((FUND, fund), (CASH, spare)) if v])
    trades = pd.concat([trades, pd.DataFrame(sold)], ignore_index=True) if sold and len(trades) else pd.DataFrame(sold) if sold else trades
    return held, trades, pd.concat([track, pd.DataFrame(days)]).rename_axis("date")


def load(root: Path = ROOT) -> dict[str, pd.DataFrame | None]:
    dates = {"holdings": ["bought"], "trades": ["bought", "sold"], "scores": ["week"], "diary": ["date"]}
    out = {k: pd.read_csv(root / f"{k}.csv", parse_dates=d) if (root / f"{k}.csv").exists() else None for k, d in dates.items()}
    out["first"] = pd.read_csv(root / "first_list.csv") if (root / "first_list.csv").exists() else None
    for name in ("track", "past"):
        path = root / f"{name}.csv"
        out[name] = pd.read_csv(path, index_col=0, parse_dates=True) if path.exists() else None
    return out
