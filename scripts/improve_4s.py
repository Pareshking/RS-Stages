"""Can 4S be improved, or can its path score improve our rules? 48 fixed combinations, chosen on 2010-17, checked on 2018-26.

    python scripts/improve_4s.py PARESH_REPO PRICE_DIR LIST OUT_CSV [timing]

`timing` repeats the "sell below 90 or trend break" books with the monthly review 0, 1, 2 and 3 weeks earlier.
"""
from __future__ import annotations

import sys
from multiprocessing import Pool

import compare_4s as c
import numpy as np
import pandas as pd
import signal_test as st

repo, prices, key, out = sys.argv[1:5]
sl, lab = st.load_lab(repo, prices, key)
S, week = c.score(lab)
with np.errstate(all="ignore"):
    R52 = np.full_like(S, np.nan)
    R52[week[52:]] = lab.px[week[52:]] / lab.px[week[:-52]] - 1
    R52[~np.isfinite(S)] = np.nan
    EFF = np.where(R52 > 0, S / R52, 0)
EFF[~np.isfinite(S)] = np.nan
g = st.signals(lab, *st.adjusted_bars(lab, prices))
ema200, high = lab.ema(200), lab.high(247)
n5 = pd.read_parquet(f"{repo}/data/nse_indices_history.parquet")
n5 = n5[n5.key == "nifty_500"].assign(date=lambda f: pd.to_datetime(f.date)).drop_duplicates("date").set_index("date").close.reindex(lab.dates).ffill()
ew = st.equal_weight(lab).reindex(lab.dates).ffill()
first = n5.first_valid_index()
n5 = n5.fillna(ew / ew[first] * n5[first])
BULL = (n5 > n5.ewm(span=50, adjust=False).mean()).to_numpy()
last_week = {(lab.dates[i].year, lab.dates[i].month): i for i in week}
MONTH = np.array([i for i in last_week.values() if i >= lab.start - 25][:-1])      # last weekly close of each month
WEEK = week[week >= lab.start - 1]


def rank(x, who):
    return pd.Series(np.where(who, x, np.nan)).rank(pct=True).to_numpy()


SCORES = {"4S": lambda i, w: S[i], "52-week return": lambda i, w: R52[i], "Site RS": lambda i, w: g["blend"][i],
          "Site RS + path": lambda i, w: rank(g["blend"][i], w) + rank(EFF[i], w) / 2,
          "Paresh score": lambda i, w: lab.momentum(i), "Paresh score + path": lambda i, w: rank(lab.momentum(i), w) + rank(EFF[i], w) / 2}
HOLD = {"weekly, top 20": (WEEK, 20, False), "monthly, top 20": (MONTH, 20, False), "monthly, sell below 40": (MONTH, 40, False),
        "monthly, sell below 90 or trend break": (MONTH, 90, True)}


def book(score, hold, gate, early=0):
    review, stay, trend = HOLD[hold]
    review = week[np.searchsorted(week, review) - early]
    review = review[review >= lab.start - 1]

    def signal(i, held):
        who = lab.member[i] & (lab.silent[i] <= 5) & np.isfinite(S[i]) & (R52[i] > 0)
        x = SCORES[score](i, who)
        who &= np.isfinite(x)
        if trend:
            who &= (lab.px[i] > ema200[i]) & (lab.px[i] >= .8 * high[i])
        order = np.argsort(-np.where(who, x, -np.inf), kind="stable")[:who.sum()]
        return {int(j) for j in order[:stay] if j in held}, [int(j) for j in order[:60]] if BULL[i] or not gate else []
    return signal, review


def one(k):
    rule, review = book(*k)
    e, x = lab.run(rule, review, n=20, cap=.15)
    y = lambda a, z: (lambda q: ((q.iloc[-1] / q.iloc[0]) ** (365.25 / (q.index[-1] - q.index[0]).days) - 1) * 100 if len(q) > 250 else np.nan)(e.loc[a:z])
    return dict(score=k[0], hold=k[1], filter=k[2], early=(k + (0,))[3], a_year=sl.cagr(e) * 100, y10_17=y("2010", "2017"), y18_26=y("2018", "2026"),
                worst_fall=(e / e.cummax() - 1).min() * 100, dear=sl.cagr(lab.run(rule, review, n=20, cap=.15, cost=.004)[0]) * 100, trades=x["trades"] / (len(e) / 248))


if __name__ == "__main__":
    timing = sys.argv[5:] == ["timing"]
    jobs = [(s, h, f, w) for s in SCORES for h in (list(HOLD)[-1:] if timing else HOLD) for f in (False, True) for w in (range(4) if timing else (0,))]
    with Pool(2) as p:
        T = pd.DataFrame(p.map(one, jobs, chunksize=1))
    T.to_csv(out, index=False, float_format="%.2f")
    pd.set_option("display.width", 200)
    print(key)
    print(T.sort_values("y10_17" if T.y10_17.notna().any() else "a_year", ascending=False).round(1).to_string(index=False))
