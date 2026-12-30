"""Moves the BUY portfolio on by a session. Safe to run any number of times.

    python scripts/buy_list_update.py

The first run after the close of `climb.START` fixes the first list, hours before the market opens and it is bought.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_stages import buy_list  # noqa: E402
from rs_stages.prices import closes, index_close, renamed  # noqa: E402

UNIVERSE = buy_list.ROOT.parent / "data" / "ind_niftytotalmarket_list.csv"
HISTORY = 800           # days of prices: RS needs a year, and so may a stock that is due to be sold


def save(name: str, table: pd.DataFrame, **kw) -> None:
    buy_list.ROOT.mkdir(exist_ok=True)
    table.to_csv(buy_list.ROOT / f"{name}.csv", date_format="%Y-%m-%d", **kw)


def main() -> None:
    last = (pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(days=1)).tz_localize(None).normalize()     # a session's prices are published overnight
    members = sorted(s for s in pd.read_csv(UNIVERSE)["Symbol"].astype(str) if not s.startswith("DUMMY"))
    old = buy_list.load()
    held, trades, track = buy_list.begin() if old["track"] is None else (old["holdings"], old["trades"], old["track"])
    start = old["first"]
    held = held.assign(symbol=held["symbol"].replace(renamed(held["symbol"], members)))           # a new symbol is not a new company
    start = None if start is None else start.rename(index=renamed(start.index, members))         # looked up apart: this list keeps the old symbol
    names = sorted({*members, *held["symbol"], *([] if start is None else start.index)} - {buy_list.CASH})
    close = closes(names, min(held["bought"].min(), last) - pd.Timedelta(days=HISTORY), last).drop(columns="NIFTY_500")
    if start is None:
        if buy_list.START not in close.index:
            print(f"The first list needs the close of {buy_list.START.date()}; nothing to do yet.")
            return
        table = buy_list.signals(close, members, buy_list.START)
        start = table.reindex([*table.index, *sorted(set(members) - set(table.index))]).assign(buy=lambda d: d["buy"].eq(True)).round(6)
        save("first_list", start)
    choose = lambda day: start if day == buy_list.START else buy_list.signals(close, members, day)  # noqa: E731
    held, trades, track = buy_list.advance(held, trades, track, close, index_close(), list(start.index), choose, new := [])
    if new:                                                                     # only ever added to
        fresh = not (buy_list.ROOT / "diary.csv").exists()
        save("diary", pd.DataFrame(new), mode="a", header=fresh, index=False, float_format="%.6f")
    save("holdings", held, index=False, float_format="%.6f")
    save("trades", trades, index=False, float_format="%.6f")
    save("track", track.round(4))
    print(f"BUY portfolio up to {track.index[-1].date()}")
    print(track.tail(3).round(2).to_string())


if __name__ == "__main__":
    main()
