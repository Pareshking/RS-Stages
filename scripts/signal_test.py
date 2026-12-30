"""Test RS-Stages' own signals on survivorship-safe NSE history.

    python scripts/signal_test.py PARESH_REPO PRICE_DIR OUT_DIR

Plan and pass marks: docs/research/SIGNAL_TEST_PLAN_2026-12-26.md. Read-only research; the app does not import it.
PRICE_DIR holds nse_long_close, nse_long_value, nse_raw_pack (.parquet) and nse_long_report.json from the Paresh
repository's data-latest release. PARESH_REPO supplies dated index lists and the account simulator.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LISTS = {"nifty_500": "2010-01-01", "nifty_total_market": "2021-11-01"}
ACTIONS = ["BUY★", "BUY", "HOLD", "WAIT", "WATCH★", "WATCH", "REDUCE", "SELL", "AVOID"]


def load_lab(repo: str, prices: str, key: str):
    sys.path[:0] = [repo, f"{repo}/scripts", f"{repo}/scripts/research"]
    import strategy_lab as sl

    lab = sl.Lab(f"{prices}/nse_long_close.parquet", f"{prices}/nse_long_value.parquet", key, LISTS[key])
    return sl, lab


def adjusted_bars(lab, prices: str):
    """Highs, lows and volumes on the adjusted close's scale, old tickers joined to today's."""
    landed = json.loads(Path(f"{prices}/nse_long_report.json").read_text())["renames_landed"]
    raw = pd.read_parquet(f"{prices}/nse_raw_pack.parquet",
                          columns=["date", "mkt", "series", "symbol", "close", "high", "low", "volume"])
    raw = raw[(raw.mkt == "N") & raw.series.isin(["EQ", "BE", "BZ"])]
    known = set(lab.cols)
    own = raw.symbol.isin(known)
    raw["name"] = np.where(own, raw.symbol, raw.symbol.map(landed))
    raw = raw[raw.name.isin(known)].copy()
    raw["own"] = own.reindex(raw.index)
    raw["rank"] = raw.series.map({"EQ": 0, "BE": 1, "BZ": 2})
    raw = raw.sort_values(["own", "rank"], ascending=[False, True]).drop_duplicates(["date", "name"])
    raw["date"] = pd.to_datetime(raw.date)

    def wide(col):
        return raw.pivot(index="date", columns="name", values=col).reindex(index=lab.dates, columns=lab.cols).to_numpy(float)

    close = wide("close")
    factor = lab.close.to_numpy() / close
    high, low = wide("high") * factor, wide("low") * factor
    px = lab.close.to_numpy()
    # Where the bar is missing (BSE fills), the close is the only price there is.
    high, low = np.where(np.isfinite(high), high, px), np.where(np.isfinite(low), low, px)
    volume = lab.value.to_numpy() / px          # rupees over adjusted price: split-proof share volume
    return np.fmax(high, px), np.fmin(low, px), volume


def signals(lab, high, low, volume) -> dict[str, np.ndarray]:
    """The site's fields (rs_stages/quant.py, screener.py) for every session and stock."""
    px = np.where(lab.fresh, lab.close.to_numpy(), np.nan)
    T, days = len(lab.dates), lab.dates
    frame = pd.DataFrame(px)

    def start(offset):
        return days.searchsorted(days - offset, side="right") - 1

    first = np.where(lab.fresh.any(0), lab.fresh.argmax(0), T)

    def calendar_mean(weeks):
        s = start(pd.Timedelta(weeks=weeks))
        total = np.vstack([np.zeros(px.shape[1]), np.nancumsum(px, 0)])
        count = np.vstack([np.zeros(px.shape[1]), np.cumsum(np.isfinite(px), 0)])
        lo, hi = np.clip(s, 0, None), np.arange(T) + 1
        with np.errstate(invalid="ignore", divide="ignore"):
            out = (total[hi] - total[lo]) / (count[hi] - count[lo])
        out[(s[:, None] < first[None, :]) | (s < 0)[:, None]] = np.nan
        return out

    def ago(months):
        s = start(pd.DateOffset(months=months))
        out = lab.px[np.clip(s, 0, None)].copy()
        out[(s < 0)[:, None] | (s[:, None] < first[None, :])] = np.nan
        return out

    p = lab.px
    blend = sum(w * (p / ago(m) - 1) for m, w in ((3, .4), (6, .2), (9, .2), (12, .2)))
    blend = np.where(lab.member, blend, np.nan)
    rs = np.rint(pd.DataFrame(blend).rank(axis=1, pct=True, method="min").to_numpy() * 98 + 1)

    ma30 = calendar_mean(30)
    slope = np.full_like(ma30, np.nan)
    slope[10:] = ma30[10:] / ma30[:-10] - 1
    above, rising, known = p > ma30, slope > 0, np.isfinite(ma30) & np.isfinite(slope)
    stage = np.where(~known, 0, np.where(above & rising, 2, np.where(above, 3, np.where(rising, 1, 4))))

    top = pd.DataFrame(high).rolling(248, min_periods=200).max().to_numpy()
    bottom = pd.DataFrame(low).rolling(248, min_periods=200).min().to_numpy()
    vol = pd.DataFrame(volume)
    ratio = (vol / vol.rolling(50, min_periods=40).mean().shift(1)).to_numpy()
    move = frame.ffill().diff().to_numpy()
    up = pd.DataFrame(np.where(move > 0, np.nan_to_num(volume), 0)).rolling(20).sum().to_numpy()
    down = pd.DataFrame(np.where(move < 0, np.nan_to_num(volume), 0)).rolling(20).sum().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        ud = np.where(down > 0, up / down, np.where(up > 0, np.inf, np.nan))
    s50, s150, s200 = (frame.ffill().rolling(n, min_periods=n).mean().to_numpy().copy() for n in (50, 150, 200))
    for s, n in ((s50, 50), (s150, 150), (s200, 200)):
        s[np.arange(T)[:, None] < first[None, :] + n - 1] = np.nan

    s2, extended, below50 = stage == 2, p / ma30 - 1 > 0.20, p < s50
    breakout = s2 & (p >= 0.97 * top) & (ratio > 1.5)
    confirmed = breakout & (ud > 1.3)
    has = np.isfinite(rs)
    action = np.select(
        [stage == 4, (stage == 3) & has & (rs < 50), stage == 3, (stage == 1) & (rs >= 80), (stage == 1) & (rs >= 50),
         stage == 1, stage == 0, ud < 0.7, ~has | (rs < 50), (rs < 80) & breakout, rs < 80, extended | below50, confirmed, breakout],
        [7, 7, 6, 4, 5, 8, 3, 6, 3, 3, 2, 3, 0, 1], default=2)
    rise200 = np.zeros_like(s2)
    rise200[21:] = s200[21:] > s200[:-21]
    template = sum(x.astype(int) for x in (
        (p > s150) & (p > s200), s150 > s200, rise200, (s50 > s150) & (s50 > s200), p > s50,
        p >= 1.30 * bottom, p >= 0.75 * top, rs >= 70))
    return {"blend": blend, "rs": rs, "stage": stage, "action": action, "template": template, "breakout": breakout,
            "extended": extended, "below50": below50, "near": p / top, "ud": ud, "ma30": ma30, "ratio": ratio}


