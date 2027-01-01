"""Fifteen published strategies as one batch. Plan, with the hurdle: docs/research/PUBLISHED_15_PLAN_2027-01-01.md.

    python scripts/published_15.py PARESH_REPO PRICE_DIR LIST OUT_DIR [COMPANY_DIR LISTING_PKL]

LIST is nifty_500, nifty_total_market or early. COMPANY_DIR holds Paresh's screener_companies.csv and results_told.csv; without it only
group A runs. Read-only research; the app does not import it.
"""
from __future__ import annotations

import sys
from itertools import combinations
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import signal_test as st
import surge_falls as sf

COST, DEAR, LAGS = .0015, .004, 6
GROUP_A = ["1 Momentum factor", "2 Ten best by momentum", "3 52-week high", "4 Consistent momentum", "5 Momentum and volume", "6 Low volatility",
           "7 Momentum among volatile", "8 Sector momentum", "9 Short-term reversal"]


def best(x, who, k, low=False):
    """The k best of `who` by x (k below 1: a share of them)."""
    who = who & np.isfinite(x)
    n = int(round(k * who.sum())) if k < 1 else min(k, who.sum())
    out = np.zeros(len(x), bool)
    out[np.argsort(np.where(who, x if low else -x, np.inf), kind="stable")[:n]] = True
    return out


def even(mask, most=1.0):
    return mask * min(1 / max(mask.sum(), 1), most)


class Market:
    """Everything a signal may look at, up to row `end`."""

    def __init__(self, lab, sector, end=None):
        cut = slice(0, end)
        self.dates, self.cols, self.start = lab.dates[cut], lab.cols, lab.start
        self.px, self.member, self.silent = lab.px[cut], lab.member[cut], lab.silent[cut]
        self.sector = np.asarray(sector)
        value = pd.DataFrame(np.asarray(lab.value)[cut]).rolling(60, min_periods=30).median().to_numpy()
        self.value = value
        old = self.ago(252)
        ok = self.member & (self.silent <= 5) & np.isfinite(old) & np.isfinite(value)
        floor = np.full(len(self.px), np.nan)
        some = ok.any(1)
        floor[some] = np.nanquantile(np.where(ok, value, np.nan)[some], .1, axis=1)
        self.can = ok & (value >= floor[:, None])
        with np.errstate(all="ignore"):
            r = self.px / self.ago(1) - 1
        r[self.silent == 20] = -.5                       # stopped trading: sold at half its last price
        self.r = np.nan_to_num(r)
        self.log = pd.DataFrame(np.log(self.px)).diff()

    def ago(self, n):
        x = np.full(self.px.shape, np.nan)
        x[n:] = self.px[:-n]
        return x

    def months(self, back=0, first=None):
        """Month-end rows, moved `back` weeks earlier."""
        p = self.dates.to_period("M")
        rows = np.flatnonzero(p[1:] != p[:-1]) - 5 * back
        return rows[(rows >= max(first or 0, self.start - 5)) & self.can.any(1)[np.maximum(rows, 0)]]


def signals(m):
    with np.errstate(all="ignore"):
        mom = m.ago(21) / m.ago(252) - 1
        year, month = m.px / m.ago(252) - 1, m.px / m.ago(21) - 1
        near = m.px / pd.DataFrame(m.px).rolling(252, min_periods=200).max().to_numpy()
        older, newer = m.ago(42) / m.ago(168) - 1, m.ago(21) / m.ago(147) - 1
        calm = m.log.rolling(250, min_periods=200).std().to_numpy()
        half = m.ago(5) / m.ago(131) - 1
        wild = m.log.rolling(126, min_periods=100).std().shift(5).to_numpy()
    groups = sorted(set(m.sector))

    def by_sector(i):
        who = m.can[i] & np.isfinite(year[i])
        mean = {g: year[i][who & (m.sector == g)].mean() for g in groups if (who & (m.sector == g)).sum() >= 5 and not g.startswith("?")}
        top = sorted(mean, key=mean.get, reverse=True)[:3]
        return sum((even(who & (m.sector == g)) / len(top) for g in top), np.zeros(len(who)))

    def traded(i):
        return even(best(m.value[i], best(mom[i], m.can[i], .1), 1 / 3))
    return {GROUP_A[0]: (1, lambda i: even(best(mom[i], m.can[i], .1))),
            GROUP_A[1]: (12, lambda i: even(best(year[i], m.can[i], 10))),
            GROUP_A[2]: (3, lambda i: even(best(near[i], m.can[i], .1))),
            GROUP_A[3]: (6, lambda i: even(best(older[i], m.can[i], .1) & best(newer[i], m.can[i], .1))),
            GROUP_A[4]: (1, traded),
            GROUP_A[5]: (1, lambda i: even(best(calm[i], m.can[i], .1, low=True))),
            GROUP_A[6]: (6, lambda i: even(best(half[i], m.can[i], .2) & best(wild[i], m.can[i], .2))),
            GROUP_A[7]: (1, by_sector),
            GROUP_A[8]: (1, lambda i: even(best(month[i], m.can[i], .1, low=True)))}


