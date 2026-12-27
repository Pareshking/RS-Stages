"""Construction choices and the hidden-momentum check for the finalists, Discovery only. usage: stage3.py PANEL"""
import pickle, sys
from multiprocessing import Pool
import numpy as np, pandas as pd
from core import *

D = Data(sys.argv[1]); lim = D.at(DISCOVERY_END); raw, R = pickle.load(open(Path(sys.argv[1]) / "ranks.pkl", "rb"))
F = {"F1": ("DCON", "DY", "AC1", "SYNC"), "F2": ("DY", "AGE", "SYNC"), "F3": ("DCON", "AGE", "TAIL", "ZERO")}
H = (1, 7)
SET = {"base 20": {}, **{f"{n} stocks": dict(n=n) for n in (10, 15, 25, 30, 50)}, "no buffer": dict(buf=1), "buffer 2.5x": dict(buf=2.5),
       "quarterly": dict(months=(1, 4, 7, 10)), "yearly Jan": dict(months=(1,)), "yearly Jul": dict(months=(7,)),
       "Feb/Aug": dict(months=(2, 8)), "Mar/Sep": dict(months=(3, 9)), "Apr/Oct": dict(months=(4, 10)), "May/Nov": dict(months=(5, 11)), "Jun/Dec": dict(months=(6, 12)),
       "inverse volatility": dict(iv=1), "double costs": dict(cost=2), "dead stocks lose 100%": dict(loss=1.0), "dead stocks lose 0": dict(loss=0.0),
       "Large only": dict(tier=(0,)), "Mid only": dict(tier=(1,)), "Small only": dict(tier=(2,)), "Micro only": dict(tier=(3,)), "Large+Mid": dict(tier=(0, 1)),
       "low past-year third": dict(mom=0), "middle past-year third": dict(mom=1), "high past-year third": dict(mom=2)}


def score(t, mix):
    X = [R[t][k] for k in mix if np.isfinite(R[t][k]).any()]
    return np.mean(X, axis=0) if X else np.where(D.elig[t], .5, np.nan)


def run(a):
    f, name, s = a
    n, sch = s.get("n", 20), schedule(D, "2008-12-25", DISCOVERY_END, s.get("months", H)); t0 = sch[0]; buf = int(n * s.get("buf", 2))
    held, P, W, U = set(), {}, {}, {}
    for t in sch:
        m = D.elig[t].copy()
        if "tier" in s:
            m &= np.isin(D.tier[t], s["tier"])
        if "mom" in s:
            q = pd.Series(np.where(D.elig[t], raw[t]["MOM"], np.nan)).rank(pct=True).to_numpy(); m &= (q > s["mom"] / 3) & (q <= (s["mom"] + 1) / 3)
        P[t] = buffered(np.where(m, score(t, F[f]), np.nan), held, n, buf); held = set(P[t].tolist()); U[t] = np.flatnonzero(m)
        v = 1 / raw[t]["VOL"][P[t]] if s.get("iv") else np.ones(len(P[t])); W[t] = v / v.sum()
    c = s.get("cost", 1)
    r, to = simulate(D, P, t0, lim, W, c, s.get("loss")); b, _ = simulate(D, U, t0, lim, None, c, s.get("loss"))
    return f, name, stats(r, b), to


if __name__ == "__main__":
    with Pool(4) as p:
        out = p.map(run, [(f, k, s) for f in F for k, s in SET.items()], chunksize=1)
    for f, k, s, to in out:
        log_trial("3", f, k, "discovery", s, to)
    X = pd.DataFrame([dict(f=f, setting=k, **{a: float(b) for a, b in s.items()}, turn=to) for f, k, s, to in out]); X.to_csv(HERE / "results" / "stage3_discovery.csv", index=False, float_format="%.4f")
    print(X.pivot(index="setting", columns="f", values=["excess", "ir", "cagr", "maxdd", "turn"]).loc[list(SET)].round(3).to_string())
    for f, mix in F.items():
        c = [pd.Series(score(t, mix)[D.elig[t]]).corr(pd.Series(raw[t]["MOM"][D.elig[t]]), method="spearman") for t in R if t < lim]; print(f, "rank correlation with 12-month momentum", round(np.nanmean(c), 3))
