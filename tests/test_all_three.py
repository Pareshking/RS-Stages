"""The "All three authors" list: the rule that was tested, and nothing looser."""
from pathlib import Path

import pandas as pd
import pytest

from rs_stages import signal_card
from tests.pages import page, store
from tests.test_streamlit_navigation import _open

GOOD = {"Above_MA_30W": True, "MA_30W_Rising": True, "Mansfield_RS": 0.1, "RS_Score": 80, "U_D": 1.31, "In_Buy_Range": True, "Trend_Template_Pass": True}


def meets(**change):
    return bool(signal_card.all_three(pd.DataFrame([GOOD | change])).iloc[0])


def test_a_stock_that_meets_every_rule_is_listed():
    assert meets()


@pytest.mark.parametrize("field, value", [
    ("Above_MA_30W", False), ("MA_30W_Rising", False), ("Mansfield_RS", 0.0), ("RS_Score", 79), ("U_D", 1.3), ("In_Buy_Range", False), ("Trend_Template_Pass", False),
    ("Mansfield_RS", None), ("RS_Score", None), ("U_D", None), ("In_Buy_Range", None),
])
def test_missing_any_one_rule_or_number_leaves_it_out(field, value):
    assert not meets(**{field: value})


@pytest.mark.parametrize("field", GOOD)
def test_an_older_snapshot_without_a_field_lists_nothing(field):
    assert not signal_card.all_three(pd.DataFrame([GOOD]).drop(columns=field)).any()


def test_yes_and_no_read_from_a_csv_as_text():
    assert signal_card.all_three(pd.DataFrame([GOOD, GOOD | {"In_Buy_Range": False}]).astype(str)).tolist() == [True, False]


def test_on_published_data_it_is_a_small_part_of_buy():
    data = pd.read_csv(Path(__file__).parents[1] / "data" / "latest_research.csv")
    listed = data[signal_card.all_three(data)]
    assert len(listed) < len(data) / 10
    if "Action" in data:
        assert listed["Action"].isin(["BUY", "BUY★"]).all()


@pytest.mark.parametrize("view", ["Setups", "Screener"])
def test_both_addresses_open_the_list(view):
    at = _open(view, list="All three authors")
    data = pd.read_csv(Path(__file__).parents[1] / "data" / "latest_research.csv")
    assert page(at)["route"] == {"page": "stocks", "list": "All three authors"}
    assert {r["s"] for r in store(at)["rows"] if "A" in r["set"]} == set(data.loc[signal_card.all_three(data), "Symbol"])
