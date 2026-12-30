# Which weekday should the weekly portfolios trade? Results (30 Dec 2026)

Plan: WEEKDAY_PLAN_2026-12-30.md. Script: `scripts/weekday_timing.py`. CAGR after 0.15% a side, before tax.

| Portfolio, list | Mon (now) | Tue | Wed | Thu | Fri | Friday minus Monday, 20 pairs: middle (range) |
|---|---|---|---|---|---|---|
| Surge weekly, Total Market since Nov 2021 | 18.7% | 22.1% | 20.8% | 20.7% | 20.8% | +0.6 (-2.0 to +3.3) |
| Surge weekly, Nifty 500 since 2010 | 20.6% | 21.3% | 20.1% | 21.8% | 22.7% | +1.5 (-0.5 to +2.5) |
| Surge weekly, 1999 to 2009 | 21.4% | 22.0% | 21.4% | 24.4% | 24.4% | +1.9 (0.0 to +3.7) |
| BUY, Total Market since Nov 2021 | 25.0% | 24.8% | 27.6% | 28.0% | 22.5% | +0.5 (-4.4 to +3.8) |
| BUY, Nifty 500 since 2010 | 20.7% | 20.0% | 21.2% | 20.3% | 20.6% | -1.5 (-4.3 to +2.1) |
| BUY, 1999 to 2009 | 31.5% | 36.1% | 29.8% | 30.2% | 31.0% | +0.5 (-7.4 to +8.2) |

**Friday fails the mark for both**: the gap had to be above 1 point on all three lists. Monday stays.

- **BUY:** no weekday leads on more than one list. Added after the first look: with 24 different starting weeks, Friday was behind Monday by 4.3 points on the Total Market (behind in all 24) and by 1.1 on the Nifty 500, and ahead by 1.7 in 1999 to 2009.
- **Surge weekly:** Friday was a little ahead on all three lists, but by only 0.6 on the list the portfolio really uses. Max drawdowns were alike: 36.7% on Monday and 36.5% on Friday there.
- The starting week alone moved BUY's Total Market result between 24.9% and 31.5%, more than any gap between weekdays. That is also why BUY shows 25.0% here and 30.5% in MONTH_END_TIMING_RESULTS_2026-12-30.md, which starts two months later.
- Over the same dates this simulation gives 18.7% for Surge weekly and 25.0% for BUY; the site's own backtests give 19.7% and 26.2%, partly because they start one trading day earlier.

Limit: every rule here was chosen after seeing most of these years, so expect less than these figures.
