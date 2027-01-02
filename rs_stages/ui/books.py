"""The paper portfolios as the site names and shows them. The rules themselves live in climb, buy_list and live_test."""
from __future__ import annotations

import pathlib

import pandas as pd

from .. import buy_list, climb, live_test, record
from .theme import fmt_date

#: Every paper portfolio with a record: key -> name. The keys are used in links. MAIN is the one that matters; the rest are experiments beside it.
MAIN = "Surge"
VARIANTS = {
    "Surge weekly": ("weekly", "Surge weekly rebalance", "It keeps only the 20 strongest stocks and is rebalanced weekly instead of monthly."),
    "Half cash": ("half", "Surge with 200-DMA cash filter", "It holds what Surge holds. When the Nifty 500 ends a week below its 200-day moving average (200-DMA), half the money moves to cash. "
                  "It goes back in once the index ends a week above it. The cash earns nothing here."),
}
#: The portfolio of the site's own BUY list. Not plain "BUY": in an address that already means a filter.
BUYS = "BUY list"
BOOKS = {"Surge": "Surge portfolio"} | {k: name for k, (_, name, _) in VARIANTS.items()} | {BUYS: "BUY portfolio"} | {k: name for k, (name, _) in live_test.RULES.items()}
#: Names short enough for a button, a table head and a file. The rest use their key.
SHORT = {"Half cash": "Surge 200-DMA filter"}

#: Every paper portfolio was bought at this close.
SINCE = "31 Dec 2026"
ONLY_BOUGHT = f"The stocks were bought at the close on {SINCE}, so this is only trading costs so far, and the index counts as 0%."


def since_bought(track: pd.DataFrame) -> pd.DataFrame:
    """A live record from the evening of the purchase, so that its costs do not read as a fall in prices."""
    return track.iloc[1:] if len(track) > 1 else track


def finished_months(track: pd.DataFrame) -> pd.DataFrame:
    """A live record up to the end of its last whole month."""
    last = track.index[-1]
    return track if climb.month_end(last)[1] <= last else track[track.index < last.replace(day=1)]


def next_check(day: pd.Timestamp) -> str:
    """When a weekly portfolio is next looked at, for a record that ends on `day`."""
    left = pd.bdate_range(day + pd.Timedelta(days=1), climb.friday(day)).difference(climb._closed())
    return f"Next check: after the last close of the week ending {fmt_date(climb.friday(day))}." if len(left) else "This week's last close is in, so any trade it calls for is made at the next session's close."


def only_bought(track: pd.DataFrame) -> bool:
    """Whether the record holds the money put in and the evening of the purchase, and no price has moved since."""
    return len(track) == 2


ALL, N500, TRI = "Equal-weight universe", "Nifty 500", "Nifty 500 TRI"
OTHER = {ALL: "the equal-weight universe", N500: "the Nifty 500 (price return)", TRI: "the Nifty 500 TRI"}
LIVE, PAST = "live", "past"


TRI_FILE = pathlib.Path(__file__).resolve().parents[2] / "data" / "nifty500_tri.csv"


def book_title(book: str) -> str:
    return f"{book} · {BOOKS[book]}" if book in live_test.RULES else BOOKS[book]


def how_chosen(book: str) -> str:
    """Why the backtest flatters this portfolio. Never leave it out beside a figure from it."""
    if book == "S6":
        return "The idea comes from a published paper, but we chose it after seeing these years, so expect less from it."
    if book in live_test.RULES:
        return "The rule is one of the best of 3,886 tried on these same years, so luck helped it a lot. Expect much less from it."
    if book == BUYS:
        return "Selling below RS 50 was chosen on 2010 to 2020 only, but the BUY rule was already known to have done well in these years, so expect less from it."
    return "The rule was chosen after seeing these years, so expect less from it."


def group(book: str) -> int:
    """Which of the frames in `records` holds this portfolio."""
    return 1 if book in live_test.RULES else 2 if book == BUYS else 0


def records() -> dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]]:
    """For the live record and the backtest: (Surge, the lists, the BUY portfolio) as daily values of 100, with the same line names everywhere."""
    names = {"monthly": MAIN} | {column: k for k, (column, _, _) in VARIANTS.items()} | {"all": ALL, "universe": ALL, "nifty500": N500, buy_list.BOOK: BUYS}
    data, lists = climb.load(), live_test.load()[1]
    mine = pd.DataFrame() if data["track"] is None else data["track"].rename(columns=names)
    lists = pd.DataFrame() if lists is None else record.with_start(lists.rename(columns=names)[[*live_test.RULES, ALL, N500]], mine.index if len(mine) else None)
    kept = buy_list.load()
    past, past_lists, buys, past_buys = (pd.DataFrame() if t is None else t.rename(columns=names) for t in (data["past"], live_test.load_past(), kept["track"], kept["past"]))
    tri = pd.read_csv(TRI_FILE, index_col="date", parse_dates=True)["tri"] if TRI_FILE.exists() else pd.Series(dtype=float)
    mine, lists, buys, past, past_lists, past_buys = (t if t.empty else t.assign(**{TRI: record.against_index(t, N500, tri)}) for t in (mine, lists, buys, past, past_lists, past_buys))
    return {LIVE: (mine, lists, buys), PAST: (past, past_lists, past_buys)}
