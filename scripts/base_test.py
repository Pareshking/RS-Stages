"""Search for early entries out of a base, before the momentum book buys. Plan: docs/research/BASE_TEST_PLAN_2026-12-26.md.

    python scripts/base_test.py PARESH_REPO PRICE_DIR OUT_DIR search FAMILY      # Nifty 500, every setting of one family (A-E)
    python scripts/base_test.py PARESH_REPO PRICE_DIR OUT_DIR judge LIST         # finalists and models on one list
    python scripts/base_test.py PARESH_REPO EARLY_DIR OUT_DIR early nifty_500  # the finalists once on 1998-2009 (nse_early_full.parquet)

    python scripts/base_test.py PARESH_REPO PRICE_DIR OUT_DIR places LIST        # returns after each momentum place
Families F-I are round 2: docs/research/BASE_TEST_PLAN_2_2026-12-26.md; `judge2` and `early2` judge them.

Read-only research; the app does not import it.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import signal_test as st

EXITS = ("X1", "X2", "X3", "X4")
OPTIONS = {"order": ("strength", "tight"), "review": ("month", "5"), "exit": EXITS}
FAMILIES = {
    "A": {"L": (60, 120, 250), "depth": (.25, .35, .50), "volume": (0, 1.5)},
    "B": {"W": (60, 120, 250), "flat": (.10, .20), "volume": (0, 1.5)},
    "C": {"L": (120, 250), "squeeze": (.20, .33), "near": (.10, .20)},
    "D": {"months": (1, 3), "top": (.80, .90), "before": (.50, .65)},
    "E": {"within": (20, 60)},
    "F": {"N": (21, 63), "V": (2, 3), "J": (.05, .08), "flat": (0, 1)},
    "G": {"M": (1, 3, 6), "top": (.67, .80), "near": (.10, .20)},
    "H": {"A": (21, 41), "B": (60, 90), "R": (0, 60)},
    "I": {"top": (.90,)},
}
ROUNDS = {"": "ABCDE", "2": "FGHI"}


class Bench:
    """The list, its fields, the momentum places and the accounts."""

    def __init__(self, repo, prices, key):
        self.key, self.repo = key, repo
        self.sl, self.lab = st.load_lab(repo, prices, key)
        lab = self.lab
        self.high, self.low, self.volume = st.adjusted_bars(lab, prices)
        self.finish()

    def finish(self):
        lab = self.lab
        self.g = st.signals(lab, self.high, self.low, self.volume)
        self.px = lab.px
        self.month = self.sl.review_rows(lab)
        self.five = np.arange(lab.start - 1, len(lab.dates), 5)
        self.live = lab.member & (lab.silent <= 5) & np.isfinite(self.g["rs"])
        self.e200 = lab.ema(200)
        self.memo = {}
        self.pct = {}

    def place(self, i):
        """Each stock's place by the live momentum score; 9999 when it does not pass the live rule's own base."""
        if i not in self.memo:
            s = self.lab.momentum(i)
            ok = self.lab.member[i] & np.isfinite(s) & (self.lab.silent[i] <= 5) & (self.px[i] >= .8 * self.lab.high(247)[i])
            out = np.full(len(s), 9999)
            order = np.argsort(-np.where(ok, s, -np.inf))[:ok.sum()]
            out[order] = np.arange(1, len(order) + 1)
            self.memo[i] = out
        return self.memo[i]

    def rank(self, name, x):
        if name not in self.pct:
            self.pct[name] = pd.DataFrame(np.where(self.live, x, np.nan)).rank(axis=1, pct=True).to_numpy()
        return self.pct[name]

    def roll(self, x, n, how):
        return getattr(pd.DataFrame(x).rolling(n, min_periods=int(n * .8)), how)().to_numpy()

    def recent(self, x, n):
        return self.roll(x.astype(float), n, "max") > 0

    def entry(self, family, p):
        lab, g, px = self.lab, self.g, self.px
        loud = True
        if p.get("volume"):
            loud = self.recent(np.nan_to_num(g["ratio"]) > p["volume"], 10)
        if family == "A":
            top = self.shift(self.roll(px, p["L"], "max"), 1)
            deep = 1 - self.shift(self.roll(px, p["L"], "min"), 1) / top
            cross = (px > top) & (deep <= p["depth"])
            # The pivot is the box top on the FIRST such close; a later new high does not move it.
            first = cross & ~self.recent(self.shift(cross.astype(float), 1), 10)
            pivot = pd.DataFrame(np.where(first, top, np.nan)).ffill(limit=9).to_numpy()
            return (px > pivot) & (px < 1.10 * pivot) & loud
        if family == "B":
            s2 = (g["stage"] == 2).astype(float)
            line = g["ma30"]
            return (s2 > 0) & (self.roll(s2, p["W"], "mean") < .25) & (np.abs(line / self.shift(line, p["W"]) - 1) < p["flat"]) & loud
        if family == "C":
            tight = self.rank("squeeze", lab.vol(20) / lab.vol(120))
            return (tight <= p["squeeze"]) & (px >= (1 - p["near"]) * self.roll(px, p["L"], "max")) & (px > g["ma30"])
        if family == "D":
            now = self.rank(f"r{p['months']}", lab.ret(21 * p["months"]))
            before = self.rank("before", lab.ago(63) / lab.ago(252) - 1)
            return (now >= p["top"]) & (before <= p["before"])
        if family == "F":
            jump, base = self.jump(p["V"], p["N"])
            return (jump >= p["J"]) & (px >= base) & (~(np.abs(self.before_jump) >= .20) if p["flat"] else True)
        if family == "G":
            return (self.sector_rank(p["M"]) >= p["top"]) & (px >= (1 - p["near"]) * self.roll(px, 120, "max")) & (px > g["ma30"])
        if family == "H":
            now = self.places()
            gain = np.minimum(self.shift(now, 63), 600) - np.minimum(now, 600)
            better = gain >= p["R"] if p["R"] else True
            return (now >= p["A"]) & (now <= p["B"]) & better & ~self.owned()
        if family == "I":
            return self.rank("all", self.signs()) >= p["top"]
        fast, slow = lab.sma(50), lab.sma(200)
        up = fast > slow
        return up & self.recent(up & ~(self.shift(up.astype(float), 1) > 0), p["within"]) & (px > fast) & (px > slow)

    def excess(self, n):
        r = np.where(self.live, self.lab.ret(n), np.nan)
        return self.lab.ret(n) - np.nanmean(np.where(self.live, r, np.nan), 1)[:, None]

    def jump(self, loud, n):
        """The largest 3-session rise over the list's, around a day of `loud` times normal volume, within n sessions, and
        the price that keeps half of it. The day counts only once its next session has closed."""
        px, three = self.px, self.shift(self.excess(3), 0)
        day = np.nan_to_num(self.g["ratio"]) >= loud
        size = np.where(self.shift(day.astype(float), 1) > 0, three, np.nan)        # known on the session after the loud day
        size[np.nan_to_num(three) <= 0] = np.nan
        best, floor, before = (np.full(px.shape, np.nan) for _ in range(3))
        start, prior = self.shift(px, 3), self.shift(px, 3) / self.shift(px, 123) - 1
        for lag in range(n - 1, -1, -1):
            s = self.shift(size, lag) if lag else size
            new = np.isfinite(s) & ~(s < best)
            best = np.where(new, s, best)
            half = start * (1 + size / 2)
            floor = np.where(new, self.shift(half, lag) if lag else half, floor)
            before = np.where(new, self.shift(prior, lag) if lag else prior, before)
        self.before_jump = before
        return best, floor

    def sectors(self):
        return pd.read_csv(f"{self.repo}/data/reference/nse_classification.csv").set_index("Symbol").Sector.to_dict() | {
            k: v for k, v in pd.read_csv(f"{self.repo}/data/reference/historical_industries.csv").set_index("NSE_SYMBOL").SECTOR.items()}

    def sector_rank(self, months):
        names = self.sectors()
        code, groups = pd.factorize(pd.Series([names.get(c) for c in self.lab.cols]))
        r = self.lab.ret(21 * months)
        use = self.live & np.isfinite(r) & (code >= 0)
        one = np.eye(len(groups))[np.maximum(code, 0)] * (code >= 0)[:, None]
        count = use.astype(float) @ one
        mean = np.where(count >= 5, (np.where(use, r, 0) @ one) / np.maximum(count, 1), np.nan)
        return np.where(code >= 0, pd.DataFrame(mean).rank(axis=1, pct=True).to_numpy()[:, np.maximum(code, 0)], np.nan)

    def places(self):
        if "places" not in self.memo:
            self.memo["places"] = np.vstack([self.place(i) if i >= self.lab.start - 70 else np.full(self.px.shape[1], 9999)
                                             for i in range(len(self.px))]).astype(float)
        return self.memo["places"]

    def owned(self):
        """Held by the momentum book at that close, or bought at the next."""
        if "owned" not in self.memo:
            lab, out = self.lab, np.zeros(self.px.shape, bool)
            lab.run(self.sl.momentum_rule(lab, keep=90, exit_ema=200), self.month, n=20, cap=.15)
            for j, a, z, _ in lab.log:
                out[a - 1:z - 1, j] = True
            closed = {(j, a) for j, a, _, _ in lab.log}
            for a, names in lab.bought.items():
                for j in names:
                    if (j, a) not in closed:
                        out[a - 1:, j] = True
            self.memo["owned"] = out
        return self.memo["owned"]

    def signs(self):
        lab, px = self.lab, self.px
        jump, _ = self.jump(2, 63)
        parts = [np.nan_to_num(jump), self.rank("r3", lab.ret(63)) - self.rank("r12", lab.ret(252)), -lab.vol(20) / lab.vol(120),
                 px / self.roll(px, 60, "max"), np.nan_to_num(self.sector_rank(3), nan=.5),
                 self.roll(self.volume, 20, "mean") / self.roll(self.volume, 120, "mean")]
        return sum(self.rank(f"sign{n}", x) for n, x in enumerate(parts))

    @staticmethod
    def shift(x, n):
        out = np.full(x.shape, np.nan)
        out[n:] = x[:len(x) - n]
        return out

    def order(self, name):
        if name == "strength":
            return self.lab.ret(63)
        return -self.memo.setdefault("tight", self.roll(self.px, 60, "max") / self.roll(self.px, 60, "min"))

    def rule(self, buy, score, exit_="X1", outside=90):
        cost: dict[int, float] = {}

        def signal(i, held):
            place = self.place(i)
            stay = self.live[i] & (self.px[i] > self.e200[i])
            if exit_ == "X2":
                for j in list(cost):
                    if j not in held:
                        del cost[j]
                for j in held:
                    cost.setdefault(j, self.px[i, j] if i < 1 else self.bought_at(i, j))
                stay = stay & np.array([self.px[i, j] >= .9 * cost[j] if j in cost else True for j in range(len(stay))])
            if exit_ == "X3":
                stay = stay & (place > 20)
            ok = self.live[i] & buy[i] & (place > outside) & (self.px[i] > self.e200[i]) & np.isfinite(score[i])
            order = np.argsort(-np.where(ok, score[i], -np.inf), kind="stable")[:ok.sum()]
            return {j for j in held if stay[j]}, [int(j) for j in order]
        return signal

    def bought_at(self, i, j):
        """The fill of the newest purchase of j at or before row i, as the simulator logged it."""
        rows = [t for t, names in self.lab.bought.items() if t <= i and j in names]
        return self.px[max(rows), j] if rows else self.px[i, j]

    def account(self, rule, review="month", exit_="X1", **k):
        return self.lab.run(rule, self.month if review == "month" else self.five, n=20, cap=.15,
                            max_hold=126 if exit_ == "X4" else None, **k)


class Early(Bench):
    """The Nifty 500 of 1998-2009 from Paresh's nse_early_full.parquet, a column a company."""

    def __init__(self, repo, prices):
        sys.path[:0] = [repo, f"{repo}/scripts", f"{repo}/scripts/research"]
        import strategy_lab as sl
        from src.engine import early_history as eh
        from src.engine import index_universe as iu
        from src.engine.backtester import _index_mask

        self.key, self.repo, self.sl = "early", repo, sl
        p = pd.read_parquet(f"{prices}/nse_early_full.parquet")
        p["date"] = pd.to_datetime(p.date)
        p = p.sort_values("volume").drop_duplicates(["date", "company"], keep="last")
        k = p.adj_close / p.close
        p["h"], p["l"], p["v"] = p.high * k, p.low * k, p.value / p.adj_close
        wide = {c: p.pivot(index="date", columns="company", values=c).astype(float) for c in ("adj_close", "h", "l", "v", "value")}
        lab = self.lab = object.__new__(sl.Lab)
        c = lab.close = wide["adj_close"]
        lab.dates, lab.cols, lab._memo = pd.DatetimeIndex(c.index), c.columns, {}
        lab.start = int(lab.dates.searchsorted(pd.Timestamp("1999-01-01")))
        hist = eh.join_membership("nifty_500", iu.index_history("nifty_500"), eh.lists())
        memo, m = {}, np.zeros(c.shape, bool)
        for i in range(lab.start - 5, len(c)):
            who = _index_mask(hist, c.columns, c.index[i], memo)
            if who is not None:
                m[i] = who.to_numpy(bool)
        lab.member, lab.px, lab.fresh = m, c.ffill().to_numpy(), c.notna().to_numpy()
        at = pd.DataFrame(np.where(lab.fresh, np.arange(len(c))[:, None], np.nan)).ffill().fillna(-1).to_numpy()
        lab.silent = np.arange(len(c))[:, None] - at
        lab.logret, lab.value = np.log(pd.DataFrame(lab.px)).diff().to_numpy(), wide["value"]
        per = c.index.to_period("M")
        lab.month_last = np.flatnonzero(np.r_[per[1:] != per[:-1], False])
        self.high = np.fmax(wide["h"].to_numpy(), lab.px)
        self.low = np.fmin(wide["l"].to_numpy(), lab.px)
        self.volume = wide["v"].to_numpy()
        self.names = p.dropna(subset=["sector"]).drop_duplicates("company", keep="last").set_index("company").sector.to_dict()
        self.finish()

    def sectors(self):
        return self.names


