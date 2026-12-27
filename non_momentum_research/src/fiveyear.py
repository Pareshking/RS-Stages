"""Strategies from books, papers, blogs and forums not tried earlier, judged on every five-year window against the Nifty 500
with dividends. Rules use their commonly published settings; none was tuned. All history is used, so nothing here is proof.
usage: fiveyear.py PANEL INDEX_PARQUET RAW_PACK MEMBERSHIP_JSON"""
import json, sys
from multiprocessing import Pool
import numpy as np, pandas as pd
from core import *

D = Data(sys.argv[1], unlock="five-year-window check of published strategies; no proof is claimed from it")
N, DAYS = len(D.dates), D.dates
ME = [int(t) for t in D.month_ends]
S0 = D.at("2009-12-31")                      # common start for everything with enough history
# ---------- index and fund series, each on the panel's sessions ----------
ix = pd.read_parquet(sys.argv[2]); ix["date"] = pd.to_datetime(ix.date)
def frame(col):
    return ix.pivot_table(index="date", columns="key", values=col, aggfunc="last").reindex(DAYS)
IC, IY, IP, IB = frame("close"), frame("div_yield"), frame("pe"), frame("pb")
raw = pd.read_parquet(sys.argv[3], filters=[("symbol", "in", ["NIFTYBEES", "GOLDBEES"])]); raw["date"] = pd.to_datetime(raw.date)
def fund(sym, col="close"):
    return raw[raw.symbol == sym].drop_duplicates("date").set_index("date")[col].reindex(DAYS).ffill()
def rets(c):
    r = c.pct_change().fillna(0); return r.where(r > -.5, 0).to_numpy()      # the 2019 unit splits
def total(k):
    c = IC[k].ffill(); return (c.pct_change() + IY[k].ffill().fillna(1.2) / 100 / 248).to_numpy()
beesr = rets(fund("NIFTYBEES")) + .012 / 248
GOLD = rets(fund("GOLDBEES"))
RATE = {2008: 7, 2009: 4.5, 2010: 5.5, 2011: 8, 2012: 8.5, 2013: 9, 2014: 9, 2015: 8.2, 2016: 7.4, 2017: 6.6, 2018: 7, 2019: 6.3, 2020: 4.2,
        2021: 3.3, 2022: 4.9, 2023: 6.9, 2024: 7.2, 2025: 6.2, 2026: 5.5}     # rounded liquid-fund yields
CASH = np.array([RATE[d.year] / 100 / 248 for d in DAYS])
N50 = np.where(np.isfinite(total("nifty_50")), total("nifty_50"), beesr)
N500 = np.where(np.isfinite(total("nifty_500")), total("nifty_500"), beesr)   # before Feb 2012: the Nifty 50 fund
LV = np.cumprod(1 + N50); FEE = .001


def mixture(W: dict, lag=1, fee=FEE):
    """W: asset returns -> target weight at each close. Trades lag sessions later at the close."""
    A = [np.nan_to_num(a) for a, _ in W]; w = np.array([np.nan_to_num(np.asarray(x, float)) for _, x in W]); r = np.zeros(N); h = w[:, 0]
    for t in range(1, N):
        g = np.array([a[t] for a in A]); r[t] = h @ g; h = h * (1 + g) / (1 + r[t]); k = t - lag
        if k >= 1 and np.abs(w[:, k] - w[:, k - 1]).max() > 1e-9:
            r[t] -= np.abs(w[:, k] - h).sum() * fee; h = w[:, k]
    return r


def hold(sig):
    """Signal defined at month-ends only, carried in between."""
    o = np.zeros(N); cur = np.nan; m = set(ME)
    for t in range(N):
        if t in m and np.isfinite(sig[t]):
            cur = sig[t]
        o[t] = 1.0 if not np.isfinite(cur) else cur
    return o


def switch(sig, eq=N50, other=CASH, lag=1):
    return mixture([(eq, sig), (other, 1 - np.asarray(sig))], lag)