def book(m, want, rest, cost):
    """Daily returns of a portfolio set to want[row] at the close after each row; what is not in stocks earns `rest`. Also yearly turnover."""
    rows = sorted(i for i in want if i + 1 < len(m.px))
    out, w, turned = np.full(len(m.px), np.nan), np.zeros(m.px.shape[1]), 0.0
    for a, b in zip(rows, rows[1:] + [len(m.px) - 2]):
        t, e = want[a], min(b + 1, len(m.px) - 1)
        move = np.abs(t - w).sum()
        turned += move
        j = np.flatnonzero(t)
        grow = np.cumprod(1 + np.c_[m.r[a + 2:e + 1, j], rest[a + 2:e + 1]], 0) * np.r_[t[j], 1 - t.sum()]
        total = grow.sum(1)
        path = np.r_[1 - move * cost, total * (1 - move * cost)]
        first = out[a + 1] if np.isfinite(out[a + 1]) else 0.0
        out[a + 1] = (1 + first) * path[0] - 1
        out[a + 2:e + 1] = path[1:] / path[:-1] - 1
        w = np.zeros_like(w)
        if len(total):
            w[j] = grow[-1, :-1] / total[-1]
        else:
            w = t
    return out, turned / max((rows[-1] - rows[0]) / 250, .1)


def parts(m, hold, pick, rest, cost, weeks=4, first=None):
    """Four starting weeks, and for a hold of several months that many overlapping parts, averaged."""
    got, turn = [], []
    for back in range(weeks):
        rows = m.months(back, first)
        memo = {i: pick(i) for i in rows}
        for c in range(hold):
            x, n = book(m, {i: memo[i] for k, i in enumerate(rows) if k == 0 or k % hold == c}, rest, cost)
            got.append(x)
            turn.append(n)
    x = np.array(got)
    ready = np.isfinite(x).all(0)
    return np.where(ready, np.where(ready, x, 0).mean(0), np.nan), np.mean(turn)


def monthly(m, x):
    s = pd.Series(x, m.dates).dropna()
    p = s.index.to_period("M")
    s = s[(p > p[0]) & (p <= m.dates[-1].to_period("M"))]       # whole months only
    return (1 + s).groupby(s.index.to_period("M")).prod() - 1


def a_year(r):
    return ((1 + r).prod() ** (12 / len(r)) - 1) * 100


def measure(m, name, net, dear, bench, turn, held, keep=None):
    a, d, b = (monthly(m, x) for x in (net, dear, bench))
    a, b, d = (x.reindex(a.index.intersection(b.index)) for x in (a, b, d))
    if keep is not None:
        a, b, d = (x[x.index.isin(keep)] for x in (a, b, d))
    x = (a - b).to_numpy()
    beta = np.cov(a, b)[0, 1] / b.var()
    left = (a - beta * b - (1 - beta) * .065 / 12).to_numpy()
    daily = pd.Series(net, m.dates).dropna()
    daily = daily[daily.index.to_period("M").isin(a.index)]
    e, eb = (1 + daily).cumprod(), (1 + pd.Series(bench, m.dates)[daily.index]).cumprod()
    return dict(rule=name, months=len(x), first=str(a.index[0]), a_year=a_year(a), bench=a_year(b), lead=a_year(a) - a_year(b), t=st.newey_west_t(x, LAGS),
                lead_dear=a_year(d) - a_year(b), fall=sf.fall(e), bench_fall=sf.fall(eb), swings_ratio=x.mean() / x.std() * 12 ** .5, beta=beta,
                risk_adj_t=st.newey_west_t(left, LAGS), turnover=turn, held=held), (a - b).rename(name), a.rename(name)


