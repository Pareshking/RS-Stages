"""Stress the rules of signal_test.py: review day, costs, late fills, liquidity, price limits, lucky trades, and labels on every day.

    python scripts/signal_test_stress.py PARESH_REPO PRICE_DIR nifty_500
"""
import sys

import numpy as np
import signal_test as t


def gated(rule, allowed):
    def signal(i, held):
        kept, buys = rule(i, held)
        return kept, [j for j in buys if allowed(i, j)]
    return signal


def main() -> None:
    repo, prices, key = sys.argv[1:4]
    sl, lab = t.load_lab(repo, prices, key)
    g = t.signals(lab, *t.adjusted_bars(lab, prices))
    rules, review, bench = t.rules(sl, lab, g), sl.review_rows(lab), t.equal_weight(lab)

    def rate(rule, rows=review, **k):
        return round(float(sl.cagr(lab.run(rule, rows, n=20, cap=0.15, **k)[0]) * 100), 1)

    print(key, "all members, equal weight:", round(sl.cagr(bench) * 100, 1))
    for h in (21, 63, 126):
        at = np.arange(lab.start, len(lab.dates) - h - 1)
        fwd = lab.px[at + 1 + h] / lab.px[at + 1] - 1
        base = lab.member[at] & lab.fresh[at] & np.isfinite(fwd) & np.isfinite(g["rs"][at])
        mean = np.nanmean(np.where(base, fwd, np.nan), 1)
        for name, mask in (("BUY or BUY★", g["action"] <= 1), ("Breakout", g["breakout"]), ("SELL", g["action"] == 7)):
            m = base & mask[at]
            count = m.sum(1)
            day = np.where(count > 0, np.where(m, fwd - mean[:, None], 0).sum(1) / np.maximum(count, 1), np.nan)
            print(f"every day, {h} sessions, {name}: {np.nanmean(day) * 100:+.2f}%, t {t.newey_west_t(day, h):.1f}, n {count.sum()}")

    move = np.zeros(lab.px.shape)
    move[1:] = lab.px[1:] / lab.px[:-1] - 1
    value = lab.med_value(60)
    busy = value >= np.nanmedian(np.where(lab.member, value, np.nan), 1)[:, None]
    daily = np.arange(lab.start - 1, len(lab.dates))
    for name, rule in rules.items():
        lab.run(rule, review, n=20, cap=0.15)
        lucky = {(j, bought) for j, bought, _, _ in sorted(lab.log, key=lambda x: -x[3])[:10]}
        print(name, {
            "five review days": [rate(rule, sl.review_rows(lab, e)) for e in (0, 4, 8, 12, 16)],
            "reviewed daily": rate(rule, daily), "0.5% a side": rate(rule, cost=0.005), "a day late": rate(rule, delay=2),
            "busier half": rate(gated(rule, lambda i, j: busy[i, j])),
            "not on a 4.75% up day": rate(gated(rule, lambda i, j: move[min(i + 1, len(move) - 1), j] < 0.0475)),
            "without its ten best trades": rate(gated(rule, lambda i, j: (j, i + 1) not in lucky))})


if __name__ == "__main__":
    main()