def rsi(c, n=2):
    d = pd.Series(c).diff(); u, v = (x.ewm(alpha=1 / n, adjust=False).mean() for x in (d.clip(lower=0), -d.clip(upper=0))); return (100 - 100 / (1 + u / v)).to_numpy()


def in_out(enter, leave):
    o, on = np.zeros(N), 0
    for t in range(N):
        on = 1 if enter[t] else 0 if leave[t] else on; o[t] = on
    return o


SECT = [f"nifty_{s}" for s in "auto bank fmcg it pharma metal energy realty media infrastructure".split()]
def sectors(score, n=3, months=(1,)):
    """Equal money in the n sectors with the highest score, reviewed at the start of the given months."""
    w = np.zeros((len(SECT), N)); cur = np.full(len(SECT), 1 / len(SECT)); first = False
    for t in range(N):
        if t in set_me and (first is False or (DAYS[t] + pd.offsets.MonthBegin(1)).month in months):
            s = score(t)
            if s is not None and np.isfinite(s).sum() == len(SECT):
                cur = np.zeros(len(SECT)); cur[np.argsort(-s)[:n]] = 1 / n; first = True
        w[:, t] = cur
    return mixture([(total(k), w[i]) for i, k in enumerate(SECT)])
set_me = set(ME)
SL = np.array([np.nancumprod(1 + np.nan_to_num(total(k))) for k in SECT]); S12 = int(np.flatnonzero(IC["nifty_500"].notna())[0])
SPB = IB[SECT].ffill().to_numpy().T


