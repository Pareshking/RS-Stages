"""A tight day near the 21-day average after a fast rise, bought on strength with a close stop.

    python scripts/tight_base_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass mark: docs/research/TIGHT_BASE_TEST_PLAN_2026-12-27.md. Read-only research; the app does not import it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import signal_test as st

COST = .0025


def fields(b):
    px, h, l = b.px, b.high, b.low
    ema = pd.DataFrame(px).ewm(span=21, min_periods=21).mean().to_numpy()
    s50, s200 = (pd.DataFrame(px).rolling(n).mean().to_numpy() for n in (50, 200))
    volume = pd.DataFrame(b.volume)
    normal = volume.rolling(50, min_periods=40).mean().shift(1).to_numpy()
    move = px / b.shift(px, 1) - 1
    fast = pd.DataFrame(((move >= .05) & (b.volume > normal)).astype(float)).rolling(63).sum().to_numpy() >= 3
    strong = b.live & (px / b.shift(px, 63) >= 1.3) & fast & (px > s50) & (s50 > s200) & (b.g["near"] >= .75) & (px >= ema) & (px <= 1.05 * ema)
    size = (h - l) / px
    tight = (size <= .03) & (size > 0) & (h <= b.shift(h, 1)) & (l >= b.shift(l, 1)) & (b.volume < normal)
    return ema, strong, tight, size


def trade(b, ema, i, j, worst, stop):
    """(buy row, sale rows, return on the money put in) or None when the next session does not trade above the signal day's high."""
    px, h, l, T = b.px[:, j], b.high[:, j], b.low[:, j], len(b.px)
    t, level = i + 1, b.high[i, j]
    if t >= T or not b.lab.fresh[t, j] or not h[t] > level:
        return None
    buy = level if l[t] <= level else (h[t] + l[t]) / 2 if worst else l[t]
    floor, half, got = buy * (1 - stop), False, 0.0
    if (l[t] if worst else px[t]) <= floor:
        return t, t, min(floor, h[t]) / buy - 1 - 2 * COST
    for d in range(t + 1, T):
        if not b.lab.fresh[d, j]:
            continue
        if l[d] <= floor:
            out = min(floor, h[d])
        elif not half and h[d] >= buy * 1.10:
            half, got, floor = True, .5 * .10, buy
            out = px[d] if px[d] < ema[d, j] else None
        else:
            out = px[d] if px[d] < ema[d, j] or (d - t >= 3 and not half and px[d] <= buy) else None
        if out is not None:
            return t, d, got + (.5 if half else 1) * (out / buy - 1) - 2 * COST
    return t, T - 1, got + (.5 if half else 1) * (px[-1] / buy - 1) - 2 * COST


def run(b, ema, mask, order, worst, stop, allow=None):
    """All trades one stock at a time, and the account that risks 0.25% on each."""
    start, T = b.lab.start, len(b.px)
    free, deals = {}, []
    for i, j in zip(*np.nonzero(mask)):
        if i < start or i <= free.get(j, -1) or (allow is not None and not allow[i]):
            continue
        r = trade(b, ema, i, j, worst, stop)
        if r:
            deals.append((*r, j, order[i, j]))
            free[j] = r[1]
    share, limit = .0025 / stop, int(stop / .0025)
    gain, held = np.zeros(T), []
    taken = 0
    for t, d, r, j, _ in sorted(deals, key=lambda x: (x[0], x[4])):
        held = [x for x in held if x >= t]
        if len(held) < limit:
            held.append(d)
            gain[d] += share * r            # booked on the day of sale
            taken += 1
    return deals, pd.Series(np.cumprod(1 + gain[start:]), index=b.lab.dates[start:]), taken


def main():
    repo, prices, out, key = sys.argv[1:5]
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    ema, strong, tight, size = fields(b)
    n5 = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"].reindex(b.lab.dates).ffill()
    up = (n5 > n5.rolling(50).mean()).to_numpy()
    rng = np.random.default_rng(1)
    signal, lottery = strong & tight, rng.random(strong.shape)
    odds = signal.sum() / max((strong & ~tight).sum(), 1), signal.sum() / b.live.sum()
    loose, anyone = strong & ~tight & (lottery < 2 * odds[0]), b.live & (lottery < 2 * odds[1])
    bench, rows = st.equal_weight(b.lab).dropna(), []
    for name, mask, stop, allow in (("tight base", signal, .02, None), ("tight base, index above 50-day", signal, .02, up), ("tight base, 1% stop", signal, .01, None),
                                    ("tight base, 3% stop", signal, .03, None), ("same stocks, not tight", loose, .02, None), ("random members", anyone, .02, None)):
        for worst in (True, False):
            deals, e, taken = run(b, ema, mask, size, worst, stop, allow)
            r = np.array([d[2] for d in deals])
            years = len(e) / 248
            if len(r):
                rows.append({"rule": name, "case": "worst" if worst else "best", "trades": len(r), "a year": len(r) / years, "won %": (r > 0).mean() * 100,
                             "avg win %": r[r > 0].mean() * 100, "avg loss %": r[r <= 0].mean() * 100, "per trade %": r.mean() * 100, "in risk units": r.mean() / stop,
                             "t": r.mean() / r.std() * np.sqrt(len(r)), "best trade %": r.max() * 100, "days held": np.mean([d[1] - d[0] for d in deals]),
                             "account a year %": (e.iloc[-1] ** (1 / years) - 1) * 100, "fall %": bt.fall(e), "taken": taken,
                             "list a year %": b.sl.cagr(bench) * 100, "list fall %": bt.fall(bench)})
    pd.DataFrame(rows).round(2).to_csv(Path(out) / f"tight_{key}.csv", index=False)


if __name__ == "__main__":
    main()
