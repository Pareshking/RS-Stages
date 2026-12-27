"""RS leading price: 6 entries x 12 exits. Plan: docs/research/RS_LEADING_PLAN_2026-12-27.md. Read-only research; the app does not import it.

    python scripts/rs_leading.py PARESH_REPO PRICE_DIR OUT_DIR LIST grid
    python scripts/rs_leading.py PARESH_REPO PRICE_DIR OUT_DIR LIST judge "ENTRY|EXIT" ["ENTRY|EXIT" ...]
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import base_test as bt
import numpy as np
import pandas as pd
import setup_test as su
import signal_test as st

repo, prices, out, key, what = sys.argv[1:6]
b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
lab, px, g = b.lab, b.px, b.g
n5 = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"]
index = n5.reindex(lab.dates).ffill()
strong = (index > n5.ewm(span=200, adjust=False).mean().reindex(lab.dates).ffill()).to_numpy()[:, None]
LEADS = su.lists(b, index.to_numpy())["RS leading price"]
e200 = lab.ema(200)
line = pd.DataFrame(px / index.to_numpy()[:, None])
weak_line = (line < line.rolling(50, min_periods=40).mean()).to_numpy()
ENTRY = {"the site's list": LEADS, "index above 200-day": LEADS & strong, "index below 200-day": LEADS & ~strong, "RS 80+": LEADS & (g["rs"] >= 80),
         "stock above 200-day": LEADS & (px > e200), "within 25% of high": LEADS & (g["near"] >= .75)}
EXIT = {**{f"after {n}": dict(hold=n) for n in (63, 126, 189, 252)}, **{f"{int(t * 100)}% below high": dict(hold=252, trail=t) for t in (.15, .2, .25)},
        "below 200-day": dict(hold=252, under=px < e200), "strength line fades": dict(hold=252, under=weak_line), "8% stop": dict(hold=252, stop=.08),
        "8% stop or 25% below high": dict(hold=252, stop=.08, trail=.25), "25% below high, no limit": dict(hold=None, trail=.25)}


class Leave:
    """Daily exits that depend on when the stock was bought."""
    def __init__(self, trail=None, stop=None, under=None):
        self.trail, self.stop, self.under, self.own = trail, stop, under, {}

    def __getitem__(self, at):
        s, j = at
        day, first, bought, top = self.own.get(j, (-9, s, px[s, j], 0.0))
        if day != s - 1:                          # a new purchase, filled at this close
            first, bought, top = s, px[s, j], 0.0
        p, top = px[s, j], max(top, px[s, j])
        self.own[j] = (s, first, bought, top)
        return (self.trail is not None and p < (1 - self.trail) * top) or (self.stop is not None and p < (1 - self.stop) * bought) or (
            self.under is not None and s - first >= 20 and bool(self.under[s, j]))


def account(entry, exit_, seed=None):
    mask, how = ENTRY[entry], EXIT[exit_]
    rng = None if seed is None else np.random.default_rng(seed)

    def signal(i, held):
        ok = np.flatnonzero(b.live[i] & mask[i])
        ok = ok[np.argsort(-g["blend"][i, ok])] if rng is None else rng.permutation(np.flatnonzero(b.live[i]))[:len(ok)]
        return set(held), [int(j) for j in ok if j not in held]
    rest = {k: v for k, v in how.items() if k != "hold"}
    return lab.run(signal, b.five, n=20, cap=.15, max_hold=how["hold"], exit_at=Leave(**rest) if rest else None)


def numbers(e, a=None, z=None):
    e = e.loc[a:z].dropna()
    return (b.sl.cagr(e) * 100, bt.fall(e)) if len(e) > 250 else (np.nan, np.nan)


def cell(job):
    e, x = account(*job)
    r = dict(entry=job[0], exit=job[1], a_year=numbers(e)[0], fall=numbers(e)[1], invested=x["invested"] * 100, trades=x["trades"], won=x["win"] * 100, each=x["avg_trade"] * 100, kept=x["hold"])
    for n, (p, q) in {"y10_17": ("2010", "2017"), "y18_26": ("2018", "2026")}.items():
        r[n], r[n.replace("y", "f")] = numbers(e, p, q)
    return r


def luck(job):
    e = account(*job)[0]
    return [numbers(e)[0], numbers(e, "2018", "2026")[0]]


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    ew = st.equal_weight(lab)
    print(key, "all stocks equally:", np.round(numbers(ew), 1), "2010-17", np.round(numbers(ew, "2010", "2017"), 1), "2018-26", np.round(numbers(ew, "2018", "2026"), 1))
    with Pool(2) as pool:
        if what == "grid":
            T = pd.DataFrame(pool.map(cell, [(a, z) for a in ENTRY for z in EXIT], chunksize=4))
            T.to_csv(Path(out) / f"rsl_{key}.csv", index=False)
            print(T.pivot(index="exit", columns="entry", values="a_year").reindex(EXIT)[list(ENTRY)].round(1).to_string())
            rows = {}
            at = np.arange(lab.start, len(px) - 254, 5)
            for h in (5, 10, 21, 42, 63, 84, 105, 126, 150, 189, 220, 252):
                f = px[at + 1 + h] / px[at + 1] - 1
                live = b.live[at] & np.isfinite(f)
                m = live & LEADS[at]
                d = np.array([f[i, m[i]].mean() - f[i, live[i]].mean() if m[i].any() else np.nan for i in range(len(at))])
                y = lab.dates[at].year
                rows[h] = {"signals": int(m.sum()), "rose %": (f[m] > 0).mean() * 100, "average %": f[m].mean() * 100, "lead a day %": np.nanmean(d) * 100, "t": st.newey_west_t(d, h // 5 + 1),
                           "lead first half": np.nanmean(d[y <= np.median(y)]) * 100, "lead second half": np.nanmean(d[y > np.median(y)]) * 100}
            print(pd.DataFrame(rows).T.round(1).to_string())
        else:
            for name in sys.argv[6:]:
                job = tuple(name.split("|"))
                e, x = account(*job)
                r = np.array(pool.map(luck, [(*job, s) for s in range(100)], chunksize=5))
                e.to_csv(Path(out) / f"rslcurve_{key}_{name.replace('|', '_').replace(' ', '')}.csv")
                line = f"{name}: a year {numbers(e)[0]:.1f} fall {numbers(e)[1]:.0f}; random middle {np.median(r[:, 0]):.1f}, beats {np.mean(r[:, 0] < numbers(e)[0]) * 100:.0f}% | trades {x['trades']} won {x['win'] * 100:.0f}% invested {x['invested'] * 100:.0f}% days {x['hold']:.0f}"
                if key == "nifty_500":
                    late = numbers(e, "2018", "2026")
                    line += f" | 2018-26: {late[0]:.1f} fall {late[1]:.0f}; random {np.median(r[:, 1]):.1f}, beats {np.mean(r[:, 1] < late[0]) * 100:.0f}%"
                print(line)
