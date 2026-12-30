"""Ranking on the month's second-last session and trading on its last, against today's timing and every other day.

    python scripts/month_end_timing_test.py PARESH_REPO PRICE_DIR LIST        # nifty_500, nifty_total_market or early

Plan: docs/research/MONTH_END_TIMING_PLAN_2026-12-30.md. Read-only research; the app does not import it.
"""
import sys

import numpy as np
import pandas as pd

import base_test as bt
import buy_exit_test as be
from rs_stages import climb

repo, prices, key = sys.argv[1:4]
b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
lab, g, dates = b.lab, b.g, b.lab.dates
px, T = lab.px, len(dates)
week, month = dates.to_period("W-FRI"), dates.to_period("M")
week_last = np.flatnonzero(np.r_[week[1:] != week[:-1], True])
month_last = np.flatnonzero(np.r_[month[1:] != month[:-1], False])
ema, high = lab.ema(climb.TREND), lab.high(climb.HIGH)
begin = max(lab.start - 1, 300)


def score(i):
    """Surge's score at session i: the 53 weekly closes ending with i itself."""
    rows = np.r_[week_last[week_last < i][-climb.WEEKS:], i]
    w = px[rows]
    gain, walked = w[-1] / w[0] - 1, np.abs(np.diff(w, axis=0)).sum(0)
    with np.errstate(all="ignore"):
        out = np.clip(gain * np.abs(w[-1] - w[0]) / walked, 0, None)
    return np.where(np.isfinite(w).all(0), out, np.nan)


def surge(i, held):
    x = score(i)
    who = b.live[i] & (x > 0) & (px[i] > ema[i]) & (px[i] >= climb.NEAR * high[i])
    order = np.argsort(-np.where(who, x, -np.inf), kind="stable")[:who.sum()]
    return {int(j) for j in order[:climb.STAY] if j in held}, [int(j) for j in order[:60]]


def says(name, e, sold=None):
    half = e.index[0] + (e.index[-1] - e.index[0]) / 2
    print(f"{key:18} {name:36} {be.rate(e):6.1f}% a year  first half {be.rate(e[:half]):6.1f}  second {be.rate(e[half:]):6.1f}  fall {be.fall(e):6.1f}%" + (f"  {sold}" if sold is not None else ""), flush=True)
    return be.rate(e)


inside = lambda r: r[(r >= begin) & (r < T - 2)]  # noqa: E731
last_week = np.array([i for i in week_last if (climb.friday(dates[i]) + pd.Timedelta(days=7)).month != climb.friday(dates[i]).month])
days = {"Surge now: last week of month": last_week, "Surge asked: second-last session": month_last - 1}
first = max(inside(r)[0] for r in days.values())                # every version is measured over the same days
got = {}
for name, r in days.items():
    e, x = lab.run(surge, inside(r), n=climb.SIZE, cap=climb.CAP, cost=climb.COST)
    got[name] = says(name, e[dates[first + 25]:], f"{x['trades'] / (len(e) / 248):.0f} trades a year")
other = [be.rate(lab.run(surge, inside(month_last - k), n=climb.SIZE, cap=climb.CAP, cost=climb.COST)[0][dates[first + 25]:]) for k in range(20)]
print(key, "Surge by sessions before the month's end, 0 to 19:", np.round(other, 1).tolist(), "middle", round(float(np.median(other)), 1), flush=True)

buy = b.live & (g["stage"] == 2) & (g["rs"] >= 80) & ~g["below50"]
stay = b.live & (g["rs"] >= 50)
a, z = inside(month_last - 1)[0], T - 1
for name, r in {"BUY now: every week": week_last, "BUY asked: once a month": month_last - 1}.items():
    r = np.unique(np.r_[a, r[(r >= a) & (r < z - 1)]])
    e, sold = be.run(b, stay, buy, r, a, z, .0015, False)
    says(name, e, f"{len(sold) / (len(e) / 248):.0f} sales a year")
    luck = [be.rate(be.run(b, stay, buy & (np.random.default_rng(s).random(px.shape[1]) >= .2), r, a, z, .0015, False)[0]) for s in range(1, 25)]
    print(key, name, "with a random fifth of stocks left out, 24 tries: middle", round(float(np.median(luck)), 1), "range", round(min(luck), 1), "to", round(max(luck), 1), flush=True)
