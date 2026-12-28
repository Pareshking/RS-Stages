"""The three authors with their shared rules and repeat signals removed, mainly after 2020.

    python scripts/no_overlap_test.py PARESH_REPO PRICE_DIR OUT_DIR nifty_total_market|nifty_500 study|account

Plan and pass mark: docs/research/NO_OVERLAP_TEST_PLAN_2026-12-29.md. Read-only research; the app does not import it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import all_three_test as at
import base_test as bt
import setup_test as su
import signal_test as st

HOLDS = (5, 21, 63, 126, 252)


def lists(b, index):
    c = at.conditions(b, index)
    old = at.lists(b, c)
    trend, strong, broke, tight = c["w_trend"], c["o_rs"], c["o_range"], su.lists(b, index)["Contracting base"]
    recent = tight | at.was(b, tight, 20)
    # The buy range already needs Stage 2, so leaving Weinstein out rebuilds it without the trend.
    pivot = b.shift(b.roll(b.high, 50, "max"), 1)
    first = (b.px > pivot) & (np.nan_to_num(b.g["ratio"]) > 1.5)
    level = pd.DataFrame(np.where(first & ~at.was(b, first, 10), pivot, np.nan)).ffill(limit=9).to_numpy()
    any_broke = (b.px > level) & (b.px <= 1.05 * level)
    blocks = [(b.shift(b.roll(b.high, 10, "max"), 10 * k) - b.shift(b.roll(b.low, 10, "min"), 10 * k)) / b.shift(b.roll(b.px, 10, "mean"), 10 * k)
              for k in (4, 3, 2, 1, 0)]
    any_tight = ((blocks[-1] / blocks[0] <= .6) & (sum((y < x).astype(int) for x, y in zip(blocks, blocks[1:])) >= 2)
                 & (b.roll(b.volume, 10, "mean") / b.shift(b.roll(b.volume, 50, "mean"), 10) <= .8)
                 & (1 - b.roll(b.low, 50, "min") / b.roll(b.high, 50, "max") <= .35))
    any_recent = any_tight | at.was(b, any_tight, 20)
    return {"No overlap": trend & strong & broke & recent, "Tight leaders": trend & strong & tight, "without Weinstein": strong & any_broke & any_recent,
            "without O'Neil": trend & recent, "without Minervini": trend & strong & broke, "All three authors (old)": old["Buy point"], "Site's BUY": old["Site's BUY"]}


def once(mask, h):
    """The first day on the list, then nothing from that stock until the holding time is over."""
    free, out = np.zeros(mask.shape[1], int), np.zeros_like(mask)
    for i in range(len(mask)):
        out[i] = mask[i] & (free <= i)
        free[out[i]] = i + h + 1
    return out


def study(b, masks, bands):
    dates, px, T, rows = b.lab.dates, b.px, len(b.px), []
    years = dates.year.to_numpy()
    spans = {"to 2020": years <= 2020, "after 2020": years >= 2021} | {str(y): years == y for y in range(2021, 2027)}
    if b.key != "nifty_500":
        del spans["to 2020"]
    for h in HOLDS:
        a = np.arange(b.lab.start, T - h - 1)
        fwd = np.full(px.shape, np.nan)
        fwd[a] = px[a + 1 + h] / px[a + 1] - 1
        rival = np.full(px.shape, np.nan)
        for band in bands.values():
            rival = np.where(band, np.nanmean(np.where(band & np.isfinite(fwd), fwd, np.nan), 1)[:, None], rival)
        over = fwd - rival
        good = np.isfinite(over)
        buys = masks["Site's BUY"] & b.live & good
        buy = np.where(buys.sum(1) > 0, np.where(buys, over, 0).sum(1) / np.maximum(buys.sum(1), 1), np.nan)[:, None]
        for name, m in ({"Every stock": None} | masks).items():
            chosen = b.live if m is None else once(m & b.live, h)
            for size, band in bands.items():
                for span, days in spans.items():
                    if size != "all" and span not in ("after 2020", "to 2020"):
                        continue
                    d, j = np.nonzero(chosen & band & good & days[:, None])
                    if len(d) < 6:
                        continue
                    r, o, extra = fwd[d, j], over[d, j], (over - buy)[d, j]
                    ok = np.isfinite(extra)
                    mean, t = at.hac(d, o, T, h + 5)
                    more, more_t = at.hac(d[ok], extra[ok], T, h + 5) if ok.sum() > 5 else (np.nan, np.nan)
                    rows.append({"list": name, "size": size, "span": span, "sessions": h, "signals": len(d), "companies": len(set(j)), "rose %": (r > 0).mean() * 100,
                                 "average": r.mean() * 100, "median": np.median(r) * 100, "worst tenth": np.percentile(r, 10) * 100, "beat size %": (o > 0).mean() * 100,
                                 "over size": mean * 100, "t": t, "over, no best 1%": np.sort(o)[:max(1, int(len(o) * .99))].mean() * 100, "over BUY": more * 100, "t BUY": more_t})
    return pd.DataFrame(rows)


def accounts(b, masks, index):
    rows, curves = [], {"Equal weight": st.equal_weight(b.lab)}
    curves["Nifty 500"] = pd.Series(index, b.lab.dates)[curves["Equal weight"].index[0]:]
    extra = {}
    for name, m in masks.items():
        curves[name], extra[name] = su.account(b, m, 126)
        if name in ("No overlap", "Tight leaders", "All three authors (old)", "Site's BUY"):
            luck = np.array([b.sl.cagr(su.account(b, m, 126, s)[0].dropna()) * 100 for s in range(30)])
            extra[name] |= {"luck": luck}
    for name, e in curves.items():
        e, x = e.dropna(), extra.get(name, {})
        row = {"list": name, "a year": b.sl.cagr(e) * 100, "largest fall": bt.fall(e), "invested %": x.get("invested", 1) * 100, "trades": x.get("trades"), "won %": x.get("win", np.nan) * 100}
        if "luck" in x:
            row |= {"random middle": np.median(x["luck"]), "beats random %": (x["luck"] < row["a year"]).mean() * 100}
        rows.append(row | {str(y): (bt.span(e, f"{y}-01-01", f"{y}-12-31").iloc[-1] / bt.span(e, f"{y}-01-01", f"{y}-12-31").iloc[0] - 1) * 100 for y in range(e.index[0].year, 2027) if len(e.loc[str(y)])})
    return pd.DataFrame(rows)


def main():
    repo, prices, out, key, part = sys.argv[1:6]
    if part == "account" and key == "nifty_500":
        st.LISTS[key] = "2021-01-01"
    b = bt.Bench(repo, prices, key)
    index = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"].reindex(b.lab.dates).ffill().to_numpy()
    masks = lists(b, index)
    if part == "study":
        table = study(b, masks, at.sizes(b))
        on = pd.DataFrame({k: (m & b.live)[-1] for k, m in masks.items()}, index=b.lab.cols)
        for k in ("No overlap", "Tight leaders"):
            print(key, k, (masks[k] & b.live)[b.lab.start:].sum(1).mean().round(2), "a day; last day:", list(on.index[on[k]]))
    else:
        table = accounts(b, masks, index)
    table.round(2).to_csv(Path(out) / f"no_overlap_{part}_{key}.csv", index=False)


if __name__ == "__main__":
    main()
