"""What happens in Surge's falls, and does any known remedy make them smaller? Plan: docs/research/SURGE_FALLS_TEST_PLAN_2026-12-27.md.

    python scripts/surge_falls.py PARESH_REPO PRICE_DIR LIST OUT_DIR      # nifty_500, nifty_total_market, or early (PRICE_DIR = early files)

Read-only research; the app does not import it.
"""
from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

import base_test as bt
import compare_4s as c
import numpy as np
import pandas as pd
import signal_test as st

repo, prices, key, out = sys.argv[1:5]
EARLY = key == "early"
if EARLY:
    bench = bt.Early(repo, prices)
    lab, sectors = bench.lab, bench.sectors()
else:
    _, lab = st.load_lab(repo, prices, key)
    sectors = bt.Bench.sectors(type("R", (), {"repo": repo})())
S, week = c.score(lab)
px, N, COST, IDLE = lab.px, len(lab.dates), .0015, .05
ema200, high = lab.ema(200), lab.high(247)
SECTOR = np.array([sectors.get(x) or f"?{x}" for x in lab.cols])
with np.errstate(all="ignore"):
    vol = lab.vol(60)
    live = lab.member & (lab.silent <= 5)
    BREADTH = np.where(live, px > lab.sma(200), False).sum(1) / np.maximum(live.sum(1), 1)
ew = st.equal_weight(lab).reindex(lab.dates).ffill()
if EARLY:
    index = ew
else:
    n5 = pd.read_parquet(f"{repo}/data/nse_indices_history.parquet")
    n5 = n5[n5.key == "nifty_500"].assign(date=lambda f: pd.to_datetime(f.date)).drop_duplicates("date").set_index("date").close.reindex(lab.dates).ffill()
    first = n5.first_valid_index()
    index = n5.fillna(ew / ew[first] * n5[first])
ABOVE50, ABOVE200 = ((index > index.ewm(span=n, adjust=False).mean()).to_numpy() for n in (50, 200))
last_week = {(lab.dates[i].year, lab.dates[i].month): i for i in week}
MONTH = np.array([i for i in last_week.values() if i >= lab.start - 25][:-1])


class Trail:
    """Sell a stock that closes `drop` below its highest close since it was bought."""
    def __init__(self, drop):
        self.drop, self.seen = drop, {}

    def __getitem__(self, at):
        s, j = at
        day, top = self.seen.get(j, (-9, 0.0))
        top = max(top, px[s, j]) if day == s - 1 else px[s, j]
        self.seen[j] = (s, top)
        return px[s, j] < (1 - self.drop) * top


def run(early=0, n=20, trail=None, daily=False, calm=False, per_sector=None, gate=False):
    review = week[np.searchsorted(week, MONTH) - early]
    review = review[review >= lab.start - 1]

    def signal(i, held):
        who = live[i] & np.isfinite(S[i]) & (S[i] > 0) & (px[i] > ema200[i]) & (px[i] >= .8 * high[i])
        order = [int(j) for j in np.argsort(-np.where(who, S[i], -np.inf), kind="stable")[:who.sum()]]
        keep = {j for j in order[:90] if j in held}
        if calm:
            limit = np.nanquantile(vol[i][live[i]], .8)
            order = [j for j in order if vol[i, j] <= limit]
        if per_sector:
            count, picked = pd.Series([SECTOR[j] for j in keep]).value_counts().to_dict(), []
            for j in order:
                if j not in keep and count.get(SECTOR[j], 0) < per_sector:
                    count[SECTOR[j]] = count.get(SECTOR[j], 0) + 1
                    picked.append(j)
                    if len(picked) >= n - len(keep):
                        break
            order = picked
        return keep, [] if gate and not ABOVE50[i] else order[:4 * n]
    leave = Trail(trail) if trail else (px < ema200) if daily else None
    e, x = lab.run(signal, review, n=n, cap=.15 * 20 / n, exit_at=leave, idle=IDLE)
    return e, x


def gold():
    r = pd.read_parquet(f"{prices}/nse_raw_pack.parquet", filters=[("symbol", "==", "GOLDBEES")])
    r = r.assign(date=pd.to_datetime(r.date)).drop_duplicates("date").set_index("date").close.reindex(lab.dates).ffill().pct_change().fillna(0)
    return r.where(r > -.5, 0)          # the 2019 unit split


def sized(e, want, other=None):
    """The portfolio at `want` of the money, the rest in cash or `other`; decided weekly, traded at the next close."""
    r = e.pct_change().fillna(0)
    rest = pd.Series(IDLE / 365 * e.index.to_series().diff().dt.days.fillna(0).to_numpy(), e.index) if other is None else other.reindex(e.index)
    w = pd.Series(want, lab.dates).reindex(e.index)
    fridays = e.index.isin(lab.dates[week])
    w = w.where(fridays).ffill().fillna(1.0).shift(1).fillna(1.0)       # decided on the week's last session, traded at the next close ...
    hold = w.shift(1).fillna(1.0)                                       # ... so it earns from the session after
    cost = w.diff().abs().fillna(0) * COST * (1 if other is None else 2)
    return (1 + hold * r + (1 - hold) * rest - cost).cumprod()


a_year = lambda e: ((e.iloc[-1] / e.iloc[0]) ** (365.25 / (e.index[-1] - e.index[0]).days) - 1) * 100  # noqa: E731
fall = lambda e: (e / e.cummax() - 1).min() * 100  # noqa: E731


