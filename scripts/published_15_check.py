"""The plan's checks on published_15.py, each in separate code where it can be.

    python scripts/published_15_check.py PARESH_REPO PRICE_DIR LIST OUT_DIR COMPANY_DIR LISTING_PKL IIMA_DIR PART      # PART: cut, random, twice, or doubt
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
import published_15 as p
import signal_test as st
import surge_falls as sf

company, listing, iima, part = sys.argv[5:9]
lab, m = sf.lab, p.market()
t_of = lambda x: st.newey_west_t(np.asarray(x), p.LAGS)  # noqa: E731


def cut():
    """Signals rebuilt from a file that ends on the day must be the ones the full file gave."""
    full, wrong, seen = p.signals(m), 0, 0
    rows = m.months()
    for i in rows[np.linspace(0, len(rows) - 1, 6).astype(int)]:
        short = p.Market(lab, m.sector, i + 1)
        for k, (_, f) in p.signals(short).items():
            seen += 1
            wrong += not np.allclose(f(i), full[k][1](i))
    print(f"cut short: {seen} portfolios rebuilt, {wrong} different")


def chance():
    """Tenths picked at random: t-stats must sit near zero before costs and be about 1 wide."""
    rng, rows = np.random.default_rng(15), m.months()
    whole, _ = p.parts(m, 1, lambda i: p.even(m.can[i]), np.zeros(len(m.px)), 0, weeks=1)
    b = p.monthly(m, whole)
    t = []
    for _ in range(200):
        x = p.book(m, {i: p.even(p.best(rng.random(len(m.cols)), m.can[i], .1)) for i in rows}, np.nan_to_num(whole), 0)[0]
        t.append(t_of((p.monthly(m, x) - b).dropna()))
    t = np.array(t)
    print(f"random tenths: average t {t.mean():.2f}, width {t.std():.2f}, above 2: {(t > 2).mean():.1%}, largest {t.max():.2f}")


def twice():
    """Strategy 1 and the benchmark again with plain pandas, month by month, then against IIM Ahmedabad's official figures."""
    c = lab.close.copy()
    f = c.ffill()
    days = f.index
    ends = [i for i in np.flatnonzero(np.diff(days.month) != 0) if i >= lab.start - 1]
    value = lab.value.rolling(60, min_periods=30).median()
    rows, old = [], pd.Series(dtype=float)
    for a, b in zip(ends[:-1], ends[1:]):
        who = pd.Series(lab.member[a], f.columns) & c.iloc[a - 5:a + 1].notna().any() & f.iloc[a - 252].notna() & value.iloc[a].notna()
        v = value.iloc[a][who]
        who = v.index[v >= v.quantile(.1)]
        score = (f.iloc[a - 21] / f.iloc[a - 252] - 1)[who].sort_values(ascending=False, kind="stable")
        top = score.index[:round(len(who) / 10)]
        g = f.iloc[b + 1] / f.iloc[a + 1]
        w = pd.Series(1 / len(top), top)
        cost = w.sub(old, fill_value=0).abs().sum() * p.COST
        grown = w * g[top]
        old = grown / grown.sum()
        rows.append((days[b].to_period("M"), g[top].mean() * (1 - cost) - 1, g[who].mean() - 1))
    x = pd.DataFrame(rows, columns=["month", "own", "all"]).set_index("month")
    print(f"second build of 1: {p.a_year(x.own):.1f}% against {p.a_year(x['all']):.1f}%, t {t_of(x.own - x['all']):.2f} (month-end start only, no half-price rule)")
    L = pd.read_csv(f"{sf.out}/published_15_{sf.key}_leads.csv", index_col=0)
    L.index = pd.PeriodIndex(L.index, freq="M")
    q = pd.read_csv(f"{iima}/2026-09_FourFactors_and_Market_Returns_Monthly_SurvivorshipBiasAdjusted.csv", index_col=0)
    q.index = pd.PeriodIndex(q.index, freq="M")
    q = (q / 100).reindex(L.index).dropna()
    L = L.loc[q.index]
    print(f"official figures {q.index[0]} to {q.index[-1]}: benchmark moves with their market {L.benchmark.corr(q.MF + q.RF):.2f}")
    for a, b in (("1 Momentum factor", "WML"), ("4 Consistent momentum", "WML"), ("3 52-week high", "WML"), ("10 Small companies", "SMB")):
        if a in L:
            y = L[a].dropna()
            print(f"   {a} lead and their {b}: {y.corr(q[b]):.2f}; return over swings, ours {y.mean() / y.std() * 12 ** .5:.2f}, theirs {q[b][y.index].mean() / q[b][y.index].std() * 12 ** .5:.2f}, their t {t_of(q[b][y.index]):.2f}")
    print("how the leads move together\n", L.drop(columns="benchmark").corr().round(2).to_string())


