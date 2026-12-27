"""The 4S score (momentumpower.in), rebuilt from its public description, against this site's and Paresh's rules.

    python scripts/compare_4s.py PARESH_REPO PRICE_DIR LIST

4S = 52-week return x efficiency ratio (net move over the sum of weekly moves), on Friday closes. Read-only research.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
import signal_test as st

PUBLISHED = dict(CUPID=4.7211, STLTECH=2.8181, MTARTECH=1.4500, HFCL=1.3863, ATHERENERG=1.2365, WELCORP=1.1007, SANSERA=1.0355,
                 SKYGOLD=.7968, CPPLUS=.7768, TDPOWERSYS=.7552, DIACABS=.7245, AVALON=.7035, RRKABEL=.6703, GRWRHITECH=.6467,
                 LAURUSLABS=.6193, AETHER=.5766, SHILPAMED=.5445, MCX=.4842, APARINDS=.4743, TMB=.4289, KIRLOSENG=.4266, INOXINDIA=.4040)


def score(lab):
    """4S on each week's last session (rows of `week`), NaN elsewhere."""
    d = pd.Series(np.arange(len(lab.dates)), lab.dates)
    week = d.groupby(lab.dates.to_period("W-FRI")).last().to_numpy()
    p = pd.DataFrame(np.where(np.arange(len(lab.dates))[:, None] >= np.where(lab.fresh.any(0), lab.fresh.argmax(0), 10**9), lab.px, np.nan)[week])
    move = p - p.shift(52)
    eff = move.abs() / p.diff().abs().rolling(52, min_periods=52).sum()
    out = np.full(lab.px.shape, np.nan)
    out[week] = (p / p.shift(52) - 1).mul(eff).clip(lower=0).to_numpy()
    return out, week


def top(lab, s, n=20, floor=.15, stay=20, bull=None):
    """Hold what stays in the top `stay` and at or above the floor; buy from the top when the market filter allows."""
    def signal(i, held):
        x = np.where(lab.member[i] & (lab.silent[i] <= 5) & (s[i] >= floor), s[i], -np.inf)
        order = [int(j) for j in np.argsort(-x, kind="stable") if np.isfinite(x[j])]
        return {j for j in order[:stay] if j in held}, order[:n] if bull is None or bull[i] else []
    return signal


