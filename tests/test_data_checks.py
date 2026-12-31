"""Each nightly data check passes good data and catches a planted fault."""
import urllib.error

import numpy as np
import pandas as pd
import pytest

from rs_stages import climb, live_test
from scripts import data_checks as c

DAY, EVE = pd.Timestamp("2026-12-29"), pd.Timestamp("2026-12-28")
NAMES = ["A", "B", "C", "D", "E"]


def research():
    return pd.DataFrame({"Symbol": NAMES, "Date": "2026-12-29", "Close": [10.0, 20, 30, 40, 50], "High_52W": 60.0, "Low_52W": 5.0, "MA_30W": 25.0,
                         "RS_Score": [1, 25, 50, 99, np.nan], "Action": "HOLD"})


def printed():
    return pd.Series([10.0, 20, 30, 40, 50], NAMES)


def test_good_table():
    assert c.check_research(research(), research(), NAMES, printed(), DAY) == ([], [])


@pytest.mark.parametrize("column, value, says", [
    ("Close", 10.1, "differs from NSE"), ("Date", "2026-12-28", "not on 2026-12-29"), ("RS_Score", 100, "Impossible"), ("Low_52W", 11.0, "Impossible"),
    ("High_52W", 9.0, "Impossible"), ("Action", None, "No Action"), ("Symbol", "B", "index list differ"), ("Symbol", "X", "index list differ"),
])
def test_faults_in_the_table(column, value, says):
    bad = research()
    bad.loc[0, column] = value
    assert any(says in w for w in c.check_research(bad, research(), NAMES, printed(), DAY)[0])


def test_many_changed_actions_are_worth_a_look():
    wrong, look = c.check_research(research(), research().assign(Action="SELL"), NAMES, printed(), DAY)
    assert not wrong and "100% of stocks changed Action" in look[0]


def test_panel():
    dates, close = pd.DatetimeIndex([EVE, DAY]), np.array([[10.0, 20, 30, 40, 50]] * 2)
    assert c.check_panel(dates, NAMES, close, research(), DAY) == ([], [])
    assert "end on 2026-12-28" in c.check_panel(dates[:1], NAMES, close[:1], research(), DAY)[0][0]
    split = close.copy()
    split[0, 0] = 20
    assert "A -50%" in c.check_panel(dates, NAMES, split, research(), DAY)[1][0]
    for value in (11, np.nan):
        other = close.copy()
        other[1, 0] = value
        assert "differ for A" in c.check_panel(dates, NAMES, other, research(), DAY)[0][0]


def test_breadth():
    row = pd.DataFrame({"Date": ["2026-12-29"], "Symbols": [5], "Above_MA_30W": [3]})
    assert c.check_breadth(row, research(), DAY) == []
    assert c.check_breadth(row.assign(Above_MA_30W=4), research(), DAY)
    assert c.check_breadth(row.assign(Date="2026-12-28"), research(), DAY)


def surge():
    held = pd.DataFrame({"book": "monthly", "symbol": ["A", climb.CASH], "bought": EVE, "amount": [50.0, 45.0], "value": [55.0, 45.0]})
    track = pd.DataFrame({"monthly": [95.0, 100.0]}, index=[EVE, DAY])
    diary = pd.DataFrame({"date": DAY, "book": "monthly", "symbol": ["A", climb.CASH], "value": [55.0, 45.0], "gain": [5.0, 0.0]})
    return held, track, diary, pd.DataFrame({"A": [100.0, 110.0]}, index=[EVE, DAY])


def test_surge():
    held, track, diary, close = surge()
    assert c.check_surge(held, track, diary, close, DAY) == []
    assert "ends on" in c.check_surge(held, track[:1], diary, close, DAY)[0]
    assert any("add up to 101" in w for w in c.check_surge(held.assign(value=[56.0, 45.0]), track, diary, close, DAY))
    assert any("day's gains" in w for w in c.check_surge(held, track, diary.assign(gain=[4.0, 0.0]), close, DAY))
    assert any("not valued at the close: A" in w for w in c.check_surge(held, track, diary, close * np.array([[1], [1.1]]), DAY))
    assert c.check_surge(held, track[:1], diary, close, DAY, "BUY")[0].startswith("The BUY portfolio ends on")
    many = pd.concat([held] * (climb.SIZE + 1))
    assert any("holds 21 stocks" in w for w in c.check_surge(many, track, diary, close, DAY))


