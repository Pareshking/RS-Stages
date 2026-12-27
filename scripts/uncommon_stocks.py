"""Are stocks that only ONE strategy likes better than those several like? Next-month return of every group, on the same dates.

    python scripts/uncommon_stocks.py PARESH_REPO PRICE_DIR LIST OUT_CSV
"""
from __future__ import annotations

import common_stocks as c
import numpy as np
import pandas as pd

lab, week, m = c.lab, c.week, c.m


def exactly(top, n, lists=None, only=None):
    """In the top `top` of exactly n lists; `only`: in that one list and no other."""
    def pick(i, held):
        yes = c.ranks(i) <= top
        q = yes.sum(0) == n
        return list(np.flatnonzero(q & yes[only] if only is not None else q))
    return pick


if __name__ == "__main__":
    T = []
    for top in (20, 30, 50):
        for n in (1, 2, 3, 4):
            T.append(c.line("exactly", f"in exactly {n} of 4 top {top}s", 1, lambda early: exactly(top, n)))
        for k in range(4):
            T.append(c.line("only", f"only in {c.NAMES[k]} top {top}", 1, lambda early: exactly(top, 1, only=k)))
    T = pd.DataFrame(T).drop(columns=["kind", "keep"])
    T.to_csv(m.out, index=False, float_format="%.2f")
    pd.set_option("display.width", 250)
    print(m.key)
    print(T.round(1).to_string(index=False))
