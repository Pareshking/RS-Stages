"""Quantpedia strategies against 1.5 times the Nifty 500 with smaller falls. Plan, with the mark: docs/research/QUANTPEDIA_PLAN_2027-01-02.md.

    python scripts/quantpedia.py PARESH_REPO PRICE_DIR LIST OUT_DIR COMPANY_DIR BRENT_CSV

LIST is nifty_500, nifty_total_market or early. COMPANY_DIR holds Paresh's screener_companies.csv and results_told.csv, BRENT_CSV is FRED's
DCOILBRENTEU. Read-only research; the app does not import it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import published_15 as p
import signal_test as st
import surge_falls as sf

COST, DEAR, ETF, IDLE, TIMES = .0015, .004, .0005, .05, 1.5


def nifty(dates):
    b = pd.read_csv(f"{sf.repo}/data/benchmarks.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").nifty500
    return b[b > 0].reindex(dates).ffill(limit=5)


def cash(dates):
    return IDLE / 365 * pd.Series(dates).diff().dt.days.fillna(0).to_numpy()


# ── A. choosing stocks ───────────────────────────────────────────────────
def bars():
    return (sf.bench.high, sf.bench.low) if sf.EARLY else st.adjusted_bars(sf.lab, sf.prices)[:2]


def trend_following(m, high, low, width=10, span=45):
    """Row -> who is owned after that close: in at a new all-time high close, out below the highest close since less `width` average true ranges."""
    px = m.px
    with np.errstate(all="ignore"):
        was = m.ago(1)
        span_day = np.fmax(high - low, np.fmax(np.abs(high - was), np.abs(low - was)))
        atr = pd.DataFrame(span_day).rolling(span, min_periods=min(30, span)).mean().to_numpy()
        top = np.fmax.accumulate(np.where(np.isfinite(px), px, -np.inf), 0)
    own, peak, out = np.zeros(px.shape[1], bool), np.zeros(px.shape[1]), {}
    for i in range(m.start - 1, len(px)):
        peak = np.where(own, np.fmax(peak, px[i]), 0)
        own &= (px[i] >= peak - width * atr[i]) & (m.silent[i] < 20)
        new = m.can[i] & ~own & (px[i] >= top[i - 1]) & (m.silent[i] == 0) & np.isfinite(atr[i])
        peak[new] = px[i][new]
        own |= new
        out[i] = own.copy()
    return out


def month_ends(m):
    q = m.dates.to_period("M")
    return np.flatnonzero(q[1:] != q[:-1])


def stock_rules(m, whole):
    """name -> (months held, chooser)"""
    mr = np.nan_to_num(whole)
    with np.errstate(all="ignore"):
        daily = m.px / m.ago(1) - 1
        daily[m.silent == 20] = np.nan
        mean = np.nanmean(np.where(m.member, np.clip(daily, -.5, .5), np.nan), 1)          # the list's average, also before the first month end
    mr = np.where(np.isfinite(whole), mr, np.nan_to_num(mean))
    x = pd.Series(mr)
    d = pd.DataFrame(daily)
    exy, ex, ey = d.mul(x, axis=0).rolling(250, min_periods=200).mean(), x.rolling(250, min_periods=200).mean(), d.rolling(250, min_periods=200).mean()
    beta = ((exy.sub(ey.mul(ex, axis=0))).div(x.rolling(250, min_periods=200).var(ddof=0), axis=0)).to_numpy()
    level = np.cumprod(1 + mr)

    def residual(i):
        rows = i - 21 * np.arange(36, -1, -1)
        if rows[0] < 0:
            return np.full(m.px.shape[1], np.nan)
        y, z = np.diff(m.px[rows], axis=0) / m.px[rows[:-1]], np.diff(level[rows]) / level[rows[:-1]]
        b = ((z - z.mean())[:, None] * (y - y.mean(0))).sum(0) / ((z - z.mean()) ** 2).sum()
        e = (y - y.mean(0) - b * (z - z.mean())[:, None])[-12:-1]
        return e.sum(0) / e.std(0, ddof=1)

    def last_year(i):
        """Return of the coming calendar month, a year ago."""
        month = (m.dates[i] + pd.Timedelta(days=12)).to_period("M") - 12
        rows = np.flatnonzero(q == month)
        return m.px[rows[-1]] / m.px[rows[0] - 1] - 1 if len(rows) and rows[0] else np.full(m.px.shape[1], np.nan)
    q = m.dates.to_period("M")
    ten = lambda f, low=False: lambda i: p.even(p.best(f(i), m.can[i], .1, low=low))  # noqa: E731
    return {"0136 Residual momentum": ten(residual), "0077 Low beta": ten(lambda i: beta[i], True), "0125 12-month cycle": ten(last_year)}


def account_rules(m, told, company):
    c = p.accounts(f"{company}/screener_companies.csv", m, told)
    c["book"] = (c.equity + c.reserves).where(lambda v: v > 0)
    money = m.sector == "Financial Services"
    with np.errstate(all="ignore"):
        older = m.ago(21) / m.ago(252) - 1

    def value(i):
        book, shares = p.as_known(c, m, i, "book", "shares")
        return p.even(p.best(book / (shares * m.px[i]), m.can[i], .1))

    def grown(i):
        g, = p.as_known(c, m, i, "growth")
        return p.even(p.best(older[i], p.best(g, m.can[i] & ~money, .1), .2))
    at = told.assign(month=told.seen.dt.to_period("M")).groupby("month").j.apply(lambda j: np.unique(j)).to_dict()

    def due(i):
        month = (m.dates[i] + pd.Timedelta(days=12)).to_period("M") - 12
        who = np.zeros(len(m.cols), bool)
        who[at.get(month, [])] = True
        return p.even(who & m.can[i], .05)
    return {"0026 Value": (value, "2015-06-20"), "0122 Momentum with asset growth": (grown, "2016-06-20"), "0080 Results premium": (due, "2020-01-10")}


def next_results(m, told, whole):
    """0238: the tenth that did worst at the last results, owned from the close before the next results session to the close after it."""
    index = np.cumprod(1 + np.nan_to_num(whole))
    e = told[["j", "row"]].drop_duplicates().sort_values("row")
    e = e[(e.row > max(m.start, 3)) & (e.row < len(m.px) - 1)]
    e["move"] = m.px[e.row + 1, e.j] / m.px[e.row - 2, e.j] - index[e.row + 1] / index[e.row - 2]
    e["last"] = e.groupby("j").move.shift()
    e["gap"] = e.row - e.groupby("j").row.shift()
    use = e[(e.gap < 140) & (e.row >= m.dates.searchsorted(pd.Timestamp("2019-08-01")))]
    days, moves, active = e.row.to_numpy(), e.move.to_numpy(), {}
    for j, t, last in use[["j", "row", "last"]].to_numpy():
        j, t = int(j), int(t)
        past = moves[(days + 1 <= t - 2) & (days > t - 62)]
        past = past[np.isfinite(past)]
        if len(past) >= 50 and np.isfinite(last) and last <= np.quantile(past, .1) and m.can[t - 2, j]:
            for i in (t - 2, t - 1):                     # bought at the close of t-1, sold at the close of t+1
                active.setdefault(i, set()).add(j)
    out = {}
    for i in range(int(use.row.min()) - 3, len(m.px) - 1):
        who = np.zeros(len(m.cols), bool)
        who[list(active.get(i, ()))] = True
        out[i] = p.even(who, .05)
    return out


# ── B. timing the index ──────────────────────────────────────────────────
def timed(index, hold, rest, cost):
    """`hold[t]`: the share in the index over session t, decided at the close before."""
    r = index.pct_change().fillna(0).to_numpy()
    moved = np.abs(np.diff(np.r_[0, hold]))
    return (1 + np.where(hold > 0, r, rest)) * (1 - moved * cost) - 1


def timings(m, index, oil):
    d, n = m.dates, len(m.dates)
    q = d.to_period("M")
    ends = month_ends(m)
    out = {}

    def monthly_rule(ok):
        """ok(i) at a month end i; traded at the next close, so it earns from the session after."""
        h = np.zeros(n)
        for a, b in zip(ends, [*ends[1:], n - 1]):
            h[a + 2:b + 2] = ok(a)
        return h
    me = index.iloc[ends]
    average = me.rolling(10).mean()
    out["0118 Trend, 10 months"] = monthly_rule(lambda i: index.iloc[i] > average.iloc[np.searchsorted(ends, i)])
    out["0031 Halloween"] = monthly_rule(lambda i: d[i].month in (10, 11, 12, 1, 2, 3))
    place = pd.Series(1, d).groupby(q).cumsum().to_numpy()
    last = np.r_[q[1:] != q[:-1], False]
    out["0041 Turn of the month"] = (last | (place <= 3)).astype(float)
    week = d.to_period("W-FRI")
    expiry = {pd.Timestamp(x) for x in (max(y for y in pd.date_range(k.start_time, k.end_time.normalize()) if y.weekday() == (1 if k >= pd.Period("2025-09") else 3)) for k in q.unique())}
    weeks = {x.to_period("W-FRI") for x in expiry}
    out["0102 Option expiry week"] = np.array([w in weeks for w in week], float)
    gap = np.array([len(pd.bdate_range(a + pd.Timedelta(days=1), b - pd.Timedelta(days=1))) > 0 for a, b in zip(d, d[1:])] + [False])
    out["0083 Before holidays"] = gap.astype(float)
    brent = pd.to_numeric(oil, errors="coerce").dropna()
    at = brent.reindex(d - pd.Timedelta(days=2), method="ffill").to_numpy()[ends]
    move, later = np.diff(at) / at[:-1], np.diff(me.to_numpy()) / me.to_numpy()[:-1]
    signs = {}
    for k in range(len(ends)):
        y, z = later[1:k], move[:max(k - 1, 0)]           # the index's month against oil's month before, all finished by month end k
        ok = np.isfinite(y) & np.isfinite(z)
        if k and ok.sum() >= 36:
            b = np.polyfit(z[ok], y[ok], 1)
            signs[ends[k]] = np.polyval(b, move[k - 1]) > IDLE / 12
    h = monthly_rule(lambda i: signs.get(i, False))
    if signs:
        h[:min(signs) + 2] = np.nan
    else:
        h[:] = np.nan
    out["0096 Oil"] = h
    return out


def surge(back, cost):
    """Surge's returns with the week's review `back` weeks early, at this cost a side."""
    plain = sf.lab.run
    sf.lab.run = lambda *a, **k: plain(*a, cost=cost, **k)
    try:
        return pd.Series(sf.run(back)[0]).pct_change().reindex(sf.lab.dates).to_numpy()
    finally:
        sf.lab.run = plain


# ── C. mixing holdings ───────────────────────────────────────────────────
def mixed(R, want, cost):
    """Returns of a mix of the columns of R, set to want[row] at the close after each row. Costs on what is moved, cash (last column) free."""
    w, out = None, np.full(len(R), np.nan)
    for t in range(len(R)):
        if w is not None:
            out[t] = (1 + R[t]) @ w - 1
            w = w * (1 + R[t]) / (1 + out[t])
        if t - 1 in want:
            to = np.asarray(want[t - 1], float)
            if w is None:
                w, out[t] = to, -cost * to[:-1].sum()
            else:
                paid = cost * np.abs(to - w)[:-1].sum()
                out[t], w = (1 + out[t]) * (1 - paid) - 1, to
    return out


def nasdaq(dates):
    r = pd.read_parquet(f"{sf.prices}/nse_raw_pack.parquet", filters=[("symbol", "in", ["N100", "MON100"])])
    c = r.assign(date=pd.to_datetime(r.date)).sort_values("symbol").drop_duplicates("date").set_index("date").close.sort_index().reindex(dates).ffill()
    g = c.pct_change()
    return g.where(g > -.5, 0).fillna(0).to_numpy(), int(np.flatnonzero(c.notna())[0])


def mixes(m, trend, calm, back, cost):
    """C0 to C5 for one starting week. `trend` and `calm` are already after this cost."""
    gold, (us, us_from), rest = sf.gold().to_numpy(), nasdaq(m.dates), cash(m.dates)
    R = np.nan_to_num(np.c_[surge(back, cost), gold, trend, calm, us, rest])
    L = np.cumprod(1 + R, 0)
    rows = m.months(back)
    first = m.start + 21
    rows = [i for i in rows if i >= first]
    yearly = [i for k, i in enumerate(rows) if k % 12 == 0]
    enough = [i for i in rows if i >= m.start + 210]
    year = [i for i in rows if i >= m.start + 253 and i >= us_from + 253]
    above = lambda i, k: L[i, k] > L[i - 21 * np.arange(10), k].mean()  # noqa: E731

    def c2(i):
        a, b = .5 * above(i, 0), .5 * above(i, 1)
        return [a, b, 0, 0, 0, 1 - a - b]

    def c4(i):
        top = np.argsort(-(L[i] / L[i - 252])[:5], kind="stable")[:3]
        return [*(np.isin(range(5), top) / 3), 0]
    f = {"C0 Surge alone": {rows[0]: [1, 0, 0, 0, 0, 0]}, "C1 Surge 3/4, gold 1/4": {i: [.75, .25, 0, 0, 0, 0] for i in yearly},
         "C2 Surge, gold, each above 10 months": {i: c2(i) for i in enough},
         "C3 Surge or gold, last quarter": {i: [1, 0, 0, 0, 0, 0] if L[i, 0] / L[i - 63, 0] >= L[i, 1] / L[i - 63, 1] else [0, 1, 0, 0, 0, 0]
                                            for k, i in enumerate([i for i in rows if i >= m.start + 64]) if k % 3 == 0},
         "C4 Best three of five": {i: c4(i) for i in year}, "C5 Surge, trend following, gold": {i: [1 / 3, 1 / 3, 1 / 3, 0, 0, 0][0:2] + [1 / 3, 0, 0, 0] for i in yearly}}
    return {k: mixed(R, v, cost) for k, v in f.items() if v}


# ── the mark ─────────────────────────────────────────────────────────────
def target(m, name, net, dear, index, whole, counted=None):
    a, d, b, w = (p.monthly(m, x) for x in (net, dear, index.pct_change(fill_method=None).to_numpy(), whole))
    keep = a.index.intersection(b.index)
    if counted is not None:
        keep = keep[keep >= pd.Period(counted)]
    a, d, b = (x.reindex(keep) for x in (a, d, b))
    days = pd.Series(net, m.dates)
    days = days[days.index.to_period("M").isin(keep)].fillna(0)
    e, eb = (1 + days).cumprod(), index.reindex(days.index)
    e, eb = pd.concat([pd.Series([1.0], [days.index[0] - pd.Timedelta(days=1)]), e]), eb
    up, down = b > 0, b < 0
    good = lambda x, y: x >= TIMES * y if y > 0 else x >= 0  # noqa: E731
    windows = [(p.a_year(a.iloc[k:k + 36]), p.a_year(b.iloc[k:k + 36])) for k in range(len(a) - 35)]
    lead = (a - w.reindex(keep)).dropna()
    r = dict(rule=name, first=str(keep[0]), months=len(a), a_year=p.a_year(a), nifty=p.a_year(b), times=p.a_year(a) / p.a_year(b), fall=sf.fall(e), nifty_fall=sf.fall(eb),
             up=a[up].mean() / b[up].mean() * 100, down=a[down].mean() / b[down].mean() * 100, often=np.mean([good(*x) for x in windows]) * 100 if windows else np.nan,
             dear=p.a_year(d), t=st.newey_west_t(lead.to_numpy(), p.LAGS))
    r |= dict(one=good(r["a_year"], r["nifty"]), two=r["fall"] >= r["nifty_fall"] and r["down"] <= 100, three=r["often"] >= 50, four=good(r["dear"], r["nifty"]))
    r["meets"] = r["one"] and r["two"] and r["three"] and r["four"]
    return r, a.rename(name)


def everything(m, company=None, oil=None):
    """name -> (net, dear, first month counted or None)"""
    rest = cash(m.dates)
    whole, _ = p.parts(m, 1, lambda i: p.even(m.can[i]), rest * 0, 0)
    done = {}
    own = trend_following(m, *bars())
    want = {i: p.even(v, .05) for i, v in own.items()}
    done["0144 Trend following"] = p.book(m, want, rest, COST)[0], p.book(m, want, rest, DEAR)[0], None
    for name, pick in stock_rules(m, whole).items():
        done[name] = p.parts(m, 1, pick, rest, COST)[0], p.parts(m, 1, pick, rest, DEAR)[0], None
    index = nifty(m.dates)
    if not sf.EARLY:
        told = p.results_dates(f"{company}/results_told.csv", None, m)
        for name, (pick, since) in account_rules(m, told, company).items():
            first = m.dates.searchsorted(pd.Timestamp(since))
            done[name] = p.parts(m, 1, pick, rest, COST, first=first)[0], p.parts(m, 1, pick, rest, DEAR, first=first)[0], None
        want = next_results(m, told, whole)
        done["0238 Reversal into next results"] = p.book(m, want, rest, COST)[0], p.book(m, want, rest, DEAR)[0], None
    for name, hold in timings(m, index, oil).items():
        ok = np.isfinite(hold) & index.notna().to_numpy()
        ok[:m.start] = False
        net, dear = (np.where(ok, timed(index, np.nan_to_num(hold), rest, c), np.nan) for c in (ETF, DEAR))
        done[name] = net, dear, None
    calm = p.signals(m)["6 Low volatility"][1]
    low = [p.parts(m, 1, calm, rest, c)[0] for c in (COST, DEAR)]
    singles = {}
    if not sf.EARLY:
        sets = [[mixes(m, done["0144 Trend following"][z], low[z], b, c) for z, c in enumerate((COST, DEAR))] for b in range(4)]
        for k in sets[0][0]:
            net, dear = (np.array([s[z][k] for s in sets]) for z in (0, 1))
            singles[k] = net
            done[k] = net.mean(0), dear.mean(0), None
    else:
        done["C0 Surge alone"] = *(np.mean([surge(b, c) for b in range(4)], 0) for c in (COST, DEAR)), None
    return done, whole, index, singles


if __name__ == "__main__":
    pd.set_option("display.width", 260, "display.max_columns", 40)
    m = p.market()
    Path(sf.out).mkdir(exist_ok=True, parents=True)
    brent = pd.read_csv(sys.argv[6], index_col=0, parse_dates=True).iloc[:, 0]
    done, whole, index, singles = everything(m, sys.argv[5], brent)
    got = [target(m, k, *v[:2], index, whole, v[2]) for k, v in done.items()]
    T = pd.DataFrame([g[0] for g in got]).set_index("rule")
    T.to_csv(f"{sf.out}/quantpedia_{sf.key}.csv")
    pd.to_pickle((done, whole, index, singles, m.dates), f"{sf.out}/quantpedia_{sf.key}.pkl")
    print(sf.key, "\n", T.round(2).to_string())
