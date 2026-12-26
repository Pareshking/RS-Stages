"""Stress the one rule that led the list on every history: next in line for the momentum book.

    python scripts/next_in_line_stress.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early

Buy places A-B by the live momentum score, tightest or highest place first, sell on a weekly close under the 30-week line.
Exploratory: found after the plans in docs/research, so every figure here describes and none proves.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import signal_test as st
import stage_test as sg


def main():
    repo, prices, out, key = sys.argv[1:5]
    out = Path(out)
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    w, sl, lab = sg.Weekly(b), b.sl, b.lab
    bench = st.equal_weight(lab)
    book, _ = lab.run(sl.momentum_rule(lab, keep=90, exit_ema=200), b.month, n=20, cap=.15)
    owned = b.owned()[w.rows]
    place = np.vstack([b.place(i) if i >= lab.start - 70 else np.full(b.px.shape[1], 9999) for i in w.rows]).astype(float)
    # The same idea from fields this site already has: its RS order among members within 20% of the 52-week high.
    near = b.px[w.rows] >= .8 * lab.high(247)[w.rows]
    own = pd.DataFrame(np.where(near & b.live[w.rows], b.g["blend"][w.rows], np.nan)).rank(axis=1, ascending=False).fillna(9999).to_numpy()
    spans = {"nifty_500": {"2010-17": ("2010-01-01", "2017-12-31"), "2018-26": ("2018-01-01", "2026-12-31"), "2010-26": ("2010-01-01", "2026-12-31")},
             "early": {"1999-09": ("1999-01-01", "2009-12-31")}}.get(key, {"TM 21-26": ("2021-11-01", "2026-12-31")})
    rows, curves = [], {"E": bench, "Momentum": book}

    def tell(name, buy, score, n=20, rows_=None, outside=20, **k):
        rule = w.rule(buy, score, "line", outside)
        weeks = w.rows[w.rows >= lab.start - 1]
        weeks = weeks if rows_ is None else weeks[rows_]
        e, x = lab.run(rule, weeks, n=n, cap=3 / n, **k)
        curves[name] = e
        row = {"rule": name}
        for label, (a, z) in spans.items():
            s, m, mo = (bt.span(v, a, z) for v in (e, bench, book))
            both = (.5 * s.pct_change() + .5 * mo.pct_change()).fillna(0).add(1).cumprod()
            row |= {f"{label} year": sl.cagr(s) * 100, "list": sl.cagr(m) * 100, "mom": sl.cagr(mo) * 100,
                    "t": st.newey_west_t((st.monthly(s) - st.monthly(m)).dropna().to_numpy(), 3), "fall": bt.fall(s), "sharpe": bt.sharpe(s),
                    "half": sl.cagr(both) * 100, "half fall": bt.fall(both), "half sharpe": bt.sharpe(both), "mom sharpe": bt.sharpe(mo),
                    "corr": st.monthly(s).corr(st.monthly(mo))}
        rows.append(row | {"trades": x["trades"], "won": x["win"] * 100, "hold": x["hold"], "invested": x["invested"] * 100})
        return list(lab.log)

    yes = (place > 20) & (place <= 90)
    log = tell("21-90, highest place", yes, -place)
    grad = bt.graduation(b, log)
    tell("and never held by momentum", yes & ~owned, -place)
    for a, z in ((21, 40), (21, 60), (31, 90), (41, 90), (61, 120), (91, 150)):
        tell(f"{a}-{z}", (place >= a) & (place <= z), -place)
    tell("30 stocks", yes, -place, n=30)
    tell("every 4th week", yes, -place, rows_=slice(None, None, 4))
    tell("every 4th week, 2 later", yes, -place, rows_=slice(2, None, 4))
    tell("0.5% a side", yes, -place, cost=.005)
    tell("a day late", yes, -place, delay=2)
    tell("1-90 by the same exits", place <= 90, -place, outside=0)
    tell("this site's RS, 21-90", (own > 20) & (own <= 90), -own, outside=0)
    chance = []
    for seed in range(100):
        e, _ = w.run(yes, np.random.default_rng(seed).random(place.shape), "line")
        chance.append([sl.cagr(bt.span(e, *v)) * 100 for v in spans.values()])
    chance = np.percentile(chance, [5, 50, 95], axis=0).round(1)
    pd.DataFrame(rows).round(2).to_csv(out / f"next_{key}.csv", index=False)
    pd.DataFrame(curves).to_csv(out / f"next_curves_{key}.csv")
    print(key, "graduation", grad, "random in 21-90 (5/50/95)", dict(zip(spans, chance.T.tolist())))


if __name__ == "__main__":
    main()