def funds():
    bc, bh, bl = (fund("NIFTYBEES", x) for x in ("close", "high", "low")); c = pd.Series(LV)
    ma = lambda n: c.rolling(n).mean().to_numpy(); O = {}
    pe, pb = IP["nifty_50"].ffill(), IB["nifty_50"].ffill(); g = pd.Series(np.cumprod(1 + GOLD)); mon = np.array([d.month for d in DAYS])
    O["Nifty P/E: out above 25, back below 20", "forums"] = (switch(1 - in_out((pe > 25).to_numpy(), (pe < 20).to_numpy())), S12)
    pr = pe.rolling(1240, min_periods=620).rank(pct=True).to_numpy()
    O["Nifty P/E against its own five years: less stock when dear", "blogs"] = (switch(hold(np.where(np.isfinite(pr), 1 - .7 * pr, np.nan))), S12 + 620)
    ann = np.array([1.0 if t in set_me and DAYS[t].month == 12 else 0 for t in range(N)])
    for a in (.5, .7, .85):
        w = np.full(N, a); w = w + np.cumsum(ann) * 1e-7           # tiny step forces the yearly reset
        O[f"{a:.0%} Nifty 500, rest gold, reset yearly", "blogs"] = (mixture([(N500, w), (GOLD, 1 - w)]), S0)
    m12 = lambda s: (s / s.shift(248) - 1).to_numpy()
    O["Nifty or gold, whichever rose more in 12 months *", "book: Dual Momentum"] = (switch(hold((m12(c) > m12(g)) * 1.0), other=GOLD), S0)
    O["Nifty above its 10-month average, else cash *", "paper: Faber"] = (switch(hold((LV > ma(207)) * 1.0)), S0)
    O["Nifty above its 200-day average, else gold *", "blogs"] = (switch(hold((LV > ma(200)) * 1.0), other=GOLD), S0)
    q = (c / g); O["Gold when stocks look dear against gold", "blogs"] = (switch(hold(np.where(np.isfinite(q.rolling(496).mean()), (q < 1.1 * q.rolling(496).mean()) * 1.0, np.nan)), other=GOLD), S0)
    v = pd.Series(N500).rolling(21).std().to_numpy(); tgt = pd.Series(v).expanding(250).median().to_numpy()
    O["Less stock when the market is shaky", "paper: Moreira & Muir"] = (switch(hold(np.minimum(1, (tgt / v) ** 2)), N500), S0)
    p = pd.Series(DAYS).dt.to_period("M"); i = p.groupby(p).cumcount(); left = p.groupby(p).cumcount(ascending=False)
    O["In the market only around month-end", "papers"] = (switch(((left <= 4) & (left > 0) | (left == 0) | (i <= 1)).to_numpy() * 1.0, lag=0), S0)
    nxt = np.array([(d + pd.offsets.BDay(1)).month for d in DAYS]); O["In the market only November to April", "paper: Halloween"] = (switch(np.isin(nxt, (11, 12, 1, 2, 3, 4)) * 1.0), S0)
    ibs = ((bc - bl) / (bh - bl)).fillna(.5).to_numpy()
    O["Buy the Nifty fund on a weak close, sell on a strong one", "blogs: IBS"] = (switch(in_out(ibs < .2, ibs > .8), lag=0), S0)
    r2 = rsi(LV); O["RSI(2) on the Nifty above its 200-day average", "book: Connors"] = (switch(in_out((r2 < 10) & (LV > ma(200)), LV > ma(5)), lag=0), S0)
    dd = LV / np.maximum.accumulate(LV) - 1; O["70% stock, 100% after a 10% fall", "forums: buy the dip"] = (switch(np.where(in_out(dd < -.1, dd > -.01) > 0, 1, .7), N500), S0)
    hi, lo = pd.Series(LV).rolling(100).max().shift(1).to_numpy(), pd.Series(LV).rolling(50).min().shift(1).to_numpy()
    O["Nifty: buy a 100-day high, sell a 50-day low *", "book: turtle traders"] = (switch(in_out(LV > hi, LV < lo)), S0)
    sm, n5 = total("nifty_smallcap_100"), total("nifty_50"); rs = pd.Series(np.nancumprod(1 + np.nan_to_num(sm)) / np.nancumprod(1 + np.nan_to_num(n5)))
    pc = rs.where(np.arange(N) > S12).rolling(744, min_periods=372).rank(pct=True).to_numpy()
    O["Small caps when they lag the Nifty, Nifty when they lead", "blogs: small/large ratio"] = (switch(hold(np.where(np.isfinite(pc), (pc < .5) * 1.0, np.nan)), sm, n5), S12 + 372)
    past = lambda n: (lambda t: None if t - n < S12 else SL[:, t] / SL[:, t - n])
    O["Last year's 3 worst sectors", "contrarian books"] = (sectors(lambda t: None if past(248)(t) is None else -past(248)(t)), S12 + 250)
    O["Last 3 years' 3 worst sectors", "contrarian books"] = (sectors(lambda t: None if past(744)(t) is None else -past(744)(t)), S12 + 750)
    O["Last year's 3 best sectors *", "blogs"] = (sectors(past(248)), S12 + 250)
    def cheap(t):
        return None if t - S12 < 500 else -np.array([(x[max(S12, t - 1240):t + 1] < x[t]).mean() for x in SPB])
    O["3 sectors cheapest on price/book against own past", "blogs"] = (sectors(cheap), S12 + 500)
    names = dict(nifty_next_50="Next 50", nifty_midcap_100="Midcap 100", nifty_smallcap_100="Smallcap 100", nifty_low_volatility_50="Low Volatility 50", nifty_high_beta_50="High Beta 50",
        nifty_alpha_50="Alpha 50 *", nifty_dividend_opportunities_50="Dividend Opportunities 50", nifty50_value_20="Nifty 50 Value 20", nifty100_quality_30="Nifty 100 Quality 30",
        nifty100_low_volatility_30="Nifty 100 Low Volatility 30", nifty100_equal_weight="Nifty 100 Equal Weight", nifty50_equal_weight="Nifty 50 Equal Weight", nifty200_quality_30="Nifty 200 Quality 30",
        nifty500_value_50="Nifty 500 Value 50", nifty_alpha_low_volatility_30="Alpha Low-Volatility 30 *", nifty_alpha_quality_value_low_volatility_30="Alpha-Quality-Value-Low-Vol 30 *",
        nifty_quality_low_volatility_30="Quality Low-Volatility 30", nifty_mnc="Foreign-owned companies (MNC)", nifty_pse="State companies (PSE)", nifty_fmcg="Consumer goods (FMCG)")
    for k, n in names.items():
        s = int(np.flatnonzero(IC[k].notna())[0]); O[f"Index: {n}", "NSE index"] = (np.nan_to_num(total(k)) - .003 / 248, s + 1)
    return O


