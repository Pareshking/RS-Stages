# Fifteen published strategies, tested as one batch: the plan

Written 1 January 2027, before any of them was run. The user's request: test the fifteen "as one batch against a hurdle you set beforehand, not one at a time until something works".

## The hurdle, fixed now

A strategy passes only if all three hold:

1. **After costs of 0.15% a side, it beats its benchmark with a t-stat above 3.** Monthly lead over the benchmark, Newey-West with 6 lags, on the main history.
2. The lead is still above zero at 0.40% a side.
3. The lead is above zero in every other history where it can be tested.

A t-stat of 2 to 3 is "not proven": written down, not tuned, not run again with other settings. Each strategy has **one** setting, below. No setting changes after the first run; a mistake in the code is corrected and noted in the results.

**What this hurdle can and cannot see.** Over 17 years a t-stat of 3 needs a lead about 0.73 times as large as its own yearly swings. Few real effects are that strong in long-only form. So a fail means "not proven here", not "disproved". With 6 to 11 years of company accounts the needed ratio is 0.9 to 1.2, so the accounts-based group is close to unable to pass. That is known before starting.

## Counting

16 tests: fifteen strategies, with number 15 being two. With 16 rules of no skill, the best t-stat is about 1.8 by luck alone. The results also give the Deflated Sharpe Ratio of the best one and the Probability of Backtest Overfitting of the price-only group. They inform; they do not change the hurdle. Earlier tests on these same prices run into the thousands, so nothing here is out of sample.

## Common rules

- **Main history:** Nifty 500, 2010 to December 2026, with the list as it stood on each date. **Other histories:** Nifty 500 1999 to 2009; Nifty Total Market, November 2021 to December 2026. The last overlaps the main one.
- **Who can be bought:** on the list that day, traded in the last 5 sessions, a year of prices, and not in the lowest tenth of the list by middle daily value traded over 60 sessions.
- **Benchmark:** every stock that can be bought, in equal weight, reset monthly, **without costs**. This is a slightly hard test. For strategies using accounts, only companies whose accounts we have.
- Long only, equal weight. Decided at a close, traded at the next close. "A tenth" means the top tenth of those that can be bought.
- A monthly strategy is run from four starting weeks and averaged, so that one lucky week cannot decide. A strategy held for several months is run as that many overlapping parts.
- A stock that stops trading is sold after 20 silent sessions at half its last price. The benchmark has the same rule.
- Prices leave out dividends on both sides. This slightly understates calm and cheap stocks.

## Group A: prices only

| # | Strategy | Setting |
|---|---|---|
| 1 | Momentum factor | Top tenth by 12-month return leaving out the latest month; monthly |
| 2 | Small momentum portfolio | 10 best by 12-month return; held 12 months |
| 3 | 52-week high | Top tenth by price over 252-session high close; held 3 months |
| 4 | Consistent momentum | In the top tenth both by months 7 to 1 back and by the last 6 months; one month's wait, held 6 months |
| 5 | Momentum and volume | Within strategy 1's tenth, the third with most value traded (60 sessions); monthly. Value traded stands in for shares turned over, which we lack |
| 6 | Low volatility | Calmest tenth by daily swings over 250 sessions; monthly |
| 7 | Momentum among volatile stocks | Top fifth by 6-month return and top fifth by 6-month volatility, leaving out the last week; held 6 months |
| 8 | Sector momentum | The 3 best sectors by 12-month average return, a third each; sectors with 5 or more stocks; monthly. Sectors are today's labels |
| 9 | Short-term reversal | Bottom tenth by last month's return; monthly. Expected to fail |

## Group B: company accounts and results dates

Accounts come from the Paresh repository's Screener file; results times from its `results_told.csv` (2019 on) and NSE's filing list (2007 to mid-2015).

**Limits known now.** Accounts exist for 392 of the 500 members of July 2015 and 484 of July 2021: companies that failed are missing. Figures are as they stand today, not as first filed. There are no total assets, current assets, receivables or share counts. "Capital" below is equity plus reserves plus borrowings, and shares are net profit over earnings a share. Banks and other financial companies are left out of 11, 12 and 15. Accounts are used only once the March results were out; where that time is unknown, from the end of June.

| # | Strategy | Setting |
|---|---|---|
| 10 | Small companies | Smallest tenth by shares times price; yearly, end of June, from 2015. Expected to fail |
| 11 | Return on assets | Top three tenths by net profit over capital; yearly, end of June |
| 12 | F-score and reversal | Worst fifth by last month's return that also score 6 or more of the 8 points we can compute; monthly. The current-ratio point is left out |
| 13 | Reversal into results | Bottom fifth of all stocks by return from 4 to 2 sessions before the results session; bought at the close 2 sessions before, sold at the close 1 session after. Money not in use sits in the benchmark; at most 5% a stock |
| 14 | Drift after results | Return over the benchmark in the 3 sessions around results; top fifth against all results of the past 90 days. Bought 2 sessions after, held 60 sessions, checked weekly; at most 5% a stock, the rest in the benchmark |
| 15a | Low accruals | Lowest tenth by (net profit less operating cash) over capital; yearly, end of June |
| 15b | Slow asset growth | Lowest tenth by one-year growth in capital; yearly, end of June |

13 assumes the results date is known two sessions ahead. Companies must give notice, but the exact hour is not known ahead; a small unfair advantage.

Measuring surprise from profits needs quarterly figures, which start in September 2023. That leaves about nine quarters, so it is not run.

## Checks on the work

- Strategy 1's lead must move with IIM Ahmedabad's official momentum factor, and the benchmark with its market return. A risk-adjusted return several times theirs means a bug.
- 200 random tenths, run the same way, must show t-stats centred near zero before costs.
- Strategy 1 is built a second time in separate code.
- The signals are recomputed on a file cut short at several past dates; they must not change.