def main() -> None:
    repo, prices, key = sys.argv[1:4]
    sl, lab = st.load_lab(repo, prices, key)
    s, week = score(lab)
    at = lab.dates.searchsorted(pd.Timestamp("2026-08-28"))
    got = pd.Series({k: s[at, lab.cols.get_loc(k)] if k in lab.cols else np.nan for k in PUBLISHED})
    pub = pd.Series(PUBLISHED)
    print("score check:", got.notna().sum(), "stocks, median error", f"{((got / pub - 1).abs()).median():.1%}, worst {((got / pub - 1).abs()).max():.1%}, rank link {got.corr(pub, method='spearman'):.3f}")
    ix = pd.read_parquet(f"{repo}/data/nse_indices_history.parquet")
    ix = ix[ix.key == "nifty_500"].assign(date=lambda f: pd.to_datetime(f.date)).drop_duplicates("date").set_index("date").close
    n5 = ix.reindex(lab.dates).ffill()
    if key == "nifty_500":       # before Feb 2012 no index file: use the equal-weighted list for the filter only
        ew = st.equal_weight(lab).reindex(lab.dates).ffill()
        first = n5.first_valid_index()
        n5 = n5.fillna(ew / ew[first] * n5[first])
    bull = (n5 > n5.ewm(span=50, adjust=False).mean()).to_numpy()
    g = st.signals(lab, *st.adjusted_bars(lab, prices))
    ours, month = st.rules(sl, lab, g), sl.review_rows(lab)
    wk = week[week >= lab.start - 1]
    books = {"4S top 20, weekly": (top(lab, s), wk), "4S top 20, weekly, market filter": (top(lab, s, bull=bull), wk),
             "4S hold while 0.15+, weekly": (top(lab, s, stay=10**6), wk), "4S hold while 0.15+, weekly, market filter": (top(lab, s, stay=10**6, bull=bull), wk),
             "Site: highest RS in Stage 2, monthly": (ours["2 Highest RS in Stage 2"], month),
             "Paresh: old rule (top 40, 50 EMA), monthly": (sl.momentum_rule(lab), month),
             "Paresh: January rule (top 90, 200 EMA), monthly": (ours["L Sell later"], month)}
    bench = st.equal_weight(lab)
    rows, curve = {}, {}
    for name, (rule, rv) in books.items():
        e, x = lab.run(rule, rv, n=20, cap=.15)
        d = st.describe(sl, e, bench, x)
        tax = sl.cagr(lab.run(rule, rv, n=20, cap=.15, tax=True)[0]) * 100
        half = sl.cagr(lab.run(rule, rv, n=20, cap=.15, cost=.004)[0]) * 100
        curve[name] = e
        rows[name] = {"a year": d["a year %"], "after tax": tax, "at 0.4% a side": half, "worst fall": d["worst fall %"], "t": d["t"],
                      "lead 10-17": d["lead 2010-17 %"], "lead 18-26": d["lead 2018-26 %"], "trades/yr": x["trades"] / ((len(e) - 1) / 248), "won": d["won %"], "invested": d["invested %"]}
    b = st.describe(sl, bench, bench)
    rows["All members, equal weight"] = {"a year": b["a year %"], "worst fall": b["worst fall %"]}
    span = n5[lab.dates[lab.start - 1]:]
    if ix.index[0] <= span.index[0]:
        rows["Nifty 500 (price)"] = {"a year": sl.cagr(span) * 100, "worst fall": (span / span.cummax() - 1).min() * 100}
    pd.set_option("display.width", 220)
    print(key, lab.dates[lab.start - 1].date(), "to", lab.dates[-1].date())
    print(pd.DataFrame(rows).T.round(1).to_string())
    C = pd.DataFrame(curve | {"All members": bench})
    print("by year %"); print(((C.resample("YE").last() / C.resample("YE").last().shift(1).fillna(1) - 1) * 100).round(0).T.set_axis([str(y) for y in sorted(set(C.index.year))], axis=1).to_string())
    m = C.resample("ME").last().pct_change().dropna()
    print("monthly link to 4S top 20:", m.corr().iloc[0].round(2).to_dict())
    r5 = {}
    for k in C:
        q = C[k].resample("ME").last(); w, u = (q / q.shift(60)) ** .2 - 1, (C["All members"].resample("ME").last() / C["All members"].resample("ME").last().shift(60)) ** .2 - 1
        if w.notna().any():
            r5[k] = {"5-year blocks ahead of all members": round((w > u).sum() / w.notna().sum(), 2), "median a year": round(w.median() * 100, 1), "worst": round(w.min() * 100, 1)}
    if r5:
        print(pd.DataFrame(r5).T.to_string())
    a, z = (lab.dates.searchsorted(pd.Timestamp(x)) for x in ("2026-03-27", "2026-08-27"))
    print("their window", lab.dates[a].date(), lab.dates[z].date(), "index", round((n5.iloc[z] / n5.iloc[a] - 1) * 100, 1), "all members", round((bench.iloc[bench.index.get_loc(lab.dates[z])] / bench[lab.dates[a]] - 1) * 100, 1))
    start = lab.start
    for name, (rule, rv) in books.items():
        out = []
        for delay in (0, 1):       # started from cash on 27 Mar, as they did
            lab.start = a + delay
            e, _ = lab.run(rule, np.r_[rv, a], n=20, cap=.15, delay=delay)
            v = e.to_numpy()[-(len(lab.dates) - a - delay + 1):]
            e = pd.Series(v, lab.dates[a + delay - 1:])
            out += [round((e[lab.dates[z]] - 1) * 100, 1), round((e.iloc[-1] / e[lab.dates[z]] - 1) * 100, 1)]
        print(f"   {name:50s} same close {out[0]:6.1f}  next close {out[2]:6.1f} | since 27 Aug (to 24 Dec) {out[3]:6.1f}")
    lab.start = start
    i = week[-1]
    print("4S top 20 on", lab.dates[i].date(), [f"{lab.cols[j]} {s[i, j]:.2f}" for j in top(lab, s)(i, set())[1]])
    print("site top 20", [lab.cols[j] for j in ours["2 Highest RS in Stage 2"](len(lab.dates) - 1, set())[1][:20]])
    print("Paresh top 20", [lab.cols[j] for j in ours["L Sell later"](len(lab.dates) - 1, set())[1][:20]])


if __name__ == "__main__":
    main()
