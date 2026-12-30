"""The faults the expert audit of 29 Dec 2026 found, so none comes back."""
import importlib.util
import pathlib

import numpy as np
import pandas as pd
import pytest

from rs_stages import buy_list, climb, live_test, prices, quant, signal_card
from rs_stages.actions import action_reason
from rs_stages.screener import TREND_TEMPLATE_CONDITIONS
from rs_stages.ui import components as ui
from tests.test_record import _Clock, open_record, words

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAMES = [f"A{i:02d}" for i in range(30)]
DAYS = pd.bdate_range("2023-01-02", "2027-03-31")
RENAMED = pd.Timestamp("2027-01-12")


def _job(name, monkeypatch):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    job = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(job)
    return job


def test_a_symbol_is_followed_unless_it_is_still_used(monkeypatch):
    monkeypatch.setattr(prices, "renames", lambda: {"OLD": "NEW", "B": "C", "X": "Z", "Y": "Z"})
    assert prices.renamed(["OLD", "A"]) == {"OLD": "NEW"}
    assert prices.renamed(["OLD", "A"], members=["OLD"]) == {}         # the index still has the old symbol
    assert prices.renamed(["B", "C"]) == {}                             # both held: two holdings must not become one
    assert prices.renamed(["X", "Y"]) == {}


def test_chains_of_new_symbols_lead_to_todays(monkeypatch):
    import io
    monkeypatch.setattr(prices, "fetch", lambda url: io.BytesIO(b'{"renames_landed": {"A": "B", "B": "C"}}'))
    assert prices.renames() == {"A": "C", "B": "C"}


@pytest.mark.parametrize("name, module, book", [("buy_list_update", buy_list, "buy"), ("climb_update", climb, "monthly")])
def test_a_new_symbol_is_not_a_sale(tmp_path, monkeypatch, name, module, book):
    """The same prices with and without a change of symbol give the same trades and values."""
    drift = np.linspace(0.0025, -0.0005, 30)
    close = pd.DataFrame(100 * np.exp((np.random.default_rng(3).normal(0, .008, (len(DAYS), 30)) + drift).cumsum(0)), DAYS, NAMES).assign(NIFTY_500=100.0)
    job, load, results = _job(name, monkeypatch), module.load, []
    for new in (None, "A00", "A03"):
        root = tmp_path / str(new)
        root.mkdir()
        monkeypatch.setattr(module, "ROOT", root)
        monkeypatch.setattr(module, "load", lambda root=root: load(root))
        monkeypatch.setattr(job, "UNIVERSE", root / "members.csv")
        for day in ("2026-12-29", "2026-12-30", "2027-01-11", "2027-01-20", "2027-03-01"):
            swap = {new: "FRESH"} if new and pd.Timestamp(day) >= RENAMED else {}
            table = close.rename(columns=swap)
            pd.DataFrame({"Symbol": [swap.get(n, n) for n in NAMES]}).to_csv(root / "members.csv", index=False)
            monkeypatch.setattr(prices, "renames", lambda swap=swap: swap)
            monkeypatch.setattr(job, "closes", lambda names, start, last, table=table: table[[*[n for n in names if n in table], "NIFTY_500"]].loc[start:last].copy())
            monkeypatch.setattr(job, "index_close", lambda table=table: table["NIFTY_500"])
            monkeypatch.setattr(job, "pd", _Clock(day))
            if name == "buy_list_update" and day == "2026-12-29":
                job.main(first=True)
            job.main()
        results.append(load(root))
    plain = results[0]
    assert "A00" in set(plain["holdings"].loc[plain["holdings"]["book"] == book, "symbol"])
    for new, got in zip(("A00", "A03"), results[1:]):
        pd.testing.assert_frame_equal(got["track"], plain["track"])
        assert len(got["trades"]) == len(plain["trades"])
        assert set(got["holdings"]["symbol"]) == {"FRESH" if s == new else s for s in plain["holdings"]["symbol"]}


