"""What stocks do after meeting Weinstein's, O'Neil's and Minervini's rules together, by size and period.

    python scripts/all_three_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass mark: docs/research/ALL_THREE_TEST_PLAN_2026-12-28.md. Read-only research; the app does not import it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt
import formula_audit_test as fa

HOLDS = (5, 10, 21, 63, 126, 252)
PERIODS = {"2010-12": ("2010", "2012"), "2013-15": ("2013", "2015"), "2016-18": ("2016", "2018"), "2019-21": ("2019", "2021"), "2022-24": ("2022", "2024"),
           "2025-26": ("2025", "2026"), "2010-17": ("2010", "2017"), "2018-26": ("2018", "2026")}
SIZES = {"large": "nifty_100", "mid": "nifty_midcap_150", "small": "nifty_smallcap_250", "micro": "nifty_microcap_250"}


def was(b, x, n):
    """True in any of the n sessions before this one."""
    return b.shift(pd.DataFrame(x.astype(float)).rolling(n, min_periods=1).max().to_numpy(), 1) > 0


def conditions(b, index):
    """The Stock page's ticks for every session and stock."""
    g, px = b.g, b.px
    s2, rs = g["stage"] == 2, g["rs"]
    line = pd.DataFrame(px / index[:, None])
    top = line.rolling(248, min_periods=200)
    high = (line >= top.max() * .995).to_numpy()
    pivot = b.shift(b.roll(b.high, 50, "max"), 1)
    first = s2 & (px > pivot) & (np.nan_to_num(g["ratio"]) > 1.5)
    broke = pd.DataFrame(np.where(first & ~was(b, first, 10), pivot, np.nan)).ffill(limit=9).to_numpy()
    volume = pd.DataFrame(b.volume)
    week = (volume.rolling(5).sum() / (volume.shift(5).rolling(20).sum() / 4)).to_numpy()
    return {"w_trend": s2, "w_mansfield": (line > top.mean()).to_numpy(), "w_volume": week >= 2, "o_rs": rs >= 80, "o_volume": np.nan_to_num(g["ratio"]) > 1.5,
            "o_ud": fa.ud_ratio(b, 50) > 1.3, "o_range": s2 & (px > broke) & (px <= 1.05 * broke), "o_line": high, "o_before": high & (g["near"] <= .95),
            "m_template": g["template"] == 8}


def lists(b, c):
    weinstein, oneil = c["w_trend"] & c["w_mansfield"], c["o_rs"] & c["o_ud"] & c["o_range"]
    trend = weinstein & c["o_rs"] & c["m_template"]
    seventeen = np.logical_and.reduce([v for k, v in c.items() if k != "o_before"])
    return {"Trend": trend, "Buy point": trend & oneil, "17 ticks": seventeen, "18 ticks": seventeen & c["o_before"], "Weinstein alone": weinstein,
            "O'Neil alone": oneil, "Minervini alone": c["m_template"], "Site's BUY": c["w_trend"] & c["o_rs"] & ~b.g["below50"]}


def sizes(b):
    """Each stock's size band on each day, by dated index membership."""
    if b.key == "early":
        return {"all": b.live}
    from src.engine import index_universe as iu
    from src.engine.backtester import _index_mask
    out = {"all": b.live}
    for name, key in SIZES.items():
        hist, memo, m = iu.index_history(key), {}, np.zeros(b.px.shape, bool)
        begin = iu.first_month(hist).start_time
        for i in range(b.lab.start, len(m)):
            if b.lab.dates[i] >= begin:
                m[i] = _index_mask(hist, b.lab.cols, b.lab.dates[i], memo).to_numpy(bool)
        out[name] = m & b.live
    split = b.lab.dates < pd.Timestamp("2016-04-01")
    out["mid+small to Mar 2016"] = b.live & ~out["large"] & split[:, None]
    return out


def hac(day, x, n_days, lags):
    """Mean over signals, and its t with errors that overlap for `lags` sessions."""
    mean = x.mean()
    e = np.bincount(day, x - mean, n_days)
    v = e @ e + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) for k in range(1, lags + 1))
    return mean, mean / (np.sqrt(v) / len(x)) if v > 0 and len(x) > 5 else np.nan


