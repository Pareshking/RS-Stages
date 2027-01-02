"""The faults the expert audit of 31 Dec 2026 found, so none comes back."""
import numpy as np
import pandas as pd
import pytest

from rs_stages import climb, live_test, signal_card
from rs_stages.ui import components as ui
from scripts import data_checks as c
from tests.pages import SITE_JS, page, store, words
from tests.test_climb import DAYS, NAMES, market
from tests.test_streamlit_navigation import _open

COVERED = set(pd.read_csv(climb.ROOT.parent / "data" / "latest_research.csv")["Symbol"])


# --- links to stocks without a page --------------------------------------------

def test_a_stock_outside_the_index_says_so_and_never_opens_another():
    at = _open("Stock", symbol="NOSUCHCO")
    shown = page(at)["detail"]
    assert shown["missing"][0] == "NOSUCHCO is not covered here" and "authors" not in shown
    assert at.query_params["symbol"] == ["NOSUCHCO"] or at.query_params["symbol"] == "NOSUCHCO"
    assert "missing" not in page(_open("Stock", symbol="<b>x</b>"))["detail"]            # only what can be a symbol is repeated


def test_live_test_links_only_stocks_that_have_a_page():
    given = store(_open("Live test"))
    picks = set(pd.read_csv(live_test.ROOT / "picks.csv")["symbol"])
    assert picks - COVERED and {h[0] for k in live_test.RULES for h in given["P"][k]["hold"]} == picks
    assert {r["s"] for r in given["rows"]} == COVERED and "${x?link(x):esc(h[0])}" in SITE_JS    # x: the stock's row, if it has one


def test_symbols_without_a_page_are_written_without_a_link():
    assert "href" not in ui.symbol_cell("X", "X Ltd", False) and "X Ltd" in ui.symbol_cell("X", "X Ltd", False)


# --- a fast fall under a strong label ------------------------------------------

def test_a_sudden_fall_is_said_beside_a_strong_label():
    assert "fell 48% in two sessions" in signal_card.sudden_fall_note(-47.8, "HOLD")
    assert signal_card.sudden_fall_note(-20.0, "BUY") and not signal_card.sudden_fall_note(-19.9, "BUY")
    assert not signal_card.sudden_fall_note(-50, "SELL") and not signal_card.sudden_fall_note(np.nan, "HOLD") and not signal_card.sudden_fall_note(50, "HOLD")


# --- the evening of the purchase ------------------------------------------------

@pytest.fixture
def evening(monkeypatch):
    """Every portfolio on the day it was bought: costs, and no price move yet."""
    close = market()
    diary = []
    held, trades, track = climb.advance(*climb.begin(), close[:climb.START + pd.offsets.BDay()], pd.Series(100.0, close.index), NAMES, diary)
    data = climb.load() | {"holdings": held, "trades": trades, "track": track, "diary": pd.DataFrame(diary)}
    picks, live, grown = live_test.load()
    monkeypatch.setattr(climb, "load", lambda: data)
    monkeypatch.setattr(live_test, "load", lambda: (picks, live.iloc[:1], grown * 0 + 1))


def test_costs_alone_are_not_shown_as_results(evening):
    record = words(_open("Track record", record="live", list="S1"))
    assert "0 of 1" not in record and "below that range" not in record and "Against random portfolios" not in record and "only trading costs so far" in record
    assert "0 sessions since the purchase" in record and "Nothing yet: no price has moved since the purchase" in record
    given = store(_open("Live test"))
    for name in ("Surge", "S1"):
        live = given["P"][name]["live"]
        assert live["days"] == 0 and live["r"] < 0 and live["dr"] is None and "rank" not in live and "dd" not in live and not given["P"][name].get("band")
    assert "only trading costs so far" in given["w"]["livesub"] and "only trading costs so far" in given["w"]["surge"][1]
    assert given["w"]["live"] == "Surge has just been bought." and "Surge" not in given["w"]["h"][1]


def test_the_score_rank_says_which_week_it_is_from():
    assert "scores today" not in words(_open("Surge portfolio"))


# --- purchases and sales --------------------------------------------------------

@pytest.fixture
def books():
    """Surge run over made-up prices that reshuffle the order, as the nightly job would save it."""
    close = pd.DataFrame(100 * np.exp(np.random.default_rng(3).normal(.001, .02, (len(DAYS), len(NAMES))).cumsum(0)), DAYS, NAMES)
    index = pd.Series(100.0 + np.arange(len(DAYS)), DAYS)
    first = climb.scores(close, climb.START).reindex(NAMES).sort_values("score", ascending=False).rename_axis("symbol")
    held, trades, track = climb.advance(*climb.begin(), close, index, NAMES, diary := [])
    return dict(held=held, track=track, diary=pd.DataFrame(diary), trades=trades, first=first, past=close, index=index, listed=NAMES)


