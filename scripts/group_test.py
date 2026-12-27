"""Sector and industry stages as a gate, and the corrected stage labels. Plan: docs/research/GROUP_TEST_PLAN_2026-12-26.md.

    python scripts/group_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import signal_test as st
import stage_test as sg

GATES = ("none", "stage 2", "just turned", "rs", "breadth", "stage 2 + rs")
ENTRIES = ("stage1 break", "stage2 break", "about to", "place 21-90")
GRID = {"by": ("sector", "industry"), "gate": GATES, "order": ("strength", "tight"), "exit": ("line", "trail")}


def names_of(b, repo, by):
    if b.key == "early":
        p = pd.read_parquet(sys.argv[2] + "/nse_early_full.parquet", columns=["company", by]).dropna()
        return p.drop_duplicates("company", keep="last").set_index("company")[by].to_dict()
    a = pd.read_csv(f"{repo}/data/reference/nse_classification.csv").set_index("Symbol")[by.capitalize()].to_dict()
    return a | pd.read_csv(f"{repo}/data/reference/historical_industries.csv").set_index("NSE_SYMBOL")[by.upper()].to_dict()


def gates(w, names):
    b = w.b
    code, groups = pd.factorize(pd.Series([names.get(c) for c in b.lab.cols]))
    one = np.eye(len(groups))[np.maximum(code, 0)] * (code >= 0)[:, None]
    live = b.live[w.rows]

    def mean(x):
        use = live & np.isfinite(x)
        n = use.astype(float) @ one
        return np.where(n >= 5, (np.where(use, x, 0) @ one) / np.maximum(n, 1), np.nan)

    r = mean(w.close / sg.lag(w.close, 1) - 1)
    index = np.where(np.isfinite(r), np.cumprod(1 + np.nan_to_num(r), 0), np.nan)
    line = w.mean(index, 30)
    up = index > line
    two = up & (line > sg.lag(line, 4))
    turned = up & (pd.DataFrame(np.where(np.isfinite(line), ~up, False).astype(float)).rolling(13).max().to_numpy() > 0)
    rs = pd.DataFrame(index / sg.lag(index, 13)).rank(axis=1, pct=True).to_numpy() >= 2 / 3
    wide = mean(np.where(np.isfinite(w.line), (w.close > w.line).astype(float), np.nan))
    wider = (wide >= .6) & (wide - sg.lag(wide, 10) >= .2)
    out = {"stage 2": two, "just turned": turned, "rs": rs, "breadth": wider, "stage 2 + rs": two & rs}
    return {k: v[:, np.maximum(code, 0)] & (code >= 0) for k, v in out.items()} | {"none": np.ones(live.shape, bool)}


def entries(w):
    b = w.b
    args = (26, .35, .08, "none")
    one, d1 = w.signal("stage1", "break", *args)
    two, d2 = w.signal("stage2", "break", *args)
    r1, d3 = w.signal("stage1", "ready", *args)
    r2, _ = w.signal("stage2", "ready", *args)
    place = np.vstack([b.place(i) if i >= b.lab.start - 70 else np.full(b.px.shape[1], 9999) for i in w.rows]).astype(float)
    return {"stage1 break": (one, -d1), "stage2 break": (two, -d2), "about to": (r1 | r2, -d3), "place 21-90": ((place > 20) & (place <= 90), -place)}


def corrected(stage):
    """Stage 1 and 3 by where the stock came from: after a Stage 2, Stage 3; after a Stage 4, Stage 1."""
    last = pd.DataFrame(np.where(np.isin(stage, (2, 4)), stage, np.nan)).ffill().to_numpy()
    return np.where(np.isin(stage, (1, 3)), np.where(last == 2, 3, np.where(last == 4, 1, 0)), stage)


def labels(b, out):
    lab, old, new, rows = b.lab, b.g["stage"], corrected(b.g["stage"]), []
    strong = b.g["rs"] >= 80
    masks = {f"{n} {k}": s == k for n, s in (("old", old), ("new", new)) for k in (1, 2, 3, 4)}
    masks |= {"new 3, RS 80+": (new == 3) & strong, "new 1, RS 80+": (new == 1) & strong, "new 3, RS under 50": (new == 3) & (b.g["rs"] < 50),
              "new 1, RS 50+": (new == 1) & (b.g["rs"] >= 50), "new 1, above the line": (new == 1) & (b.px > b.g["ma30"])}
    for h in (21, 63, 126):
        at = np.arange(lab.start, len(b.px) - h - 1, 5)
        fwd = b.px[at + 1 + h] / b.px[at + 1] - 1
        base = b.live[at] & np.isfinite(fwd)
        mean, first = np.nanmean(np.where(base, fwd, np.nan), 1), lab.dates[at] < "2018-01-01"
        for name, mask in masks.items():
            m = base & mask[at]
            ex = np.where(m.sum(1) > 0, np.where(m, fwd, 0).sum(1) / np.maximum(m.sum(1), 1), np.nan) - mean
            rows.append({"label": name, "sessions": h, "stocks": m.sum(1).mean(), "excess %": np.nanmean(ex) * 100, "t": st.newey_west_t(ex, h // 5 + 1),
                         "to 2017": np.nanmean(ex[first]) * 100 if first.any() else np.nan, "from 2018": np.nanmean(ex[~first]) * 100 if (~first).any() else np.nan})
    pd.DataFrame(rows).round(2).to_csv(out / f"labels_{b.key}.csv", index=False)


def main():
    repo, prices, out, key = sys.argv[1:5]
    out = Path(out)
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    labels(b, out)
    w, sl = sg.Weekly(b), b.sl
    bench = st.equal_weight(b.lab)
    book, _ = b.lab.run(sl.momentum_rule(b.lab, keep=90, exit_ema=200), b.month, n=20, cap=.15)
    spans = {"nifty_500": {"2010-17": ("2010-01-01", "2017-12-31"), "2018-26": ("2018-01-01", "2026-12-31")},
             "early": {"1999-09": ("1999-01-01", "2009-12-31")}}.get(key, {"TM 21-26": ("2021-11-01", "2026-12-31")})
    gate = {by: gates(w, names_of(b, repo, by)) for by in GRID["by"]}
    rows, curves = [], {"E": bench, "Momentum": book}
    for entry, (buy, tight) in entries(w).items():
        for by, g, order, exit_ in itertools.product(*GRID.values()):
            if g == "none" and by == "industry":
                continue
            e, x = w.run(buy & gate[by][g], w.strength if order == "strength" else tight, exit_)
            row = {"entry": entry, "by": by, "gate": g, "order": order, "exit": exit_}
            curves["|".join(row.values())] = e
            for name, (a, z) in spans.items():
                s, m, k = (bt.span(v, a, z) for v in (e, bench, book))
                both = (.5 * s.pct_change() + .5 * k.pct_change()).fillna(0).add(1).cumprod()
                row |= {f"lead {name}": (sl.cagr(s) - sl.cagr(m)) * 100, f"t {name}": st.newey_west_t((st.monthly(s) - st.monthly(m)).dropna().to_numpy(), 3),
                        f"year {name}": sl.cagr(s) * 100, f"fall {name}": bt.fall(s), f"sharpe {name}": bt.sharpe(s), f"mom {name}": sl.cagr(k) * 100,
                        f"mom fall {name}": bt.fall(k), f"mom sharpe {name}": bt.sharpe(k), f"half {name}": sl.cagr(both) * 100,
                        f"half fall {name}": bt.fall(both), f"half sharpe {name}": bt.sharpe(both)}
            rows.append(row | {"invested": x["invested"] * 100, "trades": x["trades"], "won": x["win"] * 100})
    pd.DataFrame(rows).round(3).to_csv(out / f"group_{key}.csv", index=False)
    pd.DataFrame(curves).to_csv(out / f"group_curves_{key}.csv")


if __name__ == "__main__":
    main()
