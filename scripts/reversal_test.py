"""A 52-week mark, a base, then a cross back over the 100- and 200-day averages.
Plan: docs/research/REVERSAL_TEST_PLAN_2026-12-27.md. Read-only research; the app does not import it.

    python scripts/reversal_test.py PARESH_REPO PRICE_DIR OUT_DIR search
    python scripts/reversal_test.py PARESH_REPO PRICE_DIR OUT_DIR judge LIST      # nifty_500, nifty_total_market or early
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import signal_test as st

AXES = {"mark": ("low", "high"), "L": (50, 75, 125), "D": (.25, .40, 9.0), "cross": ("100", "200", "both"),
        "extra": ("none", "volume", "RS 50+", "RS 80+", "RS under 80", "line", "index", "top", "volume+RS+index", "top+volume+index")}
HOLDS = (21, 63)
ORDERED = ("L", "D")
COST = .003


class Setup:
    def __init__(self, b):
        self.b, self.px = b, b.px
        lab, g, px = b.lab, b.g, b.px
        t, n = px.shape
        view = np.lib.stride_tricks.sliding_window_view
        self.age = {}
        for mark, x in (("low", b.low), ("high", -b.high)):
            age = np.full(px.shape, np.nan)
            full = np.where(np.isfinite(x), x, np.inf)
            for i in range(249, t):
                age[i] = 249 - np.argmin(full[i - 249:i + 1], axis=0)
            age[:249] = np.nan
            age[~np.isfinite(b.shift(px, 249))] = np.nan
            self.age[mark] = age
        self.top = {L: b.shift(b.roll(b.high, L, "max"), 1) for L in AXES["L"]}
        self.deep = {L: 1 - b.shift(b.roll(b.low, L, "min"), 1) / self.top[L] for L in AXES["L"]}
        a100, a200 = lab.sma(100), lab.sma(200)
        over = {"100": px > a100, "200": px > a200, "both": (px > a100) & (px > a200)}
        known = np.isfinite(b.shift(a200, 20))
        self.cross = {k: v & known & ~b.recent(np.nan_to_num(b.shift(v.astype(float), 1)), 20) for k, v in over.items()}
        self.above = px > a200
        index = st.equal_weight(lab).reindex(lab.dates)
        up = (index > index.rolling(200).mean()).to_numpy()[:, None]
        loud = b.recent(np.nan_to_num(g["ratio"]) > 1.5, 5)
        yes, rs = np.ones(px.shape, bool), g["rs"]
        self.extra = {"none": yes, "volume": loud, "RS 50+": rs >= 50, "RS 80+": rs >= 80, "RS under 80": rs < 80,
                      "line": a200 >= b.shift(a200, 20), "index": yes & up, "volume+RS+index": loud & (rs >= 50) & up}

    def signal(self, mark, L, D, cross, extra):
        new = (self.age[mark] >= L) & (self.deep[L] <= D) & self.cross[cross] & self.b.live
        if extra.startswith("top"):
            new = new & (self.px > self.top[L])
            return new & self.extra["volume"] & self.extra["index"] if "+" in extra else new
        return new & self.extra[extra]

    def events(self, sig, hold):
        """(row, column) of each signal whose stock has no earlier signal still open, with its outcome complete."""
        rows, cols = np.nonzero(sig[:len(self.px) - hold - 1])
        keep, free = [], {}
        for i, j in zip(rows, cols):
            if i >= self.b.lab.start and i >= free.get(j, 0):
                keep.append((i, j))
                free[j] = i + hold
        return np.array(keep, int).reshape(-1, 2)

    def forward(self, hold):
        f = np.full(self.px.shape, np.nan)
        f[:-hold - 1] = self.px[hold + 1:] / self.px[1:-hold] - 1
        return f, np.nanmean(np.where(self.b.live, f, np.nan), 1)


def cluster_t(dates, excess, hold):
    m = pd.Series(excess, index=dates).groupby(pd.PeriodIndex(dates, freq="M")).mean()
    return st.newey_west_t(m.to_numpy(), 1 if hold == 21 else 3)


def search(b, out):
    s, dates, rows = Setup(b), b.lab.dates, []
    fwd = {h: s.forward(h) for h in HOLDS}
    for combo in itertools.product(*AXES.values()):
        sig = s.signal(*combo)
        for hold in HOLDS:
            e, (f, mean) = s.events(sig, hold), fwd[hold]
            ex, when = f[e[:, 0], e[:, 1]] - mean[e[:, 0]], dates[e[:, 0]]
            row = dict(zip(AXES, combo)) | {"hold": hold}
            for name, m in (("2010-17", when < "2018-01-01"), ("2018-26", when >= "2018-01-01")):
                row |= {f"n {name}": m.sum(), f"excess {name}": np.nanmean(ex[m]) * 100 if m.any() else np.nan}
            rows.append(row)
    pd.DataFrame(rows).to_csv(out / "reversal_search.csv", index=False)


def finalists(out):
    d = pd.read_csv(out / "reversal_search.csv")
    picks = {}
    for (mark, hold), g in d.groupby(["mark", "hold"]):
        at = pd.DataFrame({k: g[k].map({v: n for n, v in enumerate(AXES[k])}) for k in ("L", "D", "cross", "extra")})
        score = []
        for i in at.index:
            gap = (at - at.loc[i]).abs()
            for k in ("cross", "extra"):
                gap[k] = (gap[k] > 0).astype(int)
            gap["extra"] *= 9                      # a different extra is another idea, not a neighbour
            near = g.loc[(gap.sum(axis=1) <= 1) & (g["n 2010-17"] >= 30)]
            score.append(near["excess 2010-17"].mean() if g.loc[i, "n 2010-17"] >= 150 else np.nan)
        best = g.loc[pd.Series(score, at.index).idxmax()]
        picks[f"best {mark} {hold}"] = (tuple(best[k] for k in AXES), int(hold))
        picks[f"plain {mark} {hold}"] = ((mark, 50, 9.0, "both", "none"), int(hold))
    return picks


def judge(b, out):
    s, lab, rows, rng = Setup(b), b.lab, [], np.random.default_rng(0)
    since = "2018-01-01" if b.key == "nifty_500" else "1999-01-01"
    bench = bt.span(st.equal_weight(lab), since, "2026-12-31")
    for name, (combo, hold) in finalists(out).items():
        sig, (f, mean) = s.signal(*combo), s.forward(hold)
        e = s.events(sig, hold)
        e = e[lab.dates[e[:, 0]] >= since]
        r = f[e[:, 0], e[:, 1]]
        draws = np.zeros((len(e), 1000))
        for n, i in enumerate(e[:, 0]):
            draws[n] = rng.choice(f[i, b.live[i] & s.above[i] & np.isfinite(f[i])], 1000)
        chance = np.nanmean(draws, 0)

        def rule(i, held, sig=sig):
            ok = b.live[i] & (sig[max(0, i - 4):i + 1].any(0)) & np.isfinite(b.g["blend"][i])
            order = np.argsort(-np.where(ok, b.g["blend"][i], -np.inf), kind="stable")[:ok.sum()]
            return set(held), [int(j) for j in order]
        curve, x = lab.run(rule, b.five, n=20, cap=.15, max_hold=hold)
        curve = bt.span(curve, since, "2026-12-31")
        rows.append({"rule": name, "setting": " / ".join(map(str, combo[1:])), "signals": len(e), "return": r.mean() * 100, "median": np.median(r) * 100,
                     "won": (r > 0).mean() * 100, "worst tenth": np.percentile(r, 10) * 100, "best tenth": np.percentile(r, 90) * 100,
                     "list": mean[e[:, 0]].mean() * 100, "excess net": (r - mean[e[:, 0]]).mean() * 100 - COST * 100,
                     "t": cluster_t(lab.dates[e[:, 0]], r - mean[e[:, 0]] - COST, hold), "beats random": (chance < r.mean()).mean() * 100,
                     "random": np.median(chance) * 100, "RS": np.nanmedian(b.g["rs"][e[:, 0], e[:, 1]]),
                     "account": b.sl.cagr(curve) * 100, "list a year": b.sl.cagr(bench) * 100, "fall": bt.fall(curve), "invested": x["invested"] * 100})
    pd.DataFrame(rows).round(2).to_csv(out / f"reversal_{b.key}.csv", index=False)


def main():
    repo, prices, out, what = sys.argv[1:5]
    out = Path(out)
    key = sys.argv[5] if what == "judge" else "nifty_500"
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    search(b, out) if what == "search" else judge(b, out)


if __name__ == "__main__":
    main()
