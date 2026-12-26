# Do this site's own signals work? Results (26 Dec 2026)

[Plan and pass marks, committed before the run](SIGNAL_TEST_PLAN_2026-12-26.md). Code: `scripts/signal_test.py`, `scripts/signal_test_stress.py`.
The rebuilt signals agree with the published snapshot of 24 Dec 2026 on 96.5% of Action labels (749 stocks); dividends explain most of the rest.

## Answer
1. **RS works.** The 20 highest-RS stocks, reviewed monthly, made 24.4% a year on the Nifty 500 (2010-2026, after costs) against 10.9% for all members. With Stage 2 required: 24.8%. Both pass all four marks.
2. **The BUY label does not make a usable strategy.** About one stock a day carries it. Followed daily it made 9.3% a year, less than holding every member.
3. **SELL and Stage 4 work as warnings:** 2.1% and 2.4% behind the list over the next 63 sessions (t -6.5 and -6.8).
4. **"Extended, wait" has no support.** Leaders over 20% above the 30-week line led by 3.0% in 63 sessions, those under it by 1.7%. On the Total Market the order is the other way (1.5, 1.9). Yet it is what hides most leaders today.

## Accounts, 20 stocks, 0.15% a side, before tax unless said
| Rule | Nifty 500, a year | After tax | Worst fall | t of the lead | Total Market since Nov 2021 | Verdict |
|---|---|---|---|---|---|---|
| All members, equal weight | 10.9% | | -57% | | 12.9% | |
| 20 at random, middle of 50 (5th to 95th) | 11.4% (8.5 to 15.1) | | | | 13.4% (6.5 to 20.5) | |
| 1 Highest RS | 24.4% | 22.2% | -50% | 3.5 | 18.2% | **Pass** |
| 2 Highest RS in Stage 2 | 24.8% | 22.6% | -49% | 3.6 | 19.7% | **Pass** |
| 3 BUY and SELL labels, monthly / daily | 3.4% / 9.3% | 3.1% / - | -23% / -22% | -2.1 / -0.7 | 10.4% / 5.7% | Fail |
| 4 Leaders, not extended | 16.9% | 15.0% | -46% | 1.4 | 26.6% | Fail |
| 5 Leaders, extended allowed | 21.2% | 19.2% | -49% | 2.6 | 21.8% | Fail |
| 6 Trend template 8 of 8 | 22.2% | 20.5% | -46% | 2.9 | 26.9% | Just fails |
| 7 Nearest 52-week high | 14.2% | 11.9% | -42% | 0.7 | 14.2% | Fail |
| L `Paresh` live rule, a yardstick only | 25.8% | 22.5% | -33% | 3.9 | 25.1% | |

## What tempers this
- **Review day matters:** over five review days rule 2 made 21.3 to 24.9%. Read it as about 22%, not 25%.
- **On the wider list RS is unproven:** t is 0.9 since Nov 2021 and it led in 3 of 6 years. In 2025 it lost 28% against 3% for the list.
- **It lost more than the list** in 2016, 2018 and 2025 on the Nifty 500 too, and can halve. `Paresh` found falls of 64 to 70% for similar books in 2000-2009.
- **It is not a different bet from momentum:** monthly returns of rule 2 and the `Paresh` rule correlate at 0.90 (0.69 after taking out the list).
- Costs of 0.5% a side leave 22.9%, a day's delay 24.1%, the busier half of the list 23.5%, without its ten best trades 23.4%.
- After-tax figures are about a point too high (the simulator does not tax part-sales). Dividends are left out everywhere.
- Labels read on every day instead of every 21st: BUY +2.3% in 63 sessions (t 3.1) on the Nifty 500, +0.4% (t 0.4) on the Total Market.
- Rule 6 was close, but the mark was fixed first.

## The list from rule 2, close of 24 Dec 2026
Nifty 500, Stage 2, highest RS. HEGAM is left out: the site has no RS for it after its rename. Not checked: results, valuation, pledges, exchange surveillance.

| # | Stock | Industry | Close | RS | Above 30-week line | 30-week line | Site says |
|---|---|---|---|---|---|---|---|
| 1 | CUPID | Fast Moving Consumer Goods | 405.35 | 99 | 42% | 286 | WAIT |
| 2 | ATHERENERG | Automobile and Auto Components | 2,160.60 | 99 | 44% | 1,505 | WAIT |
| 3 | LAURUSLABS | Healthcare | 2,916.00 | 98 | 49% | 1,961 | WAIT |
| 4 | SANSERA | Automobile and Auto Components | 5,393.20 | 98 | 36% | 3,968 | WAIT |
| 5 | RUBICON | Healthcare | 2,098.70 | 98 | 30% | 1,620 | WAIT |
| 6 | SAILIFE | Healthcare | 2,250.60 | 97 | 49% | 1,514 | WAIT |
| 7 | CPPLUS | Capital Goods | 4,393.80 | 97 | 16% | 3,786 | HOLD |
| 8 | WELCORP | Capital Goods | 2,286.80 | 97 | 10% | 2,086 | WAIT |
| 9 | ACUTAAS | Healthcare | 4,540.00 | 96 | 30% | 3,504 | WAIT |
| 10 | DIVISLAB | Healthcare | 12,929.00 | 96 | 42% | 9,107 | WAIT |
| 11 | INOXINDIA | Capital Goods | 2,686.80 | 96 | 33% | 2,023 | WAIT |
| 12 | AEGISLOG | Oil Gas & Consumable Fuels | 1,576.60 | 96 | 26% | 1,255 | WAIT |
| 13 | NAVINFLUOR | Chemicals | 12,005.00 | 95 | 39% | 8,607 | WAIT |
| 14 | WELSPUNLIV | Textiles | 266.90 | 95 | 30% | 206 | WAIT |
| 15 | AETHER | Chemicals | 2,084.80 | 95 | 33% | 1,570 | WAIT |
| 16 | SONACOMS | Automobile and Auto Components | 973.95 | 95 | 23% | 790 | WAIT |
| 17 | HONASA | Fast Moving Consumer Goods | 575.35 | 94 | 22% | 471 | WAIT |
| 18 | GLAND | Healthcare | 3,362.10 | 94 | 18% | 2,838 | HOLD |
| 19 | KALYANKJIL | Consumer Durables | 717.30 | 94 | 29% | 555 | WAIT |
| 20 | CRAFTSMAN | Automobile and Auto Components | 13,258.00 | 93 | 25% | 10,605 | WAIT |

The tested rule: 5% each, reviewed once a month on the second-last session, filled at the next close; sold when the stock enters Stage 3 or 4 or drops out of the top 40 by RS.
Average trade: held about 94 sessions, 47% made money.
