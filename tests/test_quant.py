import numpy as np
import pandas as pd
import pytest

from rs_stages.quant import (
    breakout,
    breakout_confirmed,
    breakout_pivot,
    calendar_asof,
    classify_stage,
    high_52w,
    in_buy_range,
    ma_30w,
    ma_slope_pct,
    mansfield_rs,
    near_52w_high,
    rs_blend,
    rs_score,
    rs_returns,
    stage_series,
    ud_classification,
    up_down_ratio,
    volume_ratio,
    weekly_volume_ratio,
)


def test_calendar_asof_uses_previous_session():
    idx = pd.DatetimeIndex(["2026-01-02", "2026-01-05", "2026-01-06"])
    assert calendar_asof(idx, pd.Timestamp("2026-01-04")) == pd.Timestamp("2026-01-02")


def test_rs_blend_exact_weights():
    r = {3: 0.10, 6: 0.20, 9: 0.30, 12: 0.40}
    assert np.isclose(rs_blend(r), 0.22)


def test_rs_score_min_percentile_and_tie():
    blend = pd.Series([0.10, 0.10, 0.20], index=["A", "B", "C"])
    got = rs_score(blend)
    assert got["A"] == got["B"] == 34.0
    assert got["C"] == 99.0


def test_rs_score_preserves_nan():
    got = rs_score(pd.Series([0.1, np.nan, 0.2], index=["A", "B", "C"]))
    assert np.isnan(got["B"])
    assert got["C"] == 99.0


def test_rs_returns_use_calendar_month_asof():
    dates = pd.date_range("2024-01-01", "2026-01-01", freq="7D")
    close = pd.Series(np.arange(len(dates), dtype=float) + 100.0, index=dates)
    latest = dates[-1]
    got = rs_returns(close, latest)
    for m in (3, 6, 9, 12):
        ref = calendar_asof(close.index, latest - pd.DateOffset(months=m))
        expected = close.loc[latest] / close.loc[ref] - 1.0
        assert np.isclose(got[m], expected)


def test_stage_boundaries():
    assert classify_stage(110, 100, 1) == "Stage 2 — Advancing"
    assert classify_stage(90, 100, 0) == "Stage 4 — Declining"


@pytest.mark.parametrize("close,slope", [(110, 0), (90, 1)])
def test_a_half_turned_stock_is_named_by_the_trend_it_came_from(close, slope):
    """The same picture is a top on the way down and a base on the way up."""
    assert classify_stage(close, 100, slope, "Stage 2 — Advancing") == "Stage 3 — Topping"
    assert classify_stage(close, 100, slope, "Stage 4 — Declining") == "Stage 1 — Basing"
    assert classify_stage(close, 100, slope) is None


def test_the_last_trend_is_carried_through_a_half_turned_spell():
    idx = pd.bdate_range("2026-01-01", periods=9)
    #        no slope yet | up   | dip | dip  | down | bounce | bounce | up
    line = [100.0, 100.0, 101.0, 102.0, 103.0, 102.0, 101.0, 100.5, 101.0]
    close = [100.0, 100.0, 105.0, 101.0, 101.0, 99.0, 104.0, 103.0, 105.0]
    got = stage_series(pd.Series(close, idx), pd.Series(line, idx), sessions=1)
    assert [None if s is None else s[6] for s in got] == ["4", "2", "3", "3", "4", "1", "1", "2"]


def test_slope_is_ten_sessions():
    idx = pd.date_range("2026-01-01", periods=11, freq="D")
    ma = pd.Series(np.linspace(100, 110, 11), index=idx)
    assert np.isclose(ma_slope_pct(ma, idx[-1], 10), 10.0)


def test_30w_ma_uses_calendar_start_asof_session():
    idx = pd.date_range("2025-01-01", "2025-07-30", freq="7D")
    close = pd.Series(100.0, index=idx)
    assert ma_30w(close, idx[-1]) == 100.0


def test_30w_ma_requires_history_before_calendar_window():
    idx = pd.date_range("2025-01-01", "2025-01-29", freq="7D")
    close = pd.Series(100.0, index=idx)
    with pytest.raises(ValueError):
        ma_30w(close, idx[-1])


def test_30w_ma_mean_over_complete_window():
    end = pd.Timestamp("2026-07-31")
    start = end - pd.Timedelta(weeks=30)
    idx = pd.date_range(start, end, freq="D")
    close = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    expected = close.mean()
    assert np.isclose(ma_30w(close, end), expected)


def test_near_52w_high_boundary():
    assert near_52w_high(97, 100)
    assert not near_52w_high(96.99, 100)


def test_52w_requires_200_sessions():
    idx = pd.bdate_range("2025-01-01", periods=199)
    high = pd.Series(100.0, index=idx)
    with pytest.raises(ValueError):
        high_52w(high, idx[-1])


def test_52w_accepts_200_sessions_inside_complete_window():
    end = pd.Timestamp("2026-07-31")
    idx = pd.bdate_range(end - pd.Timedelta(weeks=52), end)
    high = pd.Series(100.0, index=idx)
    assert high_52w(high, end) == 100.0


def test_volume_ratio_excludes_latest_volume_from_baseline():
    idx = pd.date_range("2026-01-01", periods=51, freq="D")
    volume = pd.Series([100.0] * 50 + [1000.0], index=idx)
    assert np.isclose(volume_ratio(volume, idx[-1]), 10.0)