def sharpe(e):
    r = e.pct_change().dropna()
    return float(r.mean() / r.std() * 252 ** .5)


def fall(e):
    return float((e / e.cummax() - 1).min() * 100)


def span(e, a, b):
    before = e.loc[:pd.Timestamp(a) - pd.Timedelta(days=1)]
    return pd.concat([before.iloc[-1:], e.loc[a:b]])


def search(b, family, out):
    bench = st.equal_weight(b.lab)
    keys = list(FAMILIES[family]) + list(OPTIONS)
    rows = []
    for combo in itertools.product(*FAMILIES[family].values()):
        p = dict(zip(FAMILIES[family], combo))
        buy = b.entry(family, p)
        for order, review, exit_ in itertools.product(*OPTIONS.values()):
            score = b.signs() if family == "I" else b.order(order)
            if family == "I" and order == "tight":
                continue
            e, x = b.account(b.rule(buy, score, exit_, 20 if family == "H" else 90), review, exit_)
            row = dict(zip(keys, (*combo, order, review, exit_)))
            for name, a, z in (("2010-17", "2010-01-01", "2017-12-31"), ("2018-26", "2018-01-01", "2026-12-31")):
                s, m = span(e, a, z), span(bench, a, z)
                row[f"lead {name}"] = (b.sl.cagr(s) - b.sl.cagr(m)) * 100
                row[f"fall {name}"] = fall(s)
            rows.append(row | {"trades": x["trades"], "won": x["win"], "hold": x["hold"], "invested": x["invested"]})
    pd.DataFrame(rows).to_csv(out / f"search_{family}.csv", index=False)


