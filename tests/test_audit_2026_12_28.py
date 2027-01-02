"""The five faults the expert audit of 28 Dec 2026 found, each kept from coming back."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from rs_stages import prices, record, signal_card
from rs_stages.actions import action_for, action_reason
from rs_stages.screener import TREND_HEALTH_CONDITIONS, TREND_TEMPLATE_CONDITIONS
from rs_stages.ui import components as ui
from rs_stages.ui import site

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["clean_climb", "live_test"])
def test_no_backtest_line_goes_flat(name):
    past = pd.read_csv(ROOT / name / "past.csv", index_col=0, parse_dates=True)
    still = past.diff().eq(0).rolling(4).sum().max()
    assert (still < 4).all(), still[still >= 4].index.tolist()


@pytest.mark.parametrize("stage, action", [("Stage 3 — Topping", "REDUCE"), ("Stage 1 — Basing", "AVOID"), ("Stage 2 — Advancing", "WAIT")])
def test_an_unknown_rs_is_not_called_weak(stage, action):
    row = pd.Series({"Stage": stage, "RS_Score": np.nan})
    assert action_for(row) == action
    text = action_reason(row, action)
    assert "too little history to rank it" in text and "weak" not in text and "below" not in text


def test_a_new_listing_is_not_marked_as_failing():
    new = pd.Series({"SMA_50": 10.0, "SMA_150": np.nan, "SMA_200": np.nan, "Low_52W": np.nan, "High_52W": np.nan, "RS_Score": np.nan, "TT5_Above_50": True}
                    | {f: False for f, _ in TREND_TEMPLATE_CONDITIONS if f != "TT5_Above_50"})
    answers = [(label, signal_card.answer(new, f)) for f, label in TREND_TEMPLATE_CONDITIONS]
    assert ui.met_count(answers) == (1, 7)
    shown = site.stock(pd.DataFrame([new.to_dict() | {"Symbol": "NEW"}]), "NEW", None)["authors"][-1]
    assert shown[2] == "1 of 1, 7 too early to tell" and [a for _, a in shown[3]].count(None) == 7 and 0 not in [a for _, a in shown[3]]
    assert dict(signal_card.oneil_checklist(new))["Relative strength 80 or better (leadership)"] is None
    old = new.fillna(5.0)
    assert None not in [signal_card.answer(old, f) for f, _ in TREND_TEMPLATE_CONDITIONS]


def test_every_needed_number_is_published():
    published = pd.read_csv(ROOT / "data" / "latest_research.csv", nrows=1).columns
    assert {n for needs in signal_card.NEEDS.values() for n in needs} - {"SMA_200_Before"} <= set(published)
    assert {f for f, _ in (*TREND_TEMPLATE_CONDITIONS, *TREND_HEALTH_CONDITIONS)} <= set(signal_card.NEEDS)


def test_the_live_lists_start_on_a_session_not_a_holiday():
    track = pd.DataFrame({"a": [98.5, 99.0]}, pd.DatetimeIndex(["2026-12-28", "2026-12-29"]))
    sessions = pd.DatetimeIndex(["2026-12-24", "2026-12-28", "2026-12-29"])
    assert record.with_start(track, sessions).index[0] == pd.Timestamp("2026-12-24")
    assert record.with_start(track, sessions[1:]).index[0] == pd.Timestamp("2026-12-25")


def test_stocks_left_out_of_the_price_files_use_nse(monkeypatch):
    days = pd.DatetimeIndex(["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"])
    nan = np.nan
    close = pd.DataFrame({"FULL": [1.0, 2, 3, 4], "STOPPED": [9.0, nan, nan, nan], "HALTED": [5.0, 5, nan, 6]}, days)
    rows = [(d, "EQ", s, v) for s, vs in {"STOPPED": [100, 110, 55], "ABSENT": [50, nan, 60], "HALTED": [70, nan, 80], "FULL": [7, 7, 7]}.items()
            for d, v in zip(days[1:], vs) if v == v] + [(days[1], "BE", "ABSENT", 999.0)]
    monkeypatch.setattr(prices, "as_printed", lambda d: pd.DataFrame(rows, columns=["date", "series", "symbol", "close"]))
    monkeypatch.setattr(prices, "renames", dict)
    got = prices.fill_from_nse(close, ["FULL", "STOPPED", "HALTED", "ABSENT", "UNKNOWN"], days[1])
    pd.testing.assert_frame_equal(got[["FULL", "HALTED"]], close[["FULL", "HALTED"]])       # no price on the halted day at NSE either
    assert (got["STOPPED"] / 100).tolist()[1:] == pytest.approx([1, 1.1, 1.1])              # half the price overnight is a split
    assert got["ABSENT"].tolist()[1:] == pytest.approx([50, nan, 60], nan_ok=True) and "UNKNOWN" not in got
