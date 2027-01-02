"""LOCKED_SPEC 11.2: RS places 21-90 among stocks within 20% of the high, above the 30-week line."""
from pathlib import Path

import pandas as pd

from rs_stages.screener import next_in_line
from tests.pages import fixed_words, store, texts
from tests.test_streamlit_navigation import _open

ROOT = Path(__file__).resolve().parent.parent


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


def test_the_list_tells_its_faults_and_not_its_rule():
    given = store(_open("Setups", list="Next in line"))
    told = " ".join(given["setups"]["Next in line"])
    for phrase in ("max drawdown was 36%", "lost 17% in 2025", "found by searching"):
        assert phrase in told
    every = " ".join(texts(given) + fixed_words())
    assert "weekly close below" not in every and "21st to 90th" not in every


def test_the_page_lists_exactly_these_stocks_in_this_order():
    """The list opens strongest first, which is the order of the places, and no filter changes who is on it."""
    published = pd.read_csv(ROOT / "data" / "latest_research.csv")
    places = next_in_line(published)
    assert places["RS_Place"].between(21, 90).all()
    assert [r["s"] for r in store(_open("Setups"))["rows"] if "N" in r["set"]] == places["Symbol"].tolist()
