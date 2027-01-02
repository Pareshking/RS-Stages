"""The BUY portfolio: the site's own labels, hand-checkable trades, a record that is only added to, and its pages."""
import importlib.util
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from rs_stages import buy_list as b
from rs_stages import climb
from rs_stages.actions import action_for
from rs_stages.screener import analyze_universe
from tests.pages import store
from tests.test_record import _Clock, standing_rows, words
from tests.test_streamlit_navigation import ENTRYPOINT, _open

DAYS = pd.bdate_range("2026-12-01", "2027-02-26")
NAMES = [f"A{i:02d}" for i in range(30)]
FRIDAY = pd.Timestamp("2027-01-08")


def market():
    """A00 rises fastest, A29 slowest."""
    return pd.DataFrame(100 + np.arange(len(DAYS))[:, None] * (30 - np.arange(30)) * 0.02, DAYS, NAMES)


def table(**rs):
    """A00 strongest; all but the last five are BUY. `rs` overrides one stock's RS, and takes away its BUY below 80."""
    t = pd.DataFrame({"blend": np.arange(30, 0, -1.0), "rs": [*[90.0] * 25, *[60.0] * 5]}, pd.Index(NAMES, name="symbol"))
    for name, value in rs.items():
        t.loc[name, "rs"] = value
    return t.assign(buy=t["rs"] >= 80)


def run(close, upto, choose=lambda day: table(), state=None, diary=None):
    return b.advance(*(state or b.begin()), close[:upto], pd.Series(100.0, close.index), NAMES, choose, diary)


def test_the_labels_are_the_ones_the_site_publishes():
    rng, days = np.random.default_rng(3), pd.bdate_range("2025-01-01", periods=420)
    close = pd.DataFrame(100 * np.exp(rng.normal(0.0008, .02, (420, 24)).cumsum(0)), days, NAMES[:24])
    close.iloc[:300, 0] = np.nan                                    # too short for RS
    got = b.signals(close, NAMES[:24], days[-1])
    bars = {s: pd.DataFrame({k: close[s].dropna() for k in ("Open", "High", "Low", "Close")}).assign(Volume=1e5) for s in close}
    site = analyze_universe({s: SimpleNamespace(data=d, latest_completed_session=days[-1]) for s, d in bars.items()})
    site["Action"] = [action_for(r) for _, r in site.iterrows()]
    assert set(got.index[got["buy"]]) == set(site.index[site["Action"].isin(["BUY", "BUY★"])]) != set()
    assert got["rs"].to_dict() == site["RS_Score"].dropna().to_dict() and NAMES[0] not in got.index


def test_labels_use_nothing_after_their_day():
    days = pd.bdate_range("2025-01-01", periods=420)
    close = pd.DataFrame(100 * np.exp(np.random.default_rng(3).normal(0.0008, .02, (420, 24)).cumsum(0)), days, NAMES[:24])
    later = close.copy()
    later.iloc[401:] *= 5
    pd.testing.assert_frame_equal(b.signals(close, NAMES[:24], days[400]), b.signals(later, NAMES[:24], days[400]))


def test_the_first_twenty_are_bought_at_the_next_close():
    held, trades, track = run(market(), "2026-12-31")
    mine = held[held.symbol != b.CASH]
    assert list(mine.symbol) == NAMES[:20] and (mine.bought == pd.Timestamp("2026-12-31")).all() and mine.value.nunique() == 1
    assert track.loc["2026-12-31", ["buy", "all"]].tolist() == pytest.approx([100 / 1.0015] * 2) and trades.empty