# ---------- stock baskets ----------
M = json.load(open(sys.argv[4]))["indices"]; COL = {c: i for i, c in enumerate(D.cos)}; TR = D.tr
born = np.argmax(D.has, 0); past = lambda t, n: np.where((t >= n) & (born <= t - n), TR[t] / TR[max(t - n, 0)] - 1, np.nan)
def members(k, t):
    s = set(M[k]["baseline"]["symbols"])
    for c in M[k]["changes"]:
        if pd.Timestamp(c["date"]) <= DAYS[t]:
            s = (s - set(c["removed"])) | set(c["added"])
    return np.array([COL[x] for x in s if x in COL and D.has[t, COL[x]]])
def changed(k, side, t, years):
    s = members(k, t).tolist() if side == "removed" else []
    x = {COL[a] for c in M[k]["changes"] if DAYS[t] - pd.DateOffset(years=years) < pd.Timestamp(c["date"]) <= DAYS[t] for a in c[side] if a in COL}
    return np.array([j for j in x - set(s) if D.eq[t, j] and D.has[max(t - 5, 0):t + 1, j].any() and D.dead[j] > t], int)
def top(score, ok, n):
    s = np.where(ok & np.isfinite(score), score, -np.inf); o = np.argsort(-s, kind="stable")[:n]; return o[np.isfinite(s[o])]
def inn(j):
    m = np.zeros(len(D.cos), bool); m[j] = True; return m
def recent(x, t, n):
    return x[max(t - n + 1, 0):t + 1].any(0) if x.dtype == bool else (x[max(t - n + 1, 0):t + 1] > 0).any(0)
big = lambda t, k: D.elig[t] & (D.tier[t] <= k)
Y, H, Q, MM = (1,), (1, 7), (1, 4, 7, 10), tuple(range(1, 13))
def month_div(t):
    nm = DAYS[t] + pd.offsets.MonthBegin(1); a, z = (DAYS.searchsorted(x) for x in (nm - pd.DateOffset(years=1), nm + pd.offsets.MonthBegin(1) - pd.DateOffset(years=1)))
    return np.flatnonzero(big(t, 2) & (D.div[a:z] > 0).any(0))
def drop(t):
    return D.r0[t - 59:t + 1].min(0)
def high3(t):
    return TR[t] / TR[max(t - 743, 0):t + 1].max(0)
