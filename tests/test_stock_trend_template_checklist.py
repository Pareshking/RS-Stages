"""The Stock page must itemize the Minervini trend template, not just score it.

The v2.2 block showed a single collapsed "N of 8" line for the trend template
while the pre-existing Weinstein trend-health block showed all five conditions
individually with pass/fail marks. Asked directly to check, the template had
no per-criterion breakdown anywhere on the page — this drives the real app
against a symbol picked from the live snapshot for both a full pass and a
partial pass, so it fails if the checklist regresses to a summary number again.
"""

import pandas as pd
import pytest

from rs_stages.screener import TREND_TEMPLATE_CONDITIONS
from rs_stages.ui import site
from rs_stages.ui.loaders import RESEARCH_PATH
from tests.pages import SITE_JS, page
from tests.test_streamlit_navigation import _open


def _pick_symbol(min_score: int, max_score: int) -> str | None:
    research = pd.read_csv(RESEARCH_PATH)
    if "Trend_Template_Score" not in research.columns:
        return None
    score = pd.to_numeric(research["Trend_Template_Score"], errors="coerce")
    match = research.loc[score.between(min_score, max_score), "Symbol"]
    return None if match.empty else str(match.iloc[0])


def _checklist(symbol: str) -> list:
    """Minervini's box: name, question, score, [[condition, met], …], conclusion."""
    return page(_open("Stock", symbol=symbol))["detail"]["authors"][-1]


def test_a_full_pass_shows_all_eight_conditions_checked():
    symbol = _pick_symbol(8, 8)
    if symbol is None:
        pytest.skip("no symbol passing all eight criteria in the live snapshot")
    _, _, score, conditions, _ = _checklist(symbol)
    assert score == "8 of 8" and conditions == [[site.plain(label), 1] for _, label in TREND_TEMPLATE_CONDITIONS]


def test_a_partial_pass_shows_a_mix_of_pass_and_fail_marks():
    symbol = _pick_symbol(1, 7)
    if symbol is None:
        pytest.skip("no partial-pass symbol in the live snapshot")
    marks = [met for _, met in _checklist(symbol)[3]]
    assert len(marks) == 8 and {0, 1} <= set(marks) and "✓" in SITE_JS and "✕" in SITE_JS


def test_the_disclaimer_names_exactly_three_thresholds_as_provisional():
    """The note must not call all eight provisional."""
    assert "three of his eight limits are provisional" in SITE_JS and "thresholds are provisional" not in SITE_JS
