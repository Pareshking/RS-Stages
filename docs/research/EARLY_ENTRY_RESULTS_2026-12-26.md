# Can we buy out of a base before momentum does? Results (26 Dec 2026)

Plans, each committed before its run: [1](BASE_TEST_PLAN_2026-12-26.md), [2](BASE_TEST_PLAN_2_2026-12-26.md), [3](STAGE_TEST_PLAN_2026-12-26.md),
[4](GROUP_TEST_PLAN_2026-12-26.md). Code: `scripts/base_test.py`, `stage_test.py`, `stage_hold_test.py`, `group_test.py`, `next_in_line_stress.py`.

## Answer
1. **No. No early-entry rule passed**, over about 2,700 settings: boxes, squeezes, early RS, average crosses, volume gaps, two
   models, Stage 1 and Stage 2 bases rebuilt from weekly bars, with and without sector and industry stages and RS.
2. **Not one judged base rule beat 95% of random picks** from the same pool with the same exit on the Nifty 500 in 2018-2026.
3. **Stage 1 is too early.** After a Stage 4, stocks back above a line still falling trailed the list by 1.7% over the next 63 sessions (t -3.7).
4. **The nearest thing that held is just behind the leaders:** RS places 21-90 led all members on all four histories. It is not proven, and it is momentum
   (monthly correlation with the momentum book 0.87), not a base.
5. **No rule here made 20% every year, or 10 points over the index in every up year.** The momentum book did the first in 11 of 17 years.

## Judged on Nifty 500, 2018-2026 (list 9.9% a year; momentum book 22.8%; after costs, before tax)
| Rule, chosen on 2010-2017 | A year | Beats random | t | Total Market since Nov 2021 (list 12.9%) | 1999-2009 (list 26.3%) |
|---|---|---|---|---|---|
| Box breakout | 12.1% | 6% | 0.2 | 17.3% | 35.7% |
| Stage 1 to 2, site's labels | 5.4% | 1% | -1.0 | 10.0% | 23.7% |
| Squeeze | 12.7% | 37% | 0.6 | 10.7% | 28.2% |
| Early RS | 14.3% | 30% | 0.8 | 20.3% | 26.6% |
| 50/200-day cross | 9.4% | 4% | -0.4 | 8.5% | 34.0% |
| Models: ridge / trees | 10.9 / 13.7% | 16 / 55% | 0.0 / 0.8 | - | - |
| Volume gap | 11.2% | 19% | 0.2 | 16.4% | 38.1% |
| Strong sector, near high | 7.6% | 1% | -0.8 | 11.6% | 37.1% |
| All signs together | 11.2% | 19% | 0.2 | 15.9% | 30.3% |
| Rebuilt Stage 1, about to / breaking out | 10.8 / 8.7% | 2 / 0% | -0.1 / -0.5 | 15.0 / 15.5% | 26.4 / 11.7% |
| Rebuilt Stage 2 base, about to / breaking out | 13.3 / 7.3% | 5 / 0% | 0.5 / -0.8 | 19.4 / 18.3% | 32.1 / 33.2% |
| Weinstein as written (all confirmations) | 0.9% | 0% | -1.7 | 16.5% | 16.2% |
| The same, held a year (follow-up) | 1.6% | 0% | -1.6 | 16.9% | 26.0% |

Random picks do well (13-17%) because they share the useful part: buy above the long average, sell below it.

**Selling when a stock reaches the momentum top 20 cost 3 to 7 points a year in 2010-2017 and 2 to 5 since, in every family of round 1.** The winners make their money after that.

**Sector and industry gates** (Stage 2, just turned, RS, breadth) lowered the return on average in most cases; none helped on all four histories.

**As single trades** Weinstein's full signal led the list by 8, 18 and 13% over the next year on the three histories, and doubled more often than new momentum
entries (12 against 7%, 21 against 11%, 17 against 16%). It did not survive as an account: the winners came together in a few good years, and 17 of the 18
neighbouring bases trailed the list in 2018-2026.

## What held: next in line
RS places 21-90 among stocks within 20% of the 52-week high, best place first, 20 places, weekly review, sold on a weekly close under the 30-week line.

| | A year | All members | Momentum book |
|---|---|---|---|
| Nifty 500, 2010-2017 | 26.3% | 12.0% | 29.3% |
| Nifty 500, 2018-2026 | 18.1% | 9.9% | 22.8% |
| Total Market since Nov 2021 | 21.8% | 12.9% | 25.1% |
| Nifty 500, 1999-2009 | 38.8% | 26.3% | 45.1% |

- 2010-2026: 21.9% a year against 10.9%, t 2.8, worst fall -36%, 9 of 17 years at 20% or more, three losing years (2025: -17%). In 1999-2009 it fell 66%.
- Behind the momentum book on all four. Half in each: 24.0% against 25.8%, Sharpe 1.27 against 1.32, worst fall -34% against -33%. **It adds little to a momentum book.**
- Filled from the top, it in practice buys places 21 to about 40. About two thirds of a near-identical list reached the momentum top 20, half of those
  within 7 sessions and after a rise of 5%.
- The threshold for "proven" was t >= 3 on 2018-2026. This has under 2 there, and was found by searching.

## The site's stage names are wrong
Section 5 calls "below a rising line" Stage 1 and "above a falling line" Stage 3. 88% of its Stage 1 spells begin in Stage 2: pullbacks. 88% of its Stage 3
spells begin in Stage 4: recoveries. Both last about 7 sessions. With memory of the last trend the names come right, but the advice then has to be set again:

| Next 63 sessions, against the list | Nifty 500 | Total Market |
|---|---|---|
| Pullbacks (site: Stage 1, WATCH) | -0.1% (t -0.3) | +0.2% |
| Recoveries (site: Stage 3, REDUCE or SELL) | -1.3% (t -3.1) | -0.8% |

Rows use the corrected names. So the actions are about right and the names are not.

## Limits
- 2018-2026 was looked at by every round. Industry labels are today's, not each date's. Costs of 0.15% a side are too low for 1999-2004.
- Before tax: a weekly book pays mostly short-term rates. Dividends are left out everywhere.
- Untested for lack of dated data: earnings growth, promoter holding and pledges, delivery percentage.
