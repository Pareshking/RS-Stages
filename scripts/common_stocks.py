"""Does buying only the stocks several strategies agree on beat each strategy, or the same NUMBER of stocks from one of them?

    python scripts/common_stocks.py PARESH_REPO PRICE_DIR LIST OUT_CSV

Equal weight (at most 15% each, the rest in cash), monthly, bought at the next close, 0.15% a side. Every book is run with the
review 0, 1, 2 and 3 weeks before the last week of the month and the four results are averaged.
"""
from __future__ import annotations

import itertools

import improve_4s as m
import numpy as np
import pandas as pd

lab, week = m.lab, m.week
NAMES = ["4S", "52-week return", "Site RS", "Paresh score"]
RANK = {}


def ranks(i):
    """Place of every stock in each of the four lists (1 = best)."""
    if i not in RANK:
        who = lab.member[i] & (lab.silent[i] <= 5) & np.isfinite(m.S[i]) & (m.R52[i] > 0)
        RANK[i] = np.array([pd.Series(np.where(who, m.SCORES[k](i, who), np.nan)).rank(ascending=False, method="first").fillna(9999) for k in NAMES])
    return RANK[i]


def run(pick, early, cost=.0015):
    """pick(i, held) -> stocks. Returns the daily equity curve and the average number of stocks."""
    review = week[np.searchsorted(week, m.MONTH) - early]
    review = review[(review >= lab.start - 1) & (review < len(lab.dates) - 2)]
    eq, w, out, count = 1.0, {}, np.full(len(lab.dates), np.nan), []
    for i, z in zip(review, [*review[1:], len(lab.dates) - 2]):
        a, b = i + 1, z + 1
        names = [int(j) for j in pick(i, set(w)) if lab.silent[a, j] == 0 or j in w]
        count.append(len(names))
        new = {j: min(1 / len(names), .15) for j in names if lab.silent[a, j] < 20}
        eq *= 1 - .5 * sum(v for j, v in w.items() if lab.silent[a, j] >= 20)              # gone from the exchange: half is lost
        eq *= 1 - cost * sum(abs(new.get(j, 0) - w.get(j, 0)) for j in {*new, *w})
        j, v = list(new), np.array(list(new.values()))
        path = (lab.px[a:b + 1, j] / lab.px[a, j]) @ v + 1 - v.sum() if j else np.ones(b - a + 1)
        out[a:b + 1] = eq * path
        eq *= path[-1]
        w = dict(zip(j, v * (lab.px[b, j] / lab.px[a, j]) / path[-1])) if j else {}
    e = pd.Series(out, lab.dates).dropna()
    return e, np.mean(count), count


def common(lists, top, need, keep=1):
    """In the top `top` of at least `need` of the lists; a stock held stays while it is in their top `keep` x `top`."""
    def pick(i, held):
        r = ranks(i)[lists]
        yes, stay = (r <= top).sum(0) >= need, (r <= top * keep).sum(0) >= need
        return [j for j in np.flatnonzero(yes | stay) if yes[j] or j in held]
    return pick


def single(k, n, keep=1):
    """The best n of one list, n a number or one number a month; a stock held stays while in the top keep x n."""
    turn = iter(n) if not isinstance(n, int) else itertools.repeat(n)

    def pick(i, held):
        x, r = next(turn), ranks(i)[k]
        stay = [j for j in held if r[j] <= x * keep][:x]
        return stay + [j for j in np.argsort(r, kind="stable")[:x] if j not in stay and r[j] < 9999][:x - len(stay)]
    return pick


def line(kind, name, keep, make):
    R = []
    for early in range(4):
        e, c, _ = run(make(early), early)
        d, _, _ = run(make(early), early, .004)
        y = lambda q: ((q.iloc[-1] / q.iloc[0]) ** (365.25 / (q.index[-1] - q.index[0]).days) - 1) * 100 if len(q) > 250 else np.nan
        R.append([y(e), y(e[:"2017"]), y(e["2018":]), (e / e.cummax() - 1).min() * 100, y(d), c])
    a = np.array(R)
    return dict(kind=kind, name=name, keep=keep, **dict(zip(["a_year", "y10_17", "y18_26", "worst_fall", "dear", "stocks"], a.mean(0))), low=a[:, 0].min(), high=a[:, 0].max())


if __name__ == "__main__":
    T, ALL = [], [0, 1, 2, 3]
    for keep in (1, 2):
        for k, n in itertools.product(ALL, (10, 20)):
            T.append(line("one list", f"{NAMES[k]} top {n}", keep, lambda early: single(k, n, keep)))
        sets = [(f"{need} of 4, top {top}", ALL, top, need) for top in (20, 30, 50) for need in (2, 3, 4)]
        sets += [(f"{NAMES[a]} & {NAMES[b]}, top 20", [a, b], 20, 2) for a, b in itertools.combinations(ALL, 2)]
        for name, lists, top, need in sets:
            T.append(line("common", name, keep, lambda early: common(lists, top, need, keep)))
            size = {early: run(common(lists, top, need, keep), early)[2] for early in range(4)}
            same = [line("", "", keep, lambda early: single(k, size[early], keep)) for k in lists]     # same number of stocks, one list
            T[-1]["same_number_one_list"] = np.mean([s["a_year"] for s in same])
            T[-1]["same_number_best_list"] = max(s["a_year"] for s in same)
    T = pd.DataFrame(T)
    T.to_csv(m.out, index=False, float_format="%.2f")
    pd.set_option("display.width", 250)
    print(m.key)
    print(T.round(1).to_string(index=False))
