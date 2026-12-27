"""Every strategy with and without the Nifty 100. Plan and results: docs/research/NO_LARGE_CAPS_TEST_2026-12-27.md.

    python scripts/no_large_caps.py PARESH_REPO PRICE_DIR LIST OUT_CSV
"""
import json
import sys
from multiprocessing import Pool

import improve_4s as im
import numpy as np
import pandas as pd

lab, repo = im.lab, sys.argv[1]
H = json.load(open(f"{repo}/data/membership_history.json"))["indices"]
FULL = lab.member.copy()
BIG = np.zeros_like(FULL)
col = {c: i for i, c in enumerate(lab.cols)}
for k in ("nifty_50", "nifty_next_50"):
    inside, changes, n = set(H[k]["baseline"]["symbols"]), sorted(H[k]["changes"], key=lambda c: c["date"]), 0
    for i in range(lab.start - 30, len(lab.dates)):
        while n < len(changes) and pd.Timestamp(changes[n]["date"]) <= lab.dates[i]:
            inside = (inside - set(changes[n]["removed"])) | set(changes[n]["added"])
            n += 1
        BIG[i, [col[s] for s in inside if s in col]] = True
JOBS = [(s, h) for s, h in [("4S", "monthly, sell below 90 or trend break"), ("4S", "weekly, top 20"), ("52-week return", "monthly, sell below 90 or trend break"),
                            ("Site RS", "monthly, sell below 90 or trend break"), ("Paresh score", "monthly, sell below 90 or trend break")]]


def one(job):
    (s, h), small, early = job
    lab.member[:] = FULL & ~BIG if small else FULL
    e, x = lab.run(*im.book(s, h, False, early), n=20, cap=.15)
    held = [BIG[a, j] for a, js in lab.bought.items() for j in js]
    dear = lab.run(*im.book(s, h, False, early), n=20, cap=.15, cost=.004)[0]
    return dict(rule=f"{'Surge' if s == '4S' else s}, {h[:7].strip(', ')}", small=small, week=early, a_year=im.sl.cagr(e) * 100, fall=(e / e.cummax() - 1).min() * 100, dear=im.sl.cagr(dear) * 100, large_bought=np.mean(held) * 100)


if __name__ == "__main__":
    print("large companies per day", BIG[lab.start:].sum(1).min(), BIG[lab.start:].sum(1).max(), "of them in the list", (BIG & FULL)[lab.start:].sum(1).mean().round(1))
    with Pool(2) as p:
        T = pd.DataFrame(p.map(one, [(j, b, w) for j in JOBS for b in (False, True) for w in range(4)], chunksize=2))
    for b in (False, True):
        lab.member[:] = FULL & ~BIG if b else FULL
        e = im.st.equal_weight(lab)
        T.loc[len(T)] = dict(rule="All stocks equally", small=b, week=0, a_year=im.sl.cagr(e) * 100, fall=(e / e.cummax() - 1).min() * 100, dear=np.nan, large_bought=np.nan)
    T.to_csv(sys.argv[4], index=False)
    A = T.groupby(["rule", "small"], sort=False)[["a_year", "fall", "dear", "large_bought"]].mean().unstack("small")
    w = T.pivot_table(index=["rule", "week"], columns="small", values="a_year")
    print(sys.argv[3], "\n", A.round(1).to_string(), "\nweeks better without:", (w[True] > w[False]).groupby("rule").sum().to_dict())
