"""Does a short weekly trend-flip signal predict returns, or improve Clean Climb? Four look-alikes of a flip counter, fixed in advance.

    python scripts/compare_flip.py PARESH_REPO PRICE_DIR LIST
"""
from __future__ import annotations

import improve_4s as m
import numpy as np
import pandas as pd
import signal_test as st

lab, week = m.lab, m.week
bars = st.adjusted_bars(lab, m.prices)
C = pd.DataFrame(lab.px[week])
high, low = (pd.DataFrame(np.asarray(b, float)) for b in bars[:2])
span = pd.Series(np.searchsorted(week, np.arange(len(lab.dates))))
H, L = high.groupby(span).max().iloc[:len(week)], low.groupby(span).min().iloc[:len(week)]


def hold(up, down):
    return pd.DataFrame(np.where(up, 1.0, np.where(down, -1.0, np.nan))).ffill().to_numpy()


FLIP = {"close breaks 2-week high/low": hold(C > H.rolling(2).max().shift(1), C < L.rolling(2).min().shift(1)),
        "2-week average high/low": hold(C > H.rolling(2).mean().shift(1), C < L.rolling(2).mean().shift(1)),
        "EMA 5 slope": np.sign(C.ewm(span=5, adjust=False).mean().diff()).to_numpy(), "EMA 3 slope": np.sign(C.ewm(span=3, adjust=False).mean().diff()).to_numpy()}
AT = {int(i): k for k, i in enumerate(week)}


def book(flip, base, use):
    rule, review = m.book("4S", base, False)

    def signal(i, held):
        keep, buys = rule(i, held)
        good = flip[AT[i]] > 0
        if "sell" in use:
            keep = {j for j in keep if good[j]}
        return keep, [j for j in buys if good[j]]
    return signal, review


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    print(m.key)
    first = np.searchsorted(week, lab.start)
    rows = []
    for name, f in FLIP.items():
        gap = {1: [], 4: [], 13: []}
        fresh = []
        for k in range(first, len(week) - 1):
            i = week[k]
            who = lab.member[i] & (lab.silent[i] <= 5) & np.isfinite(f[k])
            for n in gap:
                if k + n < len(week) and (k - first) % n == 0:
                    r = lab.px[week[k + n]] / lab.px[i] - 1
                    gap[n].append(np.nanmean(r[who & (f[k] > 0)]) - np.nanmean(r[who & (f[k] < 0)]) if (who & (f[k] > 0)).any() and (who & (f[k] < 0)).any() else np.nan)
            new = who & (f[k] > 0) & (f[k - 1] < 0)
            if k + 4 < len(week) and new.any() and (k - first) % 4 == 0:
                r = lab.px[week[k + 4]] / lab.px[i] - 1
                fresh.append(np.nanmean(r[new]) - np.nanmean(r[who]))
        row = {"signal": name}
        for n, v in {**gap, "fresh 4": fresh}.items():
            v = pd.Series(v).dropna()
            row[f"{n}w gap %"], row[f"{n}w t"] = v.mean() * 100, v.mean() / v.std() * len(v) ** .5
        rows.append(row)
    print("bullish minus bearish stocks, average over reviews; 'fresh 4' = just flipped up minus all, next 4 weeks")
    print(pd.DataFrame(rows).round(2).to_string(index=False))
    out = []
    for base in ("monthly, sell below 90 or trend break", "weekly, top 20"):
        for name, use in [("none", "")] + [(n, u) for n in FLIP for u in ("buy only if bullish", "buy only if bullish, sell on bearish")]:
            rule, review = m.book("4S", base, False) if name == "none" else book(FLIP[name], base, use)
            e, x = lab.run(rule, review, n=20, cap=.15)
            d = m.sl.cagr(lab.run(rule, review, n=20, cap=.15, cost=.004)[0]) * 100
            out.append(dict(base=base[:22], flip=name, use=use, a_year=m.sl.cagr(e) * 100, worst_fall=(e / e.cummax() - 1).min() * 100, dear=d, trades=x["trades"] / (len(e) / 248)))
    print(pd.DataFrame(out).round(1).to_string(index=False))
