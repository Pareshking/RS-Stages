"""The ready-made lists must offer every pre-breakout condition the site publishes.

UI_SPEC names four. The view once offered three: the trend template was missing, and nothing failed.
"""
import pandas as pd
import pytest

from rs_stages.ui import site, words
from tests.pages import SITE_JS, page, store
from tests.test_streamlit_navigation import _open

#: Every published pre-breakout condition needs a list.
REQUIRED = ["Trend template", "RS line new high before price", "VCP", "Stage 1 ready"]
RESEARCH = pd.read_csv(site.HERE.parents[1] / "data" / "latest_research.csv")


def _members(given: dict, name: str) -> list[str]:
    letter = next(k for k, v in site.LETTERS.items() if v == name)
    return [r["s"] for r in given["rows"] if letter in r["set"]]


def test_every_published_condition_has_a_list():
    assert list(store(_open("Setups"))["setups"])[:4] == REQUIRED == [name for name, _ in words.SETUP_CONDITIONS]


def test_the_page_offers_every_list_python_prepares():
    """The letters are written in two files."""
    for letter, name in site.LETTERS.items():
        assert f"['{letter}','{name}']" in SITE_JS, name
    assert set(site.LETTERS.values()) == set(words.SETUPS)


def test_the_old_address_opens_on_a_list_that_can_hold_names():
    """RS line new high before price is empty on most days; opening there reads as broken."""
    assert page(_open("Setups"))["route"] == {"page": "stocks", "list": "Trend template"}


@pytest.mark.parametrize("name", list(words.SETUPS))
def test_each_list_opens_and_holds_the_published_stocks(name):
    at = _open("Setups", list=name)
    assert page(at)["route"]["list"] == name
    column = dict(words.SETUP_CONDITIONS).get(name)
    if column:
        met = RESEARCH[column].astype(float) >= (4 if name == "Stage 1 ready" else 1)
        assert set(_members(store(at), name)) == set(RESEARCH.loc[met, "Symbol"])


def test_the_trend_template_says_its_limits_are_provisional():
    """UI_SPEC: every surface showing a trend-template result must say so."""
    assert "provisional" in store(_open("Setups"))["setups"]["Trend template"][0]


def test_the_rs_line_list_states_the_five_percent_gap():
    """The gap is ours and changes the field's meaning, so it must be visible."""
    assert "5%" in store(_open("Setups"))["setups"]["RS line new high before price"][0]


def test_an_empty_list_and_a_missing_field_read_differently(monkeypatch):
    """An unmet condition and an absent field are different facts."""
    assert "No stock matches" in SITE_JS
    notes = page(_open("Setups"))["notes"]
    assert not any("not published" in n[0] for n in notes)


def test_multiple_setups_counts_the_four_conditions_and_no_more():
    met = sum((RESEARCH[c].astype(float) >= (4 if c == "Stage1_Readiness" else 1)).astype(int) for _, c in words.SETUP_CONDITIONS)
    assert set(_members(store(_open("Setups")), "Multiple setups (2+)")) == set(RESEARCH.loc[met >= 2, "Symbol"])


def test_readiness_below_four_is_not_on_the_list():
    """Stage1_Readiness is a 0-5 score; only 4+ is the published condition."""
    frame = pd.DataFrame({"Stage1_Readiness": [5, 4, 3, None]})
    assert len(words.SETUPS["Stage 1 ready"][1](frame)) == 2
