"""Clean Climb: hand-checkable scores, review dates, trading arithmetic and an append-only record."""
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from rs_stages import climb as c
from tests.test_streamlit_navigation import ENTRYPOINT

DAYS = pd.bdate_range("2025-06-02", "2027-02-12")
NAMES = [f"A{i:02d}" for i in range(30)]


def market() -> pd.DataFrame:
    """A00 climbs fastest, A29 slowest, all in straight lines."""
    t = np.arange(len(DAYS))[:, None]
    return pd.DataFrame(100 + t * (30 - np.arange(30)) * 0.02, DAYS, NAMES)


def run(close, upto, state=None):
    held, trades, track = state or c.begin()
    return c.advance(held, trades, track, close[:upto], pd.Series(100.0, close.index), NAMES)


def test_score_by_hand():
    fridays = pd.date_range("2025-12-26", periods=53, freq="7D")
    steps = np.r_[0, np.tile([3.0, -1.0], 26)]                       # up 52 in all, having walked 104
    x = c.scores(pd.DataFrame({"X": 100 + steps.cumsum(), "DOWN": 200 - np.arange(53.0)}, fridays), fridays[-1])
    assert x.at["X", "gain"] == pytest.approx(0.52) and x.at["X", "straight"] == pytest.approx(0.5)
    assert x.at["X", "score"] == pytest.approx(0.26) and x.at["DOWN", "score"] == 0


def test_score_uses_nothing_after_its_day_and_needs_a_full_year():
    close = market()
    close.loc[:"2026-03-02", "A05"] = np.nan
    day = pd.Timestamp("2026-12-24")
    changed = close.copy()
    changed.loc[changed.index > day] *= 5
    pd.testing.assert_frame_equal(c.scores(close, day), c.scores(changed, day))
    assert np.isnan(c.scores(close, day).at["A05", "score"])


def test_groups_at_their_edges():
    assert [c.zone(v) for v in (0.2501, 0.25, 0.15, 0.1499, 0.05, 0.0499, 0)] == [
        "Strong surge", "Steady surge", "Steady surge", "Weak surge", "Weak surge", "No surge", "No surge"]


def test_review_weeks():
    assert c.is_month_end_week(pd.Timestamp("2026-12-24"))           # Friday the 25th was a holiday
    assert not c.is_month_end_week(pd.Timestamp("2026-12-31"))
    assert c.next_review(pd.Timestamp("2026-12-28")) == pd.Timestamp("2027-01-29")


def test_first_purchase_is_the_next_close_and_costs_are_paid():
    held, trades, track = run(market(), "2026-12-28")
    mine = held[(held.book == "monthly") & (held.symbol != c.CASH)]
    assert sorted(mine.symbol) == NAMES[:20] and (mine.bought == pd.Timestamp("2026-12-28")).all()
    assert (held[held.book == "all"].symbol != c.CASH).sum() == 30
    assert track.loc["2026-12-28", "monthly"] == pytest.approx(100 / 1.0015) and trades.empty


def test_monthly_waits_for_its_review_and_weekly_does_not():
    close = market()
    close.loc["2027-01-04":, "A00"] = 60.0
    held, trades, _ = run(close, "2027-01-28")
    assert "A00" in set(held[held.book == "monthly"].symbol)
    assert trades[trades.symbol == "A00"].book.tolist() == ["weekly"] and trades.sold.iloc[0] == pd.Timestamp("2027-01-11")
    held, trades, _ = run(close, "2027-02-01")
    out = trades[(trades.book == "monthly") & (trades.symbol == "A00")].iloc[0]
    assert out.sold == pd.Timestamp("2027-02-01")
    assert out.gain == pytest.approx(60 / close.at[pd.Timestamp("2026-12-28"), "A00"] * 0.9985 / 1.0015 - 1)
    assert "A20" in set(held[held.book == "monthly"].symbol)         # the next in line takes the place


def test_one_run_or_many_give_the_same_record_and_recorded_days_never_change():
    close = market()
    whole = run(close, DAYS[-1])
    state = None
    for upto in ("2026-12-28", "2027-01-05", "2027-01-05", "2027-01-29", "2027-02-01", DAYS[-1]):
        state = run(close, upto, state)
    pd.testing.assert_frame_equal(state[2], whole[2], check_freq=False)
    changed = close * 2
    after = run(changed, DAYS[-1], run(close, "2027-01-05"))
    pd.testing.assert_frame_equal(after[2][:"2027-01-05"], whole[2][:"2027-01-05"], check_freq=False)