def choose(out, family):
    """The setting with the best average 2010-2017 lead over itself and its one-step neighbours."""
    d = pd.read_csv(out / f"search_{family}.csv", dtype={"review": str})
    axes = {**FAMILIES[family], **OPTIONS}
    at = pd.DataFrame({k: d[k].map({v: n for n, v in enumerate(vals)}) for k, vals in axes.items()})
    loose = ["exit"]                                   # exits have no order: every other exit is a neighbour
    near = []
    for n in range(len(d)):
        gap = (at - at.iloc[n]).abs()
        gap[loose] = (gap[loose] > 0).astype(int)
        near.append(d.loc[gap.sum(axis=1) <= 1, "lead 2010-17"].mean())
    d["smoothed"] = near
    return d.loc[d.smoothed.idxmax()]


def features(b):
    lab, g, px = b.lab, b.g, b.px
    f = {}
    for n in (60, 120, 250):
        top, low = b.roll(px, n, "max"), b.roll(px, n, "min")
        f[f"depth{n}"], f[f"near{n}"], f[f"up{n}"] = low / top - 1, px / top - 1, px / low - 1
    for n in (1, 3, 6, 12):
        f[f"rs{n}"] = b.rank(f"r{n}", lab.ret(21 * n))
    f["gain"] = f["rs3"] - f["rs12"]
    f["line"], f["slope"] = px / g["ma30"] - 1, g["ma30"] / b.shift(g["ma30"], 50) - 1
    f["cross"] = lab.sma(50) / lab.sma(200) - 1
    f["squeeze"], f["vol"] = lab.vol(20) / lab.vol(120), b.rank("vol", lab.vol(120))
    f["ratio"] = b.roll(b.volume, 20, "mean") / b.roll(b.volume, 120, "mean")
    f["ud"] = np.clip(g["ud"], 0, 5)
    return f