# ── accounts and results dates ───────────────────────────────────────────
def results_dates(told_csv, listing, m, names=None):
    """(stock column, session the news first trades in, quarter), one a stock and quarter."""
    t = pd.read_csv(told_csv, parse_dates=["told"]).rename(columns={"told": "seen"})
    t["quarter"] = pd.PeriodIndex(t.quarter, freq="M")
    t = t[["symbol", "quarter", "seen"]]
    if listing:
        s = pd.read_pickle(listing)
        s = s[(s.seen < "2015-10-01") & s.period.isin(["Quarterly", "Annual"])]
        s = s.assign(quarter=s.end.dt.to_period("M"))[["symbol", "quarter", "seen"]].dropna()
        t = pd.concat([t, s[s.seen - s.quarter.dt.end_time < pd.Timedelta(days=120)]])
    t = t.dropna().groupby(["symbol", "quarter"], as_index=False).seen.min()
    if names is not None:                                # 1999-2009 prices are kept a company, not a symbol
        t = t.assign(symbol=t.symbol.map(names).fillna(t.symbol)).groupby(["symbol", "quarter"], as_index=False).seen.min()
    at = m.cols.get_indexer(t.symbol)
    t = t.assign(j=at)[at >= 0]
    late = t.seen.dt.hour * 60 + t.seen.dt.minute >= 15 * 60 + 30
    day = t.seen.dt.normalize() + pd.to_timedelta(late.astype(int), unit="D")
    t["row"] = m.dates.searchsorted(day)
    return t[(t.row > 260) & (t.row < len(m.dates) - 1)].sort_values(["row", "j"])


def accounts(csv, m, told):
    c = pd.read_csv(csv, low_memory=False)
    c = c[(c.part == "accounts") & (c.months == 12)].assign(end=lambda f: pd.to_datetime(f.period_end)).drop_duplicates(["symbol", "end"], keep="last")
    c = c.sort_values(["symbol", "end"])
    c["cap"] = c.equity + c.reserves + c.borrowings
    c["cap"] = c.cap.where(c.cap > 0)
    c["shares"] = (c.net_profit / c.eps).where((c.eps.abs() >= .5) & (c.net_profit / c.eps > 0))
    c["roa"], c["debt"], c["turn"] = c.net_profit / c.cap, c.borrowings / c.cap, c.sales / c.cap
    c["margin"] = (c.pbt + c.interest - c.other_income) / c.sales.where(c.sales > 0)
    c["accrual"] = (c.net_profit - c.cash_operating) / c.cap
    last = c.groupby("symbol").shift(1)
    near = (c.end - last.end).dt.days.between(330, 400)
    old = last.where(near)
    c["growth"] = c.cap / old.cap - 1
    marks = [(c.roa > 0, c.roa), (c.cash_operating > 0, c.cash_operating), (c.roa > old.roa, old.roa), (c.cash_operating > c.net_profit, c.cash_operating),
             (c.debt <= old.debt, c.debt - old.debt), (c.shares <= 1.02 * old.shares, c.shares - old.shares), (c.margin > old.margin, c.margin - old.margin),
             (c.turn > old.turn, c.turn - old.turn)]
    c["score"] = sum(a.astype(float).where(b.notna()) for a, b in marks)
    when = told.assign(end=told.quarter.dt.end_time.dt.normalize())[["symbol", "end", "seen"]]
    c = c.merge(when, on=["symbol", "end"], how="left")
    c["known"] = c.seen.dt.normalize().fillna(c.end + pd.Timedelta(days=85))
    c["j"] = m.cols.get_indexer(c.symbol)
    return c[c.j >= 0].sort_values(["end"])


def as_known(c, m, i, *fields):
    """Each stock's latest yearly accounts already public at row i, not older than 18 months."""
    d = m.dates[i]
    x = c[(c.known <= d) & (c.end > d - pd.Timedelta(days=550))].drop_duplicates("j", keep="last")
    out = []
    for f in fields:
        v = np.full(len(m.cols), np.nan)
        v[x.j] = x[f]
        out.append(v)
    return out


