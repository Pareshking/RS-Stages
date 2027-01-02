"""The faults the expert audit of 1 Jan 2027 found, so none comes back."""
import numpy as np
import pandas as pd
import pytest

from rs_stages import climb
from rs_stages.ui import books as books_
from rs_stages.ui import site
from scripts import data_checks as c
from tests.pages import page
from tests.test_audit_2026_12_31 import books, found  # noqa: F401
from tests.test_climb import DAYS, NAMES
from tests.test_streamlit_navigation import _open

D = pd.Timestamp


# --- the site --------------------------------------------------------------------

@pytest.mark.parametrize("typed", ["cupid", "CUPID "])
def test_a_symbol_opens_its_stock_however_it_is_typed(typed):
    shown = page(_open("Stock", symbol=typed))
    assert shown["route"]["symbol"] == shown["detail"]["s"] == "CUPID" and len(shown["detail"]["authors"]) == 3


class Panel:
    def __init__(self, history):
        self.history = history

    def series(self, symbol):
        return self.history


@pytest.mark.parametrize("since, told", [(0, True), (1, True), (62, True), (63, False)])
def test_a_sudden_fall_stays_on_the_page_for_63_sessions(since, told):
    close = [100.0] * 100 + [90.0, 80.0] + [80.0] * since                                   # exactly -20%
    days = pd.bdate_range("2026-01-01", periods=len(close))
    panel = Panel(pd.Series(close, days))
    said, means = site.sudden_fall("X", "HOLD", panel)
    assert bool(said) is bool(means) is told and (not told or books_.fmt_date(days[101]) in said) and site.sudden_fall("X", "SELL", panel) == ("", "")


def test_only_whole_months_are_counted():
    track = pd.DataFrame({"a": 1.0}, index=pd.bdate_range("2026-12-31", "2027-02-10"))
    assert books_.finished_months(track).index[-1] == D("2027-01-29")
    assert len(books_.finished_months(track[:"2027-01-29"])) == len(track[:"2027-01-29"])      # January's last session
    assert len(books_.finished_months(track["2027-01-01":"2027-01-15"])) == 0


def test_the_next_check_is_not_promised_for_a_week_that_is_over():
    assert books_.next_check(D("2026-12-31")).startswith("Next check") and "close is in" in books_.next_check(D("2027-01-01"))
    assert "close is in" in books_.next_check(D("2027-03-25")) or D("2027-03-26") not in climb._closed()         # Good Friday


# --- the nightly checks: no false alarm --------------------------------------------

def test_a_price_corrected_after_a_sale_is_only_worth_a_look(books):  # noqa: F811
    trades = books["trades"][books["trades"]["sold"] < books["track"].index[-1]]
    close = books["past"].copy()
    sale = trades.iloc[0]
    close.loc[sale["sold"], sale["symbol"]] *= 0.95
    assert c.check_gains(trades, close, climb.COST, "Surge", {books["track"].index[-1]}, look := []) == [] and sale["symbol"] in look[0]
    assert c.check_gains(trades, close, climb.COST, "Surge", {sale["sold"]}, [])


def test_a_suspended_stock_is_only_worth_a_look():
    days = pd.bdate_range("2026-12-01", periods=5)
    close = np.array([[1.0, 5], [2, 5], [3, 5], [4, 5], [5, np.nan]])
    now = pd.DataFrame({"Symbol": ["A", "B"], "Close": [5.0, 5.0], "Date": [days[4], days[3]]})
    assert c.check_panel(days, ["A", "B"], close, now, days[4])[0] == []
    now["Close"] = [5.0, 6.0]
    close[4, 1] = 5
    assert "B" in c.check_panel(days, ["A", "B"], close, now, days[4])[0][0]


@pytest.mark.parametrize("session, week, fine", [
    ("2027-01-08", "2027-01-08", True), ("2027-01-08", "2027-01-01", False),                # a Friday: this week's
    ("2027-01-06", "2027-01-01", True), ("2027-01-06", "2027-01-06", False),                # a Wednesday: last week's
    ("2027-01-07", "2027-01-07", True), ("2027-01-07", "2027-01-01", True)])                # Friday the 8th a holiday: either
