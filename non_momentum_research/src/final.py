"""Closing statistics and post-mortem. Selects nothing. usage: final.py PANEL INDEX_PARQUET"""
import itertools, sys
from multiprocessing import Pool
from statistics import NormalDist
import numpy as np, pandas as pd
import core
from core import *

D = Data(sys.argv[1], unlock="post-mortem after the verdict; selects nothing"); N = len(D.dates)
R, RAW = {}, {}
for t in D.month_ends:
    RAW[t] = factors(D, t); R[t] = ranks(D, t, RAW[t])
F = {"F1": ("DCON", "DY", "AC1", "SYNC"), "F2": ("DY", "AGE", "SYNC"), "F3": ("DCON", "AGE", "TAIL", "ZERO")}
sch = schedule(D, "2008-12-25", "2026-12-20", (1, 7)); t0 = sch[0]; lim = D.at(DISCOVERY_END)
KEEP = ["DCON", "DY", "AGE", "TAIL", "ZERO", "AC1", "SYNC"]
MIX = [c for k in range(1, 5) for c in itertools.combinations(KEEP, k)]


def path(mix):
    held, P = set(), {}
    for t in sch:
        P[t] = buffered(np.mean([R[t][k] for k in mix if np.isfinite(R[t][k]).any()], axis=0), held, 20, 40); held = set(P[t].tolist())
    return simulate(D, P, t0, N)[0]


if __name__ == "__main__":
    B = simulate(D, universe_picks(D, sch), t0, N)[0]
    with Pool(4) as p:
        A = np.array(p.map(path, MIX, chunksize=4))
    days = D.dates[t0:]; X = {f: A[MIX.index(tuple(k for k in KEEP if k in m))] for f, m in F.items()}
    ix = pd.read_parquet(sys.argv[2]); ix["date"] = pd.to_datetime(ix.date); I = {}
    for k in ("nifty_50", "nifty_500"):
        q = ix[ix.key == k].drop_duplicates("date").set_index("date"); q = q.reindex(days, method="ffill")
        I[k] = (q.close.pct_change() + q.div_yield.fillna(0) / 100 / 248).fillna(0).to_numpy()
    blocks = {"discovery": days <= DISCOVERY_END, "validation": (days > DISCOVERY_END) & (days <= VALID_END), "lockbox": days > VALID_END, "all": days > days[0]}
    rows = [dict(series=n, **{b: stats(r[m])["cagr"] for b, m in blocks.items()}, maxdd=stats(r)["maxdd"], sharpe=stats(r)["sharpe"])
            for n, r in {"universe": B, **I, **X}.items()]
    print("yearly return by block (continuous run)"); print(pd.DataFrame(rows).round(3).to_string(index=False))
    ntr = len(pd.read_csv(HERE / "results" / "trials.csv")); rng = np.random.default_rng(7); nd = NormalDist()
    tr = pd.read_csv(HERE / "results" / "trials.csv"); sig = (tr[tr.block == "discovery"].ir / 248**.5).std()
    g = 0.5772; e0 = sig * ((1 - g) * nd.inv_cdf(1 - 1 / ntr) + g * nd.inv_cdf(1 - 1 / ntr / np.e))
    for f, r in X.items():
        x = np.log1p(r) - np.log1p(B); n = len(x); L = 63; bs = []
        for _ in range(3000):
            s = rng.integers(0, n, n // L + 1); bs.append(x[((s[:, None] + np.arange(L)) % n).ravel()[:n]].mean() * 248)
        d = r - B; sr = d.mean() / d.std(); z = (d - d.mean()) / d.std(); sk, ku = (z**3).mean(), (z**4).mean()
        dsr = nd.cdf((sr - e0) * (n - 1) ** .5 / (1 - sk * sr + (ku - 1) / 4 * sr**2) ** .5)
        print(f, "gap/yr", round(x.mean() * 248, 3), "90% range", np.round(np.percentile(bs, [5, 95]), 3), "deflated Sharpe of the gap", round(dsr, 3), "trials", ntr)
    # overfitting: pick the best of the 98 on half the blocks, see where it lands on the other half
    G = np.array_split(np.arange(A.shape[1]), 12); E = A - B; below = []
    for c in itertools.combinations(range(12), 6):
        i, o = np.concatenate([G[k] for k in c]), np.concatenate([G[k] for k in range(12) if k not in c])
        s = E[:, i].mean(1) / E[:, i].std(1); q = E[:, o].mean(1) / E[:, o].std(1); below.append((q < q[s.argmax()]).mean() < 0.5)
    print("probability of backtest overfitting", round(np.mean(below), 3))
    ex = {b: np.array([stats(r[m])["cagr"] for r in A]) - stats(B[m])["cagr"] for b, m in blocks.items()}
    print("98 mixes: median gap", {b: round(float(np.median(v)), 3) for b, v in ex.items()}, "share beating universe", {b: round(float((v > 0).mean()), 2) for b, v in ex.items()})
    print("rank correlation of mixes' gap: discovery to validation", round(pd.Series(ex["discovery"]).corr(pd.Series(ex["validation"]), method="spearman"), 2), "to lockbox", round(pd.Series(ex["discovery"]).corr(pd.Series(ex["lockbox"]), method="spearman"), 2))
    out = []
    for k in list(GOOD) + ["MOM"]:
        v = {}
        for t in D.month_ends:
            if t + 127 < N and np.isfinite(RAW[t][k]).sum() > 25:
                m = np.isfinite(RAW[t][k]); y = D.tr[t + 127, m] / D.tr[t + 1, m] - 1; x = RAW[t][k][m] * GOOD.get(k, 1)
                if np.unique(x).size > 1:
                    v.setdefault("discovery" if t + 127 <= lim else "validation" if D.dates[t] < pd.Timestamp("2022-01-01") and D.dates[t] > DISCOVERY_END else "lockbox" if D.dates[t] > VALID_END else "x", []).append(pd.Series(x).corr(pd.Series(y), method="spearman"))
        out.append(dict(f=k, **{b: np.mean(v.get(b, [np.nan])) for b in ("discovery", "validation", "lockbox")}))
    T = pd.DataFrame(out); T.to_csv(HERE / "results" / "factor_decay.csv", index=False, float_format="%.4f"); print(T.round(3).to_string(index=False))
