"""Mistakes found on the live site in December 2026, pinned so they stay fixed."""
import pathlib
import re

import numpy as np
import pandas as pd
import pytest

from rs_stages.market import breadth_snapshot
from rs_stages.ui import components as ui
from rs_stages.ui.theme import CSS
from tests.test_streamlit_navigation import SECTIONS, _open

VIEWS = [v for pages in SECTIONS.values() for v in pages] + ["Stock"]


def _text(at) -> str:
    return " ".join(m.value for m in at.markdown)


def test_each_line_has_its_own_denominator():
    """A new stock can have a 10-week line and no 30-week one; the page and the chart must agree."""
    frame = pd.DataFrame({
        "Stage": ["Stage 2 — Advancing", None], "MA_30W": [90.0, np.nan], "MA_10W": [95.0, 50.0],
        "Above_MA_30W": [True, False], "Above_MA_10W": [True, False],
    })
    got = breadth_snapshot(frame)
    assert got["pct_above_ma_30w"] == 100 and got["pct_above_ma_10w"] == 50


@pytest.mark.parametrize("view", VIEWS)
def test_no_undefined_colour_or_leaked_colour_name(view):
    """Marks drawn in an undefined colour were invisible, and "good" / "neutral" were printed as text."""
    text = _text(_open(view))
    defined = set(re.findall(r"(--[a-z-]+):", CSS))
    assert set(re.findall(r"var\((--[a-z-]+)\)", text + CSS)) <= defined
    assert not re.search(r">\s*(good|neutral|warn)\s*<", text)
    assert ">nan<" not in text and "None<" not in text


def test_a_stock_below_its_line_is_not_said_to_be_above_it():
    assert "Above the 30-week line" not in _text(_open("Stock", symbol="STLTECH"))


def test_one_company_is_not_shown_as_a_leading_industry():
    for view in ("Dashboard", "Industries"):
        ranked = next(m.value for m in _open(view).markdown if "Textiles</span>" in m.value)
        assert "Healthcare" in ranked and "Forest Materials" not in ranked


def test_a_blank_mark_is_visible():
    html = ui._marks(2, 4, "x")
    assert html.count('class="on"') == 2 and html.count("<i></i>") == 2
    assert re.search(r"\.ws-marks i\{[^}]*background:#", CSS)


def test_only_the_brand_loses_its_line_height():
    """A wider rule once collapsed the main menu's words to nothing."""
    collapsed = [line.split("{")[0] for line in CSS.splitlines() if re.search(r"line-height:0[};]", line)]
    assert collapsed == [".st-key-top p:has(>.ws-brand)"]


def test_the_site_is_called_surge_everywhere():
    text = _text(_open())
    assert "Surge<small>By Paresh Patel</small>" in text and "RS Stages" not in text


def test_no_page_shows_how_our_own_strategies_are_calculated():
    """The owner's rule: say what Surge and Next in line are, not their formulas. Published authors' formulas may be shown."""
    text = re.sub(r"\s+", " ", pathlib.Path("app.py").read_text(encoding="utf-8"))
    for giveaway in ("traightness", ".straight", "weekly closes", "200-day average (EMA)", "90th", "within 20%", "above 0.25", "0.15 to 0.25"):
        assert giveaway not in text, giveaway
