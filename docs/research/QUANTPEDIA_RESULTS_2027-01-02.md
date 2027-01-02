# Quantpedia strategies against "1.5 times the Nifty, and less of the falls": the results

Plan and mark, written first: `QUANTPEDIA_PLAN_2027-01-02.md`. Script: `scripts/quantpedia.py`. Checks: `scripts/quantpedia_check.py`. Price only, after 0.15% a side, before tax.

## Answer

1. **No Quantpedia strategy meets the target alone.** The best, trend following (0144), made 1.8 times the Nifty 500 from 2010 with a slightly smaller fall. It fails on the Total Market (fell 24%, the index 19%) and in 1999-2009 (1.1 times).
2. **Surge already has the return:** 2.0 to 2.6 times the index in all three histories. What fails is the fall: 40% from 2010 against the index's 38%, and 33% against 19% on the Total Market.
3. **Gold mends most of that; the new strategies do not.** One mix met the mark on both lists it was planned for: a third each in Surge, trend following and gold (C5). But trend following moves with Surge at 0.91, and two thirds Surge with a third
   gold did as well without it. That second mix was looked at **after** the results, so it is weaker evidence.
4. **Nothing passes everywhere.** In 1999-2009, added as a check with gold at monthly dollar prices, both mixes beat 1.5 times in fewer than half of the 3-year stretches.
5. **No portfolio here rises 15% when the index rises 10%.** The Surge and gold mix gained about 92% of the index's rising months and lost 36% of its falling ones. It gets ahead by losing less, not by rising more.

## The log

"Times" is CAGR over the Nifty 500's (10.9%, 10.0% and 17.4% a year). "Down" is the share of the index's falling months it took. "Often" is the share of 3-year stretches with 1.5 times the index.

| | Nifty 500, 2010-26: CAGR, times | Max drawdown (index -38%) | Down | Often | Total Market, 2021-26: times, max drawdown (index -19%) | 1999-2009: times, max drawdown (index -68%) | Meets the mark |
|---|---|---|---|---|---|---|---|
| 0144 Trend following | 20.0%, 1.8 | -35% | 71% | 68% | 1.9, -24% | 1.1, -62% | Nifty 500 only |
| 0136 Residual momentum | 16.2%, 1.49 | -42% | 94% | 48% | 1.8, -27% | 1.7, -72% | No |
| 0077 Low beta | 13.9%, 1.3 | -30% | 54% | 24% | 0.9, -19% | 1.0, -49% | No |
| 0125 12-month cycle | 9.1%, 0.8 | -61% | 132% | 5% | 1.4, -30% | 1.4, -75% | No |
| 0026 Value (from Aug 2015) | 12.2%, 1.1 | **-79%** | 175% | 48% | 2.0, -27% | no accounts | No |
| 0122 Momentum with asset growth (from Aug 2016) | 18.7%, 1.6 | -42% | 101% | 44% | 2.2, -31% | no accounts | No |
| 0080 Results premium (from Mar 2020) | 17.0%, 1.1 | -31% | 74% | 0% | 0.7, -28% | no dates | No |
| 0238 Reversal into next results (from Aug 2019) | -1.2% | -20% | 22% | 0% | -0.9, -37% | no dates | No |
| 0118 Trend, index or cash | 7.8%, 0.7 | -23% | 56% | 0% | 0.5, -19% | 0.9, -34% | No |
| 0031 Halloween | 5.3%, 0.5 | -38% | 58% | 7% | 0.7, -17% | 0.8, -54% | No |
| 0041 Turn of the month | 11.0%, 1.0 | -15% | -6% | 10% | 1.1, -9% | 1.1, -24% | No |
| 0102 Option expiry week | 5.2%, 0.5 | -21% | 17% | 7% | 0.8, -9% | 0.7, -22% | No |
| 0083 Before holidays | 5.4%, 0.5 | -9% | -5% | 13% | 0.4, -6% | 0.3, -15% | No |
| 0096 Oil | 11.7%, 1.1 | -19% | 67% | 23% | 0.9, -19% | 0.9, -64% | No |
| C0 Surge alone | 22.6%, 2.1 | -40% | 78% | 74% | 2.6, -33% | 2.0, -65% | 1999-2009 only |
| C1 Surge 3/4, gold 1/4 | 21.2%, 2.0 | -30% | 46% | 57% | 2.7, -22% | see below | Nifty 500 only |
| C2 Surge and gold, each above 10 months | 13.9%, 1.3 | -22% | 9% | 21% | 2.3, -15% | | Total Market only |
| C3 Surge or gold, last quarter | 19.8%, 1.8 | -45% | 14% | 49% | 3.5, -24% | | No |
| C4 Best three of five | 19.4%, 1.5 | -29% | 42% | 39% | 2.5, -18% | | Total Market only |
| **C5 Surge, trend following, gold** | 19.4%, 1.8 | -27% | 33% | 55% | 2.4, -17% | see below | **Both lists planned** |

