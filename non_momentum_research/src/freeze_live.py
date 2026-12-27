"""Freezes the live test's stock lists from the 24 Dec 2026 close. usage: freeze_live.py PANEL OUT"""
import pickle, sys
import numpy as np, pandas as pd
from core import *

D = Data(sys.argv[1], unlock="today's picks for the live test"); O = pickle.load(open(Path(sys.argv[1]) / "lucky.pkl", "rb"))
O = O[(O.worst > 0)].sort_values("score", ascending=False); chosen = []
for r in O.itertuples():                 # best first, sharing at most one signal with any already chosen
    if len(chosen) < 5 and all(len({k for k, _ in r.m} & {k for k, _ in c.m}) <= 1 for c in chosen):
        chosen.append(r)
t = len(D.dates) - 1; raw = factors(D, t); R = ranks(D, t, raw); rows = []
mom = pd.Series(raw["MOM"])
for i, c in enumerate(chosen, 1):
    s = np.mean([R[k] if g > 0 else 1 - R[k] for k, g in c.m], axis=0); p = buffered(s, set(), 20, 20)
    print(f"S{i}", c.mix, "gap by period", round(c.early, 3), round(c.mid, 3), round(c.late, 3), "years won", round(c.years_won, 2), "| link to 12m momentum", round(pd.Series(s).corr(mom, method="spearman"), 2))
    print("   ", " ".join(D.cos[p])); rows += [(f"S{i}", D.cos[j], int(D.tier[t, j]), D.close[t, j]) for j in p]
pd.DataFrame(rows, columns=["strategy", "symbol", "tier", "signal_close"]).to_csv(f"{sys.argv[2]}/picks.csv", index=False)
e = np.flatnonzero(D.elig[t]); pd.DataFrame({"symbol": D.cos[e], "tier": D.tier[t, e]}).to_csv(f"{sys.argv[2]}/universe.csv", index=False)
print(len(e), "stocks in the comparison list")
