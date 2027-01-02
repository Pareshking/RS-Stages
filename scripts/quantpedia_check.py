"""Tries to break the results of quantpedia.py.

    python scripts/quantpedia_check.py PARESH_REPO PRICE_DIR LIST OUT_DIR PART [GOLD_MONTHLY_CSV DEXINUS_CSV]

PART: mix (the third-each mix: weeks, years, neighbours, dull gold, tax), again (trend following built a second time, and signals from files
cut short), old (1999-2009 with gold from monthly dollar prices). Run quantpedia.py first; it leaves its curves in OUT_DIR.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
import published_15 as p
import quantpedia as q
import surge_falls as sf

part = sys.argv[5]
m = p.market()
rest, index = q.cash(m.dates), q.nifty(m.dates)
done, whole, _, singles, dates = pd.read_pickle(f"{sf.out}/quantpedia_{sf.key}.pkl")
SAY = ["a_year", "nifty", "times", "fall", "nifty_fall", "up", "down", "often", "dear", "meets"]


def show(rows):
    print(pd.DataFrame([{k: r[k] for k in ["rule", *SAY]} for r in rows]).set_index("rule").round(1).to_string(), flush=True)


def third(R, weights, every=12, back=0, cost=q.COST):
    rows = [i for i in m.months(back) if i >= m.start + 21][::every]
    return q.mixed(np.c_[R, rest], {i: [*weights, 1 - sum(weights)] for i in rows}, cost)


def judged(name, curves, dear=None):
    x = np.mean(curves, 0)
    return q.target(m, name, x, x if dear is None else np.mean(dear, 0), index, whole)[0]


def mix():
    high, low = q.bars()
    gold = sf.gold().to_numpy()
    S = [[np.nan_to_num(q.surge(b, c)) for b in range(4)] for c in (q.COST, q.DEAR)]

    def trend(width=10, span=45):
        own = {i: p.even(v, .05) for i, v in q.trend_following(m, high, low, width, span).items()}
        held = np.array([(v > 0).sum() for v in own.values()])
        got = [p.book(m, own, rest, c) for c in (q.COST, q.DEAR)]
        return [np.nan_to_num(g[0]) for g in got], held, got[0][1]
    base, held, turned = trend()
    print(f"trend following holds {np.median(held):.0f} stocks in the middle, {np.percentile(held, 5):.0f} to {np.percentile(held, 95):.0f}; sells and buys {turned:.1f} times its money a year")
    k = "C5 Surge, trend following, gold"
    show([q.target(m, f"week {b}", x, x, index, whole)[0] for b, x in enumerate(singles[k])])

    def both(name, w, every=12, t=base, g=gold):
        cols = lambda z, b: np.c_[S[z][b], t[z], g]  # noqa: E731
        return judged(name, [third(cols(0, b), w, every, b) for b in range(4)], [third(cols(1, b), w, every, b, q.DEAR) for b in range(4)])
    w = [1 / 3] * 3
    flat = np.where(gold != 0, gold - gold[m.start:].mean(), 0)
    dull = np.where(gold != 0, flat + .05 / 250, 0)
    bare = np.zeros(len(gold)) + rest
    rows = [both("as planned", w), both("reset monthly", w, 1), both("reset every 3 months", w, 3), both("half Surge, quarter, quarter", [.5, .25, .25]), both("quarter, half trend, quarter", [.25, .5, .25]),
            both("40, 40, 20 gold", [.4, .4, .2]), both("Surge and trend, no gold", [.5, .5, 0]), both("Surge 2/3, gold 1/3, no trend", [2 / 3, 0, 1 / 3]), both("trend 2/3, gold 1/3, no Surge", [0, 2 / 3, 1 / 3]),
            both("gold earns 5% a year", w, g=dull), both("cash instead of gold", w, g=bare)]
    rows += [both(f"stop at {a} ranges over {b}", w, t=trend(a, b)[0]) for a, b in ((6, 45), (8, 45), (12, 45), (14, 45), (10, 20), (10, 90))]
    show(rows)
    x = pd.Series(done[k][0], m.dates).fillna(0)
    parts_ = pd.DataFrame({"mix": x, "Surge": np.mean(S[0], 0), "trend": base[0], "gold": gold, "nifty": index.pct_change().fillna(0)})[m.dates[m.start]:]
    print((((1 + parts_).groupby(parts_.index.year).prod() - 1) * 100).round(0).astype(int).T.to_string())
    monthly = (1 + parts_).resample("ME").prod() - 1
    print("monthly moves together:\n", monthly.corr().round(2).to_string())
    # tax: every gain of a year at 20% (short term) on what Surge and trend following made, none on gold till the yearly reset
    year = parts_.index.to_period("Y-MAR")
    for name in ("mix", "Surge", "trend"):
        v, lost = 1.0, 0.0
        for g in ((1 + parts_[name]).groupby(year).prod() - 1):
            gain = v * g - lost
            lost = max(-gain, 0)
            v = v * (1 + g) - .2 * max(gain, 0)
        y = len(parts_) / 248
        total = (1 + parts_.nifty).prod()
        print(f"after 20% tax on every year's gain: {name} {(v ** (1 / y) - 1) * 100:.1f}%; Nifty 500 held throughout, 12.5% at the end: {((total - .125 * (total - 1)) ** (1 / y) - 1) * 100:.1f}%")
    halves = [("2010", "2017"), ("2018", "2026")] if sf.key == "nifty_500" else []
    for a, z in halves:
        f = lambda s: (((1 + s[a:z]).prod()) ** (248 / len(s[a:z])) - 1) * 100  # noqa: E731
        d = lambda s: sf.fall((1 + s[a:z]).cumprod())  # noqa: E731
        print(a, z, {c: (round(f(parts_[c]), 1), round(d(parts_[c]), 1)) for c in parts_})


def again():
    """Trend following one stock at a time, in plain loops, and every signal again from files cut short."""
    high, low = q.bars()
    own = q.trend_following(m, high, low)
    first, wrong = m.start - 1, 0
    mine = np.zeros((len(m.px), len(m.cols)), bool)
    for j in range(len(m.cols)):
        c, h, lo = m.px[:, j], high[:, j], low[:, j]
        begin = int(np.argmax(np.isfinite(c)))
        tr = np.full(len(c), np.nan)
        for t in range(begin + 1, len(c)):
            hh, ll = (h[t] if h[t] == h[t] else c[t]), (lo[t] if lo[t] == lo[t] else c[t])
            tr[t] = max(hh, c[t - 1]) - min(ll, c[t - 1])
        best, inside, peak = -np.inf, False, 0.0
        for t in range(begin, len(c)):
            a = tr[max(t - 44, 0):t + 1]
            a = a[~np.isnan(a)]
            if t >= first:
                if inside:
                    peak = max(peak, c[t])
                    inside = c[t] >= peak - 10 * a.mean() and m.silent[t, j] < 20
                if not inside and m.can[t, j] and c[t] >= best and m.silent[t, j] == 0 and len(a) >= 30:
                    inside, peak = True, c[t]
                mine[t, j] = inside
            best = max(best, c[t])
    theirs = np.array([own[i] for i in range(first, len(m.px))])
    wrong = (mine[first:] != theirs).sum()
    print(f"trend following a second time: {theirs.sum()} stock-days, {wrong} differ")
    for j in np.flatnonzero((mine[first:] != theirs).any(0)):
        t = np.flatnonzero(mine[first:, j] != theirs[:, j]) + first
        print("  ", m.cols[j], m.dates[t[0]].date(), m.dates[t[-1]].date(), len(t))
    told = None if sf.EARLY else p.results_dates(f"{sys.argv[6]}/results_told.csv", None, m)
    full = q.stock_rules(m, whole) | ({} if sf.EARLY else {k: v[0] for k, v in q.account_rules(m, told, sys.argv[6]).items()})
    off = n = 0
    for end in (np.linspace(m.start + 900, len(m.px) - 30, 6) if not sf.EARLY and sf.key == "nifty_500" else np.linspace(m.start + 400, len(m.px) - 30, 6)).astype(int):
        cut = p.Market(sf.lab, m.sector, end)
        short = q.stock_rules(cut, whole[:end])
        if not sf.EARLY:
            short |= {k: v[0] for k, v in q.account_rules(cut, told[told.row < end], sys.argv[6]).items()}
        i = cut.months()[-1]
        for k in short:
            n += 1
            x, y = short[k](i), full[k](i)
            if not np.allclose(x, y):
                off += 1
                print("  ", k, m.dates[i].date(), "cut:", list(m.cols[(x > 0) & (y == 0)]), "full:", list(m.cols[(y > 0) & (x == 0)]))
        n += 1
        off += not np.array_equal(q.trend_following(cut, high[:end], low[:end])[i], own[i])
    print(f"signals from files cut short: {n} lists, {off} differ")


def old():
    """1999-2009, month by month: gold is the month's average dollar price times the rupee."""
    g = pd.read_csv(sys.argv[6])
    g = pd.Series(g.iloc[:, 1].to_numpy(float), pd.PeriodIndex(g.iloc[:, 0], freq="M"))
    fx = pd.to_numeric(pd.read_csv(sys.argv[7], index_col=0, parse_dates=True).iloc[:, 0], errors="coerce").dropna()
    fx = fx.groupby(fx.index.to_period("M")).mean()
    gold = (g * fx).dropna().pct_change()
    t, n = p.monthly(m, done["0144 Trend following"][0]), p.monthly(m, index.pct_change(fill_method=None).to_numpy())
    rows = []
    for b in range(4):
        s = p.monthly(m, q.surge(b, q.COST))
        x = pd.DataFrame({"Surge": s, "trend": t, "gold": gold, "nifty": n}).dropna()[pd.Period("1999-07"):]
        for name, w in {"C5 a third each": [1 / 3] * 3, "C1 Surge 3/4, gold 1/4": [.75, 0, .25], "Surge 2/3, gold 1/3": [2 / 3, 0, 1 / 3], "Surge": [1, 0, 0], "trend": [0, 1, 0], "gold": [0, 0, 1], "nifty": None}.items():
            if w is None:
                r = x.nifty
            else:
                h, r = np.array(w), []
                for k, v in enumerate(x[["Surge", "trend", "gold"]].to_numpy()):
                    h = np.array(w) * h.sum() if k % 12 == 0 else h
                    r.append((h * (1 + v)).sum() / h.sum() - 1)
                    h = h * (1 + v)
                r = pd.Series(r, x.index)
            e, d = pd.Series(np.r_[1, (1 + r).cumprod()]), x.nifty < 0
            often = [p.a_year(r.iloc[k:k + 36]) >= max(1.5 * p.a_year(x.nifty.iloc[k:k + 36]), 0) for k in range(len(r) - 35)]
            rows.append(dict(rule=name, a_year=p.a_year(r), times=p.a_year(r) / p.a_year(x.nifty), fall=sf.fall(e), down=r[d].mean() / x.nifty[d].mean() * 100, often=np.mean(often) * 100))
    print(x.index[0], x.index[-1], "falls from month ends\n", pd.DataFrame(rows).groupby("rule", sort=False).mean().round(1).to_string())


{"mix": mix, "again": again, "old": old}[part]()