def test_live():
    universe, picks = pd.DataFrame({"symbol": ["A", "B"], "tier": [0, 3]}), pd.DataFrame({"strategy": ["S1"], "symbol": ["A"], "tier": [0]})
    grown, close = pd.Series([1.1, 1.0], ["A", "B"]), pd.DataFrame({"A": [100.0, 110.0]}, index=[live_test.ENTRY, DAY])
    net = 100 * grown.to_numpy() * (1 - live_test.COST[[0, 3]]) / (1 + live_test.COST[[0, 3]])
    track = pd.DataFrame({"universe": [net.mean()], "S1": [net[0]]}, index=[DAY])
    assert c.check_live(grown, track, picks, universe, close, DAY) == []
    assert any("S1 should be" in w for w in c.check_live(grown, track + 1, picks, universe, close, DAY))
    assert any("growth does not match the closes for A" in w for w in c.check_live(grown, track, picks, universe, close * np.array([[1], [1.1]]), DAY))
    assert "ends on" in c.check_live(grown, track.set_axis([EVE]), picks, universe, close, DAY)[0]


def test_daily_records():
    days = pd.DatetimeIndex([EVE, DAY])
    assert c.check_sessions("x", days, days) == []
    assert c.check_sessions("x", days[[0, 2 - 1, 1]], days)                                         # doubled
    assert c.check_sessions("x", days, days.union([EVE + pd.Timedelta(hours=1)]))                   # one missing
    assert c.check_unchanged("x", "d,v\n1,2\n", "d,v\n1,2\n2,3\n") == []
    assert c.check_unchanged("x", "d,v\n1,2\n", "d,v\n1,9\n2,3\n")


def test_a_changed_formula_asks_for_the_audit():
    assert c.check_formulas({"a.py": "1"}, {"a.py": "1"}) == []
    assert "a.py" in c.check_formulas({"a.py": "1"}, {"a.py": "2"})[0]
    assert "b.py" in c.check_formulas({"a.py": "1"}, {"a.py": "1", "b.py": "1"})[0]
    assert all((c.ROOT / f).exists() for f in c.FORMULAS)


def test_it_looks_again_before_it_complains(monkeypatch):
    results = iter([(["late"], []), ([], [])])
    monkeypatch.setattr(c, "run", lambda: next(results))
    monkeypatch.setattr(c.time, "sleep", lambda s: None)
    c.main(tries=5)
    monkeypatch.setattr(c, "run", lambda: (["broken"], []))
    with pytest.raises(SystemExit):
        c.main(tries=2)


def test_a_file_missing_for_a_moment_is_asked_for_again(monkeypatch, capsys):
    calls = []

    def run():
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError("https://example.com/panel", 404, "Not Found", {}, None)
        return [], []
    monkeypatch.setattr(c, "run", run)
    monkeypatch.setattr(c.time, "sleep", lambda s: None)
    c.main(tries=5)
    assert len(calls) == 3 and "All data checks passed" in capsys.readouterr().out
    calls.clear()
    with pytest.raises(SystemExit):
        c.main(tries=2)
    assert "could not be read" in capsys.readouterr().out


def test_when_nse_refuses_its_file_the_copy_is_used_and_said_so(monkeypatch):
    day = pd.Timestamp("2026-12-30")
    copy = pd.DataFrame({"A": [10.0], "B": [np.nan]}, [day])

    def refuse(day):
        raise urllib.error.HTTPError("nse", 403, "Forbidden", {}, None)
    monkeypatch.setattr(c.prices, "bhavcopy", refuse)
    closes, note = c.nse_closes(day, copy)
    assert closes.to_dict() == {"A": 10.0} and "403" in note[0]
    monkeypatch.setattr(c.prices, "bhavcopy", lambda day: pd.DataFrame({"series": ["BE", "EQ", "GS"], "symbol": ["A", "A", "B"], "close": [9, 11, 5]}))
    closes, note = c.nse_closes(day, copy)
    assert closes.to_dict() == {"A": 11.0} and note == []
