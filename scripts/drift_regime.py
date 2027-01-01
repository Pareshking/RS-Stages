"""The "drift regime" factor of arXiv 2511.12490 on Indian stocks. Plan: docs/research/DRIFT_REGIME_PLAN_2027-01-01.md.

    python scripts/drift_regime.py PARESH_REPO PRICE_DIR LIST OUT_DIR      # nifty_500, nifty_total_market, or early

Read-only research; the app does not import it.
"""
from __future__ import annotations

import json
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import surge_falls as sf

warnings.filterwarnings("ignore", category=RuntimeWarning)        # days with no stock in the filter
lab, px, live, week = sf.lab, sf.px, sf.live, sf.week
T0 = lab.start


def printed():
    """Closes as printed on the day, not changed for later splits."""
    if sf.EARLY:
        p = pd.read_parquet(f"{sf.prices}/nse_early_full.parquet", columns=["date", "company", "close", "volume"])
        p = p.assign(date=pd.to_datetime(p.date), name=p.company).sort_values("volume").drop_duplicates(["date", "name"], keep="last")
    else:
        landed = json.loads(Path(f"{sf.prices}/nse_long_report.json").read_text())["renames_landed"]
        p = pd.read_parquet(f"{sf.prices}/nse_raw_pack.parquet", columns=["date", "mkt", "series", "symbol", "close"])
        p = p[(p.mkt == "N") & p.series.isin(["EQ", "BE", "BZ"])]
        own = p.symbol.isin(set(lab.cols))
        p = p.assign(date=pd.to_datetime(p.date), name=np.where(own, p.symbol, p.symbol.map(landed)), own=own, rank=p.series.map({"EQ": 0, "BE": 1, "BZ": 2}))
        p = p[p.name.isin(set(lab.cols))].sort_values(["own", "rank"], ascending=[False, True]).drop_duplicates(["date", "name"])
    return p.pivot(index="date", columns="name", values="close").reindex(index=lab.dates, columns=lab.cols).ffill().to_numpy(float)


RAW = printed()
DAY = np.full(px.shape, np.nan)
DAY[1:] = px[1:] / px[:-1] - 1
UP = pd.DataFrame((np.nan_to_num(DAY) > 0).astype(float)).rolling(63).mean().to_numpy()
old = np.cumsum(lab.fresh, 0) > 63
DRIFT = (UP > .60) & old
REV = -lab.ret(10)
NOW = np.repeat(live[-1][None, :], len(px), 0) & (lab.silent <= 5)


def score(price, who):
    """0.7 x rank of 1/price + 0.3 x z-score of the 10-day fall, over every stock in the list."""
    ok = who & np.isfinite(price) & np.isfinite(REV) & old
    value = pd.DataFrame(np.where(ok, 1 / price, np.nan)).rank(axis=1, pct=True).to_numpy()
    r = np.where(ok, REV, np.nan)
    with np.errstate(all="ignore"):
        z = (r - np.nanmean(r, 1)[:, None]) / np.nanstd(r, 1)[:, None]
    return .7 * value + .3 * z


def weights(base, drift=None):
    e = np.where(DRIFT if drift is None else drift, base, np.nan)
    with np.errstate(all="ignore"):
        z = (e - np.nanmean(e, 1)[:, None]) / np.nanstd(e, 1)[:, None]
    z = np.nan_to_num(z)
    z[(np.isfinite(e).sum(1) < 10)] = 0
    a, b = np.clip(z, 0, None), np.clip(-z, 0, None)
    return .5 * a / np.maximum(a.sum(1), 1e-9)[:, None] - .5 * b / np.maximum(b.sum(1), 1e-9)[:, None]


def book(w, wait, cost):
    """Returns of weights known at close t that earn from close t+wait on; wait -1 is the same-day mistake."""
    r, held = np.nan_to_num(DAY), np.zeros_like(w)
    k = wait + 1
    held[k:] = w[:len(w) - k] if k else w
    turn = np.abs(np.diff(held, axis=0, prepend=0)).sum(1)
    return pd.Series((held * r).sum(1) - turn * cost, lab.dates).iloc[T0:], turn[T0:].mean()


def stats(r):
    e = (1 + r).cumprod()
    return dict(a_year=sf.a_year(e), vol=r.std() * 252 ** .5 * 100, sharpe=r.mean() / r.std() * 252 ** .5, fall=sf.fall(e))