def test_the_scores_must_be_of_the_last_finished_week(monkeypatch, session, week, fine):
    days = pd.bdate_range("2025-01-01", session)
    close = pd.DataFrame(100 * np.exp(np.random.default_rng(1).normal(.002, .02, (len(days), 30))).cumprod(0) / 100, days, [f"S{i:02}" for i in range(30)])
    if session == "2027-01-07":
        monkeypatch.setattr(climb, "_closed", lambda: pd.DatetimeIndex(["2027-01-08"]))
    table = climb.scores(close, D(week)).rename_axis("symbol").reset_index().dropna(subset="score").round(4)
    table.insert(0, "week", week)
    wrong, look = c.check_scores(table, close, list(close), D(session))
    assert (wrong == [] and look == []) is fine
    if fine:
        assert c.check_scores(table.assign(score=table["score"] + .1), close, list(close), D(session))[0]


# --- the nightly checks: nothing missed ----------------------------------------------

def test_a_wrong_choice_on_an_earlier_new_day_is_found(books):  # noqa: F811
    diary, days = books["diary"], books["track"].index[1:]
    sales = books["trades"]
    day = sales["sold"].iloc[0]
    book = sales["book"].iloc[0]
    bought = diary[(diary["date"] == day) & (diary["book"] == book) & ~diary["symbol"].str.startswith("(")]
    before = c.holdings_on(diary, book, days[days.get_loc(day) - 1])
    new = bought[~bought["symbol"].isin(before)].index[0]
    spare = next(s for s in NAMES if s not in set(bought["symbol"]) | before)
    wrong = diary.assign(symbol=diary["symbol"].where(~((diary["symbol"] == diary.at[new, "symbol"]) & (diary["book"] == book) & (diary["date"] >= day)), spare))
    assert spare in found(books, diary=wrong, fresh=list(days)) or "instead of" in found(books, diary=wrong, fresh=list(days))


def test_blanks_double_sales_and_missing_books_are_found(books):  # noqa: F811
    trades, held, track = books["trades"], books["held"], books["track"]
    assert "empty values" in found(books, held=held.assign(value=held["value"].where(held.index != 2)))
    assert "written twice" in found(books, trades=pd.concat([trades, trades.iloc[:1]], ignore_index=True))
    assert "no holdings for" in found(books, held=held[held["book"] != climb.HALF])
    assert "not in the record" in found(books, held=held.assign(bought=held["bought"].where(held.index != 0, D("2026-12-25"))))
    assert "'nifty500' should be" in found(books, track=track.assign(nifty500=track["nifty500"] + np.where(track.index == track.index[3], 1, 0)), fresh=list(track.index[1:]))


def test_an_action_that_does_not_follow_from_its_row_is_found():
    now = pd.read_csv(c.ROOT / "data" / "latest_research.csv")
    past = pd.DataFrame(100.0, DAYS, NAMES)
    assert c.check_labels(now, past, DAYS[-1]) == []
    first = now["Symbol"].iloc[0]
    other = "SELL" if now["Action"].iloc[0] != "SELL" else "BUY"
    assert first in c.check_labels(now.assign(Action=now["Action"].where(now.index != 0, other)), past, DAYS[-1])[0]


def test_an_index_with_dividends_that_leaves_the_index_is_found():
    days = pd.bdate_range("2026-12-01", periods=20)
    index = pd.Series(100 * 1.001 ** np.arange(20), days)
    assert c.check_tri(index * 1.3, index) == []
    assert "2026-12-21" in c.check_tri(index * np.where(days >= "2026-12-21", 1.31, 1.3), index)[0]


def test_an_index_list_renewed_after_the_update_is_only_worth_a_look():
    file = "Company Name,Industry,Symbol\na,x,A\nb,x,{}\nd,x,DUMMYAB\n"
    old, new = c.members(file.format("B")), c.members(file.format("C"))
    assert old == ["A", "B"] and c.check_list(old, old) == []
    assert "Joined: C. Left: B." in c.check_list(old, new)[0]
