"""A recent listing must not stop the audit from publishing everyone else.

The bulk download returns one shared calendar per batch, so a stock listed last
week arrives with hundreds of empty rows before its first trade. On 17, 20, 22
and 24 Oct 2026 that made the audit's own recalculation of TRIVENIPT disagree
with production, and nothing was published for any symbol.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
import pytest

from scripts import real_data_audit as audit

SESSIONS = pd.bdate_range(end="2026-10-23", periods=340)
#: Lengths either side of every window the audit recalculates.
LISTED_FOR = [1, 2, 3, 10, 11, 19, 20, 21, 49, 50, 51, 59, 60, 61, 150, 200, 340]


def _history(seed: int, listed_for: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, len(SESSIONS))))
    frame = pd.DataFrame(
        {
            "Open": close,
            "High": close * 1.01,
            "Low": close * 0.99,
            "Close": close,
            "Volume": rng.integers(1_000, 100_000, len(SESSIONS)).astype(float),
        },
        index=SESSIONS,
    )
    frame.iloc[: len(SESSIONS) - listed_for] = np.nan
    return frame


@pytest.fixture
def run_audit(tmp_path, monkeypatch):
    histories = {f"L{n}": _history(n, n) for n in LISTED_FOR}
    universe = tmp_path / "universe.csv"
    pd.DataFrame(
        {"Symbol": list(histories), "Industry": "Test", "Company Name": list(histories)}
    ).to_csv(universe, index=False)
    output = tmp_path / "latest_research.csv"
    monkeypatch.setattr(audit, "acquire_universe_histories", lambda *a, **k: histories)
    monkeypatch.setattr(audit, "download_index_history", lambda *a, **k: _history(0, 340))
    monkeypatch.setattr(
        sys, "argv",
        ["audit", "--universe", str(universe), "--decision-date", "2026-10-24", "--output", str(output)],
    )

    def run() -> pd.DataFrame:
        audit.main()
        return pd.read_csv(output, index_col="Symbol")

    return run


def test_the_audit_publishes_with_listings_of_every_age(run_audit):
    assert set(run_audit().index) == {f"L{n}" for n in LISTED_FOR}


@pytest.mark.parametrize("name,wrong,field", [
    ("stage_series", lambda close, ma: pd.Series("Stage 1 — Basing", close.index), "Stage"),
    ("up_down_ratio", lambda close, volume, end: 1.0, "U/D"),
    ("breakout_pivot", lambda *a: 1.0, "Breakout_Pivot"),
    ("breakout", lambda *a: True, "Breakout"),
    ("mansfield_rs", lambda *a: 1.0, "Mansfield_RS"),
    ("weekly_volume_ratio", lambda *a: 1.0, "Volume_Ratio_4W"),
    ("in_buy_range", lambda *a: True, "In_Buy_Range"),
])
def test_every_corrected_formula_has_a_working_independent_check(run_audit, monkeypatch, name, wrong, field):
    monkeypatch.setattr(f"rs_stages.screener.{name}", wrong)
    with pytest.raises(SystemExit, match=f"{field} mismatch"):
        run_audit()


def test_the_pivot_check_still_catches_a_wrong_production_value(run_audit, monkeypatch):
    """Tolerating empty rows must not have disarmed the reconciliation."""
    monkeypatch.setattr("rs_stages.screener.vcp_pivot", lambda high, end: 1.0)
    with pytest.raises(SystemExit, match="L3: VCP_Pivot mismatch"):
        run_audit()
