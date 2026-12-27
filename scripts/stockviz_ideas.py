"""StockViz's published ideas against Surge. Plan: docs/research/STOCKVIZ_TEST_PLAN_2026-12-27.md.

    python scripts/stockviz_ideas.py PARESH_REPO PRICE_DIR LIST OUT_DIR      # nifty_500, nifty_total_market, or early

Read-only research; the app does not import it.
"""
from __future__ import annotations

from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import surge_falls as sf

lab, px, live, week = sf.lab, sf.px, sf.live, sf.week
RET200, VOL200 = lab.ret(200), lab.vol(200)
MOM12_1 = lab.ago(21) / lab.ago(252) - 1
DEAR = .004


def top(score, early, calm=None, cost=sf.COST):
    review = week[np.searchsorted(week, sf.MONTH) - early]
    review = review[review >= lab.start - 1]

    def signal(i, held):
        ok = live[i] & np.isfinite(score[i])
        if calm:
            ok &= np.isfinite(VOL200[i])
            if ok.any():
                ok &= VOL200[i] <= np.quantile(VOL200[i][ok], calm)
        order = [int(j) for j in np.argsort(-np.where(ok, score[i], -np.inf), kind="stable")[:min(20, ok.sum())]]
        return {j for j in order if j in held}, order
    e = lab.run(signal, review, n=20, cap=.15, idle=sf.IDLE, cost=cost)[0]
    return e, owned()


def owned():
    """The stocks held each day of the last run."""
    h = np.zeros(px.shape, bool)
    done = {(j, a) for j, a, _, _ in lab.log}
    for j, a, z, _ in lab.log:
        h[a:z, j] = True
    for a, js in lab.bought.items():
        for j in js:
            if (j, a) not in done:
                h[a:, j] = True
    return h


def surge(early, cost):
    old = sf.COST
    sf.COST = cost
    real = lab.run
    lab.run = lambda *a, **k: real(*a, **k | {"cost": cost})
    try:
        return sf.run(early)[0], owned()
    finally:
        sf.COST = old
        del lab.run


def trend(e, n, weekly=False, cost=sf.COST):
    """All in while the always-invested value is at or above its n-day average; known at the close, traded at the next, earning from the session after."""
    r = e.pct_change().fillna(0)
    rest = sf.IDLE / 365 * e.index.to_series().diff().dt.days.fillna(0)
    w = pd.Series(np.where(e < e.rolling(n, min_periods=n).mean(), 0.0, 1.0), e.index)
    if weekly:
        w = w.where(e.index.isin(lab.dates[week])).ffill().fillna(1.0)
    w = w.shift(1).fillna(1.0)
    hold = w.shift(1).fillna(1.0)
    out = (1 + hold * r + (1 - hold) * rest - w.diff().abs().fillna(0) * cost).cumprod()
    return out, w.diff().abs().sum() / (len(e) / 250), hold.mean() * 100


def one(early):
    rows, base = [], None
    for cost in (sf.COST, DEAR):
        s, own = surge(early, cost)
        m, mown = top(RET200, early, cost=cost)
        v, vown = top(MOM12_1, early, calm=.5, cost=cost)
        books = {"Surge": (s, 0, 100, own), "1 Momentum": (m, 0, 100, mown), "2 Tactical momentum, 50-day": (*trend(m, 50, cost=cost), mown),
                 "2w the same, checked weekly": (*trend(m, 50, True, cost), mown), "3 Low volatility, then momentum": (v, 0, 100, vown),
                 "4 Surge, 50-day exit": (*trend(s, 50, cost=cost), own), "4w the same, checked weekly": (*trend(s, 50, True, cost), own)}
        if cost == sf.COST:
            base = s
            books |= {f"check: momentum, {n}-day": (*trend(m, n), mown) for n in (20, 100, 200)} | {f"check: Surge, {n}-day": (*trend(s, n), own) for n in (20, 100, 200)}
            books["check: calmest third"] = (*(lambda t: (t[0], 0, 100, t[1]))(top(MOM12_1, early, calm=1 / 3)),)
        for k, (e, moves, invested, h) in books.items():
            if cost == DEAR:
                rows.append(dict(rule=k, week=early, dear=sf.a_year(e)))
                continue
            f = sf.fall(e)
            rm = e.resample("ME").last().pct_change()
            sm = s.resample("ME").last().pct_change()
            half = {f"{a}-{z}": sf.a_year(x) - sf.a_year(s.loc[a:z]) for a, z in (("2010", "2017"), ("2018", "2026")) if len(x := e.loc[a:z]) > 500}
            rows.append(dict(rule=k, week=early, a_year=sf.a_year(e), fall=f, mix=sf.mix(base, f), moves=moves, invested=invested,
                             shared=(h & own)[lab.start:].sum() / h[lab.start:].sum() * 100, corr=rm.corr(sm), **half))
    return rows


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 40)
    Path(sf.out).mkdir(exist_ok=True)
    with Pool(2) as p:
        T = pd.DataFrame(sum(p.map(one, range(4), chunksize=1), []))
    T.to_csv(f"{sf.out}/stockviz_{sf.key}.csv", index=False)
    A = T.groupby("rule", sort=False).mean().drop(columns="week")
    b = A.loc["Surge"]
    A["pass"] = (A.a_year > b.a_year) | ((A.fall >= .75 * b.fall) & (A.a_year >= b.a_year - 2))
    A["over_mix"] = A.a_year - A.mix
    w = T.dropna(subset="a_year").pivot(index="rule", columns="week", values="a_year")
    A["weeks_ahead"] = (w > w.loc["Surge"]).sum(axis=1)
    print(sf.key, lab.dates[lab.start].date(), "all stocks equally", round(sf.a_year(sf.ew.dropna()), 1), round(sf.fall(sf.ew.dropna()), 1), "\n", A.round(2).to_string())
