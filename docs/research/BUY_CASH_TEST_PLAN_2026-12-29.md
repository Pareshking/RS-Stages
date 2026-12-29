# Should the BUY portfolio hold cash in a weak market? Plan, written before the test

The owner asked for the rule Surge's cash version uses to be tested on the BUY portfolio.

**The rule, unchanged from `climb.half_step`:** when a week ends with the Nifty 500 at or below its 200-day average (exponential), half of every holding is sold at the next close. When a week ends above it, the money goes back in. Cash earns nothing.

**Beside it, for understanding only, not to choose from:** all in cash instead of half; no new purchases while the market is weak; half with a simple 200-day average; half with cash earning 4% a year;
and a fixed share always in cash, equal to the average share the rule held. Any cash makes falls smaller, so the rule must beat that last line to be worth its trouble.

Same data, 25 runs, 0.30% a side and tax as in BUY_EXIT_TEST_PLAN_2026-12-29.md.

**Pass mark.** Against today's portfolio, return a year divided by max drawdown:
1. is higher in at least 18 of 25 runs on the Total Market 2021 to 2026;
2. has a middle value no lower on each of the other three samples; and
3. is higher than for the fixed cash share in at least three of the four samples.

Surge's own result (24% against 31%, at a cost of 5.6 points a year) was known before this plan.