def test_ud_covers_exactly_the_last_50_sessions():
    idx = pd.date_range("2026-01-01", periods=60, freq="D")
    close = pd.Series([100.0 + i % 2 for i in range(60)], index=idx)
    volume = pd.Series(100.0, index=idx)
    volume.iloc[9] = 1e9        # one session too old
    assert np.isclose(up_down_ratio(close, volume, idx[-1]), 1.0)
    volume.iloc[10] = 2600.0    # the oldest session inside: 25 down days, one of them this
    assert np.isclose(up_down_ratio(close, volume, idx[-1]), 2500.0 / 5000.0)
    volume.iloc[59] = 2600.0    # the latest session counts too
    assert np.isclose(up_down_ratio(close, volume, idx[-1]), 1.0)


def test_ud_excludes_upcoming_decision_session():
    idx = pd.date_range("2026-01-01", periods=52, freq="D")
    close = pd.Series([*np.arange(51, dtype=float), 0.0], index=idx)
    volume = pd.Series(100.0, index=idx)
    assert np.isinf(up_down_ratio(close, volume, idx[-2]))
    assert np.isfinite(up_down_ratio(close, volume, idx[-1]))


def test_ud_needs_50_sessions_with_a_prior_close():
    idx = pd.date_range("2026-01-01", periods=50, freq="D")
    with pytest.raises(ValueError):
        up_down_ratio(pd.Series(1.0, idx), pd.Series(1.0, idx), idx[-1])


def test_ud_unchanged_close_is_neither():
    idx = pd.date_range("2026-01-01", periods=51, freq="D")
    assert np.isnan(up_down_ratio(pd.Series(100.0, idx), pd.Series(100.0, idx), idx[-1]))


def test_ud_threshold_precedence():
    assert ud_classification(0.59) == "Heavy Distribution"
    assert ud_classification(0.60) == "Distribution Warning"
    assert ud_classification(0.70) == "Neutral"
    assert ud_classification(1.30) == "Neutral"
    assert ud_classification(1.31) == "Accumulating"
    assert ud_classification(1.50) == "Accumulating"
    assert ud_classification(1.51) == "Strong Accumulation"


def test_a_breakout_must_close_above_the_pivot():
    s2 = "Stage 2 — Advancing"
    assert breakout(s2, 101, 100, 2.0)
    assert not breakout(s2, 100, 100, 2.0)          # at the pivot is not through it
    assert not breakout(s2, 99, 100, 2.0)           # the old rule passed this
    assert not breakout(s2, 101, 100, 1.5)
    assert not breakout("Stage 1 — Basing", 101, 100, 2.0)
    assert not breakout(s2, 101, float("nan"), 2.0)


def test_breakout_is_distinct_from_confirmation():
    s2 = "Stage 2 — Advancing"
    assert not breakout_confirmed(s2, 101, 100, 2.0, 1.3)
    assert breakout_confirmed(s2, 101, 100, 2.0, 1.31)
    assert not breakout_confirmed(s2, 101, 100, 2.0, float("nan"))


def _broke_out(sessions_ago: list[int], periods: int = 90):
    """Flat at 100 (high 101), closing above every earlier high on the given sessions."""
    idx = pd.bdate_range("2026-01-01", periods=periods)
    close, volume = pd.Series(100.0, idx), pd.Series(100.0, idx)
    high = close + 1.0
    for step, ago in enumerate(sorted(sessions_ago, reverse=True), 1):
        at = periods - 1 - ago
        close.iloc[at] = high.iloc[at] = 101.0 + 2 * step
        volume.iloc[at] = 1000.0
    return pd.Series("Stage 2 — Advancing", idx), close, high, volume, idx[-1]


def test_a_breakout_counts_for_ten_sessions():
    assert breakout_pivot(*_broke_out([0])) == 101.0
    assert breakout_pivot(*_broke_out([9])) == 101.0
    assert np.isnan(breakout_pivot(*_broke_out([10])))
    assert np.isnan(breakout_pivot(*_broke_out([])))


def test_a_second_breakout_within_ten_sessions_keeps_the_first_pivot():
    assert breakout_pivot(*_broke_out([8, 2])) == 101.0
    assert np.isnan(breakout_pivot(*_broke_out([12, 2])))      # still the old move, now too old
    assert breakout_pivot(*_broke_out([13, 2])) == 103.0       # eleven sessions apart: a new one


def test_the_buy_range_is_the_pivot_to_five_percent_past_it():
    s2 = "Stage 2 — Advancing"
    assert in_buy_range(s2, 105.0, 100.0)
    assert not in_buy_range(s2, 105.01, 100.0)
    assert not in_buy_range(s2, 100.0, 100.0)
    assert not in_buy_range("Stage 3 — Topping", 103.0, 100.0)
    assert not in_buy_range(s2, 103.0, float("nan"))


def test_mansfield_rs_is_the_line_against_its_own_year():
    idx = pd.bdate_range(end="2026-07-31", periods=300)
    line = pd.Series(1.0, idx)
    assert np.isclose(mansfield_rs(line, idx[-1]), 0.0)
    line.iloc[0] = 1e6          # older than 52 weeks
    line.iloc[-1] = 2.0
    n = int((idx >= idx[-1] - pd.Timedelta(weeks=52)).sum())
    assert np.isclose(mansfield_rs(line, idx[-1]), (2.0 / ((n + 1) / n) - 1) * 100)
    with pytest.raises(ValueError):
        mansfield_rs(line.iloc[-150:], idx[-1])


def test_weekly_volume_ratio_leaves_this_week_out_of_the_baseline():
    idx = pd.bdate_range("2026-01-01", periods=26)
    volume = pd.Series([1e9] + [100.0] * 20 + [200.0] * 5, idx)
    assert np.isclose(weekly_volume_ratio(volume, idx[-1]), 2.0)
    with pytest.raises(ValueError):
        weekly_volume_ratio(volume.iloc[-24:], idx[-1])