def by_accounts(m, company_dir, told, whole):
    """name -> (net returns, dear returns, benchmark, turnover, average stocks held, months to count)"""
    c = accounts(f"{company_dir}/screener_companies.csv", m, told)
    money = m.sector == "Financial Services"
    month = m.px / m.ago(21) - 1
    out = {}

    def run(name, since, fields, score, pick, who=lambda i: m.can[i] & ~money, yearly=True):
        first = m.dates.searchsorted(pd.Timestamp(since))
        memo = {}

        def both(i):
            if i not in memo:
                f = as_known(c, m, i, *fields)
                x = score(i, *f)
                can = who(i) & np.isfinite(x) & np.isfinite(sum(f))
                memo[i] = even(can), pick(i, x, can, f)
            return memo[i]
        bench = parts(m, 1, lambda i: both(i)[0], whole * 0, 0, first=first)[0]
        if yearly:
            rows = m.months(0, first)
            rows = [i for k, i in enumerate(rows) if k == 0 or m.dates[i].month == 6]
            want = {i: both(i)[1] for i in rows}
            net, turn = book(m, want, bench_or(bench), COST)
            dear = book(m, want, bench_or(bench), DEAR)[0]
        else:
            net, turn = parts(m, 1, lambda i: both(i)[1], bench_or(bench), COST, first=first)
            dear = parts(m, 1, lambda i: both(i)[1], bench_or(bench), DEAR, first=first)[0]
        out[name] = net, dear, bench, turn, np.mean([(v[1] > 0).sum() for v in memo.values()]), None
        print(f"   {name}: {np.mean([(v[0] > 0).sum() for v in memo.values()]):.0f} companies could be bought on average", flush=True)

    bench_or = np.nan_to_num
    run("10 Small companies", "2015-06-20", ["shares"], lambda i, s: s * m.px[i], lambda i, x, can, f: even(best(x, can, .1, low=True)), who=lambda i: m.can[i])
    run("11 Return on assets", "2015-06-20", ["roa"], lambda i, r: r, lambda i, x, can, f: even(best(x, can, .3)))
    run("12 F-score and reversal", "2016-06-20", ["score"], lambda i, s: month[i], lambda i, x, can, f: even(best(x, can, .2, low=True) & (f[0] >= 6)), yearly=False)
    run("15a Low accruals", "2016-06-20", ["accrual"], lambda i, a: a, lambda i, x, can, f: even(best(x, can, .1, low=True)))
    run("15b Slow asset growth", "2016-06-20", ["growth"], lambda i, a: a, lambda i, x, can, f: even(best(x, can, .1, low=True)))

    return out


def by_results(m, told, whole):
    """13: into results. 14: after results. Money not in use sits in the benchmark."""
    out = {}
    per_month = told.groupby(m.dates[told.row].to_period("M")).size()
    spans = [(a, z) for a, z in (("2007-04", "2015-06"), ("2019-02", "2026-12"))]
    counted = [p for p in per_month.index if any(pd.Period(a) <= p <= pd.Period(z) for a, z in spans)]
    rest, n = np.nan_to_num(whole), len(m.px)
    index = np.cumprod(1 + rest)
    go = int(np.flatnonzero(np.isfinite(whole))[0])
    ev = told[["j", "row"]].drop_duplicates().to_numpy()
    with np.errstate(all="ignore"):
        dip = m.px / m.ago(3) - 1
    active, lead_in = {}, []
    for j, t in ev:
        if t - 3 < max(go, m.start) or t + 1 >= n or not m.can[t - 3, j]:
            continue
        x = np.where(m.can[t - 3], dip[t - 2], np.nan)
        if dip[t - 2, j] <= np.nanquantile(x, .2):
            lead_in.append(m.px[t + 1, j] / m.px[t - 2, j] - index[t + 1] / index[t - 2])
            for i in range(t - 3, t):
                active.setdefault(i, set()).add(j)
    want = {}
    for i in range(max(go, m.start), n - 1):
        mask = np.zeros(len(m.cols), bool)
        mask[list(active.get(i, ()))] = True
        want[i] = even(mask, .05)
    net, turn = book(m, want, rest, COST)
    out["13 Reversal into results"] = net, book(m, want, rest, DEAR)[0], whole, turn, np.mean([len(v) for v in active.values()]), counted
    print(f"   13: {len(lead_in)} events, average lead before costs {np.mean(lead_in) * 100:.2f}% each, middle {np.median(lead_in) * 100:.2f}%", flush=True)

    e = pd.DataFrame(ev, columns=["j", "row"])
    e = e[(e.row >= max(go, m.start) + 3) & (e.row < n - 1)]
    e["move"] = m.px[e.row + 1, e.j] / m.px[e.row - 2, e.j] - index[e.row + 1] / index[e.row - 2]
    e["ok"] = m.can[e.row - 2, e.j]
    e = e[e.ok & e.move.notna()].sort_values("row")
    bar = []
    days = m.dates[e.row]
    for k, d in enumerate(days):
        before = e.move.to_numpy()[(days > d - pd.Timedelta(days=90)) & (days <= d)]
        bar.append(np.quantile(before, .8) if len(before) >= 50 else np.nan)
    e["good"] = e.move >= np.array(bar)
    week = np.flatnonzero(np.diff(m.dates.isocalendar().week.to_numpy()) != 0)
    want = {}
    for i in week[week >= max(go, m.start)]:
        x = e[(e.row + 1 <= i) & (e.row + 61 > i)].drop_duplicates("j", keep="last")
        mask = np.zeros(len(m.cols), bool)
        mask[x.j[x.good]] = True
        want[i] = even(mask, .05)
    net, turn = book(m, want, rest, COST)
    out["14 Drift after results"] = net, book(m, want, rest, DEAR)[0], whole, turn, np.mean([(v > 0).sum() for i, v in want.items() if m.dates[i].to_period("M") in counted]), counted
    return out


