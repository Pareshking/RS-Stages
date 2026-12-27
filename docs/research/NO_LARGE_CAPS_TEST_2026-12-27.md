# Without the 100 largest companies: does every strategy do better? (27 Dec 2026)

**Plan, written before the run.** The owner expects a significant gain from removing the Nifty 50 and Next 50 from the Total Market list. Members of both indices are removed as of each date.
Strategies: Surge monthly and weekly, and top 20s by 52-week return, site RS and Paresh score with Surge's exit; S1 to S6 on their own list. Average of four review weeks (S1 to S6: of 12 starting months).
Also on the Nifty 500 since 2010, because five years is short. It counts as a real gain only if the rule improves **by more than the list itself does**, on both histories.

## Results
Scripts: `scripts/no_large_caps.py`, `scripts/no_large_caps_check.py`. After costs, before tax. "With / without" the Nifty 100.

| Strategy | Nifty 500 2010-2026, a year | Largest fall | Total Market 2021-2026, a year | Largest fall |
|---|---|---|---|---|
| Surge | 22.0% / **24.6%** | -42% / -39% | 29.3% / **30.5%** | -35% / -35% |
| Surge weekly | 20.7% / 21.9% | -42% / -41% | 21.5% / 22.4% | -37% / -37% |
| 52-week return | 20.9% / 23.5% | -44% / -42% | 28.6% / 30.4% | -38% / -36% |
| Site RS | 20.8% / 23.0% | -47% / -43% | 22.8% / 25.3% | -43% / -42% |
| Paresh score | 24.4% / 26.4% | -35% / -35% | 25.9% / 26.0% | -31% / -30% |
| All stocks equally | 10.9% / 10.8% | -57% / -60% | 12.9% / 13.2% | -25% / -25% |

S1 to S6 (own list, 12 starting months from Oct 2021): no real change, -0.2 to +0.7 points a year. They hardly ever pick large companies.

- **It passes.** All five momentum rules improved on both histories, by more than the list did. On the Nifty 500 every rule improved in all four review weeks, and the average gain was positive in each of four periods
  (+2.8, +2.7, +1.4, +3.5 points for Surge).
- **Why:** the large companies Surge bought made 5% on average per trade, the others 16% (73 against several hundred trades, 2.6 times the margin of error). They take a place from a stock that moves more.
- **It is not just a shorter list:** taking out 100 random companies instead changed the Nifty 500 result by -0.7 points on average and never helped as much (24 tries).
- **On the Total Market, where Surge runs, the gain is only about 1 point**, because just 5% of its purchases are large companies. A sixth of the random removals did better there, so on that list alone it could be luck.
- **It does not reduce falls**, and smaller companies cost more to trade. At 0.4% a side the gain is the same size (21.0% to 23.6%; 28.0% to 29.2%).
