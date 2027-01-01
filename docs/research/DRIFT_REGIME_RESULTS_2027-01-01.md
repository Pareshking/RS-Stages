# "Drift regimes" (arXiv 2511.12490): results (1 Jan 2027)

Plan: DRIFT_REGIME_PLAN_2027-01-01.md. Script: `scripts/drift_regime.py`. All of this history had been seen before.

**The claim does not hold on Indian stocks, and nothing usable came out of it. Surge stays as it is.**

## Part A: the published long-short rule. Claimed: Sharpe 13.2, +158.6% a year
| Without look-ahead | Nifty 500 1999-2009 | Nifty 500 2010-2026 | Total Market 2021-2026 |
|---|---|---|---|
| Sharpe at the paper's cost (0.006%) | -0.45 | 0.27 | 0.27 |
| Return a year at that cost | -7.2% | 2.2% | 2.5% |
| Return a year at 0.15% a side | -18.6% | -13.6% | -16.2% |
| Stocks that pass the filter (paper: 35%) | 3% | 4% | 4% |

On Nifty 500 in the paper's own test years the Sharpe was 1.5 (2010-11), -1.4 (2015-16) and -0.8 (2020-21), against 16.9, 22.9 and 5.1 claimed.

**Kinder version, tried after seeing this** (weaker evidence): taking the 35% of stocks with the most up days gives Sharpe 1.35, 1.01 and 1.31 at the paper's cost, and loses 4 to 11% a year at 0.15%. With no filter at all it is
2.62, 0.48 and 1.41, so the filter, the paper's main idea, helps in only one of the three histories.

**Where does 13 come from? Not found.** Trading at the same close, adjusted prices and today's members did not create it. Earning the same day's move does give Sharpes of that size (8 to 12), but negative. The paper's code was not checked.

## Faults inside the paper
- Year 3 returned 62.0% (table 1), yet wealth went from $9.4m to $110.4m in it (table 3), 11.7 times. With 62% it would end near $15m, not $110m.
- "35% of the universe" passes the filter, about 175 of 500 stocks, yet it holds 187 long and 189 short.
- It tests 3 chosen periods of the 20 years and uses only today's members, which it admits.

## Part B: long only, against Surge (return a year / largest fall, 0.15% a side)
| | Nifty 500 1999-2009 | Nifty 500 2010-2026 | Total Market 2021-2026 |
|---|---|---|---|
| Surge | 35.2% / -66% | 22.1% / -42% | 29.4% / -35% |
| 1 Top 20 scores, weekly | 30.4% / -40% | 9.4% / -32% | 8.0% / -37% |
| 2 Top 20 scores, monthly | 30.9% / -48% | 12.8% / -32% | 12.4% / -27% |
| 3 All drift stocks equally | 27.8% / -44% | 10.7% / -33% | 10.2% / -28% |
| 4 Surge, buying only drift stocks | 41.3% / -40% | 17.5% / -46% | 22.6% / -27% |
| All stocks equally | 26.3% / -71% | 10.9% / -57% | 12.9% / -25% |

None passes. Number 4 is far better than Surge in 1999-2009 and 5 to 7 points a year worse on both later histories.

## Limits
Indian stocks, not the S&P 500, so this does not disprove the US result. Shorting is assumed free and always possible, which flatters Part A. Tax is left out.
