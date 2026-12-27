# Result: not proven

No non-momentum mix of price, volume, dividend and event signals survived. The rules were fixed in `PLAN.md` before any
return was computed; nothing here should be traded or added to the site.

Yearly return after costs, before tax:

| | Discovery 2009-18 | Validation 2019 - Jun 2022 | Lockbox Jul 2022 - Dec 2026 |
|---|---|---|---|
| Equal-weighted universe (the bar) | 16.6% | 13.8% | 19.2% |
| Nifty 500 with dividends (approx.) | 8.5% | 12.8% | 15.5% |
| F1 steady dividends + yield + low autocorrelation + low market link | 27.8% | 12.4% | 13.3% (not eligible) |
| F2 yield + age + low market link | 24.1% | 18.4% | **11.8%** |
| F3 steady dividends + age + small worst days + few stale days | 26.0% | 13.3% | 11.3% (not eligible) |

These are one continuous run. The official tests started fresh in each block and gave: Validation gaps of F1 -1.0, F2 +3.8,
F3 -1.2 points a year, so F1 and F3 failed; then F2 in the lockbox 12.7% against 19.1%, so F2 failed.

| Pass mark | Needed | F2 |
|---|---|---|
| Beats the universe in the lockbox | above 0 | -6.4 points a year |
| 90% range of the full-history gap | above 0 | -2.5 to +7.9 points |
| Deflated Sharpe of the gap, 709 trials | above 0.95 | 0.002 |
| Probability of overfitting | under 0.30 | 0.76 |

## What happened

- In Discovery 96% of the 98 mixes beat the universe, in Validation 56%, in the lockbox 10%. Their order in Discovery said
  nothing about Validation (correlation 0.06) and was inverted in the lockbox (-0.39).
- Low-risk signals faded steadily: the rank correlation of beta went 0.14, 0.06, 0.01; of worst days 0.16, 0.09, 0.04.
- Dividend signals kept a positive rank correlation (yield 0.11, 0.04, 0.07) but the top 20 did not turn that into return.
  They mostly avoid the worst stocks; the big winners of 2023-24 were not steady dividend payers.
- Buying past losers, cheap-priced or illiquid shares did not work in Discovery.
- What the finalists did deliver was a smoother ride: worst full-period fall 28-37% against 59% for the universe.

## Limits

- Post-mortem figures (F1, F3 and factor decay in the lockbox) were computed after the verdict and chose nothing.
- Starting in January 2009, near the market low, flatters every return.
- Returns are before capital-gains tax; none was computed because nothing passed.
- Nifty figures are price plus daily dividend yield, not the official total-return index.
- No share counts, so size is measured by rupees traded. No sector cap was tested.
- Dead stocks were too rare in these picks to matter: a 100% loss instead of 30% changed nothing.
- The lockbox is now used. Any further price-and-volume idea tested on these dates has no unseen data left.
