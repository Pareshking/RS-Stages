"""The paper portfolios' prices: NSE first, Screener only for stocks NSE's file lacks, Yahoo never."""
import io
import pathlib

import pandas as pd
import pytest

from rs_stages import prices

DAYS = pd.to_datetime(["2026-12-23", "2026-12-24", "2026-12-28"])


@pytest.fixture
def files(monkeypatch):
    nse = pd.DataFrame({"A": [10.0, 11, 12], "OLD": [None] * 3}, index=DAYS).astype(float)
    screener = pd.DataFrame({("A", "Close"): [1.0, 1, 1], ("B", "Close"): [5.0, 6, 7], ("B", "Volume"): [9.0, 9, 9], ("OLD", "Close"): [3.0, 3, 3]}, index=DAYS)
    index = "date,nifty500,nifty50,source\n" + "".join(f"{d.date()},{100 + i},1,nse\n" for i, d in enumerate(DAYS))

    def fetch(url):
        if url == prices.INDEX:
            return io.BytesIO(index.encode())
        out = io.BytesIO()
        (nse if url == prices.NSE else screener).to_parquet(out)
        return io.BytesIO(out.getvalue())
    monkeypatch.setattr(prices, "fetch", fetch)


def test_nse_comes_first_and_screener_fills_whole_stocks(files):
    got = prices.closes(["A", "B", "OLD", "GONE"], DAYS[0], DAYS[-1])
    assert list(got["A"]) == [10, 11, 12] and list(got["B"]) == [5, 6, 7] and list(got["OLD"]) == [3, 3, 3]
    assert "GONE" not in got and list(got["NIFTY_500"]) == [100, 101, 102]


def test_only_the_asked_sessions_are_returned(files):
    assert list(prices.closes(["A"], DAYS[1], DAYS[1]).index) == [DAYS[1]]


def test_a_file_that_stopped_updating_fails_the_job(files):
    assert len(prices.closes(["A"], DAYS[0], pd.Timestamp("2026-12-29"))) == 3        # one weekday may be a holiday
    with pytest.raises(SystemExit):
        prices.closes(["A"], DAYS[0], pd.Timestamp("2026-12-30"))


def test_the_portfolio_jobs_do_not_use_yahoo():
    for name in ("climb_update", "live_test_update"):
        assert "yf" not in (pathlib.Path("scripts") / f"{name}.py").read_text() and "yfinance" not in (pathlib.Path("scripts") / f"{name}.py").read_text()
