"""Regression coverage for Streamlit interaction/rerun failures.

A plain HTTP health check only proves that the initial script can boot. This test
explicitly changes the page and reruns the real production entrypoint,
which is the execution pattern that previously exposed the white-page crash.
"""

import re
from pathlib import Path

from streamlit.testing.v1 import AppTest

from rs_stages.ui import site
from tests.pages import SITE_JS, page, store

# AppTest resolves a relative path against the file that calls it, which would
# look for tests/app.py. The entrypoint under test is the repository's own.
ENTRYPOINT = str(Path(__file__).resolve().parent.parent / "app.py")

#: Every address the site has used. All of them must keep working.
SECTIONS = {
    "Today": ["Today", "Dashboard"],
    "Stocks": ["Stocks", "Screener", "Setups", "Surge"],
    "Market": ["Market", "Industries", "Movers"],
    "Portfolios": ["Portfolios", "Track record", "Surge portfolio", "BUY portfolio", "Live test"],
    "Guide": ["Guide", "Methodology"],
}


def _open(view=None, **params):
    at = AppTest.from_file(ENTRYPOINT, default_timeout=30)
    for key, value in ({"view": view} if view else {}).items() | params.items():
        at.query_params[key] = value
    at.run()
    assert not at.exception
    return at


def test_production_navigation_survives_repeated_reruns():
    """Every page in one visit, in the order a visitor might open them, and back to the first."""
    at = _open()
    assert page(at)["route"] == {"page": "today"}
    first = store(at)
    for view, name in [("Stocks", "stocks"), ("Stock", "stock"), ("Market", "market"), ("Portfolios", "portfolios"), ("Track record", "record"), ("Guide", "guide"), ("Today", "today")]:
        at.query_params["view"] = view
        at.run()
        assert not at.exception and page(at)["route"]["page"] == name
        assert (page(at)["detail"] is not None) == (name == "stock") and bool(at.button_group) == (name == "record")
    assert store(at) == first                                   # so the browser is not sent it again


def test_every_older_address_still_opens_its_page():
    for section, views in SECTIONS.items():
        for view in views:
            got = page(_open(view))["route"]["page"]
            assert got == ("record" if view == "Track record" else section.lower()), view
    assert page(_open("Clean Climb"))["route"] == {"page": "stocks", "list": "scores"} and page(_open("Climb portfolio"))["route"] == {"page": "portfolios", "book": "Surge"}
    assert page(_open("Live test"))["route"]["book"] == "S1" and page(_open("BUY portfolio"))["route"]["book"] == "BUY list"
    assert page(_open("No such page"))["route"] == {"page": "today"}


def test_every_link_in_the_page_script_is_an_address_the_site_knows():
    linked = {v.replace("%20", " ") for v in re.findall(r"\?view=([A-Z][A-Za-z ]+)", SITE_JS)} | set(re.findall(r"view:'([^']+)'", SITE_JS))
    assert linked and linked <= set(site.VIEWS)


def test_the_page_script_reads_only_what_it_is_given():
    """A field renamed in Python would otherwise show as "undefined" on the page."""
    given = store(_open())
    assert set(re.findall(r"\bD\.(\w+)", SITE_JS)) <= set(given) and set(re.findall(r"\bW\.(\w+)", SITE_JS)) <= set(given["w"])
    live, past = given["P"]["Surge"]["live"], given["P"]["Surge"]["past"]
    assert set(re.findall(r"\bL\.(r|eq|n|dd|dr|days|line|rank)\b", SITE_JS)) - {"rank"} <= set(live)
    assert set(re.findall(r"\bq\.(cagr|end|dd|beat|vol|beta|te|wd|how|fell|luck|cols|cal|line)\b", SITE_JS)) <= set(past)


def test_a_click_changes_the_address_and_nothing_else(monkeypatch):
    """The browser reports an opened page; only the site's own keys reach the address."""
    import app
    asked = {}
    monkeypatch.setattr(app, "state", {app.SITE: {"at": {"id": "1", "url": "?view=Stock&symbol=M%26M&evil=1"}}})
    monkeypatch.setattr(app.st, "query_params", type("Q", (), {"from_dict": staticmethod(asked.update)}))
    app._moved()
    assert asked == {"view": "Stock", "symbol": "M&M"}


def test_a_stock_address_brings_that_stock_and_leaving_it_drops_it():
    at = _open("Stock", symbol="TCS")
    assert page(at)["route"] == {"page": "stock", "symbol": "TCS"} and page(at)["detail"]["s"] == "TCS"
    at.query_params.clear()
    at.run()
    assert page(at)["route"] == {"page": "today"} and page(at)["detail"] is None
    assert page(_open("Stock"))["detail"]["authors"]              # no symbol: the strongest BUY stock


def test_links_carry_their_filters():
    assert page(_open("Screener", stage="Stage 1"))["route"] == {"page": "stocks", "stage": 1}
    for name in ("BUY", "SELL", "VCP"):
        assert page(_open("Screener", list=name))["route"] == {"page": "stocks", "list": name}
    assert page(_open("Portfolios", list="S3", record="past"))["route"] == {"page": "portfolios", "book": "S3", "kind": "past"}
