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


@pytest.fixture
def nse_days(monkeypatch):
    """A splits 1:5 on the last day; OLD became NEW the day before it. Paresh's copy ends on the first day."""
    adjusted = pd.DataFrame({"A": [20.0, 22, 23], "NEW": [7.0, 8, 9]}, index=DAYS)
    printed = {
        DAYS[0]: [("A", "EQ", 100, 110, 90, 10), ("OLD", "EQ", 7, 8, 6, 5)],
        DAYS[1]: [("A", "EQ", 110, 120, 100, 20), ("A", "BZ", 1, 1, 1, 1), ("OLD", "EQ", 8, 9, 7, 5), ("A", "GB", 5, 5, 5, 5)],
        DAYS[2]: [("A", "EQ", 23, 24, 22, 60), ("NEW", "BE", 9, 10, 8, 5)],
    }
    asked = []

    def rows(day):
        return pd.DataFrame(printed[day], columns=["symbol", "series", "close", "high", "low", "volume"]).assign(date=day)

    def fetch(url):
        out = io.BytesIO()
        if url == prices.NSE:
            adjusted.to_parquet(out)
        elif url == prices.PACK:
            rows(DAYS[0]).to_parquet(out)
        elif url == prices.REPORT:
            out.write(b'{"renames_landed": {"OLD": "NEW"}}')
        else:
            day = next(d for d in DAYS if url == prices.BHAVCOPY.format(d))
            asked.append(day)
            table = rows(day).rename(columns={"symbol": "TckrSymb", "series": "SctySrs", "close": "ClsPric", "high": "HghPric", "low": "LwPric", "volume": "TtlTradgVol"})
            table.assign(TradDt=f"{day:%Y-%m-%d}").to_csv(out, index=False, compression={"method": "zip", "archive_name": "day.csv"})
        return io.BytesIO(out.getvalue())
    monkeypatch.setattr(prices, "fetch", fetch)
    monkeypatch.setattr(prices.time, "sleep", lambda seconds: None)
    return adjusted, asked


END = DAYS[-1] + pd.Timedelta(days=1)


def test_nse_days_are_adjusted_to_pareshs_closes(nse_days):
    got = prices.histories(["A", "NEW", "GONE"], DAYS[0], END)
    assert sorted(got) == ["A", "NEW"] and list(got["A"].columns) == ["Close", "High", "Low", "Volume"]
    assert got["A"]["High"].tolist() == pytest.approx([22, 24, 24]) and got["A"]["Low"].tolist() == pytest.approx([18, 20, 22])
    assert got["A"]["Volume"].tolist() == pytest.approx([50, 100, 60])                 # five shares for one before the split
    assert got["NEW"]["High"].tolist() == pytest.approx([8, 9, 10])                    # the old symbol's days are kept


def test_only_the_days_paresh_has_not_copied_are_asked_of_nse(nse_days):
    prices.histories(["A"], DAYS[0], END)
    assert nse_days[1] == list(DAYS[1:])
    assert list(prices.histories(["NEW"], DAYS[0], DAYS[-1])["NEW"].index) == list(DAYS[:2])     # the end day is left out


def test_two_sources_that_disagree_on_the_newest_day_stop_the_run(nse_days):
    nse_days[0].loc[DAYS[-1]] *= 1.05
    with pytest.raises(SystemExit, match="differ"):
        prices.histories(["A", "NEW"], DAYS[0], END)


def test_nothing_the_site_runs_reads_yahoo():
    """The owner's rule: NSE's own file adjusted to Paresh's closes, never Yahoo."""
    root = pathlib.Path(__file__).resolve().parents[1]
    files = [root / "app.py", root / "requirements.txt", *(root / "rs_stages").rglob("*.py"),
             *(root / "scripts" / f"{n}.py" for n in ("climb_update", "live_test_update", "real_data_audit"))]
    for path in files:
        assert "yfinance" not in path.read_text(encoding="utf-8") and "yf." not in path.read_text(encoding="utf-8"), path
