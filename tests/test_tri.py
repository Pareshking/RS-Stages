"""The Nifty 500 TRI: read from the index site, checked, only added to, and lined up with the portfolios."""
import io
import json
import re

import pandas as pd
import pytest

from rs_stages import prices, record
from scripts import tri_update
from rs_stages.ui import words
from tests.pages import store
from tests.pages import words as words_of
from tests.test_streamlit_navigation import _open

DAYS = pd.DatetimeIndex(["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"], name="date")


def answer(values, name="Nifty 500"):
    rows = [{"Index Name": name, "Date": f"{d:%d %b %Y}", "TotalReturnsIndex": f"{v:,.2f}"} for d, v in zip(DAYS, values)][::-1]
    return lambda request: io.BytesIO(json.dumps(rows).encode())


def test_the_site_s_answer_is_read_oldest_first(monkeypatch):
    monkeypatch.setattr(prices, "fetch", answer([1000, 1010, 1020, 1030]))
    assert prices.total_return_index(DAYS[0], DAYS[-1]).to_dict() == dict(zip(DAYS, [1000, 1010, 1020, 1030]))


def test_another_index_is_refused(monkeypatch):
    monkeypatch.setattr(prices, "fetch", answer([1, 1, 1, 1], "Nifty 50"))
    with pytest.raises(SystemExit):
        prices.total_return_index(DAYS[0], DAYS[-1])


@pytest.fixture
def job(monkeypatch, tmp_path):
    monkeypatch.setattr(tri_update, "FILE", tmp_path / "tri.csv")
    monkeypatch.setattr(tri_update, "index_close", lambda: pd.Series([100, 101, 102, 103.0], DAYS))
    pd.Series([1000, 1010.0], DAYS[:2], name="tri").to_csv(tri_update.FILE)

    def run(values):
        monkeypatch.setattr(tri_update, "total_return_index", lambda start, end: pd.Series(values, DAYS)[lambda s: (s.index >= start) & (s.index <= end)])
        tri_update.main()
        return pd.read_csv(tri_update.FILE)["tri"].tolist()
    return run


def test_new_days_are_added_and_recorded_ones_kept(job):
    assert job([999, 1010, 1020.5, 1030.8]) == [1000, 1010, 1020.5, 1030.8]


@pytest.mark.parametrize("values", [[1000, 1010, 1100, 1110], [1000, 1010, 1020, 990], [1000, 1011, 1020, 1030]])
def test_a_wrong_number_stops_the_job_and_changes_nothing(job, values):
    with pytest.raises(SystemExit):
        job(values)
    assert pd.read_csv(tri_update.FILE)["tri"].tolist() == [1000, 1010]


def test_the_index_starts_on_the_day_the_stocks_were_bought():
    track = pd.DataFrame({"price": [100, 100, 101, 102.0]}, DAYS)
    line = record.against_index(track, "price", pd.Series([990, 1000, 1010.0], DAYS[:3]))
    assert line.iloc[:3].tolist() == pytest.approx([100, 100, 101]) and pd.isna(line.iloc[3])      # the last day is not published yet
    assert record.against_index(track.iloc[:2], "price", pd.Series(dtype=float)).tolist() == [100, 100]


def test_the_track_record_is_compared_with_the_tri_first():
    app = _open("Track record")
    pick = [s for s in app.selectbox if s.label == "Benchmark"][0]
    assert pick.value == "Nifty 500 TRI" and "the Nifty 500 TRI" in words_of(app)
    for other in pick.options[1:]:
        app.session_state["record_against"] = other
        app.run()
        assert not app.exception


def test_each_setup_says_what_to_expect():
    given = store(_open("Setups"))
    for name in words.SETUPS:
        what, usual, numbers = given["setups"][name]
        assert what and usual and re.search(r"\d+ of 100 rose", numbers), name
    assert "53 of 100" in given["average"]
