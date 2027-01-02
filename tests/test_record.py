"""Track record: hand-checkable returns, falls and calendars, and a diary that adds up to the recorded values."""
import re

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from rs_stages import buy_list
from rs_stages import climb as c
from rs_stages import live_test as lt
from rs_stages import record as r
from tests.pages import SITE_JS, page, store, words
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
    assert set(got) == {"1 day", "Since inception"}
    assert got["1 day"]["a"] == pytest.approx(102 / 101 * 100 - 100) and got["Since inception"]["a"] == pytest.approx(2)
    long = r.summary(frame(np.linspace(100, 200, 530)))
    assert {"1 week", "1 year", "YTD", "CAGR"} <= set(long) and "3 years" not in long


def test_buying_costs_on_the_first_day_are_counted():
    t = r.with_start(frame([98.5, 99], "2026-12-28"))
    assert t["a"].tolist() == [100, 98.5, 99] and t.index[0] == pd.Timestamp("2026-12-25")
    assert r.summary(t)["Since inception"]["a"] == pytest.approx(-1)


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
    index["2026-12-31":] = 110.0                                        # a jump on the buying day is nobody's gain
    track = c.advance(*c.begin(), market()[:"2027-01-04"], index, NAMES)[2]
    assert track["nifty500"].tolist() == [100] * 4


def test_what_a_list_earned_adds_up_to_its_result():
    picks = pd.DataFrame({"strategy": "S1", "symbol": ["X", "Y"], "tier": [0, 3]})
    universe, g = picks[["symbol", "tier"]], pd.DataFrame({"X": [1, 1.5], "Y": [1, .9]}, pd.bdate_range("2026-12-31", periods=2))
    result = lt.track(pd.concat([g] * 1, axis=1).assign(**{f"Z{i}": 1.0 for i in range(20)}),
                      pd.concat([universe, pd.DataFrame({"symbol": [f"Z{i}" for i in range(20)], "tier": 0})], ignore_index=True), picks)
    assert lt.earned(picks, g.iloc[-1], "S1").sum() == pytest.approx(result["S1"].iloc[-1] - 100)


def test_before_the_start_the_page_offers_the_past_test_and_says_so():
    at = _open("Track record")
    page = " ".join(m.value for m in at.markdown)
    if "The live record starts" in page:                                # true until the first session is published
        assert "This is a backtest on past prices, not a live record" in page


def standing_rows(at):
    """The table of all portfolios: its headings, and its rows without tags."""
    table = next(m.value for m in at.markdown if 'aria-label="All paper portfolios"' in m.value)
    plain = lambda cells: [re.sub("<[^>]+>", "", x).strip() for x in cells]  # noqa: E731
    head, body = table.split("<tbody>")
    return plain(re.findall(r"<th.*?</th>", head)), [plain(re.findall(r"<t[hd].*?</t[hd]>", row)) for row in body.split("</tr>") if "<tr" in row]


def open_record(book, **more):
    at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
    for k, v in ({"view": "Track record", "list": book} | more).items():
        at.query_params[k] = v
    at.run()
    assert not at.exception
    return at


def buys_not_started(monkeypatch):
    """The BUY portfolio as it was before its first purchase, whatever the saved files hold today."""
    held, trades, track = buy_list.begin()
    kept = buy_list.load() | {"holdings": held, "trades": trades, "track": track, "diary": None}
    monkeypatch.setattr(buy_list, "load", lambda: kept)


@pytest.fixture
def not_started(monkeypatch):
    held, trades, track = c.begin()
    data, picks = c.load() | {"holdings": held, "trades": trades, "track": track, "diary": None}, lt.load()[0]
    monkeypatch.setattr(c, "load", lambda: data)
    monkeypatch.setattr(lt, "load", lambda: (picks, None, None))
    buys_not_started(monkeypatch)


def test_every_past_test_starts_on_the_same_day():
    surge, lists = c.load()["past"], lt.load_past()
    assert surge.index.equals(lists.index) and set(lt.RULES) <= set(lists)
    assert (surge.iloc[0] == 100).all() and (lists.iloc[0] == 100).all()
    assert lists["nifty500"].equals(surge["nifty500"]) and lists.notna().all().all()


