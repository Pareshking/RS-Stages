"""Rebuild Weinstein's stages from weekly bars and test buying as a base ends. Plan: docs/research/STAGE_TEST_PLAN_2026-12-26.md.

    python scripts/stage_test.py PARESH_REPO PRICE_DIR OUT_DIR search WEEKS     # Nifty 500, every setting for one base length
    python scripts/stage_test.py PARESH_REPO PRICE_DIR OUT_DIR judge LIST       # nifty_500, nifty_total_market or early

Read-only research; the app does not import it.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import signal_test as st

GRID = {"weeks": (15, 26, 40), "deep": (.25, .35, .45), "flat": (.04, .08), "confirm": ("none", "volume", "rs", "all"),
        "order": ("strength", "tight"), "exit": ("line", "trail")}
GROUPS = list(itertools.product(("stage1", "stage2"), ("ready", "break")))
BOOK = {"weeks": 26, "deep": .35, "flat": .04, "confirm": "all", "order": "strength", "exit": "line"}


def lag(x, n):
    return bt.Bench.shift(x, n)


class Weekly:
    """Weekly bars of a Bench, a row a week, and the signals on them."""

    def __init__(self, b):
        self.b, lab = b, b.lab
        week = lab.dates.to_period("W-FRI")
        self.rows = np.flatnonzero(np.r_[week[1:] != week[:-1], True])
        code = pd.factorize(week)[0]
        seen = np.where(lab.fresh, 1.0, np.nan)
        by = lambda x, how: getattr(pd.DataFrame(x * seen).groupby(code), how)().to_numpy()   # noqa: E731
        self.close = lab.px[self.rows]
        self.high = np.fmax(by(b.high, "max"), self.close)
        self.volume = by(np.nan_to_num(b.volume), "sum")
        self.line = self.mean(self.close, 30)
        self.slope = self.line / lag(self.line, 10) - 1
        live = b.live[self.rows]
        r = np.where(live, self.close / lag(self.close, 1) - 1, np.nan)
        index = np.cumprod(1 + np.nan_to_num(np.nanmean(np.where(live.any(1)[:, None], r, 0), 1)))
        ratio = self.close / index[:, None]
        self.rs = ratio / self.mean(ratio, 52) - 1
        self.market = index > pd.Series(index).rolling(30).mean().to_numpy()
        self.strength = self.close / lag(self.close, 13) - 1

    @staticmethod
    def mean(x, n):
        return pd.DataFrame(x).rolling(n, min_periods=n).mean().to_numpy()

    @staticmethod
    def most(x, n, how="max"):
        return getattr(pd.DataFrame(x).rolling(n, min_periods=n), how)().to_numpy()

    def base(self, weeks, deep, flat):
        """At each week, seen from its close: is there a base over the last `weeks`, its top, its depth, does it follow a fall?"""
        top = self.most(self.high, weeks)
        depth = 1 - self.most(self.close, weeks, "min") / self.most(self.close, weeks)
        ok = (depth <= deep) & (np.abs(self.slope) <= flat)
        before = lag(pd.DataFrame(self.high).rolling(52, min_periods=20).max().to_numpy(), weeks)
        return ok, top, depth, before >= 1.15 * top

    def signal(self, kind, how, weeks, deep, flat, confirm):
        ok, top, depth, fell = self.base(weeks, deep, flat)
        ok = ok & (fell if kind == "stage1" else ~fell)
        up, rs = self.close > self.line, self.rs > 0
        if how == "ready":
            quiet = self.volume < self.mean(self.volume, 10)
            sure = {"none": True, "volume": quiet, "rs": rs, "all": quiet & rs & self.market[:, None]}[confirm]
            return ok & up & (self.close >= .95 * top) & sure, depth
        loud = self.volume >= 2 * lag(self.mean(self.volume, 4), 1)
        out = np.zeros(ok.shape, bool)
        deep_then = np.full(ok.shape, np.nan)
        for ago in (1, 2):                                      # the base as it stood the week before the breakout week
            t = lag(top, ago)
            broke = (lag(ok.astype(float), ago) > 0) & (lag(self.close, ago) <= t)
            first = lag(self.close, ago - 1) if ago > 1 else self.close
            v = lag(loud.astype(float), ago - 1) > 0 if ago > 1 else loud
            sure = {"none": True, "volume": v, "rs": rs, "all": v & rs & self.market[:, None]}[confirm]
            new = broke & (first > t) & (self.close > t) & (self.close <= 1.10 * t) & up & sure
            out |= new
            deep_then = np.where(new, lag(depth, ago), deep_then)
        return out, deep_then

    def rule(self, buy, score, exit_, outside=20):
        b, at = self.b, {int(r): n for n, r in enumerate(self.rows)}

        def signal(i, held):
            n = at[int(i)]
            if exit_ == "line":
                stay = b.live[i] & (self.close[n] >= self.line[n])
            else:
                stay = b.live[i].copy()
                for j in held:
                    start = max(t for t, names in b.lab.bought.items() if j in names)
                    stay[j] &= b.px[i, j] >= .75 * b.px[start:i + 1, j].max()
            ok = b.live[i] & buy[n] & (b.place(i) > outside) & np.isfinite(score[n])
            order = np.argsort(-np.where(ok, score[n], -np.inf), kind="stable")[:ok.sum()]
            return {j for j in held if stay[j]}, [int(j) for j in order]
        return signal

    def run(self, buy, score, exit_, **k):
        rows = self.rows[self.rows >= self.b.lab.start - 1]
        return self.b.lab.run(self.rule(buy, score, exit_), rows, n=20, cap=.15, **k)

    def made(self, kind, how, p):
        buy, depth = self.signal(kind, how, p["weeks"], p["deep"], p["flat"], p["confirm"])
        return buy, self.strength if p["order"] == "strength" else -depth


def search(w, weeks, out):
    b, bench, rows = w.b, st.equal_weight(w.b.lab), []
    for kind, how in GROUPS:
        for deep, flat, confirm, order, exit_ in itertools.product(*list(GRID.values())[1:]):
            p = dict(zip(GRID, (weeks, deep, flat, confirm, order, exit_)))
            e, x = w.run(*w.made(kind, how, p), exit_)
            row = {"kind": kind, "how": how} | p
            for name, a, z in (("2010-17", "2010-01-01", "2017-12-31"), ("2018-26", "2018-01-01", "2026-12-31")):
                s, m = bt.span(e, a, z), bt.span(bench, a, z)
                row[f"lead {name}"] = (b.sl.cagr(s) - b.sl.cagr(m)) * 100
            rows.append(row | {"trades": x["trades"], "won": x["win"], "hold": x["hold"], "invested": x["invested"]})
    pd.DataFrame(rows).to_csv(out / f"stage_{weeks}.csv", index=False)


def choose(out, kind, how):
    d = pd.concat([pd.read_csv(out / f"stage_{n}.csv", keep_default_na=False) for n in GRID["weeks"]], ignore_index=True)
    d = d[(d.kind == kind) & (d.how == how)].reset_index(drop=True)
    at = pd.DataFrame({k: d[k].map({v: n for n, v in enumerate(vals)}) for k, vals in GRID.items()})
    near = []
    for n in range(len(d)):
        gap = (at - at.iloc[n]).abs()
        gap["confirm"] = (gap["confirm"] > 0).astype(int)
        near.append(pd.to_numeric(d.loc[gap.sum(axis=1) <= 1, "lead 2010-17"]).mean())
    c = d.loc[int(np.argmax(near))]
    return {"weeks": int(c.weeks), "deep": float(c.deep), "flat": float(c.flat), "confirm": c.confirm, "order": c.order, "exit": c.exit}


def events(w, name, buy, since):
    """Each signal once (not again within 13 weeks), against the list, from the next close."""
    b = w.b
    fresh = buy & b.live[w.rows]
    for n in range(len(fresh)):
        fresh[n] &= ~fresh[max(n - 13, 0):n].any(0)
    row = {"signal": name}
    keep = w.rows >= b.lab.dates.searchsorted(pd.Timestamp(since))
    for h in (63, 126, 252):
        use = np.flatnonzero(keep & (w.rows + 1 + h < len(b.px)))
        at = w.rows[use]
        fwd = b.px[at + 1 + h] / b.px[at + 1] - 1
        base = b.live[at]
        mean = np.nanmean(np.where(base, fwd, np.nan), 1)[:, None]
        m = fresh[use] & np.isfinite(fwd)
        ex = np.where(m.sum(1) > 0, np.where(m, fwd - mean, 0).sum(1) / np.maximum(m.sum(1), 1), np.nan)
        r = fwd[m]
        row |= {f"n {h}": len(r), f"mean {h}": r.mean() * 100, f"median {h}": np.median(r) * 100, f"excess {h}": (fwd - mean)[m].mean() * 100,
                f"t {h}": st.newey_west_t(ex, h // 5 + 1), f"+50% {h}": (r >= .5).mean() * 100, f"+100% {h}": (r >= 1).mean() * 100,
                f"-20% {h}": (r <= -.2).mean() * 100}
        if h == 252:
            double = base & (fwd >= 1)
            soon = fresh.copy()
            for k in range(1, 9):
                soon |= np.nan_to_num(lag(fresh.astype(float), k)) > 0                 # signalled in the nine weeks to the start
            row["doublers caught %"] = (double & soon[use]).sum() / double.sum() * 100
            row["all days covered %"] = (base & soon[use]).sum() / base.sum() * 100
    return row


def judge(w, out):
    b, lab, sl = w.b, w.b.lab, w.b.sl
    since = {"nifty_500": "2018-01-01", "early": "1999-01-01"}.get(b.key, "2021-11-01")
    bench = st.equal_weight(lab)
    book, _ = lab.run(sl.momentum_rule(lab, keep=90, exit_ema=200), b.month, n=20, cap=.15)
    cand = {f"{k} {h}": (k, h, choose(out, k, h)) for k, h in GROUPS} | {"book": ("stage1", "break", BOOK)}
    rows, curves, ev, chance = {}, {"E": bench, "Momentum": book}, [], {}
    late = "2010-01-01" if b.key == "nifty_500" else since
    above = np.nan_to_num(w.close > w.line).astype(bool)
    for name, (k, h, p) in cand.items():
        buy, score = w.made(k, h, p)
        ev.append(events(w, name, buy, late))
        e, x = w.run(buy, score, p["exit"])
        log = list(lab.log)
        curves[name] = e
        if p["exit"] not in chance:
            chance[p["exit"]] = np.array([sl.cagr(bt.span(w.run(above, np.random.default_rng(s).random(above.shape), p["exit"])[0],
                                                          since, "2026-12-31")) * 100 for s in range(100)])
        rc = chance[p["exit"]]
        s, m, mom = (bt.span(v, since, "2026-12-31") for v in (e, bench, book))
        both = (.5 * s.pct_change() + .5 * mom.pct_change()).fillna(0).add(1).cumprod()
        d = (st.monthly(s) - st.monthly(m)).dropna().to_numpy()
        rows[name] = {"setting": str(p), "a year": sl.cagr(s) * 100, "list": sl.cagr(m) * 100, "t": st.newey_west_t(d, 3), "fall": bt.fall(s),
                      "sharpe": bt.sharpe(s), "random 50": np.median(rc), "random 95": np.percentile(rc, 95),
                      "beats random %": (rc < sl.cagr(s) * 100).mean() * 100, "momentum": sl.cagr(mom) * 100, "momentum fall": bt.fall(mom),
                      "momentum sharpe": bt.sharpe(mom), "half a year": sl.cagr(both) * 100, "half fall": bt.fall(both),
                      "half sharpe": bt.sharpe(both), "corr": st.monthly(s).corr(st.monthly(mom)), "trades": x["trades"], "won": x["win"] * 100,
                      "hold": x["hold"], "invested": x["invested"] * 100, "whole a year": sl.cagr(e) * 100,
                      "at 0.5% a side": sl.cagr(bt.span(w.run(buy, score, p["exit"], cost=.005)[0], since, "2026-12-31")) * 100} | bt.graduation(b, log)
    top = np.vstack([b.place(i) <= 20 if i >= lab.start - 70 else np.zeros(b.px.shape[1], bool) for i in w.rows])
    ev.append(events(w, "enters momentum top 20", top, late))
    ev.append(events(w, "any stock above its line", above, late))
    pd.DataFrame(ev).set_index("signal").round(1).to_csv(out / f"stage_events_{b.key}.csv")
    pd.DataFrame(rows).T.to_csv(out / f"stage_judge_{b.key}.csv")
    pd.DataFrame(curves).to_csv(out / f"stage_curves_{b.key}.csv")


def main():
    repo, prices, out, what, which = sys.argv[1:6]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    b = bt.Early(repo, prices) if which == "early" else bt.Bench(repo, prices, "nifty_500" if what == "search" else which)
    w = Weekly(b)
    search(w, int(which), out) if what == "search" else judge(w, out)


if __name__ == "__main__":
    main()
