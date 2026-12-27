"""Widest search: every single signal and pair, either direction, plus triples of the best pairs. All history is used, so the
winners are LUCKY BY CONSTRUCTION; they only earn a live test. usage: lucky.py PANEL"""
import itertools, pickle, sys
from multiprocessing import Pool
import numpy as np, pandas as pd
from core import *

D = Data(sys.argv[1], unlock="choosing strategies for the live test; no historical claim is made from it")
N = len(D.dates)
MOMENTUM_LIKE = {("REV1", -1), ("REV3", -1), ("REV5", -1)}        # flipped reversal is momentum: barred
SIG = [(k, s) for k in GOOD for s in (1, -1) if (k, s) not in MOMENTUM_LIKE and k != "SEAS"]
SCH = {m: schedule(D, "2008-12-25", "2026-06-15", (m,)) for m in (1, 7)}
SCH[7] = [t for t in SCH[7] if t not in SCH[1][:1]]
TS = sorted(set(SCH[1]) | set(SCH[7]))
R = {t: ranks(D, t, factors(D, t)) for t in TS}
B = {m: simulate(D, universe_picks(D, SCH[m]), SCH[m][0], N)[0] for m in SCH}
CUT = [pd.Timestamp("2009-01-01"), DISCOVERY_END, VALID_END, pd.Timestamp("2027-01-01")]


def val(t, k, s):
    v = R[t][k]
    return None if not np.isfinite(v).any() else (v if s > 0 else 1 - v)


def pick(mix, t, n=20):
    X = [x for x in (val(t, *q) for q in mix) if x is not None]
    return buffered(np.mean(X, axis=0) if X else np.where(D.elig[t], .5, np.nan), set(), n, n)


def one(mix):
    g, w = np.zeros((2, 3)), []
    for i, m in enumerate(SCH):
        P = {t: pick(mix, t) for t in SCH[m]}
        r, _ = simulate(D, P, SCH[m][0], N); d = D.dates[SCH[m][0]:]
        for b in range(3):
            q = (d > CUT[b]) & (d <= CUT[b + 1]); g[i, b] = stats(r[q])["cagr"] - stats(B[m][q])["cagr"]
        e, eb = pd.Series(r, d), pd.Series(B[m], d); y = (1 + e).groupby(d.year).prod() - (1 + eb).groupby(d.year).prod(); w.append((y > 0).mean())
    return dict(mix="+".join(("" if s > 0 else "-") + k for k, s in mix), early=g[:, 0].mean(), mid=g[:, 1].mean(), late=g[:, 2].mean(), worst=g.min(), years_won=np.mean(w))


if __name__ == "__main__":
    singles = [(s,) for s in SIG]; pairs = [p for p in itertools.combinations(SIG, 2) if p[0][0] != p[1][0]]
    with Pool(4) as p:
        O = pd.DataFrame(p.map(one, singles + pairs, chunksize=16)); O["m"] = singles + pairs
        O["score"] = O[["early", "mid", "late"]].min(axis=1)
        top = O.sort_values("score", ascending=False).head(40).m; tri = {tuple(sorted(set(a) | {s})) for a in top for s in SIG if s[0] not in {x[0] for x in a} and len(a) == 2}
        T = pd.DataFrame(p.map(one, list(tri), chunksize=16)); T["m"] = list(tri); T["score"] = T[["early", "mid", "late"]].min(axis=1)
    O = pd.concat([O, T]).sort_values("score", ascending=False)
    pickle.dump(O, open(Path(sys.argv[1]) / "lucky.pkl", "wb"))
    print(len(O), "tried; beat the universe in all three periods:", int((O.score > 0).sum())); print(O.drop(columns="m").head(30).round(3).to_string(index=False))
    t = len(D.dates) - 1; print("last session", D.dates[t].date(), "eligible", int(D.elig[t].sum()))
