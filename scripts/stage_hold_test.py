"""Hold textbook Stage 1 breakouts for a year: the follow-up in docs/research/STAGE_TEST_PLAN_2026-12-26.md.

    python scripts/stage_hold_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import signal_test as st
import stage_test as sg

HOLD = 252


def rule(w, buy, score, stop=None, low=None):
    b, at = w.b, {int(r): n for n, r in enumerate(w.rows)}

    def signal(i, held):
        n, stay = at[int(i)], b.lab.silent[i] <= 5
        for j in held:
            t0 = max(t for t, names in b.lab.bought.items() if j in names)
            if stop:
                stay[j] &= b.px[i, j] >= (1 - stop) * b.px[t0:i + 1, j].max()
            if low is not None:
                stay[j] &= b.px[i, j] >= low[max(n - (i - t0) // 5 - 1, 0), j]
        ok = b.live[i] & buy[n] & (b.place(i) > 20) & np.isfinite(score[n])
        order = np.argsort(-np.where(ok, score[n], -np.inf), kind="stable")[:ok.sum()]
        return {j for j in held if stay[j]}, [int(j) for j in order]
    return signal


def filled(b, e, x_invested, bench):
    """The account with its idle cash in the list instead (x_invested: share in stocks at each close)."""
    r, m = e.pct_change().fillna(0), bench.reindex(e.index).pct_change().fillna(0)
    return (1 + r + (1 - x_invested.shift(1).fillna(0)) * m).cumprod()


def main():
    repo, prices, out, key = sys.argv[1:5]
    out = Path(out)
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    w, sl, lab = sg.Weekly(b), b.sl, b.lab
    weeks = w.rows[w.rows >= lab.start - 1]
    bench = st.equal_weight(lab)
    book, _ = lab.run(sl.momentum_rule(lab, keep=90, exit_ema=200), b.month, n=20, cap=.15)
    spans = {"nifty_500": [("2010-17", "2010-01-01", "2017-12-31"), ("2018-26", "2018-01-01", "2026-12-31"), ("2010-26", "2010-01-01", "2026-12-31")],
             "early": [("1999-09", "1999-01-01", "2009-12-31")]}.get(key, [("TM 2021-26", "2021-11-01", "2026-12-31")])
    low26 = w.most(w.close, 26, "min")

    def go(p, **k):
        buy, score = w.made("stage1", "break", p)
        e, x = lab.run(rule(w, buy, score, **k), weeks, n=20, cap=.15, max_hold=HOLD)
        held = pd.Series(0.0, e.index)                                   # share invested, rebuilt from the trades
        closed = {(j, a): z for j, a, z, _ in lab.log}
        count = np.zeros(len(lab.dates))
        for a, names in lab.bought.items():
            for j in names:
                count[a:closed.get((j, a), len(count))] += 1
        held[:] = np.minimum(count[lab.dates.get_indexer(e.index)] / 20, 1)
        return e, x, held

    base = sg.BOOK
    runs = {"main": go(base), "and base low": go(base, low=low26), "and 25% trail": go(base, stop=.25), "and 35% trail": go(base, stop=.35)}
    curves = {n: r[0] for n, r in runs.items()}
    curves["main, idle in the list"] = filled(b, runs["main"][0], runs["main"][2], bench)
    above = np.nan_to_num(w.close > w.line).astype(bool)
    chance = [lab.run(rule(w, above, np.random.default_rng(s).random(above.shape)), weeks, n=20, cap=.15, max_hold=HOLD)[0] for s in range(100)]
    rows = []
    for label, a, z in spans:
        m, mom = bt.span(bench, a, z), bt.span(book, a, z)
        rc = np.array([sl.cagr(bt.span(c, a, z)) * 100 for c in chance])
        for name, e in curves.items():
            s = bt.span(e, a, z)
            both = (.5 * s.pct_change() + .5 * mom.pct_change()).fillna(0).add(1).cumprod()
            x = runs.get(name, runs["main"])[1]
            rows.append({"years": label, "rule": name, "a year": sl.cagr(s) * 100, "list": sl.cagr(m) * 100, "random 50": np.median(rc),
                         "random 95": np.percentile(rc, 95), "beats random %": (rc < sl.cagr(s) * 100).mean() * 100,
                         "t": st.newey_west_t((st.monthly(s) - st.monthly(m)).dropna().to_numpy(), 3), "fall": bt.fall(s), "sharpe": bt.sharpe(s),
                         "momentum": sl.cagr(mom) * 100, "mom fall": bt.fall(mom), "mom sharpe": bt.sharpe(mom), "half": sl.cagr(both) * 100,
                         "half fall": bt.fall(both), "half sharpe": bt.sharpe(both), "corr": st.monthly(s).corr(st.monthly(mom)),
                         "trades": x["trades"], "won": x["win"] * 100, "invested": x["invested"] * 100})
    pd.DataFrame(rows).round(2).to_csv(out / f"hold_{key}.csv", index=False)
    near = []
    for wk, deep, flat in itertools.product(*(sg.GRID[k] for k in ("weeks", "deep", "flat"))):
        e, x, _ = go(base | {"weeks": wk, "deep": deep, "flat": flat})
        near.append({"what": f"{wk}w {deep} {flat}"} | {lab_: (sl.cagr(bt.span(e, a, z)) - sl.cagr(bt.span(bench, a, z))) * 100 for lab_, a, z in spans}
                    | {"trades": x["trades"], "invested": x["invested"]})
    for c in ("none", "volume", "rs"):
        e, x, _ = go(base | {"confirm": c})
        near.append({"what": f"confirm {c}"} | {lab_: (sl.cagr(bt.span(e, a, z)) - sl.cagr(bt.span(bench, a, z))) * 100 for lab_, a, z in spans}
                    | {"trades": x["trades"], "invested": x["invested"]})
    pd.DataFrame(near).round(2).to_csv(out / f"hold_near_{key}.csv", index=False)
    pd.DataFrame(curves | {"E": bench, "Momentum": book}).to_csv(out / f"hold_curves_{key}.csv")


if __name__ == "__main__":
    main()
