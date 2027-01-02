# Quantpedia strategies against "1.5 times the Nifty, and less of the falls": the plan

Written 2 January 2027, before any of them was run. The owner's request: find high-return strategies on quantpedia.com, test them long only, "nifty 10% up, portfolio must be 15% up or more, but downside captured".

## The mark, fixed now

Everything is price only, after 0.15% a side, against the Nifty 500. A strategy **meets the target** only if all four hold in every history where it can be tested:

1. **Return:** its CAGR is at least 1.5 times the Nifty 500's.
2. **Falls:** its max drawdown is no deeper than the Nifty 500's, and over the months in which the index fell it lost no more than the index did (down capture of 100% or less).
3. **Often enough:** in at least half of all 3-year stretches it made 1.5 times the index (or simply made money where the index did not).
4. **Costs:** point 1 still holds at 0.40% a side.

Each strategy has **one** setting, below. No setting changes after the first run; a mistake in the code is corrected and noted. Meeting the target on old prices is a reason to follow something on paper, not proof: these prices have been used for thousands of tests.

"1.5 times" is measured on the whole return, not in each single year. A portfolio that rises 1.5 times as much as the index in every rise and falls less in every fall does not exist in any published source found here.

## What Quantpedia offers

About 80 strategies can be read without paying. Left out, with the reason:
- needing shorts, futures, options, currencies, crypto or single commodities: about 35;
- needing data we do not have: short interest, buybacks, 13F filings, ESG scores, filing texts, R&D, current assets, volatility futures;
- **already tested on these prices:** momentum, ten-stock momentum, 52-week high, consistent momentum, momentum with volume, momentum with volatility, low volatility, sector momentum, short-term reversal, small companies, return on assets, F-score with reversal, reversal into results, drift after results, accruals and asset growth (PUBLISHED_15_RESULTS_2027-01-01.md);
- rotation between sector and country indices: screened on 2 January in the owner's Sector-Rotation project (626 set-ups, none reliable).

## A. Choosing stocks

Lists, who can be bought, starting weeks, benchmark and dead stocks are those of PUBLISHED_15_PLAN_2027-01-01.md. Money not in stocks earns 5% a year.

| Quantpedia | Strategy | Setting |
|---|---|---|
| 0144 | Trend following | Buy a close at or above every earlier close; sell below the highest close since bought less 10 average true ranges (45 sessions). All such stocks, equal weight but at most 5% each, checked daily |
| 0136 | Residual momentum | Top tenth by the 12-month return the market does not explain, latest month left out, over its swings; 36-month regression on the list's average (their three factors are not kept up to date for India); monthly |
| 0077 | Low beta | Lowest tenth by one-year beta; monthly, without their borrowing |
| 0125 | 12-month cycle | Top tenth by the return of the same calendar month a year ago; monthly |
| 0026 | Value | Top tenth by equity and reserves over market value; monthly, from August 2015 |
| 0122 | Momentum with asset growth | Of the tenth whose capital grew most, the fifth with the best return of months 12 to 2; monthly, from August 2016 |
| 0080 | Results premium | Stocks that gave results in the same month a year ago; monthly, from 2020. Their volume rule needs four years of dates, which we lack |
| 0238 | Reversal into the next results | The tenth that did worst at their last results, bought at the close before the results session, sold a session after it; at most 5% a stock, from 2019 |

## B. Timing the index

In the Nifty 500 or in cash, 0.05% a side. They cannot hold more than the index, so they can hardly reach 1.5 times its return. They are run because they may fall less.

| Quantpedia | Strategy | Setting |
|---|---|---|
| 0118, 0001 | Trend | In when above its 10-month average at the month end |
| 0031 | Halloween | In from the end of October to the end of April |
| 0041 | Turn of the month | Bought at the close before the last session, sold at the third session's close |
| 0102 | Option expiry week | In during the week of the monthly expiry |
| 0083 | Before holidays | In on the session before a weekday on which NSE is closed |
| 0096 | Oil | In when last month's Brent change points to a return above cash, regression on all earlier months |

## C. Their allocation rules, with Surge as the share holding

Surge already returns more than 1.5 times the index; its falls are what fails. So their rules for mixing holdings are used on it. Gold is GOLDBEES, so these run from 2010 only. 0.15% a side on what is moved.

| Name | Setting |
|---|---|
| C0 | Surge alone (reference) |
| C1 | Three quarters Surge, a quarter gold, reset yearly (reference, tested in December) |
| C2, from 0001 | Half Surge, half gold; each only while above its own 10-month average, otherwise cash; monthly |
| C3, from 0044 | All in Surge or all in gold, whichever did better over the last quarter; quarterly |
| C4, from 0002 | The best three by 12-month return of: Surge, trend following (0144), low volatility, gold, Nasdaq 100 fund; monthly |
| C5 | A third each in Surge, trend following (0144) and gold, reset yearly |

C's results use Surge, whose rule was chosen on this same history, so they flatter it.

## Checks

- Signals recomputed on files cut short at past dates must not change.
- Trend following is built a second time in separate code.
- The best of the batch is rerun with other trading weeks, one by one.