def newey_west_t(x: np.ndarray, lags: int) -> float:
    x = x[np.isfinite(x)]
    e, n = x - x.mean(), len(x)
    v = e @ e / n + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lags + 1))
    return float(x.mean() / np.sqrt(v / n)) if n > lags + 2 and v > 0 else float("nan")


def label_study(lab, g) -> pd.DataFrame:
    """Part A: excess return after each label, against the equal-weighted list."""
    rs, stage = g["rs"], g["stage"]
    groups = {f"Action: {a}": g["action"] == k for k, a in enumerate(ACTIONS)}
    groups["Action: BUY or BUY★"] = g["action"] <= 1
    groups |= {f"Stage {k}": stage == k for k in (1, 2, 3, 4)}
    groups |= {f"RS {a}-{b}": (rs >= a) & (rs <= b) for a, b in ((1, 20), (21, 50), (51, 79), (80, 89), (90, 99))}
    lead = (stage == 2) & (rs >= 80)
    groups |= {"Breakout (any RS)": g["breakout"], "Trend template 8 of 8": g["template"] == 8,
               "Leaders, not extended": lead & ~g["extended"], "Leaders, extended >20%": lead & g["extended"],
               "Within 3% of 52-week high": g["near"] >= 0.97, "Distribution (U/D under 0.7)": g["ud"] < 0.7}
    rows = []
    T = len(lab.dates)
    for h in (21, 63, 126):
        at = np.arange(lab.start, T - h - 1, 21)
        fwd = lab.px[at + 1 + h] / lab.px[at + 1] - 1
        base = lab.member[at] & lab.fresh[at] & np.isfinite(fwd) & np.isfinite(rs[at])
        mean = np.nanmean(np.where(base, fwd, np.nan), 1)
        first = lab.dates[at] < "2018-01-01"
        for name, mask in groups.items():
            m = base & mask[at]
            count = m.sum(1)
            with np.errstate(invalid="ignore", divide="ignore"):
                ex = np.where(count >= 1, np.where(m, fwd, 0).sum(1) / count, np.nan) - mean
            rows.append({"group": name, "sessions": h, "stocks a day": count.mean(), "excess %": np.nanmean(ex) * 100,
                         "t": newey_west_t(ex, h // 21), "2010-17 %": np.nanmean(ex[first]) * 100 if first.any() else np.nan,
                         "2018-26 %": np.nanmean(ex[~first]) * 100})
    return pd.DataFrame(rows)


def rules(sl, lab, g) -> dict:
    """Part B: signal(row, held) -> (kept, ranked buys) for each account in the plan."""
    ok = lab.member & (lab.silent <= 5) & np.isfinite(g["rs"])

    def make(score, buy, stay, rank=None):
        def signal(i, held):
            base = ok[i] & np.isfinite(score[i])
            order = np.argsort(-np.where(base, score[i], -np.inf), kind="stable")[:base.sum()]
            pool = order if rank is None else order[:rank]
            return {int(j) for j in pool if j in held and stay[i, j]}, [int(j) for j in order if buy[i, j]]
        return signal

    rs, stage, act, yes = g["blend"], g["stage"], g["action"], np.ones_like(ok)
    s2, lead = stage == 2, (stage == 2) & (g["rs"] >= 80) & ~g["below50"] & ~(g["ud"] < 0.7)
    sold = (act == 6) | (act == 7)
    return {
        "1 Highest RS": make(rs, yes, yes, 40),
        "2 Highest RS in Stage 2": make(rs, s2, (stage == 2) | (stage == 1), 40),
        "3 This site's BUY and SELL labels": make(rs, act <= 1, ~sold),
        "4 Leaders, not extended": make(rs, lead & ~g["extended"], ~sold),
        "5 Leaders, extended allowed": make(rs, lead, ~sold),
        "6 Trend template 8 of 8": make(rs, g["template"] == 8, g["template"] >= 6),
        "7 Nearest 52-week high": make(g["near"], yes, yes, 40),
        "L Sell later": sl.momentum_rule(lab, keep=90, exit_ema=200),
    }


def monthly(e: pd.Series) -> pd.Series:
    return e.resample("ME").last().pct_change().dropna()


def held_universe(lab, cost: float) -> pd.Series:
    """The members at the start, bought in equal amounts at the next close and never changed: how the live records keep their benchmark."""
    start = lab.start - 1
    px = pd.DataFrame(lab.px[start:]).ffill().to_numpy()
    m = lab.member[start] & np.isfinite(px[1])
    grown = np.nanmean(px[1:, m] / px[1, m], 1) / (1 + cost)
    return pd.Series(np.r_[1.0, grown], lab.dates[start:])


def equal_weight(lab) -> pd.Series:
    """All members, put back to equal weight each month, without costs."""
    marks = np.r_[lab.start - 1, lab.month_last[lab.month_last >= lab.start], len(lab.dates) - 1]
    value, out = 1.0, {lab.dates[marks[0]]: 1.0}
    for a, b in zip(marks[:-1], marks[1:]):
        if b <= a:
            continue
        m = lab.member[max(a, lab.start)] & lab.fresh[max(a, lab.start)]
        path = np.nanmean(lab.px[a:b + 1, m] / lab.px[a, m], 1) * value
        out |= dict(zip(lab.dates[a + 1:b + 1], path[1:]))
        value = path[-1]
    return pd.Series(out)


def describe(sl, e, bench, extra=None) -> dict:
    drop = float((e / e.cummax() - 1).min())
    r, b = monthly(e).align(monthly(bench), join="inner")
    d = (r - b).to_numpy()
    row = {"a year %": sl.cagr(e) * 100, "worst fall %": drop * 100, "vol %": e.pct_change().std() * 252 ** .5 * 100,
           "lead over all members %": (sl.cagr(e) - sl.cagr(bench)) * 100, "t": newey_west_t(d, 3)}
    for name, a, z in (("2010-17", "2010-01-01", "2017-12-31"), ("2018-26", "2018-01-01", "2026-12-31")):
        x, y = e.loc[a:z], bench.loc[a:z]
        row[f"lead {name} %"] = (sl.cagr(x) - sl.cagr(y)) * 100 if len(x) > 250 else np.nan
    return row | ({"trades": extra["trades"], "won %": extra["win"] * 100, "held (days)": extra["hold"],
                   "invested %": extra["invested"] * 100} if extra else {})


def accounts(sl, lab, g):
    review, bench = sl.review_rows(lab), equal_weight(lab)
    rows, curves = {"E All members, equal weight": describe(sl, bench, bench)}, {"E": bench}
    for name, rule in rules(sl, lab, g).items():
        e, x = lab.run(rule, review, n=20, cap=0.15)
        after, _ = lab.run(rule, review, n=20, cap=0.15, tax=True)
        rows[name] = describe(sl, e, bench, x) | {"after tax %": sl.cagr(after) * 100}
        curves[name] = e
    ok = lab.member & (lab.silent <= 5) & np.isfinite(g["rs"])
    chance = []
    for seed in range(50):
        rng = np.random.default_rng(seed)

        def rule(i, held, rng=rng):
            # Replace two a month, about the turnover of the real books.
            mine = [j for j in held if ok[i, j]]
            rng.shuffle(mine)
            return set(mine[:18]), rng.permutation(np.flatnonzero(ok[i])).tolist()
        e, _ = lab.run(rule, review, n=20, cap=0.15)
        chance.append(sl.cagr(e) * 100)
    return pd.DataFrame(rows).T, curves, np.array(chance)


def main() -> None:
    repo, prices, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    for key in sys.argv[4:] or LISTS:
        sl, lab = load_lab(repo, prices, key)
        g = signals(lab, *adjusted_bars(lab, prices))
        np.savez_compressed(out / f"{key}_last.npz", cols=np.array(lab.cols, dtype="U20"), member=lab.member[-1],
                            px=lab.px[-1], **{k: v[-1] for k, v in g.items()})
        label_study(lab, g).round(3).to_csv(out / f"{key}_labels.csv", index=False)
        table, curves, chance = accounts(sl, lab, g)
        table["beats random %"] = [(chance < v).mean() * 100 for v in table["a year %"]]
        table.round(2).to_csv(out / f"{key}_accounts.csv")
        pd.DataFrame(curves).to_csv(out / f"{key}_curves.csv")
        np.savetxt(out / f"{key}_random.csv", chance, fmt="%.3f")
        print(key, "random books:", np.percentile(chance, [5, 50, 95]).round(1))


if __name__ == "__main__":
    main()
