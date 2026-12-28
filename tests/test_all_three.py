"""The "All three authors" list: the rule that was tested, and nothing looser."""
from pathlib import Path

import pandas as pd
import pytest

from streamlit.testing.v1 import AppTest

from rs_stages import signal_card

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


@pytest.mark.parametrize("page, group", [("Setups", "setups_group"), ("Screener", "screener_preset")])
def test_both_pages_open_the_list(page, group):
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=60)
    at.query_params["view"] = page
    at.run()
    at.button_group(key=group).set_value("All three authors").run()
    assert not at.exception
    data = pd.read_csv(Path(__file__).parents[1] / "data" / "latest_research.csv")
    listed = set(data.loc[signal_card.all_three(data), "Symbol"])
    shown = "".join(m.value for m in at.markdown)
    assert all(symbol in shown for symbol in listed) or not listed