def test_the_small_book_never_holds_a_large_company_and_surge_still_may():
    held, trades, track = c.begin()
    held, trades, track = c.advance(held, trades, track, market()[:"2026-12-28"], pd.Series(100.0, DAYS), NAMES, large=frozenset({"A00", "A03", "NOT LISTED"}))
    names = {b: set(held[(held.book == b) & (held.symbol != c.CASH)].symbol) for b in ("monthly", "small")}
    assert names["monthly"] == set(NAMES[:20]) and names["small"] == set(NAMES[:22]) - {"A00", "A03"}


def test_half_the_money_leaves_after_a_weak_week_and_returns_after_a_strong_one():
    close, index = market(), pd.Series(100.0, DAYS)
    index.iloc[:] = np.linspace(100, 140, len(DAYS))
    index["2027-01-06":"2027-01-19"] = 50.0                          # a Wednesday to a Tuesday two weeks later
    def at(day):
        held, _, track = c.begin()
        held, _, track = c.advance(held, pd.DataFrame(), track, close[:day], index, NAMES)
        return held[held.book == c.HALF].set_index("symbol")["value"], track
    value, track = at("2027-01-08")
    assert list(value.index) == [c.FUND] and np.allclose(track["half"], track["monthly"])       # the week is not over
    value, track = at("2027-01-11")
    whole = track.at[pd.Timestamp("2027-01-11"), "monthly"]
    assert value[c.FUND] == pytest.approx(whole / 2) and value[c.CASH] == pytest.approx(whole / 2 * (1 - c.COST))
    value, track = at("2027-01-22")
    assert c.CASH in value.index                                     # strong since Wednesday, but the week has not ended
    value, track = at("2027-01-25")
    assert list(value.index) == [c.FUND] and track["half"].iloc[-1] == pytest.approx(value[c.FUND])


def test_half_uses_nothing_after_its_day():
    index = pd.Series(np.linspace(100, 140, len(DAYS)), DAYS)
    later = index.copy()
    later["2027-01-11":] = 1.0
    pd.testing.assert_series_equal(c.weak(index)[:"2027-01-08"], c.weak(later)[:"2027-01-08"])


def test_a_split_corrected_late_heals():
    close = market()
    late = close.copy()
    late.loc["2027-01-06", "A03"] /= 2                               # the provider shows the split a day before fixing history
    state = run(late, "2027-01-06")
    fixed = close.copy()
    fixed["A03"] /= 2
    assert run(fixed, "2027-01-08", state)[2]["monthly"].iloc[-1] == pytest.approx(run(close, "2027-01-08")[2]["monthly"].iloc[-1])


def test_new_listings_do_not_make_old_days_incomplete_but_a_thin_day_is_skipped():
    close = market()
    close.loc[:"2026-10-01", NAMES[20:]] = np.nan
    assert len(c.complete(close, NAMES)) == len(close)
    close.loc["2026-12-29", NAMES[:5]] = np.nan
    assert pd.Timestamp("2026-12-29") not in run(close, "2026-12-30")[2].index


def test_portfolio_page_after_it_has_started(tmp_path, monkeypatch):
    held, trades, track = run(market(), DAYS[-1])
    trades = pd.DataFrame([dict(book="monthly", symbol="A29", bought=DAYS[-30], sold=DAYS[-1], gain=0.1)])
    table = c.scores(market(), pd.Timestamp("2027-02-05")).sort_values("score", ascending=False).assign(week="2027-02-05", score_before=0.1)
    table.rename_axis("symbol").to_csv(tmp_path / "scores.csv")
    held.to_csv(tmp_path / "holdings.csv", index=False); trades.to_csv(tmp_path / "trades.csv", index=False); track.to_csv(tmp_path / "track.csv")
    data = c.load(tmp_path)
    monkeypatch.setattr(c, "load", lambda: data)
    at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
    at.query_params["view"] = "Surge portfolio"
    at.run()
    assert not at.exception
    page = " ".join(m.value for m in at.markdown)
    assert "Holding now" in page and "Sold" in page and "26 Feb 2027" in page


def test_the_daily_job_reads_enough_prices_for_a_settled_average():
    from scripts import climb_update
    days = climb_update.HISTORY / 7 * 5 * 0.96                       # sessions, less holidays
    assert (1 - 2 / (c.TREND + 1)) ** days < 0.001                   # what the first price still weighs in the 200-day average


def test_the_large_list_must_be_about_100_companies(monkeypatch):
    import io
    from rs_stages import prices
    lists = iter(["Symbol\n" + "\n".join(f"{a}{i}" for i in range(50)) for a in "XY"])
    monkeypatch.setattr(prices, "fetch", lambda url: io.StringIO(next(lists)))
    assert len(prices.large_companies()) == 100
    monkeypatch.setattr(prices, "fetch", lambda url: io.StringIO("Symbol\nX1\n"))
    with pytest.raises(SystemExit):
        prices.large_companies()
