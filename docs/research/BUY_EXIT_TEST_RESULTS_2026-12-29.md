# When should the BUY portfolio replace a stock? Results

Plan: BUY_EXIT_TEST_PLAN_2026-12-29.md. Code: scripts/buy_exit_test.py, scripts/buy_exit_check.py.

**No rule passed. The portfolio keeps selling below RS 50.**

Chosen on 2010 to 2020: worst rank held 60, checked weekly. It then failed the first two conditions and missed the third by a wide margin.

Middle of 25 runs, checked weekly, return a year after 0.30% a side and tax / max drawdown. In brackets, runs of 25 that returned more than today's rule.

| Rule | Nifty 500 2010-2020 (to choose) | Total Market 2021-26 | Nifty 500 2021-26 | 1999-2009 |
|---|---|---|---|---|
| RS below 50 only (today) | 16.9 / -50 | 27.9 / -36 | 29.5 / -38 | 33.8 / -77 |
| Worst rank held 30 | 15.5 / -47 (6) | 15.5 / -38 (0) | 19.2 / -42 (0) | 19.7 / -77 (0) |
| Worst rank held 40 | 16.8 / -48 (7) | 14.9 / -41 (0) | 20.7 / -40 (0) | 24.7 / -75 (1) |
| **Worst rank held 60** | **19.6 / -45 (20)** | **15.8 / -39 (0)** | **22.0 / -41 (1)** | **29.2 / -74 (2)** |
| Worst rank held 80 | 18.2 / -45 (17) | 17.0 / -39 (0) | 23.6 / -43 (0) | 34.7 / -73 (9) |
| Worst rank held 100 | 17.2 / -49 (11) | 16.8 / -41 (0) | 25.7 / -40 (1) | 32.1 / -71 (6) |
| Worst rank held 150 | 17.8 / -51 (12) | 20.1 / -42 (1) | 28.0 / -38 (9) | 32.5 / -75 (9) |
| 10% below 52-week high | 13.5 / -31 (0) | 14.7 / -38 (0) | 19.8 / -31 (0) | 27.4 / -50 (2) |
| 15% below | 15.9 / -33 (7) | 20.7 / -39 (1) | 21.8 / -33 (0) | 31.9 / -56 (7) |
| 20% below | 16.9 / -39 (12) | 28.5 / -33 (17) | 29.2 / -35 (12) | 32.2 / -60 (9) |
| 25% below | 14.3 / -45 (0) | 25.7 / -39 (9) | 28.4 / -39 (8) | 31.9 / -60 (7) |
| Below 50-day average | 11.0 / -43 (0) | 18.3 / -39 (0) | 19.9 / -34 (0) | 26.9 / -69 (1) |
| Below 100-day average | 15.0 / -46 (2) | 15.5 / -46 (0) | 19.0 / -43 (0) | 36.5 / -72 (13) |
| Below 200-day average | 17.1 / -45 (9) | 20.2 / -44 (0) | 25.6 / -45 (3) | 32.3 / -77 (12) |
| Rank 90, 20% below, 200-day | 14.9 / -41 (3) | 22.2 / -37 (1) | 27.6 / -34 (6) | 33.0 / -61 (8) |

Checking every four weeks changed no conclusion; scripts/buy_exit_test.py prints all 30.

## What it says

- **Replacing sooner did not pay.** A worst rank held of 30 to 100 lost to today's rule in all 25 runs on the Total Market. It sells 41 to 129 stocks a year against 18, and cuts winners during ordinary pauses.
- **Moving averages did not reduce the fall reliably.** The 100-day and 200-day averages made it deeper after 2021.
- **20% below the high is the only near miss:** about the same return with a smaller fall in all four samples. A second look, made after seeing this, tried 16% to 30% with open gains taxed at the end. On the Total Market 18% and 22% returned 22.3
  and 25.9 with falls of 39 and 37, against 27.2 and 33 for 20% and 26.7 and 36 for today's rule. A limit that works at 20 and not at 18 is mostly luck. On the Nifty 500 and on 1999-2009 every limit from 16% to 20% did make falls smaller.

## Limits

- Differences between rules rest on one history. The 25 runs share most of their stocks, so they are not 25 separate proofs. Month by month, the worst ranks held trailed today's rule on the Total Market with t about -2.
- The main table does not tax gains still open at the end, which favours rules that hold long. Taxing them takes about 1 point off today's rule and changes no conclusion.
- The later years had been seen in earlier BUY tests.
- The simulator reproduces the live BUY portfolio code on the same prices to within 0.00005%.
