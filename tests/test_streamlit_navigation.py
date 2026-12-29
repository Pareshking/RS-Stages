"""Regression coverage for Streamlit interaction/rerun failures.

A plain HTTP health check only proves that the initial script can boot. This test
explicitly changes the navigation widget and reruns the real production entrypoint,
which is the execution pattern that previously exposed the white-page crash.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

# AppTest resolves a relative path against the file that calls it, which would
# look for tests/app.py. The entrypoint under test is the repository's own.
ENTRYPOINT = str(Path(__file__).resolve().parent.parent / "app.py")

SECTIONS = {
    "Today": ["Dashboard"],
    "Stocks": ["Screener", "Setups"],
    "Market": ["Market", "Industries", "Movers"],
    "Portfolios": ["Track record", "Surge portfolio", "Surge", "BUY portfolio", "Live test"],
    "Guide": ["Methodology"],
}


def _open(view=None, **params):
    at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
    for key, value in ({"view": view} if view else {}).items() | params.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception
    return at


def test_production_navigation_survives_repeated_reruns():
    """Every page, reached the way a visitor does: a section, then a page in it."""
    at = _open()
    assert at.session_state["view"] == "Dashboard"
    for section, pages in [*SECTIONS.items(), ("Today", ["Dashboard"])]:
        at.button_group(key="nav_section").set_value(section).run()
        assert not at.exception and at.session_state["view"] == pages[0]
        for page in pages[1:]:
            at.button_group(key="nav_page").set_value(page).run()
            assert not at.exception and at.session_state["view"] == page
        assert pages == ["Dashboard"] or at.query_params["view"] == pages[-1]


def test_every_older_address_still_opens_its_page():
    for view in [v for pages in SECTIONS.values() for v in pages] + ["Stock"]:
        assert _open(view).session_state["view"] == view
    for old, new in {"Clean Climb": "Surge", "Climb portfolio": "Surge portfolio"}.items():
        at = _open(old)
        assert at.session_state["view"] == new and at.query_params["view"] == new
    assert _open("No such page").session_state["view"] == "Dashboard"


def test_the_search_box_opens_a_stock_and_the_address_follows():
    at = _open("Market")
    symbol = at.selectbox(key="find_stock").options[5].split(" · ")[0]
    at.selectbox(key="find_stock").set_value(symbol).run()
    assert not at.exception
    assert at.session_state["view"] == "Stock" and at.session_state["symbol"] == symbol
    assert at.query_params["symbol"] == symbol
    at.button_group(key="nav_section").set_value("Today").run()
    assert at.session_state["view"] == "Dashboard" and "symbol" not in at.query_params


def test_links_carry_their_filters():
    at = _open("Screener", stage="Stage 1")
    assert at.selectbox(key="screener_stage").value == "Stage 1 · Basing"
    assert _open("Screener", list="BUY").button_group(key="screener_preset").value == "BUY"