@pytest.mark.parametrize("book", ["Surge", "Surge weekly", "Half cash", *lt.RULES])
def test_the_past_test_of_every_portfolio(book, not_started):
    at = open_record(book)
    page = words(at)
    assert at.button_group(key="record_kind").value == "past" and at.button_group(key="record_book").value == book
    for part in ("Growth of ₹100", "Trailing returns", "Returns by period", "Monthly and calendar-year returns", "Statistical significance: skill or luck?", "Backtest methodology", "This is a backtest on past prices, not a live record", "29 Oct 2021"):
        assert part in page, part
    for live_only in ("Against random portfolios", "Live against backtest", "Contribution to return</h2>", "How it is recorded"):
        assert live_only not in page, live_only
    assert ("published paper, but we chose it after" in page) == (book == "S6")
    assert ("one of the best of 3,886 tried" in page) == (book in ("S1", "S2", "S3", "S4", "S5"))
    assert ("0.22% to 0.87% of each trade" in page) == (book in lt.RULES)
    assert ("The main portfolio." in page) == (book == "Surge")
    for other in ("Equal-weight universe", "Nifty 500"):
        at.session_state["record_against"] = other
        assert not at.run().exception


def test_the_past_table_has_every_portfolio_and_says_why_it_flatters(not_started):
    at = open_record("Surge")
    head, rows = standing_rows(at)
    assert head == ["Portfolio", "Since inception", "CAGR", "Excess return (pp a year)", "Max drawdown"]
    names = [r[0] for r in rows]
    assert names[0] == "Surge portfolio Main" and names[1].startswith("Experiments") and sum("Main" in n for n in names) == 1
    assert [n.split(" ·")[0] for n in names[5:11]] == list(lt.RULES) and names[2:5] == ["Surge weekly rebalance", "Surge with 200-DMA cash filter", "BUY portfolio"] and names[-1] == "Nifty 500 TRI (total return)"
    got = {n.split(" ·")[0]: r for n, r in zip(names, rows)}
    past = lt.load_past()
    a_year = r.summary(past)["CAGR"]
    assert got["S1"][1:4] == [f"{past['S1'].iloc[-1] - 100:+.1f}%", f"{a_year['S1']:+.1f}%", f"{a_year['S1'] - a_year['universe']:+.1f}"]
    page = words(at)
    for caveat in ("A backtest on past prices, not a live record.", "best of 3,886 rules", "S6 comes from a published paper", "only once a year", "0.22% to 0.87%", "The live record starts"):
        assert caveat in page, caveat
    assert "list=S1&amp;record=past" in page and "dummy" not in page.lower()


def test_choosing_live_before_it_starts_shows_no_numbers(not_started):
    for book in ("Surge", "S1"):
        at = open_record(book, record="live")
        page = words(at)
        assert "nothing recorded yet" in page and "Growth of ₹100" not in page and "All paper portfolios" not in page
        at.button_group(key="record_kind").set_value("past").run()
        assert not at.exception and "Growth of ₹100" in words(at)


def test_the_main_tag_is_on_surge_alone():
    assert SITE_JS.count(">Main<") == 1 and "k=='Surge'?'<span class=\"tag\">Main</span>'" in SITE_JS
    assert list(store(_open("Portfolios"))["P"])[0] == "Surge" and page(_open("Surge portfolio"))["route"]["book"] == "Surge"


@pytest.fixture
def started(monkeypatch):
    diary = []
    held, trades, track = c.advance(*c.begin(), market(), pd.Series(100.0, DAYS), NAMES, diary)
    data = c.load() | {"holdings": held, "trades": trades, "track": track, "diary": pd.DataFrame(diary)}
    picks, universe = lt.load()[0], pd.read_csv(lt.ROOT / "universe.csv")
    days = pd.bdate_range(lt.ENTRY, DAYS[-1])
    g = pd.DataFrame(np.linspace(1, 1.1, len(days))[:, None].repeat(len(universe), 1), days, universe["symbol"])
    lists = lt.track(g, universe, picks, pd.Series(100.0, days))
    monkeypatch.setattr(c, "load", lambda: data)
    monkeypatch.setattr(lt, "load", lambda: (picks, lists, g.iloc[-1]))
    buys_not_started(monkeypatch)


