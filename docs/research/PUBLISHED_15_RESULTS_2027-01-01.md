# Fifteen published strategies, tested as one batch: the results

Plan and hurdle, written first: `PUBLISHED_15_PLAN_2027-01-01.md`. Script: `scripts/published_15.py`. Checks: `scripts/published_15_check.py`.

## Answer

**Three of 16 tests clear the hurdle: momentum (1), consistent momentum (4) and low accruals (15a). None is a reason to change anything.**

- Momentum and consistent momentum are close relatives of Surge: their leads move with Surge's at 0.86 and 0.80. Both earned less than Surge in all three histories.
- Low accruals clears it on paper only. Choosing in August instead of June drops the t-stat from 3.0 to 1.8; December gives 0.0. Companies that failed are missing from the accounts, and it has no separate history to confirm it.
- Drift after results (14) is the most interesting fail. It has a t-stat of 3.0 on the main history and moves little with Surge (0.33), but it lost to its benchmark in 2007 to 2009.

## The log

Lead is in points a year over an equal-weight benchmark, after 0.15% a side. "t" is the t-stat of the monthly lead. Main history: Nifty 500, February 2010 to December 2026 unless noted.

| # | Strategy | A year | Benchmark | Lead | t | Lead at 0.40% | 1999-2009: lead, t | Total Market 2021-26: lead, t | Result |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Momentum factor | 19.5% | 10.9% | 8.6 | **3.17** | 6.5 | 4.5, 0.68 | 11.1, 2.35 | **Passes** |
| 2 | Ten best by momentum | 17.1% | 10.9% | 6.2 | 2.03 | 5.7 | 0.5, 0.47 | 13.3, 2.01 | Not proven |
| 3 | 52-week high | 19.2% | 10.9% | 8.2 | **3.04** | 6.4 | 0.1, -0.44 | 5.0, 1.61 | Fails: average monthly lead below zero in 1999-2009 |
| 4 | Consistent momentum | 19.9% | 10.9% | 9.0 | **3.28** | 7.9 | 1.2, 0.23 | 11.5, 2.17 | **Passes** |
| 5 | Momentum and volume | 13.8% | 10.9% | 2.8 | 0.90 | 0.5 | -6.2, -0.23 | 7.1, 1.37 | Fails |
| 6 | Low volatility | 13.2% | 10.9% | 2.3 | 0.17 | 1.4 | -4.4, -1.20 | -5.0, -1.21 | Fails |
| 7 | Momentum among volatile | 14.0% | 10.9% | 3.0 | 1.58 | 2.1 | -12.5, -1.38 | 9.0, 1.70 | Fails |
| 8 | Sector momentum | 15.4% | 10.9% | 4.4 | 1.72 | 2.5 | 7.8, 1.09 | 2.4, 0.62 | Fails |
| 9 | Short-term reversal | 1.7% | 10.9% | -9.3 | -2.96 | -14.5 | -10.5, -2.21 | -5.6, -1.95 | Fails, as expected |
| 10 | Small companies (from Aug 2015) | 15.0% | 13.5% | 1.5 | 1.07 | 1.1 | no accounts | 0.2, 0.43 | Fails, as expected |
| 11 | Return on assets (from Aug 2015) | 11.6% | 13.7% | -2.2 | -1.79 | -2.4 | no accounts | -3.8, -2.81 | Fails |
| 12 | F-score and reversal (from Aug 2016) | 12.4% | 14.2% | -1.8 | -0.48 | -7.3 | no accounts | -1.0, -0.32 | Fails |
| 13 | Reversal into results (2010-15, 2019-26) | 6.4% | 12.5% | -6.1 | -3.04 | -14.0 | 8.7, 1.73 (2007-09) | -11.8, -4.47 | Fails |
| 14 | Drift after results (2010-15, 2019-26) | 17.9% | 12.5% | 5.4 | **3.02** | 1.9 | -0.9, -0.46 (2007-09) | 9.0, 5.57 | Fails: behind in 2007-09 |
| 15a | Low accruals (from Aug 2016) | 21.3% | 14.2% | 7.1 | **3.08** | 6.6 | no accounts | 4.1, 1.48 | **Passes on paper**; see below |
| 15b | Slow asset growth (from Aug 2016) | 13.7% | 14.3% | -0.6 | 0.23 | -1.0 | no accounts | 1.4, 0.55 | Fails |