def test_a_stock_is_sold_below_50_and_only_after_the_week_ends():
    weak = lambda day: table(A03=49 if day == FRIDAY else 90, A04=50 if day == FRIDAY else 90)  # noqa: E731
    assert run(market(), FRIDAY, weak)[1].empty
    held, trades, _ = run(market(), "2027-01-11", weak)
    close = market()
    assert trades.symbol.tolist() == ["A03"] and trades.sold.iloc[0] == pd.Timestamp("2027-01-11")
    assert trades.gain.iloc[0] == pytest.approx(close.at[pd.Timestamp("2027-01-11"), "A03"] / close.at[pd.Timestamp("2026-12-31"), "A03"] * .9985 / 1.0015 - 1)
    assert {"A04", "A20"} <= set(held.symbol) and "A21" not in set(held.symbol)            # at 50 it stays; the next BUY takes the place


def test_a_stock_no_longer_ranked_is_sold_and_places_stay_empty_without_buys():
    choose = lambda day: table().drop("A00").assign(buy=False) if day > b.START else table()  # noqa: E731
    held, trades, _ = run(market(), "2027-01-11", choose)
    assert trades.symbol.tolist() == ["A00"] and (held.symbol != b.CASH).sum() == 19 and held[held.symbol == b.CASH].value.iloc[0] > 4.9


def test_one_run_or_many_give_the_same_record_and_the_diary_adds_up():
    choose = lambda day: table(A03=40, A07=30) if day >= FRIDAY else table()  # noqa: E731
    whole = run(market(), DAYS[-1], choose, diary=(diary := []))
    state = None
    for upto in ("2026-12-30", "2026-12-31", "2027-01-08", "2027-01-11", "2027-01-11", DAYS[-1]):
        state = run(market(), upto, choose, state)
    for one, many in zip(whole, state):
        pd.testing.assert_frame_equal(one, many, check_freq=False)
    held, _, track = whole
    assert held.value.sum() == pytest.approx(track.buy.iloc[-1])
    moved = pd.DataFrame(diary).groupby("date")["gain"].sum()
    assert moved.to_numpy() == pytest.approx(track.buy.diff().dropna().to_numpy())


def test_a_corrected_split_heals_itself():
    close = market()
    state = run(close, "2027-01-05")
    fixed = close.copy()
    fixed["A00"] /= 2
    assert run(fixed, "2027-01-06", state=state)[2].buy.iloc[-1] == pytest.approx(run(close, "2027-01-06")[2].buy.iloc[-1])


