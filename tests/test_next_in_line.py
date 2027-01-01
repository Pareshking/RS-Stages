"""LOCKED_SPEC 11.2: RS places 21-90 among stocks within 20% of the high, above the 30-week line."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from rs_stages.screener import next_in_line

ENTRYPOINT = str(Path(__file__).resolve().parent.parent / "app.py")


def _frame(n=120):
    return pd.DataFrame({
        "Symbol": [f"S{i}" for i in range(1, n + 1)],
        "RS_Blend": [1 - i / 1000 for i in range(1, n + 1)],
        "Pct_From_52W_High": -5.0,
        "Above_MA_30W": True,
    })


def test_places_21_to_90_best_first():
    got = next_in_line(_frame().sample(frac=1, random_state=0))
    assert list(got["RS_Place"]) == list(range(21, 91))
    assert got["Symbol"].iloc[0] == "S21"


def test_a_stock_far_below_its_high_takes_no_place():
    f = _frame()
    f.loc[f["Symbol"] == "S1", "Pct_From_52W_High"] = -20.01
    f.loc[f["Symbol"] == "S2", "Pct_From_52W_High"] = -20.0
    got = next_in_line(f)
    assert got["Symbol"].iloc[0] == "S22"


def test_a_stock_below_its_line_keeps_its_place_but_is_not_listed():
    f = _frame()
    f.loc[f["Symbol"] == "S21", "Above_MA_30W"] = False
    got = next_in_line(f)
    assert list(got["RS_Place"]) == list(range(22, 91))


def test_missing_values_are_left_out():
    f = _frame()
    f.loc[0, "RS_Blend"] = None
    f.loc[1, "Pct_From_52W_High"] = None
    assert next_in_line(f)["Symbol"].iloc[0] == "S23"


def _open():
    at = AppTest.from_file(ENTRYPOINT, default_timeout=60)
    at.query_params["view"] = "Setups"
    at.run()
    [c for c in at.segmented_control if c.label == "Setup"][0].set_value("Next in line").run()
    assert not at.exception
    return at


def test_the_section_tells_its_faults_and_not_its_rule():
    text = " ".join(m.value for m in _open().markdown)
    for phrase in ("max drawdown was 36%", "lost 17% in 2025", "found by searching", "sorted by RS rank"):
        assert phrase in text
    assert "weekly close below" not in text and "21st to 90th" not in text


def test_filters_do_not_renumber_the_places():
    at = _open()
    toggle = [t for t in at.toggle if t.key == "setups_liquid"][0]
    toggle.set_value(False).run()
    whole = " ".join(m.value for m in at.markdown)
    toggle = [t for t in at.toggle if t.key == "setups_liquid"][0]
    toggle.set_value(True).run()
    assert not at.exception
    assert "RS rank" in whole
    published = pd.read_csv(Path(ENTRYPOINT).parent / "data" / "latest_research.csv")
    assert next_in_line(published)["RS_Place"].between(21, 90).all()


@pytest.mark.parametrize("sort", ["Closest to pivot", "RS (high to low)"])
def test_other_sorts_still_work(sort):
    at = _open()
    [s for s in at.selectbox if s.label == "Sort by"][0].set_value(sort).run()
    assert not at.exception