# ── the batch as a whole ─────────────────────────────────────────────────
def deflated(leads, tries):
    """Chance that the best lead is better than the best of `tries` rules without skill (Bailey and Lopez de Prado, 2014)."""
    N, sr = NormalDist(), {k: v.mean() / v.std() for k, v in leads.items()}
    top = max(sr, key=sr.get)
    x, s = leads[top], sr[top]
    bar = np.std(list(sr.values()), ddof=1) * ((1 - .5772) * N.inv_cdf(1 - 1 / tries) + .5772 * N.inv_cdf(1 - 1 / (tries * np.e)))
    z = (s - bar) * (len(x) - 1) ** .5 / (1 - x.skew() * s + (x.kurt() + 2) / 4 * s * s) ** .5
    return top, N.cdf(z)


def overfit(leads, blocks=12):
    """How often the best rule of one half of the history is below the middle in the other half."""
    x = pd.concat(leads.values(), axis=1).dropna().to_numpy()
    b = np.array_split(np.arange(len(x)), blocks)
    bad = []
    for half in combinations(range(blocks), blocks // 2):
        a = np.concatenate([b[k] for k in half])
        z = np.setdiff1d(np.arange(len(x)), a)
        one, two = (x[r].mean(0) / x[r].std(0) for r in (a, z))
        bad.append((two < two[one.argmax()]).mean() < .5)
    return np.mean(bad)


def market():
    return Market(sf.lab, [str(s) for s in sf.SECTOR])


if __name__ == "__main__":
    pd.set_option("display.width", 260, "display.max_columns", 40)
    m = market()
    Path(sf.out).mkdir(exist_ok=True, parents=True)
    whole, _ = parts(m, 1, lambda i: even(m.can[i]), np.zeros(len(m.px)), 0)
    print(sf.key, "could be bought on average:", round(np.mean([m.can[i].sum() for i in m.months()])), flush=True)
    rest = np.nan_to_num(whole)
    done = {}
    for name, (hold, pick) in signals(m).items():
        net, turn = parts(m, hold, pick, rest, COST)
        dear, _ = parts(m, hold, pick, rest, DEAR)
        done[name] = net, dear, whole, turn, np.mean([(pick(i) > 0).sum() for i in m.months()]), None
    if len(sys.argv) > 5:
        names = None
        if sf.EARLY:
            f = pd.read_parquet(f"{sf.prices}/nse_early_full.parquet", columns=["symbol", "company", "date"])
            names = f.sort_values("date").drop_duplicates("symbol", keep="last").set_index("symbol").company
        told = results_dates(f"{sys.argv[5]}/results_told.csv", sys.argv[6] if len(sys.argv) > 6 else None, m, names)
        if not sf.EARLY:
            done |= by_accounts(m, sys.argv[5], told, whole)
        done |= by_results(m, told, whole)
    got = [measure(m, k, *v) for k, v in done.items()]
    T = pd.DataFrame([g[0] for g in got]).set_index("rule")
    surge = np.mean([pd.Series(sf.run(w)[0]).pct_change().reindex(m.dates).to_numpy() for w in range(4)], 0)
    T["surge"] = [a_year(monthly(m, surge).reindex(g[2].index).dropna()) for g in got]
    T.to_csv(f"{sf.out}/published_15_{sf.key}.csv")
    pd.concat([g[1] for g in got] + [(monthly(m, surge) - monthly(m, whole)).rename("Surge"), monthly(m, whole).rename("benchmark")], axis=1).to_csv(f"{sf.out}/published_15_{sf.key}_leads.csv")
    print(T.round(2).to_string())
    A = {g[1].name: g[1] for g in got if g[1].name in GROUP_A}
    top, p = deflated({g[1].name: g[1] for g in got}, 16)
    print(f"best: {top}; chance it is better than the luckiest of 16 without skill: {p:.0%}; overfitting of group A: {overfit(A):.0%}")