def _job(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("buy_list_update", b.ROOT.parent / "scripts" / "buy_list_update.py")
    job = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(job)
    days = pd.bdate_range("2025-06-02", "2027-02-12")
    prices = pd.DataFrame(100 * np.exp(np.random.default_rng(5).normal(0.001, .015, (len(days), 30)).cumsum(0)), days, NAMES).assign(NIFTY_500=100.0)
    pd.DataFrame({"Symbol": NAMES}).to_csv(tmp_path / "members.csv", index=False)
    monkeypatch.setattr(b, "ROOT", tmp_path)
    monkeypatch.setattr(job, "UNIVERSE", tmp_path / "members.csv")
    monkeypatch.setattr(job, "closes", lambda names, start, last: prices.loc[start:last].copy())
    monkeypatch.setattr(job, "index_close", lambda: prices["NIFTY_500"])
    monkeypatch.setattr(job, "renamed", lambda symbols, members=(): {})
    monkeypatch.setattr(b, "load", lambda root=tmp_path, load=b.load: load(root))
    return job


def test_the_daily_job_keeps_the_first_list_and_only_adds(tmp_path, monkeypatch):
    job = _job(tmp_path, monkeypatch)
    monkeypatch.setattr(job, "pd", _Clock("2026-12-30"))
    job.main()
    assert not (tmp_path / "first_list.csv").exists() and not (tmp_path / "track.csv").exists()          # its close is not out yet
    monkeypatch.setattr(job, "pd", _Clock("2026-12-31"))
    job.main()
    fixed = (tmp_path / "first_list.csv").read_bytes()
    saved = (tmp_path / "track.csv").read_text()
    assert len(b.load(tmp_path)["track"]) == 1 and not (tmp_path / "diary.csv").exists()
    for morning in ("2026-12-31", "2027-01-01", "2027-01-01", "2027-01-06", "2027-01-20"):
        monkeypatch.setattr(job, "pd", _Clock(morning))
        job.main()
        text = (tmp_path / "track.csv").read_text()
        assert text.startswith(saved) and (tmp_path / "first_list.csv").read_bytes() == fixed
        saved = text
    data = b.load(tmp_path)
    assert list(data["track"].index) == list(pd.bdate_range("2026-12-30", "2027-01-19"))
    assert data["diary"]["gain"].sum() == pytest.approx(data["track"]["buy"].iloc[-1] - 100, abs=1e-3)


def first_list():
    """A first list with real symbols, as the job would save it. The labels are made up, so tomorrow's data cannot change the test."""
    t = pd.read_csv(b.ROOT.parent / "data" / "latest_research.csv").sort_values("RS_Blend", ascending=False).set_index("Symbol")
    return pd.DataFrame({"blend": t["RS_Blend"], "rs": np.linspace(99, 1, len(t)), "buy": np.arange(len(t)) < 40}).rename_axis("symbol")


def ranked_surge(monkeypatch):
    """Surge ranked for the first time and not bought yet."""
    held, trades, track = climb.begin()
    data = climb.load()
    data |= {"first": data["scores"], "holdings": held, "trades": trades, "track": track, "diary": None}
    monkeypatch.setattr(climb, "load", lambda: data)


def test_the_page_before_the_first_purchase(monkeypatch):
    ranked_surge(monkeypatch)
    held, trades, track = b.begin()
    data = b.load() | {"first": first_list(), "holdings": held, "trades": trades, "track": track, "diary": None}
    monkeypatch.setattr(b, "load", lambda: data)
    mine = store(_open("BUY portfolio"))["P"]["BUY list"]
    assert mine["live"] is None and not mine["hold"] and not mine["done"] and mine["past"]["how"]        # a backtest, and how its rule was chosen


@pytest.fixture
def started(monkeypatch):
    ranked_surge(monkeypatch)
    first = first_list()
    names = list(first.index[:60])
    close = pd.DataFrame(100 + np.arange(len(DAYS))[:, None] * np.linspace(1, -.5, 60), DAYS, names)
    choose = lambda day: first if day == b.START else first.assign(rs=first["rs"].where(first.index != names[0], 40), buy=first["buy"] & (first.index != names[0]))  # noqa: E731
    held, trades, track = b.advance(*b.begin(), close, pd.Series(np.linspace(100, 104, len(DAYS)), DAYS), names, choose, diary := [])
    data = b.load() | {"first": first, "holdings": held, "trades": trades, "track": track, "diary": pd.DataFrame(diary)}
    monkeypatch.setattr(b, "load", lambda: data)


def test_the_pages_once_it_has_begun(started):
    mine = store(_open("BUY portfolio"))["P"]["BUY list"]
    how = " ".join(mine["how"])
    assert len(mine["hold"]) == 20 and len(mine["done"]) == 1 and mine["done"][0][3] > 0 and ("Next check" in how or "last close is in" in how)
    at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
    at.query_params["view"], at.query_params["list"] = "Track record", "BUY list"
    at.run()
    assert not at.exception and at.button_group(key="record_book").value == "BUY list"
    page = words(at)
    assert "since 31 Dec 2026" in page and "An experiment, for comparison only." in page and "Contribution to return</h2>" in page and "Closed trades</h2>" in page
    rows = standing_rows(at)[1]
    assert any(r[0].startswith("BUY portfolio") for r in rows)
    past = AppTest.from_file(ENTRYPOINT, default_timeout=30)
    past.query_params["view"], past.query_params["list"], past.query_params["record"] = "Track record", "BUY list", "past"
    past.run()
    assert not past.exception and "chosen on 2010 to 2020" in words(past) and "This one is then checked every week" in words(past)
    assert climb.load()["track"] is not None
