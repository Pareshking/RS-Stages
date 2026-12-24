"""RS ranks must compare one session, without letting stragglers hold it back."""
from __future__ import annotations

import numpy as np
import pandas as pd

from scripts.real_data_audit import align_to_common_session, build_universe_snapshots

DECISION = pd.Timestamp("2026-10-23")
NEWEST, PRIOR = pd.Timestamp("2026-10-22"), pd.Timestamp("2026-10-21")


def _history(last: pd.Timestamp, sessions: int = 30) -> pd.DataFrame:
    """Padded to the newest session, as the bulk download delivers it."""
    index = pd.bdate_range(end=NEWEST, periods=30)
    frame = pd.DataFrame({c: 100.0 for c in ("High", "Low", "Close", "Volume")}, index=index)
    frame.loc[index > last] = np.nan
    frame.iloc[: 30 - sessions] = np.nan
    return frame


def _align(histories: dict) -> tuple[pd.Series, list]:
    snapshots, _ = build_universe_snapshots(histories, histories, DECISION)
    aligned, dropped = align_to_common_session(snapshots, histories)
    return pd.Series({s: v.latest_completed_session for s, v in aligned.items()}), dropped


def _universe(**counts: tuple[int, pd.Timestamp]) -> dict:
    return {f"{k}{i}": _history(last) for k, (n, last) in counts.items() for i in range(n)}


def test_the_october_split_is_ranked_on_one_session():
    dates, dropped = _align(_universe(new=(366, NEWEST), old=(383, PRIOR)))
    assert set(dates) == {PRIOR} and len(dates) == 749 and not dropped


def test_a_few_stragglers_do_not_hold_the_universe_back():
    dates, _ = _align(_universe(new=(98, NEWEST), old=(2, PRIOR)))
    assert (dates == NEWEST).sum() == 98


def test_long_suspended_symbols_cost_at_most_one_session():
    suspended = pd.Timestamp("2026-10-01")
    dates, _ = _align(_universe(new=(90, NEWEST), gone=(10, suspended)))
    assert dates.max() == PRIOR
    assert (dates == suspended).sum() == 10


def test_a_first_day_listing_is_reported_when_the_universe_steps_back():
    histories = _universe(new=(5, NEWEST), old=(5, PRIOR)) | {"IPO": _history(NEWEST, sessions=1)}
    dates, dropped = _align(histories)
    assert "IPO" not in dates.index
    assert [name for name, _ in dropped] == ["IPO"]
