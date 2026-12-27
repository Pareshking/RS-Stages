"""Track record: hand-checkable returns, falls and calendars, and a diary that adds up to the recorded values."""
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from rs_stages import climb as c
from rs_stages import live_test as lt
from rs_stages import record as r
from tests.test_climb import DAYS, NAMES, market
from tests.test_streamlit_navigation import ENTRYPOINT, _open


def frame(values, start="2026-12-24", **other):
    days = pd.bdate_range(start, periods=len(values))
    return pd.DataFrame({"a": values, **other}, index=days, dtype=float)


def test_months_run_from_the_last_close_of_the_month_before():
    t = frame([100, 110, 121, 121, 121, 121, 133.1, 146.41])          # Thu 24 Dec ... Mon 4 Jan
    got = r.by_period(t, "Monthly")["a"]
    assert list(got.index) == [pd.Timestamp("2026-12-31"), pd.Timestamp("2027-01-04")]
    assert got.tolist() == pytest.approx([21, 21])
    assert r.by_period(t, "Financial year")["a"].tolist() == pytest.approx([46.41])
    assert r.by_period(t, "Yearly")["a"].tolist() == pytest.approx([21, 21])


@pytest.mark.parametrize("frequency", list(r.FREQUENCIES))
def test_every_frequency_multiplies_to_the_whole(frequency):
    walk = 100 * np.exp(np.r_[0, np.random.default_rng(0).normal(0, .01, 700).cumsum()])
    t = frame(walk)
    assert (1 + r.by_period(t, frequency)["a"] / 100).prod() == pytest.approx(walk[-1] / 100)


def test_look_backs_leave_out_what_is_not_covered():
    got = r.summary(frame([100, 99, 101, 102]))
    assert set(got) == {"1 day", "Since the start"}
    assert got["1 day"]["a"] == pytest.approx(102 / 101 * 100 - 100) and got["Since the start"]["a"] == pytest.approx(2)
    long = r.summary(frame(np.linspace(100, 200, 530)))
    assert {"1 week", "1 year", "Year so far", "A year, since the start"} <= set(long) and "3 years" not in long


def test_buying_costs_on_the_first_day_are_counted():
    t = r.with_start(frame([98.5, 99], "2026-12-28"))
    assert t["a"].tolist() == [100, 98.5, 99] and t.index[0] == pd.Timestamp("2026-12-25")
    assert r.summary(t)["Since the start"]["a"] == pytest.approx(-1)


def test_the_worst_fall_and_its_dates():
    t = frame([100, 120, 90, 60, 120, 130, 117])["a"]
    got = r.worst_fall(t)
    assert got["fall"] == pytest.approx(-50) and got["now"] == pytest.approx(-10)
    assert (got["peak"], got["low"], got["back"]) == (t.index[1], t.index[3], t.index[4])
    assert r.worst_fall(t[:4])["back"] is None


def test_risk_and_luck_by_hand():
    steps = np.tile([1.02, .99], 130)
    t = frame(np.r_[100, 100 * steps.cumprod()], b=np.r_[100, 100 * (1 + (steps - 1) / 2).cumprod()])
    got = r.risk(t, "a", "b")
    assert got["beta"] == pytest.approx(2) and got["swing"] == pytest.approx(2 * got["swing_other"]) and got["worst_day"] == pytest.approx(-1)
    fee = pd.concat([t.iloc[:1] * 1.2, t])                             # a big first-day cost is not a worst day
    fee.index = pd.bdate_range("2026-12-24", periods=len(fee))
    assert r.risk(fee, "a", "b")["worst_day"] == pytest.approx(-1)
    assert r.risk(t[:15], "a", "b") == {} and r.lead_check(t[:60], "a", "b") == {"months": 4}
    lead = r.by_period(t, "Monthly").eval("a - b")
    assert r.lead_check(t, "a", "b")["t"] == pytest.approx(lead.mean() / lead.std() * len(lead) ** .5)


def test_calendar_has_a_row_a_year_and_blanks_where_nothing_was_recorded():
    grid = r.calendar(frame([100, 110, 121, 121, 121, 121, 133.1, 146.41]), "a")
    assert grid.index.tolist() == [2027, 2026] and grid.at[2026, "Dec"] == pytest.approx(21) and np.isnan(grid.at[2026, "Nov"])


def test_the_diary_adds_up_to_the_recorded_values_every_day():
    close = market()
    close.loc["2027-01-20":, "A02"] *= .5                               # forces a sale at the review
    held, trades, track, diary = *c.begin(), []
    for upto in ("2027-01-05", DAYS[-1]):
        held, trades, track = c.advance(held, trades, track, close[:upto], pd.Series(100.0, close.index), NAMES, diary)
    diary = pd.DataFrame(diary)
    assert "A02" in set(trades[trades.book == "monthly"].symbol)
    for book in ("monthly", "weekly"):
        mine = diary[diary.book == book].groupby("date")[["value", "gain"]].sum()
        np.testing.assert_allclose(mine["value"], track[book].iloc[1:])
        np.testing.assert_allclose(mine["gain"], track[book].diff().iloc[1:], atol=1e-9)
        assert c.earned(diary, book).sum() == pytest.approx(track[book].iloc[-1] - 100)
    assert not diary.duplicated(["date", "book", "symbol"]).any()