def doubt():
    """Where the results of 14 and 15a come from. Not new settings: these cannot turn a fail into a pass."""
    L = pd.read_csv(f"{sf.out}/published_15_{sf.key}_leads.csv", index_col=0)
    L.index = pd.PeriodIndex(L.index, freq="M")
    print("lead a year in points, and t, by stretch")
    for a, z in (("1999", "2004"), ("2005", "2009"), ("2010", "2015-06"), ("2015-07", "2020"), ("2021", "2026")):
        x = L.drop(columns="benchmark").loc[a:z]
        print(f"  {a} to {z}: " + "; ".join(f"{k.split()[0]}: {x[k].mean() * 1200:.1f} ({t_of(x[k].dropna()):.1f})" for k in x if x[k].count() > 24))
    told = p.results_dates(f"{company}/results_told.csv", None if listing == "-" else listing, m)
    whole, _ = p.parts(m, 1, lambda i: p.even(m.can[i]), np.zeros(len(m.px)), 0)
    index = np.cumprod(1 + np.nan_to_num(whole))
    go = np.flatnonzero(np.isfinite(whole))[0]
    e = told[(told.row > go + 3) & (told.row < len(m.px) - 64)].copy()
    move = lambda a, b: m.px[e.row + b, e.j] / m.px[e.row + a, e.j] - index[e.row + b] / index[e.row + a]  # noqa: E731
    e["first"] = move(-2, 1)
    for k in (1, 2, 5, 10, 20, 60):
        e[f"to {k}"] = move(2, 2 + k)
    e["before"] = move(-22, -2)
    e = e[m.can[e.row - 2, e.j]]
    e["fifth"] = e.groupby("quarter")["first"].transform(lambda x: pd.qcut(x, 5, labels=False, duplicates="drop") + 1)
    print("14, event by event: % over the benchmark after the close 2 sessions past results, by fifth of the first reaction\n",
          (e.groupby("fifth")[["first", "before"] + [f"to {k}" for k in (1, 2, 5, 10, 20, 60)]].mean() * 100).round(2).to_string())
    q = e[e.fifth == 5].groupby("quarter")["to 60"].mean().dropna()
    print(f"   top fifth, {len(q)} quarters as single observations: {q.mean() * 100:.2f}%, t {q.mean() / q.std() * len(q) ** .5:.2f}, quarters ahead {(q > 0).mean():.0%}")
    c = p.accounts(f"{company}/screener_companies.csv", m, told)
    money = m.sector == "Financial Services"
    for mon in (6, 7, 8, 9, 12):
        rows = [i for i in m.months(0, m.dates.searchsorted(pd.Timestamp("2016-06-20"))) if m.dates[i].month == mon or i == m.months(0, m.dates.searchsorted(pd.Timestamp("2016-06-20")))[0]]
        allr = m.months(0, m.dates.searchsorted(pd.Timestamp("2016-06-20")))
        memo = {i: (x := p.as_known(c, m, i, "accrual")[0], m.can[i] & ~money & np.isfinite(x)) for i in allr}
        b = p.parts(m, 1, lambda i: p.even(memo[i][1]), np.zeros(len(m.px)), 0, weeks=1, first=m.dates.searchsorted(pd.Timestamp("2016-06-20")))[0]
        a = p.book(m, {i: p.even(p.best(memo[i][0], memo[i][1], .1, low=True)) for i in rows}, np.nan_to_num(b), p.COST)[0]
        d = (p.monthly(m, a) - p.monthly(m, b)).dropna()
        print(f"   15a chosen each year at the end of month {mon}: {d.mean() * 1200:.1f} points a year, t {t_of(d):.2f}; from July 2021: {d['2021-07':].mean() * 1200:.1f}, t {t_of(d['2021-07':]):.2f}")
    print("15a, sectors held in the last three choices:", pd.Series(m.sector[np.concatenate([np.flatnonzero(p.best(memo[i][0], memo[i][1], .1, low=True)) for i in rows[-3:]])]).value_counts().head(6).to_dict())


{"cut": cut, "random": chance, "twice": twice, "doubt": doubt}[part]()