def part_a():
    steps = [("as published, no look-ahead", RAW, live, 1), ("1 + same close", RAW, live, 0), ("2 + adjusted price", px, live, 0),
             ("3 + today's members", px, NOW, 0), ("4 + same day's move", px, NOW, -1), ("honest, but the same-day mistake", RAW, live, -1),
             ("honest, but today's members and adjusted price", px, NOW, 1)]
    rows = []
    for name, price, who, wait in steps:
        w = weights(score(price, who))
        a, turn = book(w, wait, .00006)
        b, _ = book(w, wait, .0015)
        long, _ = book(np.clip(w, 0, None) * 2, wait, 0)
        short, _ = book(np.clip(w, None, 0) * 2, wait, 0)
        rows.append(dict(rule=name) | stats(a) | {"sharpe_15bp": stats(b)["sharpe"], "a_year_15bp": stats(b)["a_year"], "turnover": turn * 100,
                    "long_leg": long.mean() * 25200, "short_leg": short.mean() * 25200})
    # Added after the first run: 35% of stocks qualify in the paper, 3 to 4% here; and the paper's own three test periods.
    up = pd.DataFrame(np.where(live & old, UP, np.nan)).rank(axis=1, pct=True).to_numpy()
    base = score(RAW, live)
    for name, drift in (("after the fact: the 35% with most up days", up > .65), ("after the fact: no filter", live)):
        w = weights(base, drift)
        a, turn = book(w, 1, .00006)
        b = stats(book(w, 1, .0015)[0])
        rows.append(dict(rule=name) | stats(a) | {"sharpe_15bp": b["sharpe"], "a_year_15bp": b["a_year"], "turnover": turn * 100,
                    "long_leg": book(np.clip(w, 0, None) * 2, 1, 0)[0].mean() * 25200, "short_leg": book(np.clip(w, None, 0) * 2, 1, 0)[0].mean() * 25200})
        for y in ("2010", "2015", "2020"):
            x = a.loc[y:str(int(y) + 1)]
            if len(x) > 400:
                print(name, y, "and the next year, Sharpe", round(stats(x)["sharpe"], 2))
    first = book(weights(base), 1, .00006)[0]
    for y in ("2010", "2015", "2020"):
        x = first.loc[y:str(int(y) + 1)]
        if len(x) > 400:
            print("as published,", y, "and the next year, Sharpe", round(stats(x)["sharpe"], 2))
    return pd.DataFrame(rows).set_index("rule")


BASE = score(RAW, live)
COUNT = (DRIFT & live).sum(1)


def simple(early, weekly=False, everything=False):
    review = week[np.searchsorted(week, sf.MONTH) - early] if not weekly else week - early
    review = review[review >= T0 - 1]
    n = 60 if everything else 20

    def signal(i, held):
        ok = live[i] & DRIFT[i] & np.isfinite(BASE[i])
        if everything:
            return set(), []
        order = [int(j) for j in np.argsort(-np.where(ok, BASE[i], -np.inf), kind="stable")[:min(n, ok.sum())]]
        return {j for j in order if j in held}, order
    return lab.run(signal, review, n=n, cap=.15, idle=sf.IDLE)[0]


def all_drift(early):
    """Every drift stock equally, put back to equal each month; cash when there is none; 0.15% on what changes hands."""
    marks = week[np.searchsorted(week, sf.MONTH) - early]
    marks = np.append(marks[marks >= T0 - 1] + 1, len(px) - 1)        # bought at the next close
    marks = np.unique(np.clip(marks, 0, len(px) - 1))
    value, out, w = 1.0, {lab.dates[marks[0]]: 1.0}, np.zeros(px.shape[1])
    for a, b in zip(marks[:-1], marks[1:]):
        pick = live[a - 1] & DRIFT[a - 1]
        new = pick / max(pick.sum(), 20)
        value *= 1 - np.abs(new - w).sum() * sf.COST
        move = px[a:b + 1] / px[a]
        path = np.nan_to_num(move[:, pick]) @ new[pick] + 1 - new.sum()
        out |= dict(zip(lab.dates[a + 1:b + 1], path[1:] * value))
        w = np.nan_to_num(new * move[-1]) / path[-1]
        value *= path[-1]
    return pd.Series(out)


def surge_drift(early):
    review = week[np.searchsorted(week, sf.MONTH) - early]
    review = review[review >= T0 - 1]

    def signal(i, held):
        who = live[i] & np.isfinite(sf.S[i]) & (sf.S[i] > 0) & (px[i] > sf.ema200[i]) & (px[i] >= .8 * sf.high[i])
        order = [int(j) for j in np.argsort(-np.where(who, sf.S[i], -np.inf), kind="stable")[:who.sum()]]
        return {j for j in order[:90] if j in held}, [j for j in order if DRIFT[i, j]][:80]
    return lab.run(signal, review, n=20, cap=.15, idle=sf.IDLE)[0]


def one(early):
    base = sf.run(early)[0]
    books = {"Surge": base, "1 top 20 scores, weekly": simple(early, True), "2 top 20 scores, monthly": simple(early), "3 all drift stocks equally": all_drift(early), "4 Surge, buying only drift stocks": surge_drift(early)}
    return [dict(rule=k, week=early, a_year=sf.a_year(e), fall=(f := sf.fall(e)), mix=sf.mix(base, f)) for k, e in books.items()]


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 40)
    Path(sf.out).mkdir(exist_ok=True)
    A = part_a()
    A.to_csv(f"{sf.out}/drift_a_{sf.key}.csv")
    c, m = COUNT[T0:], live[T0:].sum(1)
    print(sf.key, lab.dates[T0].date(), f"drift stocks: {100 * (c / m).mean():.0f}% of the list, median {np.median(c):.0f}, under 10 on {100 * (c < 10).mean():.0f}% of days\n", A.round(2).to_string())
    with Pool(2) as p:
        T = pd.DataFrame(sum(p.map(one, range(4), chunksize=1), []))
    T.to_csv(f"{sf.out}/drift_b_{sf.key}.csv", index=False)
    B = T.groupby("rule", sort=False)[["a_year", "fall", "mix"]].mean()
    b = B.loc["Surge"]
    B["pass"] = (B.a_year > b.a_year) | ((B.fall >= .75 * b.fall) & (B.a_year >= b.a_year - 2))
    w = T.pivot(index="rule", columns="week", values="a_year")
    B["weeks_ahead"] = (w > w.loc["Surge"]).sum(axis=1)
    print("all stocks equally", round(sf.a_year(sf.ew.dropna()), 1), round(sf.fall(sf.ew.dropna()), 1), "\n", B.round(1).to_string())
