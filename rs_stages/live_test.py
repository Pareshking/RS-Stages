"""Paper tracking of the frozen lists in live_test/. Not an input to any RS-Stages calculation."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "live_test"
ENTRY, END = pd.Timestamp("2026-12-28"), pd.Timestamp("2027-12-31")
COST = 0.0012 + np.array([0.0010, 0.0020, 0.0040, 0.0075])   # one way, by size tier
RANDOM_PORTFOLIOS, SEED, MIN_COVERAGE = 1000, 20261224, 0.95
RULES = {
    "S1": ("Calm closes, busy days", "Closing prices move little, the range within each day is wide, and more is traded on days the price rises."),
    "S2": ("Small and waking up", "Smaller stocks with few bad days, trading more than usual over the last 3 months."),
    "S3": ("Buyers in charge", "Few bad days, wide daily ranges, and most of the money traded on rising days."),
    "S4": ("Dividend and buyback", "High dividend yield, a recent buyback, and more traded on days the price rises."),
    "S5": ("Low volatility, rising interest", "Moves less than the market, trades more than usual, with the money on rising days."),
    "S6": ("Dropped from the Nifty 500", "Every tradable stock removed from the Nifty 500 in the last 5 years. Index funds had to sell them."),
}


def growth(close: pd.DataFrame, universe: pd.Series, old: pd.Series | None = None) -> pd.DataFrame:
    """Each stock's value of 1 rupee since the entry close, by session. Gaps hold the last price; a stock the
    provider no longer serves keeps its last recorded value."""
    close = close.loc[(close.index >= ENTRY) & (close.index <= END)].reindex(columns=universe)
    if close.empty or close.index[0] != ENTRY:
        return pd.DataFrame(columns=list(universe), dtype=float)
    close = close[close.notna().mean(axis=1) >= MIN_COVERAGE]
    if close.empty or close.index[0] != ENTRY:
        raise ValueError("the entry session is incomplete; try again later")
    out = close.ffill() / close.iloc[0]
    for s in out.columns[out.isna().any()]:
        value = 1.0 if old is None else float(old.get(s, 1.0))
        out[s] = out[s].fillna(value)
    return out


def track(g: pd.DataFrame, universe: pd.DataFrame, picks: pd.DataFrame, index: pd.Series | None = None) -> pd.DataFrame:
    """Net value of each list, the universe and the random portfolios (100 = money put in), by session."""
    if g.empty:
        return pd.DataFrame()
    cost = pd.Series(COST[universe["tier"]], index=universe["symbol"])
    net = 100 * g[universe["symbol"]] * (1 - cost) / (1 + cost)
    values = net.to_numpy()
    out = pd.DataFrame({"universe": values.mean(axis=1)}, index=g.index)
    rng = np.random.default_rng(SEED)
    # each list is ranked against random lists of its own size
    rand = {n: np.column_stack([values[:, rng.choice(values.shape[1], n, replace=False)].mean(axis=1) for _ in range(RANDOM_PORTFOLIOS)])
            for n in sorted({20, *picks.groupby("strategy").size()})}
    for q in (5, 50, 95):
        out[f"random_{q}"] = np.percentile(rand[20], q, axis=1)
    for name, rows in picks.groupby("strategy"):
        v = net[rows["symbol"]].mean(axis=1)
        out[name] = v
        out[f"{name}_rank"] = (rand[len(rows)] < v.to_numpy()[:, None]).mean(axis=1) * 100
    if index is not None:
        i = index.reindex(g.index).ffill()
        out["nifty500"] = 100 * i / i.iloc[0]
    out.index.name = "date"
    return out


def stock_days(g: pd.DataFrame, picks: pd.DataFrame) -> pd.DataFrame:
    """Value of 1 rupee in each listed stock, by session."""
    return g[sorted(set(picks["symbol"]))].round(5).rename_axis("date")


def earned(picks: pd.DataFrame, grown: pd.Series, key: str) -> pd.Series:
    """What each stock of one list added to the 100 put in, after buying and selling costs, largest first."""
    rows = picks[picks["strategy"] == key]
    cost = COST[rows["tier"]]
    net = grown.reindex(rows["symbol"]).fillna(1.0).to_numpy() * (1 - cost) / (1 + cost) - 1
    return pd.Series(100 * net / len(rows), rows["symbol"]).sort_values(ascending=False)


def append(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """Add sessions after the last recorded one. Recorded days are never changed."""
    if old is None or old.empty:
        return new
    return pd.concat([old, new[new.index > old.index[-1]]])


def load_past(root: Path = ROOT) -> pd.DataFrame | None:
    """The same rules on old prices, picked again once a year (scripts/lists_past.py). A test, never joined to the live record."""
    path = root / "past.csv"
    return pd.read_csv(path, index_col=0, parse_dates=True) if path.exists() else None


def load(root: Path = ROOT) -> tuple[pd.DataFrame, pd.DataFrame | None, pd.Series | None]:
    picks = pd.read_csv(root / "picks.csv")
    p, s = root / "track.csv", root / "stocks.csv"
    return (picks, pd.read_csv(p, index_col=0, parse_dates=True) if p.exists() else None,
            pd.read_csv(s, index_col=0)["growth"] if s.exists() else None)
