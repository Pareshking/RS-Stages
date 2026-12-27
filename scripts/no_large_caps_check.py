"""Is the gain from leaving out the Nifty 100 real? By period, against removing 100 random members, and what the large ones earned.

    python scripts/no_large_caps_check.py PARESH_REPO PRICE_DIR LIST OUT_CSV
"""
import sys
from multiprocessing import Pool

import no_large_caps as nl
import numpy as np
import pandas as pd

lab, im = nl.lab, nl.im
RULE = ("4S", "monthly, sell below 90 or trend break")
PERIODS = [("2010", "2013"), ("2014", "2017"), ("2018", "2021"), ("2022", "2026")]


def curve(member, early):
    lab.member[:] = member
    return lab.run(*im.book(*RULE, False, early), n=20, cap=.15)[0]


def luck(seed):
    """Remove 100 random companies, the same ones throughout, from the ones that are not large."""
    who = np.random.default_rng(seed).permutation(np.flatnonzero(nl.FULL.any(0)))
    share = 100 / nl.FULL[lab.start:].sum(1).mean()
    out = np.zeros(nl.FULL.shape[1], bool)
    out[who[:int(share * len(who))]] = True
    return im.sl.cagr(curve(nl.FULL & ~out, seed % 4)) * 100 - im.sl.cagr(curve(nl.FULL, seed % 4)) * 100


def large(early):
    """Average result of the large and the other stocks bought, and the gain by period."""
    curve(nl.FULL, early)
    t = pd.DataFrame(lab.log, columns=["j", "a", "z", "r"])
    big = nl.BIG[t.a, t.j]
    full, small = curve(nl.FULL, early), curve(nl.FULL & ~nl.BIG, early)
    part = lambda e, a, z: im.sl.cagr(e.loc[a:z]) * 100 if len(e.loc[a:z]) > 250 else np.nan  # noqa: E731
    return dict(n_large=big.sum(), large=t.r[big].mean() * 100, others=t.r[~big].mean() * 100, t=(t.r[~big].mean() - t.r[big].mean()) / np.sqrt(t.r[~big].var() / (~big).sum() + t.r[big].var() / big.sum()),
                **{f"{a}-{z}": part(small, a, z) - part(full, a, z) for a, z in PERIODS})


if __name__ == "__main__":
    with Pool(2) as p:
        a = pd.DataFrame(p.map(large, range(4), chunksize=1))
        r = np.array(p.map(luck, range(24), chunksize=2))
    print(sys.argv[3], "\n", a.round(1).to_string(), "\n", a.mean().round(1).to_dict())
    print("random 100 removed: average", r.mean().round(1), "low/high", r.min().round(1), r.max().round(1), "share with a larger gain", (r > (im.sl.cagr(curve(nl.FULL & ~nl.BIG, 0)) - im.sl.cagr(curve(nl.FULL, 0))) * 100).mean())