new = lambda t: D.elig[t] & (born > 60) & (t - born <= 744)
BASKETS = {
    ("Dogs of the Nifty: 10 highest yields in the Nifty 50", "book: Dogs of the Dow"): (Y, lambda t: top(factors(D, t)["DY"], inn(members("nifty_50", t)), 10)),
    ("10 worst Nifty 50 stocks of the past year", "contrarian books"): (Y, lambda t: top(-past(t, 248), inn(members("nifty_50", t)), 10)),
    ("20 worst of the 100 most traded, past year", "paper: De Bondt & Thaler"): (Y, lambda t: top(-past(t, 248), big(t, 0), 20)),
    ("Fallen giants: 20 furthest below 3-year high, top 250", "contrarian books"): (H, lambda t: top(-high3(t), big(t, 1), 20)),
    ("Dropped from the Nifty 500, held 1 year", "paper: Research Affiliates"): (Q, lambda t: changed("nifty_500", "removed", t, 1)),
    ("Dropped from the Nifty 500, held 5 years", "paper: Research Affiliates"): (Q, lambda t: changed("nifty_500", "removed", t, 5)),
    ("Dropped from the Next 50, held 3 years", "paper: Research Affiliates"): (Q, lambda t: changed("nifty_next_50", "removed", t, 3)),
    ("Added to the Nifty 500, held 1 year", "index-effect papers"): (Q, lambda t: changed("nifty_500", "added", t, 1)),
    ("Added to the Next 50, held 1 year", "index-effect papers"): (Q, lambda t: changed("nifty_next_50", "added", t, 1)),
    ("Stocks due to go ex-dividend next month", "paper: Hartzmark & Solomon"): (MM, month_div),
    ("First dividend in three years", "dividend papers"): (Q, lambda t: np.flatnonzero(big(t, 3) & recent(D.div, t, 250) & ~recent(D.div, t - 250, 750) & (born <= t - 1000))),
    ("Bonus issue in the last six months", "event papers"): (Q, lambda t: np.flatnonzero(D.elig[t] & recent(D.bonus, t, 124))),
    ("Demerger or merger in the past year", "book: Greenblatt"): (Q, lambda t: np.flatnonzero(D.elig[t] & recent(D.scheme, t, 248))),
    ("Listed 1-3 years ago", "IPO papers"): (Q, lambda t: np.flatnonzero(new(t))),
    ("Listed 1-3 years ago, below first-day close", "blogs: broken IPOs"): (Q, lambda t: np.flatnonzero(new(t) & (TR[t] < TR[born, np.arange(len(D.cos))]))),
    ("Biggest one-day falls of the past quarter, top 250", "overreaction papers"): (MM, lambda t: top(-drop(t), big(t, 1), 15)),
    ("Same calendar month did well in past years, top 500", "paper: Heston & Sadka"): (MM, lambda t: top(factors(D, t)["SEAS"], big(t, 2), 30)),
}


def basket(key):
    months, f = BASKETS[key]; P = {t: f(t) for t in schedule(D, "2009-12-25", "2026-12-20", months)}; P = {t: np.asarray(v, int) for t, v in P.items()}
    P = {t: v if len(v) else np.array([], int) for t, v in P.items()}; t0 = min(t for t in P if len(P[t]) >= 5)
    W = {t: np.full(len(v), min(1 / max(len(v), 1), .1)) for t, v in P.items()}       # never above 10% a stock
    r, to = simulate(D, P, t0, N, W); return key, np.r_[np.zeros(t0), r], t0, to, float(np.median([len(v) for v in P.values()]))


def weekly():
    P = {t: top(-past(t, 5), big(t, 0), 10) for t in range(S0, N - 1, 5)}; r, to = simulate(D, P, S0, N)
    return ("10 worst of the week, top 100, swapped weekly", "short-term reversal papers"), np.r_[np.zeros(S0), r], S0, to, 10


def connors():
    """RSI(2) below 5 above the 200-day average, top 100; sold above the 5-day average. Ten equal places, idle money in cash."""
    X = pd.DataFrame(TR); d = X.diff(); u, v = (x.ewm(alpha=.5, adjust=False).mean() for x in (d.clip(lower=0), -d.clip(upper=0)))
    R2, A200, A5 = (100 - 100 / (1 + u / v)).to_numpy(), X.rolling(200).mean().to_numpy(), X.rolling(5).mean().to_numpy(); del X, d, u, v
    val, cash, nav, out, tr = {}, 1.0, 1.0, np.zeros(N), 0
    for t in range(S0, N):
        cash *= 1 + CASH[t]; val = {j: x * (1 + D.r0[t, j]) for j, x in val.items()}
        for j in list(val):
            if D.has[t, j] and TR[t, j] > A5[t, j] or t > D.dead[j]:
                x = val.pop(j); tr += x / nav; cash += x * (1 - CHARGE - SLIP[0])
        tot = cash + sum(val.values()); c = [j for j in np.flatnonzero(big(t, 0) & (R2[t] < 5) & (TR[t] > A200[t])) if j not in val]
        for j in sorted(c, key=lambda j: R2[t, j])[:10 - len(val)]:
            x = min(tot / 10, cash); val[j] = x * (1 - CHARGE - SLIP[0]); cash -= x
        tot = cash + sum(val.values()); out[t] = tot / nav - 1; nav = tot
    return ("RSI(2) dips in the 100 most traded", "book: Connors"), out, S0, tr / ((N - S0) / 248), 10