@pytest.mark.parametrize("view", ["Home", "Track record", "Surge portfolio", "BUY portfolio", "Live test"])
def test_the_pages_before_and_after_the_first_ranking(view, monkeypatch):
    """Two evenings that come once: nothing is ranked yet, then the first lists are out and nothing is bought."""
    empty = {"first": None, "holdings": None, "trades": None, "track": None, "diary": None}
    surge, buys, picks = c.load() | empty, buy_list.load() | empty, lt.load()[0]
    monkeypatch.setattr(c, "load", lambda: surge)
    monkeypatch.setattr(buy_list, "load", lambda: buys)
    monkeypatch.setattr(lt, "load", lambda: (picks, None, None))
    def told():
        at = _open(view)
        given = store(at)
        assert ("31 Dec 2026" if view == "Track record" else "31 December 2026") in words(at)
        assert all(p["live"] is None and not p["done"] for p in given["P"].values()) and "have not started" in given["w"]["live"] and not given["w"]["sales"]
        assert not any(r["sg"] or r["buy"] for r in given["rows"]) and "Surge" not in " ".join(given["w"]["h"])
    told()
    surge |= dict(zip(("holdings", "trades", "track"), c.begin())) | {"first": surge["scores"]}
    buys |= dict(zip(("holdings", "trades", "track"), buy_list.begin()))
    buys["first"] = surge["scores"].set_index("symbol").assign(rs=90.0, buy=True)
    told()


def test_the_page_once_the_record_has_begun(started):
    for book in ("Surge", "Surge weekly", "Half cash", "S1", "S6"):
        at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
        at.query_params["view"], at.query_params["list"] = "Track record", book
        at.run()
        assert not at.exception
        page = " ".join(m.value for m in at.markdown)
        assert "Contribution to return</h2>" in page and "This is a backtest on past prices" not in page
        assert at.button_group(key="record_book").value == book
        assert at.button_group(key="record_kind").value == "live" and "How it is recorded" in page and "Live against backtest" in page
        assert ("Against random portfolios" in page) == (book in lt.RULES)
        head, rows = standing_rows(at)
        assert head == ["Portfolio", "1 day", "1 week", "MTD", "3 months", "Since inception", "Excess return (pp)", "Max drawdown"]
        assert rows[0][0] == "Surge portfolio Main" and len([x for x in rows if len(x) > 1]) == 12
        past = open_record(book, record="past")
        assert "This is a backtest on past prices" in words(past) and "Against random portfolios" not in words(past) and "The live record starts" not in words(past)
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
    monkeypatch.setattr(job, "closes", lambda names, start, last: prices.loc[start:last].copy())
    monkeypatch.setattr(job, "index_close", lambda: prices["NIFTY_500"])
    monkeypatch.setattr(job, "renamed", lambda symbols, members=(): {})
    monkeypatch.setattr(c, "load", lambda root=tmp_path, load=c.load: load(root))
    monkeypatch.setattr(job, "pd", _Clock("2026-12-30"))
    job.main()
    assert [f.name for f in tmp_path.iterdir()] == ["members.csv"]      # the ranking close is not out yet
    monkeypatch.setattr(job, "pd", _Clock("2026-12-31"))
    job.main()
    first = (tmp_path / "first_list.csv").read_bytes()
    assert len(c.load(tmp_path)["track"]) == 1 and not (tmp_path / "diary.csv").exists()
    swapped = c.load(tmp_path)["first"].assign(score=lambda t: t["score"].iloc[::-1].to_numpy())
    swapped.to_csv(tmp_path / "first_list.csv", index=False)            # a list that is not what the prices now say
    monkeypatch.setattr(job, "pd", _Clock("2027-01-01"))
    with pytest.raises(SystemExit, match="not the published list"):
        job.main()
    assert len(c.load(tmp_path)["track"]) == 1 and not (tmp_path / "diary.csv").exists()
    (tmp_path / "first_list.csv").write_bytes(first)
    saved = ""
    for evening in ("2027-01-01", "2027-01-02", "2027-01-02", "2027-01-08"):
        monkeypatch.setattr(job, "pd", _Clock(evening))
        job.main()
        text = (tmp_path / "diary.csv").read_text()
        assert text.startswith(saved)
        saved = text
    data = c.load(tmp_path)
    assert list(data["track"].index[1:]) == list(pd.bdate_range("2026-12-31", "2027-01-07"))
    assert (tmp_path / "first_list.csv").read_bytes() == first
    assert not data["diary"].duplicated(["date", "book", "symbol"]).any() and data["diary"]["date"].nunique() == 6
    assert c.earned(data["diary"], "monthly").sum() == pytest.approx(data["track"]["monthly"].iloc[-1] - 100, abs=1e-3)


class _Clock:
    """pandas, with the evening's time as now."""
    def __init__(self, day):
        self.Timestamp = type("Timestamp", (), {"now": staticmethod(lambda tz=None: pd.Timestamp(f"{day} 18:52", tz=tz))})

    def __getattr__(self, name):
        return getattr(pd, name)
