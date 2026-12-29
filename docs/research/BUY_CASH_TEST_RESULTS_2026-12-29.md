# Should the BUY portfolio hold cash in a weak market? Results

Plan: BUY_CASH_TEST_PLAN_2026-12-29.md. Code: scripts/buy_cash_test.py.

**It failed all three conditions. The BUY portfolio stays fully invested.**

Middle of 25 runs after 0.30% a side and tax: return a year / max drawdown, and return divided by drawdown.

| | Total Market 2021-26 | Nifty 500 2021-26 | Nifty 500 2010-20 | 1999-2009 |
|---|---|---|---|---|
| Today | 27.9 / -36, 0.78 | 29.5 / -38, 0.77 | 16.9 / -50, 0.34 | 33.8 / -77, 0.44 |
| **Half in cash while weak** | **20.6 / -33, 0.63** | **24.8 / -33, 0.72** | **14.0 / -43, 0.33** | **36.1 / -67, 0.54** |
| Fixed share always in cash | 24.8 / -32, 0.77 | 26.6 / -35, 0.76 | 14.6 / -44, 0.33 | 28.2 / -69, 0.41 |
| All in cash while weak | 15.9 / -34, 0.47 | 17.6 / -33, 0.54 | 10.5 / -29, 0.38 | 35.3 / -56, 0.62 |
| No new purchases while weak | 25.2 / -35, 0.73 | 29.8 / -35, 0.89 | 16.3 / -45, 0.35 | 36.6 / -76, 0.48 |
| Half, simple average | 19.6 / -34, 0.58 | 22.2 / -35, 0.64 | 14.2 / -42, 0.34 | 35.4 / -66, 0.54 |
| Half, cash earns 4% | 21.1 / -32, 0.66 | 25.3 / -32, 0.75 | 14.7 / -42, 0.35 | 37.1 / -65, 0.57 |

- Condition 1: a better ratio in 0 of 25 runs on the Total Market. Condition 2: lower on both Nifty 500 samples. Condition 3: better than the fixed share on one sample of four (11% cash on the Total Market, 10%, 14% and 18%).
- It moved in or out of cash 22 times in five years on the Total Market. Each round trip pays costs and tax, and it buys back higher after a false alarm.
- It worked in 1999-2009, which held two long crashes. That is what such a rule is for: it is an insurance against a long crash, and it has cost 3 to 7 points a year since 2010.
- "No new purchases while weak" did well on three samples and worse on the Total Market, which is what the portfolio buys from. It was in the plan for understanding only, so it is an idea for a later test, not a result.

The simulator gives the same values as buy_exit_test.py when no cash rule is used. A first run counted the months before the index history begins (June 1999) as weak; this table is from the corrected run.
