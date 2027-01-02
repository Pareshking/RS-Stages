"""One standard term for each idea, on every page (docs/UI_SPEC.md, Terminology). The home-made words they replaced must not come back."""
import ast
import re
from pathlib import Path

import pytest

from rs_stages import live_test
from rs_stages.ui.words import SETUPS
from tests.pages import fixed_words, page, store, texts
from tests.test_record import not_started, open_record, started, words  # noqa: F401  (fixtures)
from tests.test_streamlit_navigation import SECTIONS, _open

ROOT = Path(__file__).resolve().parents[1]
#: Every file whose text can reach a page.
FILES = ["app.py", *(f"rs_stages/{n}.py" for n in ("actions", "climb", "live_test", "movers", "record", "screener", "signal_card")),
         *(f"rs_stages/ui/{n}.py" for n in ("books", "charts", "components", "dispatch", "loaders", "site", "theme", "words"))]
OLD = [
    # performance
    r"\bthe lead\b", r"\ba lead\b", r"\blead over\b", r"\blead a year\b", r"\blead, points\b", r"^(?-i:Lead)$", r"points (a year )?(ahead|behind)", r"months ahead", r"\bahead of\b",
    r"compare with", r"^comparison$", r"of the comparison", r"another comparison", r"since the start", r"(month|year) so far", r", so far\b", r"^a year$", r"% a year\b",
    r"(largest|worst|deepest) fall\b(?! from a peak)", r"below (its|the) peak", r"falls from the peak", r"made good", r"yearly swing", r"move per 1%", r"usual gap",
    r"\bpast (tests?|record)\b", r"test on old prices", r"stocks? (held )?equally", r"held equally", r"which stocks made", r"(helped|hurt) most", r"return record",
    r"changed every week", r"weekly version", r"without the 100 largest", r"half in cash in weak", r"on course\?", r"against chance", r"random lists", r"sold at a profit",
    r"value of ₹100", r"₹100 is now", r"next review", r"reviewed (once|weekly|monthly)", r"\blow swing\b",
    # prices and volume
    r"\b(10|30)-week (average )?line\b", r"\b\d+-session average", r"tightening range", r"contracting base", r"rs leading price", r"leading price", r"stacked \(2", r"range now", r"volume now",
    r"to breakout", r"next breakout level", r"level it broke", r"traded a day", r"trading above ₹", r"volume ratio", r"\bu/d\b", r"heavy selling ended", r"\b(rs|score) place\b", r"^(?-i:Place)$",
]
VIEWS = [v for pages in SECTIONS.values() for v in pages] + ["Stock"]


def old_words(text: str) -> list[str]:
    return [p for p in OLD if re.search(p, text.strip(), re.I)]


def shown(at) -> list[str]:
    """Every word a visitor can read on a page: text, tooltips, buttons, pickers and their help. Charts and `site.js` are covered by the source checks."""
    parts = [m.value for m in at.markdown]
    found = [t for part in parts for t in re.split(r"<[^>]+>", part)] + [t for part in parts for t in re.findall(r'(?:title|aria-label)="([^"]*)"', part)]
    for widget in [*at.button_group, *at.selectbox, *at.toggle, *at.multiselect, *at.slider, *at.expander, *at.get("download_button")]:
        proto = getattr(widget, "proto", None)
        found += [str(getattr(widget, "label", "") or ""), str(getattr(proto, "help", "") or ""), *map(str, getattr(widget, "options", None) or [])]
    return found + [t for t in re.split(r"<[^>]+>", "\n".join(texts(page(at)) + texts(store(at))))]


def check(at) -> None:
    assert [(t, old_words(t)) for t in shown(at) if old_words(t)] == []


@pytest.mark.parametrize("view", VIEWS)
def test_no_page_uses_a_home_made_term(view):
    check(_open(view))


@pytest.mark.parametrize("book", ["Surge", "Surge weekly", "Half cash", "S1", "S6"])
def test_no_track_record_uses_a_home_made_term(book, started):  # noqa: F811
    for kind in ("live", "past"):
        check(open_record(book, record=kind))


def test_no_setup_list_uses_a_home_made_term():
    for name in SETUPS:
        check(_open("Setups", list=name))


def test_the_page_script_uses_no_home_made_term():
    found = fixed_words()
    assert any("equal-weight universe" in t for t in found) and any(t.startswith("Most of this site starts") for t in found)
    assert [(t, old_words(t)) for t in found if old_words(t)] == []


@pytest.mark.parametrize("name", FILES)
def test_no_text_in_the_code_uses_a_home_made_term(name):
    """Also covers what a test page does not show: chart legends, file names, and messages for rare cases."""
    tree = ast.parse((ROOT / name).read_text(encoding="utf-8"))
    comments = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    texts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in comments]
    assert [(t, old_words(t)) for t in texts if old_words(t)] == []


def test_the_standard_terms_are_on_the_track_record_and_explained_in_the_guide(not_started):  # noqa: F811
    record, guide = words(open_record("Surge")), [t[0] for t in store(_open("Methodology"))["terms"]]
    for term in ("CAGR", "Since inception", "Excess return", "Max drawdown", "Volatility", "Beta", "Tracking error", "Equal-weight universe", "Backtest"):
        assert term in record and (term in guide or term == "Max drawdown" and "Drawdown" in guide), term


def test_the_check_itself_catches_the_old_words():
    for text in ("Lead a year", "Lead", "Largest fall", "A year, since the start", "All stocks equally", "Past test, Oct 2021", "Yearly swing", "above its 30-week line"):
        assert old_words(text), text
    assert set(live_test.RULES) == {"S1", "S2", "S3", "S4", "S5", "S6"} and not old_words("Excess return (pp a year)")