def test_the_live_test_prices_a_renamed_stock_and_keeps_its_frozen_symbol(tmp_path, monkeypatch):
    job = _job("live_test_update", monkeypatch)
    universe = pd.read_csv(live_test.ROOT / "universe.csv")
    held = pd.read_csv(live_test.ROOT / "picks.csv")["symbol"].iloc[0]
    for f in ("universe.csv", "picks.csv"):
        (tmp_path / f).write_bytes((live_test.ROOT / f).read_bytes())
    picks = live_test.load()[0]
    monkeypatch.setattr(live_test, "ROOT", tmp_path)
    monkeypatch.setattr(live_test, "load", lambda: (picks, None, None))
    monkeypatch.setattr(prices, "renames", lambda: {held: "FRESH"})
    monkeypatch.setattr(job, "pd", _Clock("2027-01-05"))
    days = pd.bdate_range("2026-12-28", "2027-01-04")
    names = [s if s != held else "FRESH" for s in universe["symbol"]]
    table = pd.DataFrame(np.linspace(100, 110, len(days))[:, None].repeat(len(names), 1), days, names).assign(NIFTY_500=1.0)
    monkeypatch.setattr(job, "closes", lambda asked, start, last: table[[*[n for n in asked if n in table], "NIFTY_500"]].copy())
    monkeypatch.setattr(job, "fill_from_nse", lambda frame, asked, since: frame)
    job.main()
    stocks = pd.read_csv(tmp_path / "stocks.csv", index_col=0)["growth"]
    assert list(stocks.index) == list(universe["symbol"]) and stocks[held] == pytest.approx(1.1)


def test_nses_days_under_the_old_symbol_belong_to_the_new_one(monkeypatch):
    days = pd.DatetimeIndex(["2026-12-28", "2026-12-29"])
    monkeypatch.setattr(prices, "renames", lambda: {"OLD": "NEW"})
    monkeypatch.setattr(prices, "as_printed", lambda d: pd.DataFrame([(days[0], "EQ", "OLD", 10.0), (days[1], "EQ", "NEW", 11.0)], columns=["date", "series", "symbol", "close"]))
    assert prices.fill_from_nse(pd.DataFrame(index=days), ["NEW"], days[0])["NEW"].tolist() == pytest.approx([10, 11])


def test_a_new_listing_keeps_the_returns_it_has():
    days = pd.bdate_range("2026-05-01", "2026-12-29")
    close = pd.Series(np.linspace(100, 200, len(days)), days)
    with pytest.raises(ValueError):
        quant.rs_returns(close, days[-1])
    got = quant.rs_returns(close, days[-1], partial=True)
    assert got[3] > 0 and got[6] > got[3] and np.isnan([got[9], got[12], quant.rs_blend(got)]).all()      # too new for an RS all the same


def test_the_template_counts_only_what_can_be_measured():
    row = pd.Series({f: True for f, _ in TREND_TEMPLATE_CONDITIONS} | {n: 1.0 for f, _ in TREND_TEMPLATE_CONDITIONS for n in signal_card.NEEDS[f]})
    assert "8/8" in ui._cell("template", pd.concat([row, pd.Series({"Trend_Template_Score": 8})]), None, None)
    new = pd.concat([row, pd.Series({"Trend_Template_Score": 5})])
    new[["High_52W", "Low_52W", "RS_Score"]] = np.nan
    assert "5/5" in ui._cell("template", new, None, None)


def test_the_buy_reason_does_not_deny_a_breakout():
    text = action_reason({"Stage": "Stage 2 — Advancing", "RS_Score": 90}, "BUY")
    assert "No recent breakout" not in text and "fresh breakout" in text


def test_every_backtest_ends_on_the_same_day_and_has_one_benchmark():
    surge, buys, lists = climb.load()["past"], buy_list.load()["past"], live_test.load_past()
    assert surge.index[-1] == buys.index[-1] == lists.index[-1] == climb.START
    pd.testing.assert_series_equal(surge["all"], buys["all"])
    assert surge["all"].iloc[1] == pytest.approx(100 / 1.0015, abs=1e-3)       # bought once, at the next close, as in the live record


def test_the_address_follows_the_chosen_portfolio_and_a_second_tap_changes_nothing():
    at = open_record("BUY list", record="past")
    at.button_group(key="record_book").set_value("S1").run()
    assert not at.exception and at.query_params["list"] in ("S1", ["S1"]) and at.query_params["record"] in ("past", ["past"])
    at.button_group(key="record_kind").set_value("live").run()
    assert at.query_params["record"] in ("live", ["live"]) and at.button_group(key="record_book").value == "S1"
    at.button_group(key="record_book").set_value(None).run()
    assert not at.exception and at.button_group(key="record_book").value == "S1" and at.query_params["list"] in ("S1", ["S1"])


def test_the_buying_day_is_explained(monkeypatch):
    data = climb.load()
    monkeypatch.setattr(climb, "load", lambda: data | {"track": data["track"].iloc[:3]})
    at = open_record("Surge", record="live")
    at.button_group(key="record_frequency").set_value("Daily").run()
    assert "On 28 Dec 2026 the portfolio bought at the close" in words(at)
    at.button_group(key="record_frequency").set_value("Monthly").run()
    assert "portfolio bought at the close, so" not in words(at)