def mix(e, target):
    """What Surge plus a fixed share of cash earns when its largest fall is `target`."""
    if target <= fall(e):
        return a_year(e)
    lo, hi = 0.0, 1.0
    for _ in range(14):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if fall(sized(e, m)) > target else (lo, m)
    return a_year(sized(e, lo))


def overlays(e):
    r, own = e.pct_change(), e.reindex(lab.dates)
    swing = r.rolling(126).std()
    usual = swing.expanding(126).median()
    scale = (usual / swing).clip(upper=1).reindex(lab.dates).fillna(1)
    below = (e < e.rolling(200, min_periods=200).mean()).reindex(lab.dates).fillna(False).to_numpy()
    few = BREADTH < .4
    del own
    f = {"half out: index below 200-day": np.where(ABOVE200, 1, .5), "out: index below 200-day": np.where(ABOVE200, 1.0, 0),
         "half out: under 40% above 200-day": np.where(few, .5, 1), "out: under 40% above 200-day": np.where(few, 0, 1.0),
         "half out: own value below 200-day": np.where(below, .5, 1), "out: own value below 200-day": np.where(below, 0, 1.0), "smaller when swings are large": scale}
    o = {k: sized(e, v) for k, v in f.items()}
    if not EARLY:
        g = gold()
        o["a quarter in gold always"] = sized(e, .75, g)
        o["gold when index below 200-day"] = sized(e, np.where(ABOVE200, 1.0, 0), g)
        o["gold when own value below 200-day"] = sized(e, np.where(below, 0, 1.0), g)
    return o


STOCKS = {"sell 15% below its high": dict(trail=.15), "sell 20% below its high": dict(trail=.2), "sell 25% below its high": dict(trail=.25),
          "sell below 200-day, any day": dict(daily=True), "without the most volatile fifth": dict(calm=True), "at most 4 from a sector": dict(per_sector=4),
          "30 stocks": dict(n=30), "40 stocks": dict(n=40), "no buys: index below 50-day": dict(gate=True)}


def one(early):
    base = run(early)[0]
    curves = {"Surge": base} | {k: run(early, **v)[0] for k, v in STOCKS.items()} | overlays(base)
    rows = []
    for k, e in curves.items():
        f = fall(e)
        rows.append(dict(rule=k, week=early, a_year=a_year(e), fall=f, months=((e.resample("ME").last().pct_change() < -.1).mean() * 100), mix=mix(base, f)))
    return rows


def story():
    """Each fall of 15% or more: the portfolio, the list, the index, and what the holdings did."""
    e = run()[0]
    top, low, falls = e.index[0], e.index[0], []
    for d in e.index:
        if e[d] >= e[top] or d == e.index[-1]:
            if e[low] / e[top] <= .85:
                falls.append((top, low, d if e[d] >= e[top] else None))
            top = low = d
        elif e[d] < e[low]:
            low = d
    log = pd.DataFrame(lab.log, columns=["j", "a", "z", "r"])
    done = set(zip(log.j, log.a))
    extra = [(j, a, N - 1, np.nan) for a, js in lab.bought.items() for j in js if (j, a) not in done]
    log = pd.concat([log, pd.DataFrame(extra, columns=log.columns)])
    rows = []
    for a, b, z in falls:
        i, k = lab.dates.get_loc(a), lab.dates.get_loc(b)
        h = log[(log.a <= i) & (log.z > i)]
        js = h.j.to_numpy()
        to = np.minimum(h.z.to_numpy(), k)
        moved = np.array([px[t, j] / px[i, j] - 1 for t, j in zip(to, js)])
        m = live[i]
        year = lambda q: np.nanmedian(px[i, q] / px[max(i - 250, 0), q] - 1) * 100  # noqa: E731
        share = pd.Series(SECTOR[js]).value_counts(normalize=True)
        rows.append(dict(peak=a.date(), low=b.date(), days=k - i, back=z and z.date(), surge=(e[b] / e[a] - 1) * 100, list=(ew[b] / ew[a] - 1) * 100, index=(index[b] / index[a] - 1) * 100,
                         held=len(js), fell=(moved < 0).mean() * 100, over20=(moved < -.2).mean() * 100, worst5=np.sort(moved)[:5].sum() / max(moved.sum(), -99) * 100, rise_before=year(js), rise_list=year(m),
                         vol_ratio=np.nanmedian(vol[i, js]) / np.nanmedian(vol[i, m]), top_sector=share.index[0], top_share=share.iloc[0] * 100, breadth=BREADTH[i] * 100, breadth_low=BREADTH[k] * 100,
                         kept=int((h.z > k).sum())))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 40)
    Path(out).mkdir(exist_ok=True)
    with Pool(2) as p:
        T = pd.DataFrame(sum(p.map(one, range(4), chunksize=1), []))
    T.to_csv(f"{out}/falls_{key}.csv", index=False)
    A = T.groupby("rule", sort=False)[["a_year", "fall", "months", "mix"]].mean()
    A["over_mix"] = A.a_year - A.mix
    A["weeks_over"] = (T.a_year > T.mix).groupby(T.rule).sum()
    A["mildest"], A["deepest"] = T.groupby("rule").fall.max(), T.groupby("rule").fall.min()
    print(key, lab.dates[lab.start].date(), "\n", A.round(1).to_string(), "\n", story().round(0).to_string())
