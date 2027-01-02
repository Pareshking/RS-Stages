"""The Stock page must separate Weinstein, O'Neil and Minervini into their
own boxes rather than one flat signal card mixing all three.

Asked whether Weinstein and O'Neil got the same treatment as Minervini's new
trend-template checklist, the page turned out to mix all three authors' facts
into one "Signal card" and one flat "Every signal against its threshold"
table, while the RS-line evidence (attributed to O'Neil in the citation text)
was displayed inside Minervini's section. This drives the real Stock page for
symbols picked from the live snapshot to pin the corrected structure.
"""

import pandas as pd
import pytest

from rs_stages.ui import site
from rs_stages.ui.loaders import RESEARCH_PATH
from tests.pages import SITE_JS, page, store
from tests.test_streamlit_navigation import _open


def _any_symbol() -> str:
    return str(pd.read_csv(RESEARCH_PATH)["Symbol"].dropna().iloc[0])


def _wait_symbol() -> str | None:
    research = pd.read_csv(RESEARCH_PATH)
    if "Action" not in research.columns:
        return None
    match = research.loc[research["Action"].isin(["WAIT", "WATCH"]), "Symbol"]
    return None if match.empty else str(match.iloc[0])


def _stock(symbol: str) -> dict:
    """What the page of one stock is given, with its row from the day's list."""
    at = _open("Stock", symbol=symbol)
    return page(at)["detail"] | {"row": next(r for r in store(at)["rows"] if r["s"] == symbol)}


def _numbers(stock: dict) -> set[str]:
    return {name for _, rows in stock["numbers"] for name, _, _ in rows}


def test_all_three_authors_have_their_own_box():
    assert [a[0] for a in _stock(_any_symbol())["authors"]] == ["Weinstein", "O’Neil", "Minervini"]


def test_each_criterion_stands_under_its_own_author_only():
    """RS-line evidence once sat in Minervini's section; it belongs to O'Neil."""
    weinstein, oneil, minervini = ([label for label, _ in a[3]] for a in _stock(_any_symbol())["authors"])
    assert any("RS line" in t for t in oneil) and not any("RS line" in t for t in weinstein + minervini)
    assert any("Relative strength 80 or better" in t for t in oneil)
    assert not set(weinstein) & set(oneil) and len(minervini) == 8


def test_every_measured_value_is_still_on_the_page():
    assert {"RS line", "RS line, 52-week high", "Relative volume", "Up/down volume", "Mansfield relative strength"} <= _numbers(_stock(_any_symbol()))


def test_no_author_s_conclusion_names_another():
    for name, _, _, _, said in _stock(_any_symbol())["authors"]:
        assert not any(other in said for other in ("Weinstein", "Neil", "Minervini") if other not in name)


def test_what_a_waiting_stock_waits_for_is_said():
    wait_symbol = _wait_symbol()
    if wait_symbol is None:
        pytest.skip("no WAIT symbol in the live snapshot")
    assert any("waiting for" in n for n in _stock(wait_symbol)["notes"])


def test_no_exception_across_a_sample_of_symbols():
    """A structural regression here would crash every stock page, not one."""
    for symbol in pd.read_csv(RESEARCH_PATH)["Symbol"].dropna().astype(str).sample(5, random_state=0):
        assert _stock(symbol)["authors"]


# --- one verdict ---------------------------------------------------------------


def test_the_label_and_its_reason_are_the_published_ones():
    """The page shows the locked decision, never a second one of its own."""
    symbol = _any_symbol()
    research = pd.read_csv(RESEARCH_PATH).set_index("Symbol")
    shown = _stock(symbol)
    assert shown["row"]["a"] == research.at[symbol, "Action"] and shown["reason"] == site.plain(research.at[symbol, "Action_Reason"])


def test_minervini_is_labelled_context_not_a_vote():
    assert "Minervini’s reading is context, not a vote" in SITE_JS


def test_a_full_template_pass_can_sit_beside_a_non_buy_action():
    """Minervini does not vote: a stock can meet all eight and still not be a BUY."""
    research = pd.read_csv(RESEARCH_PATH)
    found = research[(research["Trend_Template_Score"] == 8) & ~research["Action"].str.startswith("BUY")]
    if found.empty:
        pytest.skip("every full pass is a BUY today")
    shown = _stock(found["Symbol"].iloc[0])
    assert shown["authors"][2][2] == "8 of 8" and shown["row"]["a"] == found["Action"].iloc[0]


def test_an_author_with_nothing_to_say_says_nothing():
    """A row with no classifiable Stage, RS or v2.2 evidence yields no quotes."""
    from rs_stages import signal_card

    empty_row = pd.Series({"Stage": None, "RS_Score": float("nan")})
    assert signal_card.weinstein_line(empty_row) == ""
    assert signal_card.oneil_line(empty_row) == ""
    assert signal_card.minervini_line(empty_row) == ""
