"""Should a sudden fall change the label, or make a portfolio sell or not buy?

    python scripts/sudden_fall.py PARESH_REPO PRICE_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass marks: docs/research/SUDDEN_FALL_PLAN_2027-01-01.md. Read-only research; the app does not import it.
"""
import sys
from functools import cache

import numpy as np
import pandas as pd

import base_test as bt
import buy_exit_test as be
from rs_stages import climb

FALLS = {"30% in 2": (.30, 2), "20% in 2": (.20, 2), "25% in 2": (.25, 2), "40% in 2": (.40, 2), "30% in 5": (.30, 5)}
AHEAD, TRIES, WAIT, APART = (5, 21, 63, 126, 252), 20, 21, 63

repo, prices, key = sys.argv[1:4]
b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
lab, g, dates = b.lab, b.g, b.lab.dates
px, T, K = lab.px, len(dates), lab.px.shape[1]
week, month = dates.to_period("W-FRI"), dates.to_period("M")
week_last = np.flatnonzero(np.r_[week[1:] != week[:-1], True])
month_last = np.flatnonzero(np.r_[month[1:] != month[:-1], False])
ema, high = lab.ema(climb.TREND), lab.high(climb.HIGH)
begin = max(lab.start - 1, 300)

# The site's labels: Stage 3 is what follows Stage 2, so the last trend decides.
trend = pd.DataFrame(np.where(np.isin(g["stage"], (2, 4)), g["stage"], np.nan)).ffill().to_numpy()
two, mixed, rs = g["stage"] == 2, (g["stage"] == 1) | (g["stage"] == 3), g["rs"]
keep = b.live & ((two & (rs >= 50)) | (mixed & (trend == 2) & (rs >= 80)))            # HOLD, BUY or BUY★
fell = {name: np.nan_to_num(px / b.shift(px, n) - 1) <= -x for name, (x, n) in FALLS.items()}
lately = {name: pd.DataFrame(f.astype(float)).rolling(WAIT, min_periods=1).max().to_numpy() > 0 for name, f in fell.items()}


def label():
    for name, f in fell.items():
        rows, last = [], {}
        for i, j in zip(*np.nonzero(f & keep & lab.fresh)):
            if i < begin or i - last.get(j, -APART) < APART:
                continue
            last[j], row = i, {"date": dates[i], "symbol": lab.cols[j], "fall": px[i, j] / px[i - FALLS[name][1], j] - 1}
            others = keep[i] & ~lately[name][i]
            for n in AHEAD:
                if i + 1 + n < T:
                    move = px[i + 1 + n] / px[i + 1] - 1
                    row[n], row[f"gap{n}"] = move[j], move[j] - move[others].mean()
            rows.append(row)
        t = pd.DataFrame(rows)
        if t.empty:
            print(f"{key:18} label {name}: none")
            continue
        for n in AHEAD:
            x = t.dropna(subset=[f"gap{n}"]) if f"gap{n}" in t else t.iloc[:0]
            m = x.groupby(x["date"].dt.to_period("M"))[f"gap{n}"].mean() if len(x) else pd.Series(dtype=float)
            if len(m) > 2:
                print(f"{key:18} label {name}: {len(x):4} falls in {len(m):3} months, {n:3} sessions on: own {x[n].mean() * 100:+6.1f}%, middle {x[n].median() * 100:+6.1f}%, rose {(x[n] > 0).mean() * 100:3.0f}%, "
                      f"gap {x[f'gap{n}'].mean() * 100:+6.1f}, middle {x[f'gap{n}'].median() * 100:+6.1f}, by month {m.mean() * 100:+6.1f}, t {m.mean() / m.std() * len(m) ** .5:+.2f}", flush=True)
        if name == "30% in 2":
            print(t.sort_values("fall").head(25)[["date", "symbol", "fall", *[n for n in (63, 252) if n in t]]].round(2).to_string(index=False))


@cache
def scored(i):
    w = px[np.r_[week_last[week_last < i][-climb.WEEKS:], i]]
    gain, walked = w[-1] / w[0] - 1, np.abs(np.diff(w, axis=0)).sum(0)
    with np.errstate(all="ignore"):
        x = np.clip(gain * np.abs(w[-1] - w[0]) / walked, 0, None)
    return np.where(b.live[i] & np.isfinite(w).all(0) & (x > 0), x, -np.inf)


def surge(use, block, sells, weekly):
    def pick(i, held):
        x = scored(i)
        ok = np.isfinite(x) & use
        if not weekly:
            ok &= (px[i] > ema[i]) & (px[i] >= climb.NEAR * high[i])
        order = [int(j) for j in np.argsort(-np.where(ok, x, -np.inf), kind="stable")[:ok.sum()]]
        stay = {j for j in order[:climb.SIZE if weekly else climb.STAY] if j in held}
        return stay, [j for j in order if block is None or not block[i, j]][:60]
    r = week_last if weekly else month_last - 1
    return lab.run(pick, r[(r >= begin) & (r < T - 2)], n=climb.SIZE, cap=climb.CAP, cost=climb.COST, exit_at=sells)


def buys(use, block, sells):
    ends = week_last[(week_last >= begin) & (week_last < T - 2)]
    weekly = np.zeros(T, bool)
    weekly[ends] = True
    stay = b.live & (rs >= 50)
    buy = b.live & two & (rs >= 80) & ~g["below50"] & use
    if block is not None:
        buy = buy & ~block
    if sells is None:
        return be.run(b, stay, buy, ends, ends[0], T - 1, .0015, False)
    stay = np.where(weekly[:, None], stay, True) & ~sells                             # RS is looked at weekly, the fall every day
    days = np.flatnonzero(weekly | sells.any(1))
    return be.run(b, stay, buy & weekly[:, None], days[(days >= ends[0]) & (days < T - 2)], ends[0], T - 1, .0015, False)


def portfolios():
    masks = [np.ones(K, bool)] + [np.random.default_rng(s).random(K) >= .2 for s in range(1, TRIES + 1)]
    for book, run in (("Surge", lambda *a: surge(*a, False)), ("Surge weekly", lambda *a: surge(*a, True)), ("BUY", buys)):
        start = dates[begin + 30]
        base = [run(m, None, None)[0][start:] for m in masks]
        cagr, deep = np.array([be.rate(e) for e in base]), np.array([be.fall(e) for e in base])
        print(f"{key:18} {book:12} as it is              CAGR {cagr[0]:5.1f}%  max drawdown {deep[0]:5.1f}%", flush=True)
        for name in FALLS:
            for how, sells in (("no buying", None), ("no buying, sells", fell[name])):
                curves = [run(m, lately[name], sells)[0][start:] for m in masks]
                c, d = np.array([be.rate(e) for e in curves]), np.array([be.fall(e) for e in curves])
                gap, less = (c - cagr)[1:], (d - deep)[1:]
                changed = sum(not np.allclose(x.to_numpy(), y.to_numpy()) for x, y in zip(curves, base))
                print(f"{key:18} {book:12} {name}, {how:16} CAGR {c[0]:5.1f}%  max drawdown {d[0]:5.1f}%  pairs: CAGR {np.median(gap):+.2f} ({gap.min():+.1f} to {gap.max():+.1f}), better {(gap > 0).sum()}/{TRIES}, "
                      f"drawdown {np.median(less):+.2f}, runs changed {changed}/{TRIES + 1}", flush=True)


label()
portfolios()
