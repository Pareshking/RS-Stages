"""When should the BUY portfolio replace a stock: worst rank held, distance from the 52-week high, moving averages.

    python scripts/buy_exit_test.py PARESH_REPO PRICE_DIR OUT_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass mark: docs/research/BUY_EXIT_TEST_PLAN_2026-12-29.md. Read-only research; the app does not import it.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import base_test as bt

PLACES, RUNS = 20, 25
SPANS = {"nifty_500": {"2010-2020": ("2010-01-01", "2020-12-31"), "2021-2026": ("2021-01-01", "2026-12-31")},
         "nifty_total_market": {"2021-2026": ("2021-10-29", "2026-12-31")}, "early": {"1999-2009": ("1999-01-01", "2009-12-31")}}


def rules(b):
    """Name -> the stocks that may stay, for every session."""
    px, rs = b.lab.px, b.g["rs"]
    rank = pd.DataFrame(np.where(b.live, b.g["blend"], np.nan)).rank(axis=1, ascending=False, method="first").to_numpy()
    top, base = b.lab.high(247), b.live & (rs >= 50)
    out = {"RS 50 only": base} | {f"rank {n}": base & (rank <= n) for n in (30, 40, 60, 80, 100, 150)}
    out |= {f"{n}% off high": base & (px >= (1 - n / 100) * top) for n in (10, 15, 20, 25)} | {f"{n}-day average": base & (px >= b.lab.sma(n)) for n in (50, 100, 200)}
    out["rank 90, high, 200-day"] = base & (rank <= 90) & (px >= .8 * top) & (px >= b.lab.sma(200))
    return out


def run(b, stay, buy, reviews, a, z, cost, taxed):
    """Daily values from session a to z. `reviews`: sessions whose close decides; the next one trades."""
    px, blend, dates = b.lab.px, b.g["blend"], b.lab.dates
    held, cash, out, sold = {}, 1.0, np.empty(z - a + 1), []          # stock -> [session bought, amount put in]
    out[0], last = 1.0, a
    for d in [*reviews, z]:
        t = min(d + 1, z)
        if held:                                                      # value from the last trade to this one
            j, w = list(held), np.array([v[1] / px[v[0], s] for s, v in held.items()])
            out[last - a + 1:t - a + 1] = cash + px[last + 1:t + 1, j] @ w
        else:
            out[last - a + 1:t - a + 1] = cash
        last = t
        if d == z or t == z:
            break
        for s in [s for s in held if not stay[d, s]]:
            when, paid = held.pop(s)
            got, days = paid * px[t, s] / px[when, s] * (1 - cost), (dates[t] - dates[when]).days
            gain = got - paid * (1 + cost)
            cash += got - (gain * (.2 if days <= 365 else .125) if taxed else 0)
            sold.append((days, gain > 0))
        want = np.flatnonzero(buy[d] & stay[d] & b.lab.fresh[t])
        want = [s for s in want[np.argsort(-blend[d, want], kind="stable")] if s not in held][:PLACES - len(held)]
        if want:
            total = cash + sum(v[1] * px[t, s] / px[v[0], s] for s, v in held.items())
            each = min(total / PLACES, cash / len(want) / (1 + cost))
            held |= {s: [t, each] for s in want}
            cash -= each * (1 + cost) * len(want)
        out[t - a] = cash + sum(v[1] * px[t, s] / px[v[0], s] for s, v in held.items())
    return pd.Series(out, dates[a:z + 1]), sold


def rate(e):
    return ((e.iloc[-1] / e.iloc[0]) ** (365.25 / (e.index[-1] - e.index[0]).days) - 1) * 100


def fall(e):
    return (e / e.cummax() - 1).min() * 100


def main():
    repo, prices, out, key = sys.argv[1:5]
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    g, dates, k = b.g, b.lab.dates, b.lab.px.shape[1]
    buy = b.live & (g["stage"] == 2) & (g["rs"] >= 80) & ~g["below50"]
    week = dates.to_period("W-FRI")
    ends = np.flatnonzero(np.r_[week[1:] != week[:-1], False])
    allowed = [np.ones(k, bool)] + [np.random.default_rng(s).random(k) >= .2 for s in range(1, RUNS)]
    rows, months = [], {}
    for span, (p, q) in SPANS[key].items():
        a, z = max(b.lab.start - 1, dates.searchsorted(pd.Timestamp(p))), dates.searchsorted(pd.Timestamp(q), side="right") - 1
        weeks = ends[(ends >= a) & (ends < z - 1)]
        for name, stay in rules(b).items():
            for pace, step in (("weekly", 1), ("every 4 weeks", 4)):
                curves = []
                for r, ok in enumerate(allowed):
                    when = weeks if step == 1 else np.unique(np.r_[weeks[0], weeks[r % 4::4]])
                    e, sold = run(b, stay, buy & ok, when, a, z, .003, True)
                    gross = run(b, stay, buy & ok, when, a, z, .0015, False)[0]
                    curves.append(e.resample("ME").last().pct_change().dropna())
                    rows.append({"span": span, "rule": name, "pace": pace, "run": r, "net": rate(e), "net fall": fall(e), "gross": rate(gross), "gross fall": fall(gross),
                                 "trades a year": len(sold) / ((dates[z] - dates[a]).days / 365.25), "days": np.mean([x[0] for x in sold]), "won": np.mean([x[1] for x in sold]) * 100})
                months[span, name, pace] = pd.concat(curves, axis=1).mean(axis=1)
    t = pd.DataFrame(rows)
    t.to_csv(Path(out) / f"buy_exit_{key}.csv", index=False)
    now = t[(t.rule == "RS 50 only") & (t.pace == "weekly")].set_index(["span", "run"])
    t = t.join(now[["net", "net fall"]].add_suffix(" now"), on=["span", "run"])
    s = t.assign(better=t["net"] > t["net now"], shallower=t["net fall"] > t["net fall now"]).groupby(["span", "rule", "pace"], sort=False).agg(
        net=("net", "median"), low=("net", "min"), high=("net", "max"), fall=("net fall", "median"), gross=("gross", "median"), gross_fall=("gross fall", "median"),
        better=("better", "sum"), shallower=("shallower", "sum"), trades=("trades a year", "median"), days=("days", "median"), won=("won", "median"))
    diff = {i: m - months[i[0], "RS 50 only", "weekly"] for i, m in months.items()}
    s["t"] = [d.mean() / d.std() * len(d) ** .5 if d.std() else np.nan for d in (diff[i] for i in s.index)]
    print(key)
    print(s.round(1).to_string())


if __name__ == "__main__":
    main()
