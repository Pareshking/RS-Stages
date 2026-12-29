"""Should the BUY portfolio hold cash while the Nifty 500 is below its 200-day average, as Surge's cash version does?

    python scripts/buy_cash_test.py PARESH_REPO PRICE_DIR LIST        # nifty_500, nifty_total_market or early

Plan and pass mark: docs/research/BUY_CASH_TEST_PLAN_2026-12-29.md. Read-only research; the app does not import it.
"""
import sys

import numpy as np
import pandas as pd

import base_test as bt
import buy_exit_test as x


def run(b, stay, buy, reviews, a, z, cost, taxed, weak=None, out_share=.5, no_buys=False, interest=0.0):
    """As buy_exit_test.run, with `out_share` of everything in a reserve while `weak`. Returns daily values, the reserve's share and the number of moves."""
    px, blend, dates = b.lab.px, b.g["blend"], b.lab.dates
    lots, cash, spare, moves, last = {}, 1.0, 0.0, 0, a          # stock -> [[session bought, amount put in], ...]
    value, kept = np.ones(z - a + 1), np.zeros(z - a + 1)

    def sell(s, part, t):
        """Money received for `part` of every lot of s, after costs and tax."""
        got = 0.0
        for lot in lots[s]:
            paid = lot[1] * part
            back = paid * px[t, s] / px[lot[0], s] * (1 - cost)
            got += back - ((back - paid * (1 + cost)) * (.2 if (dates[t] - dates[lot[0]]).days <= 365 else .125) if taxed else 0)
            lot[1] -= paid
        return got

    worth = lambda s, t: sum(p * px[t, s] / px[d, s] for d, p in lots[s])  # noqa: E731
    for d in [*reviews, z]:
        t = min(d + 1, z)
        grow = (1 + interest) ** (np.arange(1, t - last + 1) / 248)
        flat = [(when, s, p) for s, ls in lots.items() for when, p in ls]
        stocks = px[last + 1:t + 1, [f[1] for f in flat]] @ np.array([f[2] / px[f[0], f[1]] for f in flat]) if flat else 0.0
        value[last - a + 1:t - a + 1] = cash + spare * grow + stocks
        kept[last - a + 1:t - a + 1] = spare * grow / value[last - a + 1:t - a + 1]
        spare, last = spare * grow[-1] if len(grow) else spare, t
        if d == z or t == z:
            break
        for s in [s for s in lots if not stay[d, s]]:
            cash += sell(s, 1.0, t)
            del lots[s]
        low = weak is not None and weak[d]
        want = np.flatnonzero(buy[d] & stay[d] & b.lab.fresh[t]) if not (no_buys and low) else np.array([], int)
        want = [s for s in want[np.argsort(-blend[d, want], kind="stable")] if s not in lots][:x.PLACES - len(lots)]
        if want and cash > 1e-12:
            each = min((cash + sum(worth(s, t) for s in lots)) / x.PLACES, cash / len(want) / (1 + cost))
            lots |= {s: [[t, each]] for s in want}
            cash -= each * (1 + cost) * len(want)
        if weak is not None and not no_buys:
            if low and not spare:
                spare = cash * out_share + sum(sell(s, out_share, t) for s in lots)
                cash, moves = cash * (1 - out_share), moves + 1
                if out_share == 1:
                    lots = {}
            elif not low and spare:
                now = {s: worth(s, t) for s in lots}
                fund, moves = cash + sum(now.values()), moves + 1
                if out_share == 1:                              # nothing left to scale: the places are filled again at the next review
                    cash += spare
                else:
                    for s, w in now.items():
                        lots[s].append([t, spare * w / fund / (1 + cost)])
                    cash += spare * cash / fund
                spare = 0.0
        if out_share == 1 and low and weak is not None and not no_buys and lots:
            spare += cash + sum(sell(s, 1.0, t) for s in lots)
            cash, lots = 0.0, {}
        value[t - a] = cash + spare + sum(worth(s, t) for s in lots)
        kept[t - a] = spare / value[t - a]
    return pd.Series(value, dates[a:z + 1]), kept.mean(), moves


def main():
    repo, prices, key = sys.argv[1:4]
    b = bt.Early(repo, prices) if key == "early" else bt.Bench(repo, prices, key)
    g, dates, k = b.g, b.lab.dates, b.lab.px.shape[1]
    index = pd.read_csv(f"{repo}/data/benchmarks.csv", index_col="date", parse_dates=True)["nifty500"].dropna()
    known = lambda low: low.where(index.notna().cumsum() >= 200, False).astype(float).reindex(dates, method="ffill").fillna(0).to_numpy() > 0  # noqa: E731
    ema, sma = known(index <= index.ewm(span=200, adjust=False).mean()), known(index <= index.rolling(200).mean())
    stay = b.live & (g["rs"] >= 50)
    buy = b.live & (g["stage"] == 2) & (g["rs"] >= 80) & ~g["below50"]
    week = dates.to_period("W-FRI")
    ends = np.flatnonzero(np.r_[week[1:] != week[:-1], False])
    allowed = [np.ones(k, bool)] + [np.random.default_rng(s).random(k) >= .2 for s in range(1, x.RUNS)]
    kinds = {"today": {}, "half in cash": dict(weak=ema), "all in cash": dict(weak=ema, out_share=1.0), "no new purchases": dict(weak=ema, no_buys=True),
             "half, simple average": dict(weak=sma), "half, cash earns 4%": dict(weak=ema, interest=.04)}
    for span, (p, q) in x.SPANS[key].items():
        a, z = max(b.lab.start - 1, dates.searchsorted(pd.Timestamp(p))), dates.searchsorted(pd.Timestamp(q), side="right") - 1
        when, got, falls = ends[(ends >= a) & (ends < z - 1)], {}, {}
        for name, kw in kinds.items():
            res = [run(b, stay, buy & ok, when, a, z, .003, True, **kw) for ok in allowed]
            got[name] = np.array([(x.rate(e), x.fall(e), share, n) for e, share, n in res])
            falls[name] = [e for e, _, _ in res]
        check = x.run(b, stay, buy, when, a, z, .003, True)[0]
        assert np.allclose(check, falls["today"][0]), "the two simulators differ"
        part = np.median(got["half in cash"][:, 2])
        steady = [(1 + e.pct_change().fillna(0) * (1 - part)).cumprod() for e in falls["today"]]
        got["fixed cash share"] = np.array([(x.rate(e), x.fall(e), part, 0) for e in steady])
        ratio = {n: r[:, 0] / -r[:, 1] for n, r in got.items()}
        print(f"\n{key} {span}, market weak {ema[when].mean() * 100:.0f}% of weeks")
        for n, r in got.items():
            m = np.median(r, axis=0)
            print(f"  {n:21} return {m[0]:5.1f}  fall {m[1]:6.1f}  ratio {np.median(ratio[n]):.2f}  better ratio {(ratio[n] > ratio['today']).sum():2}  better return {(r[:, 0] > got['today'][:, 0]).sum():2}"
                  f"  smaller fall {(r[:, 1] > got['today'][:, 1]).sum():2}  in cash {m[2] * 100:3.0f}%  moves {m[3]:.0f}")


if __name__ == "__main__":
    main()