Surge over the same months: 22.9% from 2010, 34.9% in 1999-2009, 29.2% in Total Market, 24.4% against low accruals' 21.3%, and 27.3% against drift's 17.9%. Surge's rule was chosen on this history, so its figures flatter it. The fifteen were not.

Total Market 2021-26 overlaps the main history, so it is not a separate confirmation.

## The batch as a whole

- **Deflated Sharpe.** The steadiest of the 16 is drift after results. The chance that it beats the luckiest of 16 rules without skill is **39%**. The usual bar is 95%. So no single winner here is proven once the number of tries is counted.
- **Overfitting of group A.** In 24% of splits, the best rule of one half fell below the middle in the other half. Momentum tends to stay ahead.
- Five tests reached a t-stat of 3, where luck among 16 would give a best of about 1.8. So there is something real in the batch, mostly momentum under several names.

## Number 14, drift after results

Because 5.57 in Total Market looked too good, it was taken apart. Each result was followed on its own, in the Nifty 500:

| First reaction (3 sessions) | Lead 10 sessions later | 20 | 60 |
|---|---|---|---|
| Worst fifth, -7.1% | -0.6% | -0.7% | -1.5% |
| Second | -0.1% | -0.3% | -0.4% |
| Middle | -0.1% | -0.2% | -0.1% |
| Fourth | 0.1% | 0.2% | 0.5% |
| Best fifth, +7.6% | 0.6% | 1.1% | 1.6% |

The steps run in order, and the best fifth was ahead in 75% of 53 quarters. No error was found. Against it: 1.6% before costs is small next to a round trip of 0.3% to 0.8%; the lead was only 1.9 points (t 0.7) in 2010 to mid-2015; it was behind in 2007-09; and mid-2015 to 2018 has no results dates.

## Number 15a, low accruals

| Chosen at the end of | Lead a year (average monthly lead times 12) | t |
|---|---|---|
| June (the plan) | 6.6 | 3.04 |
| July | 5.5 | 2.59 |
| August | 5.0 | 1.84 |
| September | 5.4 | 1.65 |
| December | 0.0 | 0.01 |

(This small table uses a single starting week for the benchmark, hence 3.04 and not 3.08.) There are only 11 yearly choices. The accounts are today's figures, not those first filed.

## Checks

| Check | Result |
|---|---|
| Signals rebuilt from files cut short at 6 dates | 54 portfolios, none different |
| 200 random tenths before costs | Average t 0.06, spread 0.96, largest 2.61 |
| Strategy 1 built again in separate code | 19.1% and t 2.94, against 19.5% and 3.17; one starting week instead of four |
| Benchmark against IIM Ahmedabad's market return | Move together at 0.93 |
| Strategy 1's lead against their momentum factor | 0.67; return over swings 0.73, theirs 0.88 (theirs also shorts losers and has no costs) |
| Strategy 10's lead against their size factor | 0.62; theirs earned nothing over these years |

The second build also shows how thin the margin is: 2.94 would have failed. Treat anything near 3 as borderline.

## Changes from the plan

- The first run left out 13 and 14 for 2007-2009, although the plan asked for every history that can be tested. Adding it turned 14 from a pass into a fail. No setting was changed.
- Two details the plan did not spell out: accounts without a known results date count as known 85 days after the year end, and the share-count point of the F-score allows 2% for rounding.
- 13 is bought at the same close that completes its signal, as the plan's table says. That favours it, and it still lost.

## Limits

- All of these prices have been used for thousands of earlier tests here. Only results from now on are truly new.
- Prices leave out dividends.
- Failed companies are missing from the accounts before about 2021.
- Sector labels are today's.
