"""The faults the expert audit of 30 Dec 2026 found, so none comes back."""
import re

import numpy as np
import pandas as pd
import pytest

from rs_stages import signal_card
from rs_stages.screener import TREND_TEMPLATE_CONDITIONS
from rs_stages.ui import components as ui
from tests.test_record import words
from tests.test_streamlit_navigation import _open

SHORT = r"pivot broken in the last 10 sessions(?!, with no other breakout)"


@pytest.mark.parametrize("view", ["Stock", "Setups", "Screener", "Methodology"])
def test_the_buy_range_rule_is_told_whole(view):
    assert not re.search(SHORT, words(_open(view)))


def test_the_table_counts_a_new_stocks_conditions_as_its_own_page_does():
    """The 200-DMA cannot be compared with a month ago before 221 sessions."""
    row = pd.Series({n: 1.0 for f, _ in TREND_TEMPLATE_CONDITIONS for n in signal_card.NEEDS[f]} | {"Trend_Template_Score": 4})
    row[["High_52W", "Low_52W", "RS_Score", "SMA_200_Before"]] = np.nan
    assert "4/4" in ui._cell("template", row, None, None)