The Total Market years lie inside the main history, so they are not a second confirmation.

- **Timing the index** never came near 1.5 times, as the plan expected. Turn of the month matched the index with less than half its fall at 0.05% a side; at 0.40% a side nothing is left (2.1% a year).
- **Value** shows why a high published return is not enough: it fell 79%.
- Against an equal-weight list, only trend following has a t-stat above 3 (3.3), on one list. Elsewhere it is 2.1 and -1.0.

## Taking the mix apart

| | Nifty 500, 2010-26: CAGR, max drawdown, often | Total Market, 2021-26 | 1999-2009, from month ends (index 17.4%, -61%) |
|---|---|---|---|
| C5: a third each in Surge, trend, gold | 19.4%, -27%, 55% | 23.5%, -17%, 96% | 25.9% (1.49 times), -43%, 25% |
| **Surge two thirds, gold one third** (seen afterwards) | 20.5%, -28%, 52% | 26.6%, -18.7%, 96% | 30.5% (1.8 times), -44%, 42% |
| C1: Surge 3/4, gold 1/4 | 21.2%, -30%, 57% | 26.7%, -22%, 100% | 31.7% (1.8 times), -49%, 46% |
| Surge and trend, no gold | 21.3%, -37%, 75% | 22.1%, -28%, 100% | |
| C5 if gold had earned 5% a year | 16.8%, -27%, 36% | 18.1%, -18%, 71% | |
| C5 with cash instead of gold | 16.4%, -25%, 36% | 17.0%, -18%, 25% | |

- **Most of the smaller fall comes from holding less in shares; the good return comes from gold's good years.** Gold made 72% in 2025 while Surge lost 21%. With gold at 5% a year the return is still 1.55 times the index, but less than half of the 3-year stretches meet the mark.
- **Two thirds and one third, year by year:** ahead of the index in 12 of 17 years. In the 13 years the index rose, it made 1.5 times as much in 7. It lost 14.5% in 2018 while the index lost 3.4%, and was once below its peak for about two years.
- **Trend following is hard to follow:** about 122 stocks at a time (168 on the Total Market), and nearly six times its money bought and sold in a year.
- The mixes hold for all four starting weeks, for stops of 6 to 14 ranges, and for ranges over 20 to 90 sessions. That says the setting is not fragile, not that it will last.
- **Tax, roughly:** with 20% taken from every year's gain, C5 made 15.6% a year from 2010; the Nifty 500 held throughout and taxed at 12.5% at the end made 9.8%. That is harsh on gold and leaves out surcharge and cess.

## Checks

| Check | Result |
|---|---|
| Trend following built again, one stock at a time | 612,366 stock-days, 99 differ: stocks in the days after they stopped trading. On the Total Market 43 of 270,958 |
| Signals from files cut short at six dates, both lists | 84 lists, 1 differs: MMTC gave its March 2021 accounts in October, which the cut file could not know. The full run leaves them out until October, rightly |
| C5 by starting week | 19.2% to 19.9%, falls 26.3% to 26.9%; 23.2% to 23.6%, falls 16.6% to 17.7% |

## Changes from the plan

- In the first run the 0.40% line of the mixes did not charge that cost inside Surge and trend following. Corrected; no result changed sides.
- The 1999-2009 mixes were not planned. They use monthly average gold prices in dollars times the rupee, without import duty or fund costs, and falls measured from month ends, which makes them look smaller.

## Limits

- Surge's rule was chosen on this same history, so every mix with Surge is flattered. So is gold, by the years since 2019.
- 20 set-ups were run here, and thousands earlier on the same prices. Only results from now on are new.
- Prices and the index both leave out dividends. Failed companies are missing from the accounts before about 2021.
- Quantpedia's paid list (over 1,000 strategies) was not seen.
