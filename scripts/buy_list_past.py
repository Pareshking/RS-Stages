"""Writes buy_list/past.csv: the BUY portfolio's rule on the past, for the Track record page. Run by hand; not part of the daily job.

    python scripts/buy_list_past.py PARESH_REPO PRICE_DIR

Nifty Total Market members as of each date, next-session closes, 0.15% a side, no dividends, before tax. The live code runs on the old
prices. It also prints other sale levels, other starting weeks and random choices from the same list, to show how much was luck.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import base_test as bt  # noqa: E402

from rs_stages import buy_list, climb  # noqa: E402
from rs_stages.prices import index_close  # noqa: E402

repo, prices = sys.argv[1:3]
b = bt.Bench(repo, prices, "nifty_total_market")
lab, g, index = b.lab, b.g, index_close()
names, row = list(lab.cols), {d: i for i, d in enumerate(lab.dates)}
buy = b.live & (g["stage"] == 2) & (g["rs"] >= buy_list.BUY_RS) & ~g["below50"]
close = pd.DataFrame(lab.px, lab.dates, names)


def choose(day, rng=None):
    i = row[day]
    t = pd.DataFrame({"blend": g["blend"][i], "rs": g["rs"][i], "buy": buy[i]}, names)[b.live[i]]
    return t.sort_values("blend", ascending=False, kind="stable") if rng is None else t.sample(frac=1, random_state=rng)


def run(start, rng=None, sell=buy_list.SELL_RS):
    buy_list.SELL_RS = sell
    begins = lab.dates[start]
    got = buy_list.advance(*buy_list.begin(begins), close.iloc[start:], index, [n for n, m in zip(names, lab.member[start]) if m], lambda day: choose(day, rng))
    buy_list.SELL_RS = 50
    return got


def says(name, track, trades):
    v = track[buy_list.BOOK]
    held = (trades["sold"] - trades["bought"]).dt.days.mean() / 7
    print(f"{name:>22}: {((v.iloc[-1] / v.iloc[0]) ** (365.25 / (v.index[-1] - v.index[0]).days) - 1) * 100:5.1f}% a year, fall {(v / v.cummax() - 1).min() * 100:5.1f}%, "
          f"{len(trades)} sold, {(trades['gain'] > 0).mean() * 100:.0f}% won, {held:.0f} weeks")


buy_list.complete = lambda close, universe: close           # the research prices are already filled and complete
held, trades, track = run(lab.start - 1)
assert np.allclose(track["all"] / 100, bt.st.held_universe(lab, buy_list.COST).reindex(track.index), rtol=1e-9)      # as Surge's backtest has it
track["nifty500"] = index.reindex(track.index)               # from the same first day as Surge's backtest
track = (100 * track / track.iloc[0])[:climb.BACKTEST_END]           # every backtest on the page ends where the live records begin
assert track.notna().all().all() and index.index.isin(track.index)[index.index >= track.index[0]][:len(track)].all()
track.round(4).to_csv(buy_list.ROOT / "past.csv")
says("the rule", track, trades)
says("every stock", track.assign(buy=track["all"]), trades)
if "more" in sys.argv:
    for level in (40, 60, 70):
        says(f"sell below {level}", *run(lab.start - 1, sell=level)[:0:-1])
    for weeks in (4, 13, 26):
        says(f"starting {weeks} weeks later", *run(lab.start - 1 + 5 * weeks)[:0:-1])
    for seed in range(8):
        says(f"random order {seed}", *run(lab.start - 1, np.random.RandomState(seed))[:0:-1])
