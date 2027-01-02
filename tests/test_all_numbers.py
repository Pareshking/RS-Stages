"""All numbers on a stock's page: every value has its meaning beside it, and a missing one is never turned into a No or a zero."""
import numpy as np
import pandas as pd

from rs_stages.ui import site
from rs_stages.ui.loaders import RESEARCH_PATH

ROW = pd.read_csv(RESEARCH_PATH).iloc[0]


def cells(row: pd.Series) -> dict[str, str]:
    return {name: value for _, rows in site.all_numbers(row) for name, value, _ in rows}


def test_every_number_says_what_it_means():
    cards = site.all_numbers(ROW)
    assert [title for title, _ in cards][:4] == ["Strength", "Averages", "Volume", "Breakout"]
    assert all(meaning for title, rows in cards if not title.startswith("Trend health") for _, _, meaning in rows)


def test_a_missing_value_is_a_dash_and_never_a_no():
    empty = cells(pd.Series(np.nan, ROW.index, dtype=object))
    assert empty["Breakout"] == empty["Confirmed"] == empty["VCP"] == "–"
    assert {empty[k] for k in ("RS blend", "30-week MA", "Relative volume", "Up/down volume", "Pivot", "50-DMA")} == {"—"}


def test_yes_and_no_follow_the_field():
    assert [cells(pd.Series(ROW.to_dict() | {"Breakout": b}))["Breakout"] for b in (True, False)] == ["Yes", "No"]


def test_numbers_are_rounded_the_same_in_a_sentence_and_in_a_table():
    """Half away from zero, like the page script; Python alone rounds 0.25 down."""
    assert [site.pct(v) for v in (0.25, -0.25, 0.04, -0.04, 0)] == ["+0.3%", "−0.3%", "0.0%", "0.0%", "0.0%"]