def test_the_index_starts_when_the_portfolios_buy():
    index = pd.Series(100.0, DAYS)
    index["2026-12-28":] = 110.0                                        # a jump on the buying day is nobody's gain
    track = c.advance(*c.begin(), market()[:"2026-12-29"], index, NAMES)[2]
    assert track["nifty500"].tolist() == [100] * 4


def test_what_a_list_earned_adds_up_to_its_result():
    picks = pd.DataFrame({"strategy": "S1", "symbol": ["X", "Y"], "tier": [0, 3]})
    universe, g = picks[["symbol", "tier"]], pd.DataFrame({"X": [1, 1.5], "Y": [1, .9]}, pd.bdate_range("2026-12-28", periods=2))
    result = lt.track(pd.concat([g] * 1, axis=1).assign(**{f"Z{i}": 1.0 for i in range(20)}),
                      pd.concat([universe, pd.DataFrame({"symbol": [f"Z{i}" for i in range(20)], "tier": 0})], ignore_index=True), picks)
    assert lt.earned(picks, g.iloc[-1], "S1").sum() == pytest.approx(result["S1"].iloc[-1] - 100)


def test_before_the_start_the_page_offers_the_past_test_and_says_so():
    at = _open("Track record")
    page = " ".join(m.value for m in at.markdown)
    if "The live record starts" in page:                                # true until the first session is published
        assert "This is a test on old prices, not a record" in page


def test_the_page_once_the_record_has_begun(monkeypatch):
    diary = []
    held, trades, track = c.advance(*c.begin(), market(), pd.Series(100.0, DAYS), NAMES, diary)
    data = c.load() | {"holdings": held, "trades": trades, "track": track, "diary": pd.DataFrame(diary)}
    picks, universe = lt.load()[0], pd.read_csv(lt.ROOT / "universe.csv")
    days = pd.bdate_range("2026-12-28", DAYS[-1])
    g = pd.DataFrame(np.linspace(1, 1.1, len(days))[:, None].repeat(len(universe), 1), days, universe["symbol"])
    lists = lt.track(g, universe, picks, pd.Series(100.0, days))
    monkeypatch.setattr(c, "load", lambda: data)
    monkeypatch.setattr(lt, "load", lambda: (picks, lists, g.iloc[-1]))
    for book in ("Surge", "Surge weekly", "S1", "S6"):
        at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
        at.query_params["view"], at.query_params["list"] = "Track record", book
        at.run()
        assert not at.exception
        page = " ".join(m.value for m in at.markdown)
        assert "Which stocks made it" in page and "This is a test on old prices" not in page
        assert at.button_group(key="record_book").value == book
    for frequency in r.FREQUENCIES:
        at.button_group(key="record_frequency").set_value(frequency).run()
        assert not at.exception


def test_the_evening_job_saves_every_file_and_only_adds(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("climb_update", c.ROOT.parent / "scripts" / "climb_update.py")
    job = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(job)
    pd.DataFrame({"Symbol": NAMES}).to_csv(tmp_path / "members.csv", index=False)
    monkeypatch.setattr(c, "ROOT", tmp_path)
    monkeypatch.setattr(job, "UNIVERSE", tmp_path / "members.csv")
    prices = market().drop(pd.Timestamp("2026-12-25")).assign(NIFTY_500=100.0)
    monkeypatch.setattr(job, "download", lambda names, start, last: prices.loc[start:last].copy())
    monkeypatch.setattr(c, "load", lambda root=tmp_path, load=c.load: load(root))
    saved = ""
    for evening in ("2026-12-28", "2026-12-29", "2026-12-29", "2027-01-04"):
        monkeypatch.setattr(job, "pd", _Clock(evening))
        job.main()
        text = (tmp_path / "diary.csv").read_text()
        assert text.startswith(saved)
        saved = text
    data = c.load(tmp_path)
    assert list(data["track"].index[1:]) == list(pd.bdate_range("2026-12-28", "2027-01-04"))
    assert not data["diary"].duplicated(["date", "book", "symbol"]).any() and data["diary"]["date"].nunique() == 6
    assert c.earned(data["diary"], "monthly").sum() == pytest.approx(data["track"]["monthly"].iloc[-1] - 100, abs=1e-3)


class _Clock:
    """pandas, with the evening's time as now."""
    def __init__(self, day):
        self.Timestamp = type("Timestamp", (), {"now": staticmethod(lambda tz=None: pd.Timestamp(f"{day} 18:52", tz=tz))})

    def __getattr__(self, name):
        return getattr(pd, name)
