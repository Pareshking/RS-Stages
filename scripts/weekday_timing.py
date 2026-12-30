"""The weekly portfolios traded on each weekday: does Friday beat Monday?

    python scripts/weekday_timing.py PARESH_REPO PRICE_DIR LIST        # nifty_500, nifty_total_market or early

Plan: docs/research/WEEKDAY_PLAN_2026-12-30.md. Read-only research; the app does not import it.
"""
import sys
from functools import cache

import numpy as np

import base_test as bt
import buy_exit_test as be
from rs_stages import climb

DAYS, TRIES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday"), 20

repo, prices, key = sys.argv[1:4]
b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
lab, g, dates = b.lab, b.g, b.lab.dates
px, T = lab.px, len(dates)
week = dates.to_period("W-FRI")
week_last = np.flatnonzero(np.r_[week[1:] != week[:-1], True])
starts = np.r_[0, week_last[:-1] + 1]
begin = max(lab.start - 1, 300)


def ranked(weekday):
    """The session before each week's trade."""
    trade = [next((i for i in range(z, a - 1, -1) if dates[i].weekday() <= weekday), a) for a, z in zip(starts, week_last)]
    r = np.array(trade) - 1
    return r[(r >= begin) & (r < T - 2)]


@cache
def order(i):
    """Surge weekly's stocks in order: the 53 weekly closes ending with session i, no trend condition."""
    w = px[np.r_[week_last[week_last < i][-climb.WEEKS:], i]]
    gain, walked = w[-1] / w[0] - 1, np.abs(np.diff(w, axis=0)).sum(0)
    with np.errstate(all="ignore"):
        x = np.clip(gain * np.abs(w[-1] - w[0]) / walked, 0, None)
    who = b.live[i] & np.isfinite(w).all(0) & (x > 0)
    return np.argsort(-np.where(who, x, -np.inf), kind="stable")[:who.sum()]


buy = b.live & (g["stage"] == 2) & (g["rs"] >= 80) & ~g["below50"]
stay = b.live & (g["rs"] >= 50)
reviews = {d: ranked(k) for k, d in enumerate(DAYS)}
first = max(r[0] for r in reviews.values()) + 6                 # every day is measured from the same date, once all have bought
kept = [np.ones(px.shape[1], bool)] + [np.random.default_rng(s).random(px.shape[1]) >= .2 for s in range(1, TRIES + 1)]


def surge_weekly(day, use):
    def pick(i, held):
        o = [int(j) for j in order(i) if use[j]]
        return {j for j in o[:climb.SIZE] if j in held}, o[:60]
    return lab.run(pick, reviews[day], n=climb.SIZE, cap=climb.CAP, cost=climb.COST)[0]


def buy_list(day, use):
    r = reviews[day]
    return be.run(b, stay, buy & use, r[r < T - 2], r[0], T - 1, .0015, False)[0]


for name, run in (("Surge weekly", surge_weekly), ("BUY", buy_list)):
    rates = {}
    for day in DAYS:
        lines = [run(day, use)[dates[first]:] for use in kept]
        rates[day] = np.array([be.rate(e) for e in lines])
        e = lines[0]
        half = e.index[0] + (e.index[-1] - e.index[0]) / 2
        print(f"{key:18} {name:13} {day:10} {rates[day][0]:5.1f}%  halves {be.rate(e[:half]):5.1f} {be.rate(e[half:]):5.1f}  max drawdown {be.fall(e):5.1f}%  middle with a fifth left out {np.median(rates[day][1:]):5.1f}", flush=True)
    gap = (rates["Friday"] - rates["Monday"])[1:]
    print(f"{key:18} {name:13} Friday minus Monday, pairs: middle {np.median(gap):+.1f}, range {gap.min():+.1f} to {gap.max():+.1f}, Friday ahead {(gap > 0).sum()} of {TRIES}", flush=True)

# Added after the first look: BUY keeps its stocks for months, so the week it starts in matters. 24 starts, all measured from the same later day.
later, rates = dates[first + 24 * 5 + 5], {}
for day in ("Monday", "Friday"):
    r = reviews[day][reviews[day] < T - 2]
    rates[day] = np.array([be.rate(be.run(b, stay, buy, r[k:], r[k], T - 1, .0015, False)[0][later:]) for k in range(24)])
    print(f"{key:18} BUY {day} by start week, 24 starts: middle {np.median(rates[day]):.1f}, range {rates[day].min():.1f} to {rates[day].max():.1f}")
gap = rates["Friday"] - rates["Monday"]
print(f"{key:18} BUY Friday minus Monday by start week: middle {np.median(gap):+.1f}, Friday ahead {(gap > 0).sum()} of 24")
