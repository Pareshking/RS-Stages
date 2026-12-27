# RS leading price: how long to hold, and when to sell. Results (27 Dec 2026)

Plan: RS_LEADING_PLAN_2026-12-27.md. Script: `scripts/rs_leading.py`. After costs, before tax, idle money earning nothing.

## The signal is slow
Average return over the index list after a stock joins the list, by day:

| Sessions held | Nifty 500 2010-2026 | Total Market 2021-2026 | Nifty 500 1999-2009 |
|---|---|---|---|
| 10 | -0.6 | -0.8 | -0.6 |
| 21 | 0.0 | 0.0 | -0.6 |
| 63 | +1.3 | -0.6 | +0.7 |
| 126 | +4.2 (t 3.7) | +2.4 (t 1.1) | +1.7 (t 0.8) |
| 189 | +5.5 (t 3.7) | +3.2 (t 1.4) | +0.6 (t 0.3) |
| 252 | +7.2 (t 4.1) | +4.4 (t 1.7) | +2.8 (t 1.2) |

No gain for one to two months, then a lead that builds up to a year, the same shape on all three. Only the longest history is beyond chance. Exits that react quickly (its strength line turning, an 8% stop) did worst.

## The choice made on 2010-2017, judged on other years
Buy only while the Nifty 500 is above its 200-day average; sell below the stock's own 200-day average.

| | A year / largest fall | All stocks equally | Beats random portfolios |
|---|---|---|---|
| Nifty 500 2018-2026 | 10.1% / -26% | 9.8% / -57% | 93% |
| Total Market 2021-2026 | 16.0% / -24% | 12.9% / -25% | 95% |
| Nifty 500 1999-2009 | 22.0% / -48% | 26.3% / -71% | 82% |

**It fails the pass mark**, on 1999-2009. It fell much less than the market there and in 2018-2026. The ranking of the 72 combinations in 2010-17 says little about 2018-26 (rank link 0.3), so fine tuning is not worth it.

## Best-looking versions, found after seeing the results (weaker evidence)
Average of five buying days (lowest to highest); random portfolios sold by the same exit.

| | Nifty 500 2010-2026 | Total Market 2021-2026 | Nifty 500 1999-2009 |
|---|---|---|---|
| Index above 200-day; sell 25% below its high, no time limit | 15.0% (13.1-18.7), -27%, beats 92% | 15.7% (11.6-20.8), -23%, beats 84% | 26.2% (23.5-30.4), -46%, beats 96% |
| No index condition; sell 25% below its high, no time limit | 16.4% (15.4-17.3), -30%, beats 68% | 21.5% (19.0-27.3), -26%, beats 92% | 19.0% (14.4-24.8), -65%, beats 36% |
| No index condition; hold a year | 18.0% (16.9-18.8), -41%, beats 100% | 16.7% (11.4-19.7), -28%, beats 80% | 19.1% (17.0-22.1), -75%, beats 52% |
| Surge, for comparison | 21.1%, -45% | 30.6%, -31% | 37.7%, -66% |

- The first keeps up with or beats all stocks held equally on all three histories, with a much smaller fall on the two long ones (-27% against -57%, -46% against -71%). The buying day alone moves it by 6 to 9 points a year.
- **It does not beat Surge on any history**, and its months move closely with Surge's (link 0.7 to 0.85).
- Half in Surge and half in the first version: 18.5% / -33%, 23.4% / -25%, 34.7% / -53%. Surge with just enough cash for the same fall made 17.2%, 25.3% and 29.4%, so the pair was better on two histories and worse on the latest.

## Conclusion
The holding period was the main fault of the first test: this is a hold for six months to a year, not for three months. With an index condition and a wide exit it is a calmer portfolio than Surge, not a better one.
