"""The live test: frozen inputs, append-only record, hand-checkable arithmetic."""
import hashlib

import numpy as np
import pandas as pd
import pytest

from rs_stages import live_test as lt

DAYS = pd.to_datetime(["2026-12-31", "2027-01-01", "2027-01-04"])


def small():
    names = [f"A{i}" for i in range(40)]
    uni = pd.DataFrame({"symbol": names, "tier": [0] * 40})
    close = pd.DataFrame(100.0, DAYS, names)
    close.loc[DAYS[1]:, names[:20]] = 110.0
    return uni, close, pd.DataFrame({"strategy": "S1", "symbol": names[:20]})


def test_lists_are_frozen():
    """Editing a list after the start would make the whole test worthless."""
    digest = {n: hashlib.sha256((lt.ROOT / n).read_bytes()).hexdigest()[:16] for n in ("picks.csv", "universe.csv")}
    assert digest == {"picks.csv": "afb19c27abc7f2dd", "universe.csv": "ef9ac66f3bc9072c"}
    picks, uni = pd.read_csv(lt.ROOT / "picks.csv"), pd.read_csv(lt.ROOT / "universe.csv")
    assert picks.groupby("strategy").symbol.nunique().to_dict() == {k: 155 if k == "S6" else 20 for k in lt.RULES}
    assert set(picks.symbol) <= set(uni.symbol)


def test_values_rank_and_costs():
    uni, close, picks = small()
    out = lt.track(lt.growth(close, uni["symbol"]), uni, picks)
    assert out["S1"].iloc[0] == pytest.approx(100 * (1 - 0.0022) / 1.0022)
    assert out["S1"].iloc[1] / out["S1"].iloc[0] == pytest.approx(1.10)
    assert out["universe"].iloc[1] / out["universe"].iloc[0] == pytest.approx(1.05)
    assert out["S1_rank"].iloc[1] > 99
    assert out["random_5"].iloc[1] < out["random_50"].iloc[1] < out["random_95"].iloc[1]


def test_a_list_is_ranked_against_random_lists_of_its_own_size():
    uni, close, _ = small()
    wide = pd.DataFrame({"strategy": "S6", "symbol": uni["symbol"][:38]})     # 20 of 38 rise: the best any 38-stock list can do
    out = lt.track(lt.growth(close, uni["symbol"]), uni, wide)
    assert out["S6"].iloc[1] < out["random_95"].iloc[1]                      # small lists can do better by luck
    assert 50 < out["S6_rank"].iloc[1] < 100                                 # some of its own size tie with it


def test_recorded_days_never_change():
    uni, close, picks = small()
    first = lt.track(lt.growth(close.iloc[:2], uni["symbol"]), uni, picks)
    close.iloc[1] *= 3
    both = lt.append(first, lt.track(lt.growth(close, uni["symbol"]), uni, picks))
    pd.testing.assert_frame_equal(both.iloc[:2], first)
    assert list(both.index) == list(DAYS)


def test_vanished_stock_keeps_its_last_value_and_thin_days_are_skipped():
    uni, close, _ = small()
    close["A0"] = np.nan
    assert (lt.growth(close, uni["symbol"], pd.Series({"A0": 0.4}))["A0"] == 0.4).all()
    close.iloc[2, :20] = np.nan
    assert DAYS[2] not in lt.growth(close, uni["symbol"]).index


def test_nothing_before_the_entry_session():
    uni, close, _ = small()
    close.index = close.index - pd.Timedelta(days=10)
    assert lt.growth(close, uni["symbol"]).empty


def test_every_listed_stock_is_recorded_every_session():
    uni, close, picks = small()
    out = lt.stock_days(lt.growth(close, uni["symbol"]), picks)
    assert list(out.index) == list(DAYS) and set(out.columns) == set(picks.symbol)
    assert out["A3"].tolist() == [1.0, 1.1, 1.1]
