"""Old formulas against corrected ones. Plan: docs/research/FORMULA_AUDIT_PLAN_2026-12-27.md.

    python scripts/formula_audit_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import group_test as gt
import signal_test as st

NAMES = ("BUY★", "BUY", "HOLD", "WAIT", "WATCH★", "WATCH", "REDUCE", "SELL", "AVOID")


def ud_ratio(b, n):
    v, move = np.nan_to_num(b.volume), np.vstack([np.full(b.px.shape[1], np.nan), np.diff(b.px, axis=0)])
    up, down = (pd.DataFrame(np.where(m, v, 0)).rolling(n).sum().to_numpy() for m in (move > 0, move < 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(down > 0, up / down, np.where(up > 0, np.inf, np.nan))


def main():
    repo, prices, out, key = sys.argv[1:5]
    out = Path(out)
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    g, px, lab, sl = b.g, b.px, b.lab, b.sl
    stage, rs = gt.corrected(g["stage"]), g["rs"]
    pivot = b.shift(pd.DataFrame(b.high).rolling(50, min_periods=50).max().to_numpy(), 1)
    s2, loud = stage == 2, np.nan_to_num(g["ratio"]) > 1.5
    brk = s2 & (px > pivot) & loud
    # The pivot of the first break in the last ten sessions.
    first = brk & ~(b.shift(pd.DataFrame(brk.astype(float)).rolling(10, min_periods=1).max().to_numpy(), 1) > 0)
    broke = pd.DataFrame(np.where(first, pivot, np.nan)).ffill(limit=9).to_numpy()
    recent = s2 & (px > broke) & (px <= 1.05 * broke)
    chased = s2 & (px > 1.05 * broke)
    ud50, ud20 = ud_ratio(b, 50), g["ud"]
    lead = s2 & (rs >= 80)
    blocks = [(b.shift(b.roll(b.high, 10, "max"), 10 * k) - b.shift(b.roll(b.low, 10, "min"), 10 * k)) / b.shift(b.roll(px, 10, "mean"), 10 * k)
              for k in (4, 3, 2, 1, 0)]
    fewer = sum((y < x).astype(int) for x, y in zip(blocks, blocks[1:]))
    dry = b.roll(b.volume, 10, "mean") / b.shift(b.roll(b.volume, 50, "mean"), 10)
    depth = 1 - b.roll(b.low, 50, "min") / b.roll(b.high, 50, "max")
    vcp = s2 & (blocks[-1] / blocks[0] <= .6) & (dry <= .8) & (fewer >= 2) & (depth <= .35)
    ma10 = b.roll(px, 49, "mean")
    ready = sum(x.astype(int) for x in (b.shift(np.zeros_like(px), 0) + (g["ma30"] / b.shift(g["ma30"], 10) - 1) >= -.001, rs >= 50,
                                        blocks[-1] / blocks[0] <= .7, dry <= .9, px > ma10))
    masks = {"breakout, old": g["breakout"], "breakout, new": brk, "breakout old, RS 80+": g["breakout"] & (rs >= 80), "breakout new, RS 80+": brk & (rs >= 80),
             "in buy range, RS 80+": recent & (rs >= 80), "past buy range, RS 80+": chased & (rs >= 80),
             "leader (Stage 2, RS 80+)": lead, "leader above 50-day": lead & ~g["below50"], "leader under 50-day": lead & g["below50"],
             "leader, over 20% extended": lead & g["extended"], "leader, not extended": lead & ~g["extended"],
             "leader, U/D 20 under 0.7": lead & (ud20 < .7), "leader, U/D 50 under 0.7": lead & (ud50 < .7),
             "Stage 2, U/D 20 under 0.7": s2 & (ud20 < .7), "Stage 2, U/D 50 under 0.7": s2 & (ud50 < .7),
             "leader, U/D 20 over 1.3": lead & (ud20 > 1.3), "leader, U/D 50 over 1.3": lead & (ud50 > 1.3),
             "Stage 3, RS 80+": (stage == 3) & (rs >= 80), "Stage 3, RS 50-79": (stage == 3) & (rs >= 50) & (rs < 80), "Stage 3, RS under 50": (stage == 3) & (rs < 50),
             "Stage 1, RS 80+": (stage == 1) & (rs >= 80), "Stage 1, RS 50-79": (stage == 1) & (rs >= 50) & (rs < 80), "Stage 1, RS under 50": (stage == 1) & (rs < 50),
             "Stage 1, readiness 4-5": (stage == 1) & (ready >= 4), "Stage 1, readiness 0-3": (stage == 1) & (ready < 4),
             "contracting base (VCP_Setup)": vcp, "Stage 4": stage == 4, "Stage 2, RS under 50": s2 & (rs < 50), "Stage 2, RS 50-79": s2 & (rs >= 50) & (rs < 80)}
    rows = []
    for h in (21, 63):
        at = np.arange(lab.start, len(px) - h - 1, 5)
        fwd = px[at + 1 + h] / px[at + 1] - 1
        base = b.live[at] & np.isfinite(fwd)
        mean, early = np.nanmean(np.where(base, fwd, np.nan), 1), lab.dates[at] < "2018-01-01"
        for name, m in masks.items():
            m = base & m[at]
            ex = np.where(m.sum(1) > 0, np.where(m, fwd, 0).sum(1) / np.maximum(m.sum(1), 1), np.nan) - mean
            rows.append({"what": name, "sessions": h, "stocks": m.sum(1).mean(), "excess": np.nanmean(ex) * 100, "t": st.newey_west_t(ex, h // 5 + 1),
                         "to 2017": np.nanmean(ex[early]) * 100 if early.any() else np.nan, "after": np.nanmean(ex[~early]) * 100 if (~early).any() else np.nan})
    pd.DataFrame(rows).round(2).to_csv(out / f"audit_{key}.csv", index=False)

    def action(buy, hold3, dist):
        """The eight maps, as indexes into NAMES. Never uses anything after the row's own close."""
        has = np.isfinite(rs)
        conf = recent & (ud50 > 1.0)
        bad = (ud50 < .7) & bool(dist == "D1")
        if buy == "B1":
            top = np.where(conf, 0, np.where(recent, 1, 2))
        else:
            top = np.where(g["below50"], 2, np.where(recent, 0, 1))
        three = np.where(rs >= 80, 2 if hold3 == "P2" else 6, np.where(rs >= 50, 6, 7))
        return np.select([stage == 4, (stage == 3) & has, stage == 3, stage == 1, ~s2, bad, ~has | (rs < 50), rs < 80],
                         [7, three, 6, np.where(rs >= 80, 4, np.where(rs >= 50, 5, 8)), 3, 6, 3, 2], default=top)

    maps = {"today": g["action"]} | {"+".join(x): action(*x) for x in itertools.product(("B1", "B2"), ("P1", "P2"), ("D1", "D2"))}
    spans = {"nifty_500": {"2010-17": ("2010-01-01", "2017-12-31"), "2018-26": ("2018-01-01", "2026-12-31")},
             "early": {"1999-09": ("1999-01-01", "2009-12-31")}}.get(key, {"TM 21-26": ("2021-11-01", "2026-12-31")})
    bench, rows = st.equal_weight(lab), []
    for name, a in maps.items():
        for when, review in (("weekly", b.five), ("monthly", b.month)):
            def signal(i, held, a=a):
                ok = b.live[i] & (a[i] <= 1) & np.isfinite(g["blend"][i])
                order = np.argsort(-np.where(ok, g["blend"][i], -np.inf), kind="stable")[:ok.sum()]
                return {j for j in held if b.live[i, j] and a[i, j] not in (6, 7)}, [int(j) for j in order]
            e, x = lab.run(signal, review, n=20, cap=.15)
            row = {"map": name, "review": when}
            for label, (p, q) in spans.items():
                s, m = bt.span(e, p, q), bt.span(bench, p, q)
                row |= {f"year {label}": sl.cagr(s) * 100, f"lead {label}": (sl.cagr(s) - sl.cagr(m)) * 100, f"fall {label}": bt.fall(s),
                        f"t {label}": st.newey_west_t((st.monthly(s) - st.monthly(m)).dropna().to_numpy(), 3)}
            rows.append(row | {"invested": x["invested"] * 100, "trades": x["trades"], "buys a day": ((a <= 1) & b.live)[lab.start:].sum(1).mean()})
    pd.DataFrame(rows).round(2).to_csv(out / f"maps_{key}.csv", index=False)


if __name__ == "__main__":
    main()
