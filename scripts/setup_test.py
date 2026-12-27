"""What stocks did after entering each Setups list, and RS leading price as a portfolio.

    python scripts/setup_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass mark: docs/research/SETUP_TEST_PLAN_2026-12-27.md. Read-only research; the app does not import it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import group_test as gt
import signal_test as st


def lists(b, index):
    """The site's Setups conditions for every session and stock."""
    g, px = b.g, b.px
    stage, rs = gt.corrected(g["stage"]), g["rs"]
    line = pd.DataFrame(px / index[:, None])
    high = line.rolling(248, min_periods=200).max()
    leads = (line >= high * (1 - .005)).to_numpy() & (g["near"] <= .95)
    blocks = [(b.shift(b.roll(b.high, 10, "max"), 10 * k) - b.shift(b.roll(b.low, 10, "min"), 10 * k)) / b.shift(b.roll(px, 10, "mean"), 10 * k)
              for k in (4, 3, 2, 1, 0)]
    fewer = sum((y < x).astype(int) for x, y in zip(blocks, blocks[1:]))
    dry = b.roll(b.volume, 10, "mean") / b.shift(b.roll(b.volume, 50, "mean"), 10)
    depth = 1 - b.roll(b.low, 50, "min") / b.roll(b.high, 50, "max")
    base = (stage == 2) & (blocks[-1] / blocks[0] <= .6) & (dry <= .8) & (fewer >= 2) & (depth <= .35)
    ready = (stage == 1) & (sum(x.astype(int) for x in (g["ma30"] / b.shift(g["ma30"], 10) - 1 >= -.001, rs >= 50, blocks[-1] / blocks[0] <= .7,
                                                        dry <= .9, px > b.roll(px, 49, "mean"))) >= 4)
    place = pd.DataFrame(np.where(b.live & (g["near"] >= .8), g["blend"], np.nan)).rank(axis=1, ascending=False).to_numpy()
    above, template = px > g["ma30"], g["template"] == 8
    recent = b.shift(pd.DataFrame(leads.astype(float)).rolling(20, min_periods=1).max().to_numpy(), 1) > 0
    return {
        "Trend template": template, "RS leading price": leads, "Contracting base": base, "Stage 1 ready": ready,
        "Next in line": (place >= 21) & (place <= 90) & above,
        "Stacked (2+)": sum(x.astype(int) for x in (template, leads, base, ready)) >= 2,
        "All Stage 2": stage == 2,
        "RSL, 10% below high": leads & (g["near"] <= .90), "RSL, 15% below high": leads & (g["near"] <= .85),
        "RSL, above 30-week line": leads & above, "RSL, RS 80+": leads & (rs >= 80), "RSL, first day": leads & ~recent,
    }


def after(b, masks):
    lab, px, rows = b.lab, b.px, []
    for h in (21, 63, 126):
        at = np.arange(lab.start, len(px) - h - 1, 5)
        fwd = px[at + 1 + h] / px[at + 1] - 1
        base = b.live[at] & np.isfinite(fwd)
        mean = np.nanmean(np.where(base, fwd, np.nan), 1)
        for name, m in ({"Every stock": np.ones_like(b.live)} | masks).items():
            m = base & m[at]
            n = m.sum(1)
            day = np.where(n > 0, np.where(m, fwd, 0).sum(1) / np.maximum(n, 1), np.nan)
            r, over = fwd[m], (fwd - mean[:, None])[m]
            if len(r):
                rows.append({"list": name, "sessions": h, "a day": n.mean(), "signals": len(r), "companies": m.any(0).sum(), "rose %": (r > 0).mean() * 100,
                             "average": r.mean() * 100, "middle": np.median(r) * 100, "worst tenth": np.percentile(r, 10) * 100,
                             "beat avg %": (over > 0).mean() * 100, "over avg, per signal": over.mean() * 100,
                             "over avg, per day": np.nanmean(day - mean) * 100, "t": st.newey_west_t(day - mean, h // 5 + 1)})
    return pd.DataFrame(rows)


def account(b, mask, hold, seed=None):
    """Weekly buys into at most 20 places. With a seed, as many random members instead, on the same days."""
    lab, g = b.lab, b.g
    rng = None if seed is None else np.random.default_rng(seed)

    def signal(i, held):
        ok = np.flatnonzero(b.live[i] & mask[i])
        if rng is not None:
            ok = rng.permutation(np.flatnonzero(b.live[i]))[:len(ok)]
        else:
            ok = ok[np.argsort(-g["blend"][i, ok])]
        keep = set(held) if hold else {j for j in held if b.px[i, j] >= g["ma30"][i, j]}
        return keep, [int(j) for j in ok if j not in held]
    return lab.run(signal, b.five, n=20, cap=.15, max_hold=hold)


def main():
    repo, prices, out, key = sys.argv[1:5]
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    n5 = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"]
    masks = lists(b, n5.reindex(b.lab.dates).ffill().to_numpy())
    after(b, masks).round(2).to_csv(Path(out) / f"setups_{key}.csv", index=False)
    bench, rows = st.equal_weight(b.lab), []
    for name in ("RS leading price", "RSL, above 30-week line", "RSL, RS 80+"):
        for hold in (63, 126, None):
            e, x = account(b, masks[name], hold)
            row = {"list": name, "hold": hold or "30-week line", "a year": b.sl.cagr(e.dropna()) * 100, "index a year": b.sl.cagr(bench.dropna()) * 100,
                   "fall": bt.fall(e.dropna()), "index fall": bt.fall(bench.dropna()), "invested %": x["invested"] * 100, "trades": x["trades"], "won %": x["win"] * 100}
            if name == "RS leading price":
                luck = [b.sl.cagr(account(b, masks[name], hold, s)[0].dropna()) * 100 for s in range(30)]
                row |= {"random middle": np.median(luck), "beats random %": np.mean(np.array(luck) < row["a year"]) * 100}
            rows.append(row)
    pd.DataFrame(rows).round(2).to_csv(Path(out) / f"setup_accounts_{key}.csv", index=False)


if __name__ == "__main__":
    main()
