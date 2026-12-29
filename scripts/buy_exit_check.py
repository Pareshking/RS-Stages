"""After buy_exit_test.py: limits near 20% below the 52-week high, with gains still open at the end taxed too. Made after seeing the results.

    python scripts/buy_exit_check.py PARESH_REPO PRICE_DIR LIST
"""
import sys

import numpy as np
import pandas as pd

import base_test as bt
import buy_exit_test as x

repo, prices, key = sys.argv[1:4]
b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
g, dates = b.g, b.lab.dates
buy = b.live & (g["stage"] == 2) & (g["rs"] >= 80) & ~g["below50"]
week = dates.to_period("W-FRI")
ends = np.flatnonzero(np.r_[week[1:] != week[:-1], False])
allowed = [np.ones(b.lab.px.shape[1], bool)] + [np.random.default_rng(s).random(b.lab.px.shape[1]) >= .2 for s in range(1, x.RUNS)]
known, top = x.rules(b), b.lab.high(247)
tests = {k: known[k] for k in ("RS 50 only", "rank 60", "rank 150")} | {f"{n}% off high": known["RS 50 only"] & (b.lab.px >= (1 - n / 100) * top) for n in (16, 18, 20, 22, 24, 30)}
for span, (p, q) in x.SPANS[key].items():
    a, z = max(b.lab.start - 1, dates.searchsorted(pd.Timestamp(p))), dates.searchsorted(pd.Timestamp(q), side="right") - 1
    when, got = ends[(ends >= a) & (ends < z - 1)], {}
    shut = when[-1]                                                     # everything is sold, and taxed, on the last trade
    for name, stay in tests.items():
        end = stay.copy()
        end[shut] = False
        got[name] = np.array([(x.rate(e := x.run(b, end, buy & ok, when, a, z, .003, True)[0]), x.fall(e)) for ok in allowed])
    now = got["RS 50 only"]
    for name, r in got.items():
        print(f"{key:18} {span} {name:13} return {np.median(r[:, 0]):5.1f}  fall {np.median(r[:, 1]):6.1f}  better {(r[:, 0] > now[:, 0]).sum():2}  shallower {(r[:, 1] > now[:, 1]).sum():2}")
