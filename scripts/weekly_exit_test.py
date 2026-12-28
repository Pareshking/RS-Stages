"""The three authors on weekly bars, with 17 ways to sell.

    python scripts/weekly_exit_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass mark: docs/research/WEEKLY_EXIT_TEST_PLAN_2026-12-29.md. Read-only research; the app does not import it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import all_three_test as at
import base_test as bt
import signal_test as st

FIXED = (4, 8, 13, 26, 39, 52, 78, 104)
RULES = ("under 30-week MA", "under 10-week MA", "8% stop or 25% profit", "8% stop, 10-week MA", "8% stop, 30-week MA", "15% off high", "20% off high", "25% off high", "RS under 50")
EXITS = tuple(f"{n} weeks" for n in FIXED) + RULES
COST = .0015
SPANS = {"nifty_500": {"2010-2020": ("2010-01-01", "2020-12-31"), "2021-2026": ("2021-01-01", "2026-12-31")}, "nifty_total_market": {"2021-2026": ("2021-11-01", "2026-12-31")},
         "early": {"1999-2009": ("1999-01-01", "2009-12-31")}}


def back(x, n):
    return bt.Bench.shift(x, n)


def roll(x, n, how="mean"):
    return getattr(pd.DataFrame(x).rolling(n, min_periods=n), how)().to_numpy()


class Week:
    def __init__(self, b, index):
        self.b, lab = b, b.lab
        week = lab.dates.to_period("W-FRI")
        rows = np.flatnonzero(np.r_[week[1:] != week[:-1], True])
        code = pd.factorize(week)[0]
        seen = np.where(lab.fresh, 1.0, np.nan)
        by = lambda x, how: getattr(pd.DataFrame(x * seen).groupby(code), how)().to_numpy()   # noqa: E731
        c = self.close = lab.px[rows]
        self.high, self.low, volume = np.fmax(by(b.high, "max"), c), np.fmin(by(b.low, "min"), c), by(np.nan_to_num(b.volume), "sum")
        self.fill = lab.px[np.minimum(rows + 1, len(lab.px) - 1)]            # traded at the next session's close
        self.when = lab.dates[np.minimum(rows + 1, len(lab.px) - 1)]
        self.live, self.gone = b.live[rows], lab.silent[rows] >= 20
        self.rs, self.blend = b.g["rs"][rows], b.g["blend"][rows]
        self.ma10, self.ma30, ma40 = roll(c, 10), roll(c, 30), roll(c, 40)
        line = c / index[rows][:, None]
        trend = (c > self.ma30) & (self.ma30 > back(self.ma30, 4))
        pivot = back(roll(self.high, 10, "max"), 1)
        broke = (c > pivot) & (volume > 1.5 * back(roll(volume, 10), 1))
        old = back(broke.astype(float), 1) > 0
        level = np.where(old, back(pivot, 1), np.where(broke, pivot, np.nan))                # a breakout last week keeps its pivot
        range_ = (c > level) & (c <= 1.05 * level)
        move = c - back(c, 1)
        up, down = roll(np.where(move > 0, volume, 0), 10, "sum"), roll(np.where(move < 0, volume, 0), 10, "sum")
        top, low = roll(self.high, 52, "max"), roll(self.low, 52, "min")
        template = ((c > self.ma30) & (c > ma40) & (self.ma30 > ma40) & (ma40 > back(ma40, 4)) & (self.ma10 > self.ma30) & (self.ma10 > ma40) & (c > self.ma10)
                    & (c >= 1.3 * low) & (c >= .75 * top) & (self.rs >= 70))
        two = (roll(self.high, 2, "max") - roll(self.low, 2, "min")) / roll(c, 2)
        fewer = sum((back(two, 2 * k) < back(two, 2 * k + 2)).astype(int) for k in range(4))
        tight = ((two / back(two, 8) <= .6) & (fewer >= 2) & (roll(volume, 2) / back(roll(volume, 10), 2) <= .8)
                 & (1 - roll(self.low, 10, "min") / roll(self.high, 10, "max") <= .35))
        tight = pd.DataFrame(tight.astype(float)).rolling(5, min_periods=1).max().to_numpy() > 0      # this week or the four before
        strong = self.rs >= 80
        self.above = self.live & (c > self.ma30)
        self.lists = {"All three authors": trend & (line > roll(line, 52)) & strong & (up > 1.3 * down) & range_ & template, "No overlap": trend & strong & range_ & tight,
                      "BUY": trend & strong & (c > self.ma10)}
        self.lists = {k: v & self.live for k, v in self.lists.items()}
        self.first = int(np.searchsorted(rows, lab.start - 1))
        # Average stock of each size, as a growing index, to hold a trade against.
        r = np.vstack([self.fill[1:] / self.fill[:-1] - 1, np.zeros(c.shape[1])])
        self.step = np.nan_to_num(r)
        self.band, self.rival = np.zeros(c.shape, int), [self.grow(self.live)]
        self.names = ["all"]
        for name, m in at.sizes(b).items():
            if name != "all" and m.any():
                self.rival.append(self.grow(m[rows] & self.live))
                self.band[m[rows]] = len(self.names)
                self.names.append(name)
        self.rival = np.array(self.rival)

    def grow(self, m):
        mean = np.where(m, self.step, 0).sum(1) / np.maximum(m.sum(1), 1)
        return np.cumprod(np.r_[1, 1 + mean[:-1]])

    def sells(self, exit_, n, age, paid, peak):
        c = self.close[n]
        if exit_.endswith("weeks"):
            return age >= int(exit_.split()[0])
        stop = c < .92 * paid
        return {"under 30-week MA": c < self.ma30[n], "under 10-week MA": c < self.ma10[n], "8% stop or 25% profit": stop | (c >= 1.25 * paid),
                "8% stop, 10-week MA": stop | (c < self.ma10[n]), "8% stop, 30-week MA": stop | (c < self.ma30[n]), "15% off high": c < .85 * peak, "20% off high": c < .80 * peak,
                "25% off high": c < .75 * peak, "RS under 50": self.rs[n] < 50}[exit_]

    def run(self, buy, exit_, a, z, places=None, seed=None):
        """Weekly returns and trades. `buy`: weeks x stocks. Without `places`, a basket of every open trade kept at equal weight."""
        k, T = self.close.shape[1], len(self.close)
        held, born, paid, peak = np.zeros(k, bool), np.zeros(k, int), np.zeros(k), np.zeros(k)
        worth, cash, out, trades = np.zeros(k), 1.0, [], []
        rng = None if seed is None else np.random.default_rng(seed)
        for n in range(a, z):
            peak = np.maximum(peak, self.close[n])
            sold = held & (self.sells(exit_, n, n - born, paid, peak) | self.gone[n])
            for j in np.flatnonzero(sold):
                trades.append((j, born[j], n, 0))
            held &= ~sold
            want = buy[n] & ~held & ~sold & np.isfinite(self.fill[n])
            if places:
                cash += worth[sold].sum() * (1 - COST)
                worth[sold] = 0
                pick = np.flatnonzero(want)
                pick = rng.permutation(pick) if rng is not None else pick[np.argsort(-np.nan_to_num(self.blend[n, pick], nan=-9))]
                pick = pick[:places - held.sum()]
                want = np.zeros(k, bool)
                want[pick] = True
                before = cash + worth.sum()
                each = min(before / places, cash / max(len(pick), 1))
                worth[pick], cash = each * (1 - COST), cash - each * len(pick)
            held |= want
            born[want], paid[want], peak[want] = n, self.fill[n, want], self.fill[n, want]
            if places:
                worth *= 1 + self.step[n]
                out.append((cash + worth.sum()))
            else:
                m = held.sum()
                out.append(self.step[n, held].mean() - COST * (want.sum() + sold.sum()) / m if m else 0.0)
        for j in np.flatnonzero(held):
            trades.append((j, born[j], z, 1))
        e = pd.Series(np.r_[1, out] if places else np.cumprod(1 + np.r_[0, out]), self.when[a:z + 1])
        return e, pd.DataFrame(trades, columns=["j", "a", "z", "open"])

    def per_trade(self, t):
        r = self.fill[t.z, t.j] / self.fill[t.a, t.j] * (1 - COST) / (1 + COST) - 1
        s = self.band[t.a, t.j]
        t = t.assign(r=r, over=r - (self.rival[s, t.z] / self.rival[s, t.a] - 1), weeks=t.z - t.a, size=[self.names[x] for x in s])
        return t[np.isfinite(t.r)]


def rate(e):
    return ((e.iloc[-1] / e.iloc[0]) ** (365.25 / (e.index[-1] - e.index[0]).days) - 1) * 100


def main():
    repo, prices, out, key = sys.argv[1:5]
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    index = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"].reindex(b.lab.dates).ffill().to_numpy()
    w, rows, sizes = Week(b, index), [], []
    for span, (p, q) in SPANS[key].items():
        a, z = max(w.first, w.when.searchsorted(pd.Timestamp(p))), min(w.when.searchsorted(pd.Timestamp(q), side="right") - 1, len(w.close) - 2)
        base = pd.Series(w.rival[0][a:z + 1], w.when[a:z + 1])
        rows.append({"list": "Every stock", "exit": "", "span": span, "basket a year": rate(base), "basket fall": bt.fall(base)})
        for name, on in w.lists.items():
            buy = on & ~(back(on.astype(float), 1) > 0)
            for exit_ in EXITS:
                e, t = w.run(buy, exit_, a, z)
                t = w.per_trade(t)
                lead = (e.pct_change() - base.pct_change()).dropna().to_numpy()
                row = {"list": name, "exit": exit_, "span": span, "basket a year": rate(e), "basket fall": bt.fall(e), "t": st.newey_west_t(lead, 8), "trades": len(t), "open at end": t.open.sum(),
                       "won %": (t.r > 0).mean() * 100, "average": t.r.mean() * 100, "median": t.r.median() * 100, "average win": t.r[t.r > 0].mean() * 100, "average loss": t.r[t.r <= 0].mean() * 100,
                       "weeks held": t.weeks.mean(), "over size": t.over.mean() * 100, "over size per week": t.over.sum() / t.weeks.sum() * 100}
                e20, _ = w.run(buy, exit_, a, z, 20)
                luck = [rate(w.run(buy, exit_, a, z, 20, s)[0]) for s in range(20)]
                row |= {"20 places": rate(e20), "20 fall": bt.fall(e20), "20 random low": np.percentile(luck, 5), "20 random mid": np.median(luck), "20 random high": np.percentile(luck, 95)}
                if span != "2010-2020":
                    chance = []
                    for s in range(40):
                        rng, other = np.random.default_rng(s), np.zeros_like(buy)
                        for n in range(a, z):
                            pool, k = np.flatnonzero(w.above[n]), int(buy[n].sum())
                            other[n, rng.choice(pool, min(k, len(pool)), replace=False)] = True
                        chance.append(rate(w.run(other, exit_, a, z)[0]))
                    row |= {"random stocks": np.median(chance), "beats random %": (np.array(chance) < row["basket a year"]).mean() * 100}
                rows.append(row)
                for size, g in t.groupby("size"):
                    sizes.append({"list": name, "exit": exit_, "span": span, "size": size, "trades": len(g), "won %": (g.r > 0).mean() * 100, "average": g.r.mean() * 100, "weeks held": g.weeks.mean(),
                                  "over size": g.over.mean() * 100, "over size per week": g.over.sum() / g.weeks.sum() * 100})
    pd.DataFrame(rows).round(2).to_csv(Path(out) / f"weekly_exit_{key}.csv", index=False)
    pd.DataFrame(sizes).round(2).to_csv(Path(out) / f"weekly_exit_sizes_{key}.csv", index=False)
    print(key, {k: (int(v[w.first:].sum()), round(v[w.first:].sum(1).mean(), 1)) for k, v in w.lists.items()}, "last week:", {k: list(b.lab.cols[v[-1]])[:12] for k, v in w.lists.items() if k != "BUY"})


if __name__ == "__main__":
    main()
