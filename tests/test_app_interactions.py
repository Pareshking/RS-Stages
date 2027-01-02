"""The addresses and lists behind the controls of the Stocks and Market pages.

The controls themselves run in the browser: `tests/browser/check.js` clicks them.
"""
import pandas as pd
import pytest

from rs_stages.market import industry_leadership
from rs_stages.movers import transitions
from rs_stages.ui import site
from rs_stages.ui.loaders import load_snapshot
from tests.pages import page, store
from tests.test_streamlit_navigation import _open

SNAP = load_snapshot()


def test_every_industry_opens_its_own_stocks():
    given = store(_open("Industries"))
    for name, stocks in SNAP.research.groupby("Industry")["Symbol"]:
        asked = site.route({"view": "Industries", "industry": name}, set(), SNAP.research["Industry"].unique().tolist())
        assert asked["page"] == "stocks" and {r["s"] for r in given["rows"] if r["i"] == asked["industry"]} == set(stocks), name


def test_an_industry_with_an_ampersand_survives_the_address():
    at = _open("Industries", industry="Metals & Mining")
    assert page(at)["route"] == {"page": "stocks", "industry": "Metals, mining"}


def test_without_an_industry_the_market_page_opens():
    assert page(_open("Industries"))["route"] == {"page": "market"} == page(_open("Industries", industry="No such thing"))["route"]


def test_the_industry_table_holds_every_industry():
    ranked = industry_leadership(SNAP.research)
    shown = store(_open("Market"))["I"]
    assert [r[1] for r in shown] == ranked["Stocks"].tolist() and sum(r[1] for r in shown) == SNAP.research["Industry"].notna().sum()


def test_every_changed_stock_is_reachable():
    """No group is cut short on its way to the page: the page shows 20 and a button for the rest."""
    if SNAP.previous is None:
        pytest.skip("no previous snapshot published in this checkout")
    shown = {len(g[2]) for g in store(_open("Movers"))["CH"]}
    assert {len(g["rows"]) for g in transitions(SNAP.research, SNAP.previous).values()} <= shown


@pytest.mark.parametrize("stage", [1, 2, 3, 4])
def test_a_stage_in_the_address_is_understood(stage):
    at = _open("Screener", stage=f"Stage {stage}")
    assert page(at)["route"] == {"page": "stocks", "stage": stage}
    assert sum(r["st"] == stage for r in store(at)["rows"]) == SNAP.research["Stage"].astype(str).str.startswith(f"Stage {stage}").sum()


def test_the_stocks_are_sent_once_each_and_strongest_first():
    rows = store(_open("Stocks"))["rows"]
    rs = pd.Series([r["rs"] for r in rows], dtype=float).dropna()
    assert sorted(r["s"] for r in rows) == sorted(SNAP.research["Symbol"]) and rs.is_monotonic_decreasing
