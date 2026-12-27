"""Single factors on Discovery. usage: stage1.py PANEL"""
import pickle, sys
import numpy as np, pandas as pd
import core
from core import *

D = Data(sys.argv[1]); lim = D.at(DISCOVERY_END)
cache = Path(sys.argv[1]) / "ranks.pkl"
raw = {int(t): factors(D, t) for t in D.month_ends}
R = {t: ranks(D, t, raw[t]) for t in raw}
pickle.dump((raw, R), open(cache, "wb"))
tr = D.tr.copy()
for j in np.flatnonzero(D.dead < 10**9):
    tr[D.dead[j] + 1:, j] *= 1 - D.loss[j]
months = [t for t in R if t + 127 <= lim]
half = len(months) // 2


def ic(k, sel=None, h=126):
    out = []
    for t in months:
        x = R[t][k] if np.isfinite(raw[t][k]).any() else None
        if x is None:
            out.append(np.nan); continue
        m = D.elig[t] & np.isfinite(raw[t][k]) & (True if sel is None else D.tier[t] == sel)
        y = tr[t + 1 + h] / tr[t + 1] - 1
        out.append(pd.Series(x[m]).corr(pd.Series(y[m]), method="spearman") if m.sum() >= 25 and np.unique(x[m]).size > 1 else np.nan)
    return np.array(out)


sched = schedule(D, "2008-12-25", DISCOVERY_END, (1, 7)); start = sched[0]
bench, bt = simulate(D, universe_picks(D, sched), start, lim)
sb = stats(bench); print("universe", {k: round(v, 3) for k, v in sb.items()}, "turnover", round(bt, 2), "from", D.dates[start].date())
rows = []
for k in GOOD:
    x = ic(k, h=21 if k == "SEAS" else 126); a = np.isfinite(x)
    if a.sum() < 24:
        print("too little history", k, a.sum()); continue
    tiers = [np.nanmean(ic(k, s, 21 if k == "SEAS" else 126)) for s in range(4)]
    v = x[a]; h1, h2 = v[:len(v) // 2].mean(), v[len(v) // 2:].mean()
    q = []
    for part in range(5):
        pk = {}
        for t in sched:
            s = np.where(D.elig[t] & np.isfinite(raw[t][k]), R[t][k], np.nan); n = np.isfinite(s).sum()
            o = np.argsort(-np.nan_to_num(s, nan=-1), kind="stable")[:n]
            pk[t] = o[n * part // 5:n * (part + 1) // 5]
        if part in (0, 4):
            r, to = simulate(D, pk, start, lim)
            s_ = stats(r, bench); q.append((s_, to)); 
            if part == 0:
                log_trial("1", k, "top fifth half-yearly", "discovery", s_, to)
    rows.append(dict(f=k, ic=np.nanmean(x), t=newey_west_t(x, 6 if k != "SEAS" else 1), h1=h1, h2=h2, **{f"T{i}": tiers[i] for i in range(4)},
                     top=q[0][0]["excess"], bottom=q[1][0]["excess"], topvol=q[0][0]["vol"], topdd=q[0][0]["maxdd"], turn=q[0][1]))
T = pd.DataFrame(rows).set_index("f")
T["pass"] = (T.t >= 2) & (T.h1 > 0) & (T.h2 > 0) & (T.top > 0) & ((T[["T0", "T1", "T2", "T3"]] > 0).sum(axis=1) >= 3)
T = T.sort_values("t", ascending=False); T.to_csv(HERE / "results" / "stage1_discovery.csv", float_format="%.4f")
print(T.round(3).to_string())