def study(b, masks, bands, index):
    dates, px, T, rows = b.lab.dates, b.px, len(b.px), []
    calm = index > pd.Series(index).rolling(200).mean().to_numpy()
    spans = {"all years": np.ones(T, bool)} | {k: (dates >= a) & (dates <= f"{z}-12-31") for k, (a, z) in PERIODS.items()}
    spans |= {"market above 200-day": calm, "market below 200-day": ~calm}
    started = {k: m & b.live & ~was(b, m & b.live, 20) for k, m in masks.items()}
    for h in HOLDS:
        at = np.arange(b.lab.start, T - h - 1)
        fwd = np.full(px.shape, np.nan)
        fwd[at] = px[at + 1 + h] / px[at + 1] - 1
        low = np.full(px.shape, np.nan)
        low[at] = pd.DataFrame(px[::-1]).rolling(h + 1).min().to_numpy()[::-1][at + 1] / px[at + 1] - 1
        # Each stock against the average of its own size that day; the whole list where no size is known.
        rival = np.full(px.shape, np.nan)
        for name, band in bands.items():
            mean = np.nanmean(np.where(band & np.isfinite(fwd), fwd, np.nan), 1)
            rival = np.where(band, mean[:, None], rival)
        over = fwd - rival
        good = np.isfinite(over)
        # And against the site's BUY of that day, whole list.
        buys = masks["Site's BUY"] & b.live & good
        buy = np.where(buys.sum(1) > 0, np.where(buys, over, 0).sum(1) / np.maximum(buys.sum(1), 1), np.nan)[:, None]
        for band_name, band in bands.items():
            for when, chosen in (("first day", started), ("every day", masks), ("every stock", {"Every stock": b.live})):
                for name, m in chosen.items():
                    base = m & band & good
                    for span, days in spans.items():
                        if span != "all years" and (when != "first day" or name not in ("Trend", "Buy point", "Site's BUY")) and when != "every stock":
                            if not (band_name == "all" and span in ("2010-17", "2018-26")):
                                continue
                        d, j = np.nonzero(base & days[:, None])
                        if not len(d):
                            continue
                        r, o = fwd[d, j], over[d, j]
                        mean, t = hac(d, o, T, h + 5)
                        extra = (over - buy)[d, j]
                        ok = np.isfinite(extra)
                        more, more_t = hac(d[ok], extra[ok], T, h + 5) if ok.sum() > 5 else (np.nan, np.nan)
                        rows.append({"list": name, "size": band_name, "when": when, "span": span, "sessions": h, "signals": len(d), "companies": len(set(j)),
                                     "rose %": (r > 0).mean() * 100, "average": r.mean() * 100, "median": np.median(r) * 100, "worst tenth": np.percentile(r, 10) * 100,
                                     "best tenth": np.percentile(r, 90) * 100, "beat size %": (o > 0).mean() * 100, "over size": mean * 100, "t": t,
                                     "over BUY": more * 100, "t BUY": more_t, "deepest fall, median": np.median(low[d, j]) * 100,
                                     "fell 10% on the way %": (low[d, j] <= -.10).mean() * 100})
    return pd.DataFrame(rows)


def main():
    repo, prices, out, key = sys.argv[1:5]
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    index = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"].reindex(b.lab.dates).ffill().to_numpy()
    c = conditions(b, index)
    masks, bands = lists(b, c), sizes(b)
    study(b, masks, bands, index).round(2).to_csv(Path(out) / f"all_three_{key}.csv", index=False)
    s = b.lab.start
    count = pd.DataFrame({k: {"stocks a day": (m & b.live)[s:].sum(1).mean(), "days with none %": ((m & b.live)[s:].sum(1) == 0).mean() * 100, "stock-days": (m & b.live)[s:].sum()}
                          for k, m in (masks | c).items()}).T
    count.round(2).to_csv(Path(out) / f"all_three_count_{key}.csv")
    last = pd.DataFrame({k: v[-1] for k, v in ({"live": b.live} | {n: b.live & m for n, m in bands.items()} | c | masks).items()}, index=b.lab.cols)
    last.to_csv(Path(out) / f"all_three_last_{key}.csv")
    print(key, b.lab.dates[-1].date(), "sizes", {k: int(v[-1].sum()) for k, v in bands.items()})


if __name__ == "__main__":
    main()