def model_scores(b):
    """Two score arrays, filled on monthly review rows from the fourth year, each year fitted on finished outcomes only."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    f, rows = features(b), b.month[b.month >= b.lab.start]
    X, y, who = [], [], []
    T = len(b.lab.dates)
    for n, i in enumerate(rows):
        place = b.place(i)
        last = b.place(rows[n - 3]) if n >= 3 else place
        names = np.flatnonzero(b.live[i] & (place > 90))
        x = np.column_stack([v[i, names] for v in f.values()] + [np.minimum(place, 600)[names], (np.minimum(last, 600) - np.minimum(place, 600))[names]])
        X.append(x)
        who.append(names)
        fwd = b.px[i + 127, names] / b.px[i + 1, names] - 1 if i + 127 < T else np.full(len(names), np.nan)
        y.append(pd.Series(fwd).rank(pct=True).to_numpy())
    scores = {"ridge": np.full(b.px.shape, np.nan), "trees": np.full(b.px.shape, np.nan)}
    years = b.lab.dates[rows].year
    for year in sorted(set(years)):
        begin = b.lab.dates.searchsorted(pd.Timestamp(f"{year}-01-01"))
        past = [n for n, i in enumerate(rows) if i + 127 < begin]
        if len(past) < 24:
            continue
        A, t = np.vstack([X[n] for n in past]), np.concatenate([y[n] for n in past])
        good = np.isfinite(t)
        A, t = np.nan_to_num(A[good], posinf=0, neginf=0), t[good]
        kinds = {"ridge": make_pipeline(StandardScaler(), Ridge(1000.0)),
                 "trees": HistGradientBoostingRegressor(max_iter=150, learning_rate=.03, max_leaf_nodes=8, min_samples_leaf=300,
                                                        l2_regularization=10, random_state=0)}
        for name, kind in kinds.items():
            kind.fit(A, t)
            for n in np.flatnonzero(years == year):
                scores[name][rows[n], who[n]] = kind.predict(np.nan_to_num(X[n], posinf=0, neginf=0))
    return scores


def graduation(b, log, horizon=126):
    """Of the buys, how many reach the momentum top 20 in `horizon` sessions, how soon, and the rise before it."""
    five = b.five
    def when(j, t):
        for i in five[(five > t) & (five <= t + horizon)]:
            if b.place(i)[j] <= 20:
                return i
        return None
    hits = [(when(j, t), j, t) for j, t, _, _ in log if t + horizon < len(b.px)]
    got = [(i - t, b.px[i, j] / b.px[t, j] - 1) for i, j, t in hits if i is not None]
    return {"reach top 20 %": 100 * len(got) / max(len(hits), 1), "sessions before": np.median([x[0] for x in got]) if got else np.nan,
            "rise before %": 100 * np.median([x[1] for x in got]) if got else np.nan}


def judge(b, out, batch=""):
    lab, sl = b.lab, b.sl
    bench = st.equal_weight(lab)
    book, _ = lab.run(sl.momentum_rule(lab, keep=90, exit_ema=200), b.month, n=20, cap=.15)
    since = {"nifty_500": "2018-01-01", "early": "1999-01-01"}.get(b.key, "2021-11-01")
    cand = {}
    for fam in ROUNDS[batch]:
        c = choose(out, fam)
        p = {k: c[k] for k in FAMILIES[fam]}
        p = {k: int(v) if k in ("L", "W", "months", "within", "N", "M", "A", "B", "R") else float(v) for k, v in p.items()}
        cand[f"{fam} {p}"] = (b.entry(fam, p), b.signs() if fam == "I" else b.order(c["order"]), c["review"], c["exit"])
    if b.key == "nifty_500" and not batch:
        above = b.px > b.g["ma30"]
        for name, s in model_scores(b).items():
            cand[f"Model {name}"] = (above, s, "month", "X1")
    chance, rows, curves = {}, {}, {"E": bench, "Momentum": book}
    yes = np.ones(b.px.shape, bool)
    for name, (buy, score, review, exit_) in cand.items():
        outside = 20 if name[0] == "H" else 90
        band = yes if outside == 90 else (b.places() <= 90) & ~b.owned()
        e, x = b.account(b.rule(buy, score, exit_, outside), review, exit_)
        log = list(lab.log)
        curves[name] = e
        if (review, exit_, outside) not in chance:
            draws = []
            for seed in range(100):
                rnd = np.random.default_rng(seed).random(b.px.shape)
                draws.append(sl.cagr(span(b.account(b.rule(band, rnd, exit_, outside), review, exit_)[0], since, "2026-12-31")) * 100)
            chance[review, exit_, outside] = np.array(draws)
        s, m, k = (span(v, since, "2026-12-31") for v in (e, bench, book))
        d = (st.monthly(s) - st.monthly(m)).dropna().to_numpy()
        both = (.5 * s.pct_change() + .5 * k.pct_change()).fillna(0).add(1).cumprod()      # put back to half and half daily
        rc = chance[review, exit_, outside]
        rows[name] = {"order": "" if name[0] == "M" else choose(out, name[0])["order"], "review": review, "exit": exit_,
                      "a year": sl.cagr(s) * 100, "list": sl.cagr(m) * 100, "t": st.newey_west_t(d, 3), "fall": fall(s), "sharpe": sharpe(s),
                      "random 50": np.median(rc), "random 95": np.percentile(rc, 95), "beats random %": (rc < sl.cagr(s) * 100).mean() * 100,
                      "momentum": sl.cagr(k) * 100, "momentum fall": fall(k), "momentum sharpe": sharpe(k),
                      "half a year": sl.cagr(both) * 100, "half fall": fall(both), "half sharpe": sharpe(both),
                      "corr": st.monthly(s).corr(st.monthly(k)), "trades": x["trades"], "won": x["win"] * 100, "hold": x["hold"],
                      "invested": x["invested"] * 100, "whole a year": sl.cagr(e) * 100,
                      "at 0.5% a side": sl.cagr(span(b.account(b.rule(buy, score, exit_, outside), review, exit_, cost=.005)[0], since, "2026-12-31")) * 100} | graduation(b, log)
    rng = np.random.default_rng(0)
    pool = [(int(rng.choice(np.flatnonzero(b.live[i] & (b.place(i) > 90) & (b.px[i] > b.e200[i])))), i + 1, 0, 0)
            for i in np.repeat(b.month[(b.month >= lab.start) & (b.month < len(b.px) - 130)], 5)
            if (b.live[i] & (b.place(i) > 90) & (b.px[i] > b.e200[i])).any()]
    rows["Pool at random"] = graduation(b, pool)
    pd.DataFrame(rows).T.to_csv(out / f"judge{batch}_{b.key}.csv")
    pd.DataFrame(curves).to_csv(out / f"judge{batch}_{b.key}_curves.csv")


def places(b, out):
    """Description only: the return after each momentum place, over the equal-weighted list."""
    rows, jump = [], b.jump(2, 63)[0]
    bands = {"1-20": (1, 20), "21-40": (21, 40), "41-90": (41, 90), "91-150": (91, 150), "151+": (151, 9998), "not near high": (9999, 9999)}
    for h in (21, 63, 126):
        at = np.arange(b.lab.start, len(b.px) - h - 1, 21)
        fwd = b.px[at + 1 + h] / b.px[at + 1] - 1
        base = b.live[at] & np.isfinite(fwd)
        mean = np.nanmean(np.where(base, fwd, np.nan), 1)
        place, up, first = b.places()[at], b.px[at] > b.e200[at], b.lab.dates[at] < "2018-01-01"
        for (name, (a, z)), kind in itertools.product(bands.items(), ("all", "above 200-day", "above 200-day, jump 8%+")):
            m = base & (place >= a) & (place <= z)
            m = m if kind == "all" else m & up & ((np.nan_to_num(jump[at]) >= .08) | (kind == "above 200-day"))
            n = m.sum(1)
            ex = np.where(n > 0, np.where(m, fwd, 0).sum(1) / np.maximum(n, 1), np.nan) - mean
            rows.append({"place": name, "which": kind, "sessions": h, "stocks": n.mean(), "excess %": np.nanmean(ex) * 100,
                         "t": st.newey_west_t(ex, h // 21), "2010-17 %": np.nanmean(ex[first]) * 100 if first.any() else np.nan,
                         "2018-26 %": np.nanmean(ex[~first]) * 100 if (~first).any() else np.nan})
    pd.DataFrame(rows).round(2).to_csv(out / f"places_{b.key}.csv", index=False)


def main():
    repo, prices, out, what, which = sys.argv[1:6]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    b = Early(repo, prices) if what.startswith("early") else Bench(repo, prices, "nifty_500" if what == "search" else which)
    if what == "search":
        search(b, which, out)
    elif what == "places":
        places(b, out)
    else:
        judge(b, out, "2" if what.endswith("2") else "")


if __name__ == "__main__":
    main()