def found(books, **changed):
    return " ".join(c.check_portfolio("Surge", **(books | changed)))


def test_honest_trades_pass(books):
    assert len(books["trades"]) and found(books) == ""


def test_planted_trading_faults_are_found(books):
    diary, track, trades = books["diary"], books["track"], books["trades"]
    day = track.index[1]
    mine = diary.index[(diary["date"] == day) & (diary["book"] == "weekly") & ~diary["symbol"].str.startswith("(")]
    assert "instead of" in found(books, diary=diary.assign(symbol=diary["symbol"].where(diary.index != mine[0], "WRONG")))
    assert "trading costs should be" in found(books, diary=diary.assign(gain=diary["gain"].where(diary["symbol"] != climb.COSTS, 0)))
    assert "not equal parts" in found(books, diary=diary.assign(value=diary["value"] + np.where(diary.index == mine[0], 1, 0) - np.where(diary.index == mine[1], 1, 0)))
    assert "every recorded day" in found(books, diary=diary.iloc[:0])
    assert "trades file differ" in found(books, trades=trades.iloc[:0])
    assert "closed trades does not match" in found(books, trades=trades.assign(gain=trades["gain"] + .01), fresh=list(track.index[1:]))
    assert "'half' should be" in found(books, track=track.assign(half=track["half"] + .1))
    assert "'nifty500' should be" in found(books, track=track.assign(nifty500=track["nifty500"] + .1))
    assert "not for trading" in " ".join(c.check_trades(diary, trades, books["held"], track, {b: {day} for b in ("monthly", "weekly")}, climb.COST, "Surge"))


def test_a_price_corrected_after_it_was_recorded_is_only_worth_a_look():
    day, eve = DAYS[-1], DAYS[-2]
    held = pd.DataFrame({"book": "monthly", "symbol": ["A"], "bought": eve, "amount": 50.0, "value": 55.0})
    track = pd.DataFrame({"monthly": [50.0, 55.0]}, index=[eve, day])
    diary = pd.DataFrame({"date": [day], "book": "monthly", "symbol": "A", "value": 55.0, "gain": 5.0})
    seen, now = pd.DataFrame({"A": [100.0, 110.0]}, [eve, day]), pd.DataFrame({"A": [100.0, 108.0]}, [eve, day])
    assert c.check_surge(held, track, diary, now, day, panel=seen, look=(look := [])) == [] and "A was corrected" in look[0]
    assert "not valued" in c.check_surge(held, track, diary, now, day, panel=now, look=[])[0]


def test_live_test_lines_are_drawn_again():
    uni = pd.DataFrame({"symbol": [f"S{i}" for i in range(60)], "tier": np.arange(60) % 4})
    picks = uni.head(20).assign(strategy="S1")
    days = pd.DatetimeIndex([live_test.ENTRY, live_test.ENTRY + pd.offsets.BDay()])
    grown = pd.DataFrame([np.ones(60), np.linspace(.9, 1.2, 60)], days, uni["symbol"])
    index, close = pd.Series([100.0, 101.0], days), 100 * grown
    track = live_test.track(grown, uni, picks, index)
    check = lambda t: " ".join(c.check_live(grown.iloc[-1], t, picks, uni, close, days[-1], index))  # noqa: E731
    assert check(track) == ""
    assert "random_95" in check(track.assign(random_95=track["random_95"] + 1)) and "S1_rank" in check(track.assign(S1_rank=50.0)) and "nifty500" in check(track + 1)
    daily = live_test.stock_days(grown, picks)
    assert c.check_daily(daily, grown.iloc[-1], picks, track) == []
    assert c.check_daily(daily * 1.01, grown.iloc[-1], picks, track) and c.check_daily(daily.iloc[:1], grown.iloc[-1], picks, track)


def test_stocks_outside_pareshs_file_are_held_against_nses_prints():
    due = live_test.ENTRY + pd.offsets.BDay()
    rows = pd.DataFrame({"date": [live_test.ENTRY, due] * 2, "symbol": ["A", "A", "B", "B"], "series": "EQ", "close": [10.0, 11, 10, 5]})
    got = c.check_printed(pd.Series({"A": 1.1, "B": 1.0, "C": 1.0}), ["A", "B", "C"], rows, due)
    assert len(got) == 2 and got[0].endswith("bonus: B.") and "C" in got[1]
