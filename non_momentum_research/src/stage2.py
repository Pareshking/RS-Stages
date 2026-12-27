"""Mixes of 1-4 factors on Discovery. usage: stage2.py PANEL"""
import itertools, pickle, sys
from multiprocessing import Pool
import numpy as np, pandas as pd
from core import *

PANEL = sys.argv[1]
D = Data(PANEL); lim = D.at(DISCOVERY_END); raw, R = pickle.load(open(Path(PANEL) / "ranks.pkl", "rb"))
T = pd.read_csv(HERE / "results" / "stage1_discovery.csv", index_col=0)
cand = list(T[T["pass"]].index)
ms = [t for t in R if t <= lim]
C = sum(pd.DataFrame({k: R[t][k][D.elig[t]] for k in cand}).corr().fillna(0) for t in ms) / len(ms)
keep, groups = [], {}
for k in cand:                                    # already sorted by t
    g = next((q for q in keep if abs(C.at[k, q]) > 0.7), None)
    if g is None:
        keep.append(k); groups[k] = [k]
    else:
        groups[g].append(k)
keep = keep[:8]
M = ((1, 7), (4, 10)); SCH = {m: schedule(D, "2008-12-25", DISCOVERY_END, m) for m in M}; t0 = SCH[M[0]][0]
B = {m: simulate(D, universe_picks(D, SCH[m]), t0, lim)[0] for m in M}


def score(t, mix):
    X = [R[t][k] for k in mix if np.isfinite(R[t][k]).any()]
    return np.mean(X, axis=0) if X else np.where(D.elig[t], 0.5, np.nan)


def picks(mix, sch, n, buf):
    held, out = set(), {}
    for t in sch:
        out[t] = buffered(score(t, mix), held, n, buf); held = set(out[t].tolist())
    return out


def one(mix):
    rows = []
    for n in (15, 20, 30):
        for m in M:
            r, to = simulate(D, picks(mix, SCH[m], n, 2 * n), t0, lim)
            rows.append((n, m, stats(r, B[m]), to))
    return mix, rows


if __name__ == "__main__":
    print("groups", groups); print("used", keep); print(C.loc[keep, keep].round(2).to_string())
    mixes = [c for k in range(1, 5) for c in itertools.combinations(keep, k)]
    out = []
    with Pool(4) as p:
        for mix, rows in p.imap(one, mixes):
            for n, m, s, to in rows:
                log_trial("2", "+".join(mix), f"n{n} months{m[0]}-{m[1]} buffer{2*n}", "discovery", s, to)
            f = lambda k: np.mean([s[k] for *_, s, _ in rows])
            out.append(dict(mix="+".join(mix), k=len(mix), ir=f("ir"), excess=f("excess"), worst=min(s["excess"] for *_, s, _ in rows), cagr=f("cagr"),
                            sharpe=f("sharpe"), maxdd=min(s["maxdd"] for *_, s, _ in rows), turn=np.mean([x[3] for x in rows])))
    O = pd.DataFrame(out).sort_values("ir", ascending=False); O.to_csv(HERE / "results" / "stage2_discovery.csv", index=False, float_format="%.4f")
    print(len(O), "mixes; universe", {k: round(float(v), 3) for k, v in stats(B[M[0]]).items()})
    print(O.head(20).round(3).to_string(index=False)); print(O[O.k == 1].round(3).to_string(index=False)); print("median", O[["ir", "excess"]].median().round(3).to_dict())
