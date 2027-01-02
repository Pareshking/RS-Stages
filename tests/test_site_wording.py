"""Mistakes found on the live site in December 2026, pinned so they stay fixed."""
import pathlib
import re

import numpy as np
import pandas as pd
import pytest

from rs_stages.market import breadth_snapshot
from rs_stages.ui.site import MIN_INDUSTRY, assets
from rs_stages.ui.theme import CSS
from tests.pages import SITE_JS, store, words
from tests.test_streamlit_navigation import SECTIONS, _open

VIEWS = [v for pages in SECTIONS.values() for v in pages] + ["Stock"]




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
    text = words(_open(view))
    defined = set(re.findall(r"(--[a-z-]+):", CSS))
    assert set(re.findall(r"var\((--[a-z-]+)\)", text + CSS)) <= defined
    assert not re.search(r">\s*(good|neutral|warn)\s*<", text)
    assert ">nan<" not in text and "None<" not in text


def test_a_stock_below_its_line_is_not_said_to_be_above_it():
    assert "Above the 30-week MA" not in words(_open("Stock", symbol="STLTECH"))


def test_one_company_is_not_shown_as_a_leading_industry():
    """Industries with fewer than 5 stocks are named apart from the ranking, and never in the heading."""
    given = store(_open("Market"))
    small = [r[0] for r in given["I"] if r[1] < MIN_INDUSTRY]
    assert small and not any(name.lower() in given["w"]["industries"].lower() for name in small)
    assert f"filter(r=>r[1]>={MIN_INDUSTRY})" in SITE_JS and f"filter(r=>r[1]<{MIN_INDUSTRY})" in SITE_JS


def test_the_pages_colours_are_all_defined():
    """Marks drawn in an undefined colour were invisible."""
    css, known = assets()["css"] + SITE_JS, set(re.findall(r"(--[a-z0-9-]+):", assets()["css"] + SITE_JS))
    assert set(re.findall(r"var\((--[a-z0-9-]+)\)", css)) <= known


def test_the_site_is_called_surge_everywhere():
    assert "<b>Surge</b><small>By Paresh Patel</small>" in SITE_JS
    assert not re.search("RS[ -]Stages", words(_open()) + SITE_JS)


def test_no_page_shows_how_our_own_strategies_are_calculated():
    """The owner's rule: say what Surge and Next in line are, not their formulas. Published authors' formulas may be shown."""
    files = ("app.py", *(f"rs_stages/ui/{n}" for n in ("site.py", "site.js", "words.py", "books.py")))
    text = re.sub(r"\s+", " ", " ".join(pathlib.Path(f).read_text(encoding="utf-8") for f in files))
    for giveaway in ("traightness", ".straight", "weekly closes", "200-day average (EMA)", "90th", "within 20%", "above 0.25", "0.15 to 0.25"):
        assert giveaway not in text, giveaway
