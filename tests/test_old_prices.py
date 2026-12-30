"""The site shows the date of its prices and says so when they are old."""
import pandas as pd
import pytest

from rs_stages import buy_list, climb, prices
from tests.test_app_interactions import _app, _markdown

WARNING = "last updated for the close on"


def at(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="Asia/Kolkata")


@pytest.mark.parametrize("newest, now, old", [
    ("2026-12-24", "2026-12-27 12:00", False),      # Christmas was a holiday
    ("2026-12-24", "2026-12-28 12:00", False),      # Monday: Monday's own close is not due yet
    ("2026-12-24", "2026-12-29 08:00", False),      # before the morning's update is done
    ("2026-12-24", "2026-12-29 10:00", True),
    ("2026-12-28", "2026-12-29 12:00", False),
    ("2026-12-28", "2026-12-30 12:00", False),      # one missed update looks the same as a holiday
    ("2026-12-28", "2026-12-31 12:00", True),
])
def test_old_means_more_than_one_weekday_is_missing(newest, now, old):
    assert prices.is_old(pd.Timestamp(newest), at(now)) is old


@pytest.mark.parametrize("view", ["Setups", "Industries", "Market"])
def test_the_page_shows_the_date_of_its_prices(view):
    assert "Prices are from the close on" in _markdown(_app(view))


@pytest.mark.parametrize("view", ["Dashboard", "Screener", "Setups", "Stock", "Surge", "Surge portfolio", "BUY portfolio", "Track record"])
def test_every_page_warns_once_when_its_prices_are_old(view, monkeypatch):
    for module in (climb, buy_list):                    # as if the portfolios had started, whatever the saved files hold today
        data = module.load() | dict(zip(("holdings", "trades", "track"), module.begin()))
        data["first"] = climb.load()["scores"] if module is climb else climb.load()["scores"].set_index("symbol").assign(rs=90.0, buy=True)
        monkeypatch.setattr(module, "load", lambda data=data: data)
    monkeypatch.setattr(prices, "is_old", lambda newest: True)
    assert _markdown(_app(view)).count(WARNING) == 1
    monkeypatch.setattr(prices, "is_old", lambda newest: False)
    assert WARNING not in _markdown(_app(view))
