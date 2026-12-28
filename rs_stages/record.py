"""Performance arithmetic for the paper portfolios. Everything is worked out from recorded daily values; nothing is stored here.

A record is a frame of daily values, one column per line, whose first row is the money put in (100). Every return is a plain
price return after the costs already inside the values.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

SESSIONS = 248                      # trading days in a year
#: Name on the page -> pandas period.
FREQUENCIES = {"Daily": "D", "Weekly": "W-FRI", "Monthly": "M", "Quarterly": "Q-DEC", "Yearly": "Y-DEC", "Financial year": "Y-MAR"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def with_start(track: pd.DataFrame, sessions: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Add the money put in (100) as a first row when the first recorded day already carries buying costs.

    It is dated the last of `sessions` before that day, or the weekday before when they do not go back that far."""
    if track.empty or (track.iloc[0] == 100).all():
        return track
    first = track.index[0]
    earlier = [] if sessions is None else sessions[sessions < first]
    return pd.concat([pd.DataFrame(100.0, [earlier[-1] if len(earlier) else first - pd.offsets.BDay()], track.columns), track])


def against_index(track: pd.DataFrame, price: str, index: pd.Series) -> pd.Series:
    """`index` as a line of `track`: 100 until the day the stocks were bought, which is the last of the opening days on which the `price` index stands at 100.

    Days the index has no value for yet are left empty."""
    moved = track.index[(track[price] != 100).to_numpy()]
    waiting = track.index if moved.empty else track.index[track.index < moved[0]]
    bought = index.get(waiting[-1])
    line = pd.Series(np.nan, track.index) if bought is None else 100 * index.reindex(track.index) / bought
    line[waiting] = 100.0
    return line


def by_period(track: pd.DataFrame, frequency: str) -> pd.DataFrame:
    """Returns in % for each day, week, month, quarter or year, labelled by its last recorded session.

    The first period runs from the start, and the last one up to the latest session, so together they multiply to the whole."""
    body = track.iloc[1:]
    if body.empty:
        return pd.DataFrame(columns=track.columns, dtype=float)
    period = body.index.to_period(FREQUENCIES[frequency])
    last = body.groupby(period).last()
    before = last.shift()
    before.iloc[0] = track.iloc[0]
    out = (last / before - 1) * 100
    out.index = pd.DatetimeIndex(body.index.to_series().groupby(period).last().to_numpy(), name="to")
    return out


def summary(track: pd.DataFrame) -> dict[str, pd.Series]:
    """Returns in % over the usual look-backs. One the record does not cover yet is left out."""
    end, start = track.index[-1], track.index[0]
    out = {}
    if len(track) > 1:
        out["1 day"] = (track.iloc[-1] / track.iloc[-2] - 1) * 100
    for name, since in (("1 week", end - pd.Timedelta(days=7)), ("MTD", end.replace(day=1) - pd.Timedelta(days=1)),
                        ("1 month", end - pd.DateOffset(months=1)), ("3 months", end - pd.DateOffset(months=3)),
                        ("6 months", end - pd.DateOffset(months=6)), ("YTD", end.replace(month=1, day=1) - pd.Timedelta(days=1)),
                        ("1 year", end - pd.DateOffset(years=1)), ("3 years", end - pd.DateOffset(years=3))):
        if since >= start:
            out[name] = (track.iloc[-1] / track.loc[:since].iloc[-1] - 1) * 100
    out["Since inception"] = (track.iloc[-1] / track.iloc[0] - 1) * 100
    years = (end - start).days / 365.25
    if years >= 1:
        out["CAGR"] = ((track.iloc[-1] / track.iloc[0]) ** (1 / years) - 1) * 100
    return out


def falls(value: pd.Series) -> pd.Series:
    """Drawdown: how far each day's value is below the highest so far, in %."""
    return (value / value.cummax() - 1) * 100


def worst_fall(value: pd.Series) -> dict:
    """The max drawdown: its size, its peak and low days, and the day the old peak was passed again (None if not yet)."""
    down = falls(value)
    low = down.idxmin()
    peak = value[:low].idxmax()
    back = value[low:]
    back = back[back >= value[peak]]
    return {"fall": float(down.min()), "peak": peak, "low": low, "back": back.index[0] if len(back) and down.min() < 0 else None, "now": float(down.iloc[-1])}


def risk(track: pd.DataFrame, book: str, against: str) -> dict[str, float]:
    """Annualised volatility, beta and tracking error from daily returns. Empty before 20 sessions: too few to mean anything.

    The first day is left out: it holds the buying costs, not a market move."""
    r = track[[book, against]].pct_change().iloc[2:]
    if len(r) < 20:
        return {}
    mine, other = r[book], r[against]
    year = math.sqrt(SESSIONS)
    return {"swing": mine.std() * year * 100, "swing_other": other.std() * year * 100,
            "beta": mine.cov(other) / other.var() if other.var() else math.nan, "stray": (mine - other).std() * year * 100,
            "worst_day": mine.min() * 100, "worst_day_on": mine.idxmin()}


def lead_check(track: pd.DataFrame, book: str, against: str) -> dict[str, float]:
    """Is the excess return larger than chance would give? Monthly excess returns, their average, and how many standard errors it is from zero."""
    months = by_period(track, "Monthly")
    lead = months[book] - months[against]
    n, spread = len(lead), lead.std()
    if n < 12 or not spread:
        return {"months": n}
    t = lead.mean() / (spread / math.sqrt(n))
    return {"months": n, "average": lead.mean(), "t": t, "needed": math.ceil((2 * spread / lead.mean()) ** 2) if lead.mean() > 0 else math.nan}


def usual_range(past: pd.Series, sessions: int, low: float = 10, high: float = 90) -> tuple[float, float, float] | None:
    """Low, middle and high return in % over every stretch of `sessions` days in a backtest."""
    if sessions < 1 or sessions * 2 > len(past):
        return None
    moves = (past.shift(-sessions) / past - 1).dropna() * 100
    return tuple(float(x) for x in np.percentile(moves, (low, 50, high)))


def calendar(track: pd.DataFrame, column: str) -> pd.DataFrame:
    """One row a year, newest first: twelve months and the year, in %."""
    months, years = by_period(track[[column]], "Monthly")[column], by_period(track[[column]], "Yearly")[column]
    grid = pd.DataFrame({"y": months.index.year, "m": months.index.month, "v": months.to_numpy()}).pivot(index="y", columns="m", values="v").reindex(columns=range(1, 13))
    grid.columns = MONTHS
    grid["Year"] = pd.Series(years.to_numpy(), years.index.year)
    return grid.sort_index(ascending=False)