def taxloss():
    P, r, on = {}, N500.copy(), np.zeros(N, bool)
    for y in range(2010, 2027):
        a, z = D.at(f"{y}-03-24"), D.at(f"{y}-06-30"); P[a] = top(-past(a, 248), big(a, 2), 20); P[z] = np.array([], int); on[a + 1:z + 2] = True
    a0 = min(P); q, to = simulate(D, P, a0, N); q = np.r_[np.zeros(a0), q]; r[on] = q[on]; edge = np.flatnonzero(np.diff(on.astype(int)) != 0) + 1; r[edge] -= FEE
    return ("Past-year losers bought late March, sold end June; index otherwise", "tax-loss papers"), r, S0, to + 1, 20


def windows(r, b, s):
    """Yearly return gap in every five-year window starting at a month-end."""
    a, c = np.log1p(r).cumsum(), np.log1p(b).cumsum(); g = []
    for t in ME:
        e = DAYS.searchsorted(DAYS[t] + pd.DateOffset(years=5)) - 1
        if t >= s and DAYS[t] + pd.DateOffset(years=5) <= DAYS[-1] + pd.Timedelta(days=8):
            g.append((DAYS[t], np.exp((a[e] - a[t]) / 5) - np.exp((c[e] - c[t]) / 5)))
    return pd.Series(dict(g), dtype=float)


def job(k):
    return basket(k) if k in BASKETS else {"w": weekly, "c": connors, "t": taxloss}[k]()


if __name__ == "__main__":
    sch = schedule(D, "2009-12-25", "2026-12-20", H); U = np.r_[np.zeros(sch[0]), simulate(D, universe_picks(D, sch), sch[0], N)[0]]
    with Pool(4) as p:
        B = p.map(job, ["c", "w", "t"] + list(BASKETS), chunksize=1)
    R = {k: (r, s, np.nan, np.nan, False) for k, (r, s) in funds().items()} | {k: (r, s, to, n, True) for k, r, s, to, n in B}
    R["Every eligible stock, equal money", "yardstick"] = (U, sch[0], np.nan, np.nan, True)
    rows, keep = [], {}
    for (name, src), (r, s, to, n, stock) in R.items():
        s = max(s, S0); w = windows(r, N500, s); u = windows(r, U, s); a, b = stats(r[s + 1:]), stats(N500[s + 1:]); keep[name] = w
        halves = [stats(r[x])["cagr"] - stats(N500[x])["cagr"] for x in np.array_split(np.arange(s + 1, N), 3)]
        rows.append(dict(strategy=name, source=src, kind="stocks" if stock else "index/fund", start=DAYS[s].date(), windows=len(w), beat_market=(w > 0).mean(), median_gap=w.median(), worst_gap=w.min(), best_gap=w.max(),
            latest_gap=w.iloc[-1] if len(w) else np.nan, beat_universe=(u > 0).mean() if stock else np.nan, median_vs_universe=u.median() if stock else np.nan, cagr=a["cagr"], market=b["cagr"], third1=halves[0], third2=halves[1], third3=halves[2],
            maxdd=a["maxdd"], market_dd=b["maxdd"], turnover=to, names=n))
        if src != "yardstick":
            log_trial("6", name, src, "all", stats(r[s + 1:], N500[s + 1:]), to)
    T = pd.DataFrame(rows).sort_values(["beat_market", "median_gap"], ascending=False); T.to_csv(HERE / "results" / "fiveyear.csv", index=False, float_format="%.4f")
    pd.DataFrame(keep).to_csv(HERE / "results" / "fiveyear_windows.csv", float_format="%.4f")
    pd.to_pickle({k[0]: v[:2] for k, v in R.items()} | {"_N500": N500}, Path(sys.argv[1]) / "fiveyear.pkl")
    pd.set_option("display.width", 260); print(T.drop(columns=["source", "kind"]).assign(strategy=T.strategy.str[:52]).round(3).to_string(index=False))
