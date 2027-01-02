"""The faults the expert audit of 30 Dec 2026 found, so none comes back."""
import re

import numpy as np
import pandas as pd
import pytest

from rs_stages import signal_card
from rs_stages.screener import TREND_TEMPLATE_CONDITIONS
from rs_stages.ui import site
from tests.pages import fixed_words, words
from tests.test_streamlit_navigation import _open

SHORT = r"pivot broken in the last 10 sessions(?!, with no other breakout)"


@pytest.mark.parametrize("view", ["Stock", "Setups", "Screener", "Methodology"])
def test_the_buy_range_rule_is_told_whole(view):
    assert not any(re.search(SHORT, t) for t in fixed_words())
    assert not re.search(SHORT, words(_open(view)))


def test_a_new_stock_is_counted_out_of_the_conditions_it_can_have():
    """The 200-DMA cannot be compared with a month ago before 221 sessions."""
    row = pd.Series({f: True for f, _ in TREND_TEMPLATE_CONDITIONS} | {n: 1.0 for f, _ in TREND_TEMPLATE_CONDITIONS for n in signal_card.NEEDS[f]})
    row[["High_52W", "Low_52W", "RS_Score", "SMA_200_Before"]] = np.nan
    assert site.stock(pd.DataFrame([row.to_dict() | {"Symbol": "NEW"}]), "NEW", None)["authors"][-1][2] == "4 of 4, 4 too early to tell"
