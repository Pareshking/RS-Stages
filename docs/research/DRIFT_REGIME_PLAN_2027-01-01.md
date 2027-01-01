# "Drift regimes" (arXiv 2511.12490): plan, written before the run (1 Jan 2027)

**The claim.** On S&P 500 stocks: Sharpe 13, +158.6% a year, 12% volatility. Each day, among stocks that rose on over 60% of the last 63 sessions, buy low-priced recent losers and short high-priced recent
winners: score = 0.7 x rank of (1 / price) + 0.3 x z-score of minus the 10-day return.

**Doubts from reading it.** It uses only today's index members. It does not say whether price is adjusted for later splits; if it is, a low old price partly means "rose a lot later".
Its tables disagree: year 3 is +62.0%, yet wealth grows 11.7 times in that year.

**Data.** Nifty 500 1999-2009, Nifty 500 2010-2026, Nifty Total Market Nov 2021-2026. Members as of each date.

**Part A, as published** (half long, half short, daily, no market exposure), without look-ahead: the price as printed that day, members of that day, traded at the next close.
Then one change at a time, added up, to see what creates the claimed result: (1) traded at the same close; (2) adjusted price; (3) today's members only; (4) earning the same day's move that made the signal.
Costs: their 0.006% and our 0.15% a side. The short side is mostly not possible in India (only futures stocks), so Part A tests the claim, not something to trade.

**Part B, what could be used here** (long only, 0.15% a side, average of four review dates, against Surge):
1. the 20 highest scores among drift stocks, changed weekly; 2. the same, monthly; 3. all drift stocks equally, monthly; 4. Surge, buying only drift stocks.

**Pass mark for Part B**, on all three histories: a higher return than Surge; or a largest fall at least a quarter smaller for at most 2 points a year.
