"""Production data-boundary primitives for RS-Stages.

Acquisition is separated from quantitative calculations. The pre-market
information-set invariant is enforced before calculations consume the data.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class DecisionSnapshot:
    """Market data snapshot permitted for a pre-market decision."""

    decision_date: pd.Timestamp
    latest_completed_session: pd.Timestamp
    data: pd.DataFrame


def normalize_session_index(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize market data to a sorted, unique tz-naive DatetimeIndex."""
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("Market data must use a DatetimeIndex")
    if frame.index.has_duplicates:
        raise ValueError("Duplicate market-data sessions detected")
    out = frame.copy()
    idx = pd.DatetimeIndex(out.index)
    if idx.tz is not None:
        idx = idx.tz_convert(None)
    out.index = idx.normalize()
    if out.index.has_duplicates:
        raise ValueError("Duplicate sessions after timestamp normalization")
    return out.sort_index()


def latest_completed_session(index: pd.DatetimeIndex, decision_date: pd.Timestamp) -> pd.Timestamp:
    """Return the latest session strictly before decision session D."""
    idx = pd.DatetimeIndex(index).sort_values().unique()
    if idx.tz is not None:
        idx = idx.tz_convert(None)
    decision = pd.Timestamp(decision_date)
    if decision.tzinfo is not None:
        decision = decision.tz_convert(None)
    decision = decision.normalize()
    pos = idx.searchsorted(decision, side="left") - 1
    if pos < 0:
        raise ValueError("No completed market session exists before decision date")
    return idx[pos]


def build_decision_snapshot(market_data: pd.DataFrame, decision_date: pd.Timestamp) -> DecisionSnapshot:
    """Freeze only information available before the upcoming session opens.

    The boundary is the latest session that actually carries a Close, not merely
    the latest row the provider emitted. A provider can publish a dated row before the
    session's values are final, and a row with no Close is not a completed
    session: adopting it as the information boundary fabricates a boundary and
    §3 forbids that. Downstream the consequence was total — every calendar
    window would start and end one session late, so the 30-week average, its
    slope, Stage and every v2.2 field disagreed with an independent
    recalculation that had dropped the empty row first.

    Only the boundary is chosen this way. Interior rows are left untouched, so
    no history is discarded: a window mean skips a NaN and a window that never
    contained the row produce the same number.
    """
    data = normalize_session_index(market_data)
    decision = pd.Timestamp(decision_date)
    usable = data.index[data["Close"].notna()] if "Close" in data.columns else data.index
    latest = latest_completed_session(usable, decision)
    return DecisionSnapshot(
        decision_date=decision.normalize(),
        latest_completed_session=latest,
        data=data.loc[:latest].copy(),
    )


def validate_market_columns(frame: pd.DataFrame) -> None:
    """Require adjusted Close/High and raw share Volume columns."""
    required = {"Close", "High", "Volume"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required market columns: {sorted(missing)}")


def load_nse_constituents_csv(path: str | Path) -> pd.DataFrame:
    """Load the NSE universe and ignore symbols reserved for corporate actions.

    Symbols beginning with the literal prefix ``DUMMY`` are excluded from the
    analytical universe. The downloaded CSV itself remains unchanged so it is
    preserved as the official source file.
    """
    frame = pd.read_csv(path)
    required = {"Symbol", "Industry"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"NSE CSV missing required columns: {sorted(missing)}")
    if frame["Symbol"].isna().any() or frame["Industry"].isna().any():
        raise ValueError("NSE CSV contains missing Symbol or Industry values")
    frame["Symbol"] = frame["Symbol"].astype(str).str.strip()
    if frame["Symbol"].eq("").any():
        raise ValueError("NSE CSV contains empty Symbol values")
    if frame["Symbol"].duplicated().any():
        raise ValueError("NSE CSV contains duplicate symbols")
    return frame.loc[~frame["Symbol"].str.startswith("DUMMY", na=False)].copy()
