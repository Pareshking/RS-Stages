"""The frozen finalists on a later block. usage: judge.py PANEL validation | judge.py PANEL lockbox F1 [F2 ..]"""
import sys
import numpy as np, pandas as pd
from core import *

panel, block, only = sys.argv[1], sys.argv[2], sys.argv[3:]
F = {"F1": ("DCON", "DY", "AC1", "SYNC"), "F2": ("DY", "AGE", "SYNC"), "F3": ("DCON", "AGE", "TAIL", "ZERO")}
D = Data(panel, unlock="final test of " + ", ".join(only) if block == "lockbox" else None)
a, z = {"validation": ("2018-12-25", "2022-06-30"), "lockbox": ("2022-06-25", "2026-12-31")}[block]


def score(t, r, mix):
    return np.mean([r[k] for k in mix if np.isfinite(r[k]).any()], axis=0)


sch = schedule(D, a, z, (1, 7)); end = min(D.at(z) + 1, len(D.dates)); R = {t: ranks(D, t, factors(D, t)) for t in sch}
B, bt = simulate(D, universe_picks(D, sch), sch[0], end)
print(block, D.dates[sch[0]].date(), "to", D.dates[end - 1].date(), "universe", {k: round(float(v), 3) for k, v in stats(B).items()})
yr = D.dates[sch[0]:end].year; keep = {"universe": B}
for f in only or F:
    held, P = set(), {}
    for t in sch:
        P[t] = buffered(score(t, R[t], F[f]), held, 20, 40); held = set(P[t].tolist())
    r, to = simulate(D, P, sch[0], end); s = stats(r, B); log_trial("4" if block == "validation" else "5", f, "frozen", block, s, to); keep[f] = r
    print(f, {k: round(float(v), 3) for k, v in s.items()}, "turnover", round(to, 2))
    if block == "lockbox":
        pd.DataFrame([(D.dates[t].date(), D.cos[j]) for t in sch for j in P[t]], columns=["date", "stock"]).to_csv(HERE / "results" / f"{f}_{block}_holdings.csv", index=False)
X = pd.DataFrame(keep, index=D.dates[sch[0]:end]); X.to_csv(HERE / "results" / f"{block}_daily.csv", float_format="%.6f")
print(((1 + X).groupby(yr).prod() - 1).round(3).to_string())
