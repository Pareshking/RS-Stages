# Published strategies on every five-year window

61 strategies from books, papers, blogs and forums that the earlier study had not tried, at their usual published settings.
Each was compared with the Nifty 500 **with dividends** over every five-year window starting at a month-end from December 2009
(145 windows with full history, fewer for newer indices). Full table: `results/fiveyear.csv`; every window:
`results/fiveyear_windows.csv`. Code: `src/fiveyear.py`.

**Result: nothing non-momentum with full history beat the market in most windows by a useful margin and did so steadily.**

## Read this before the table
- 145 overlapping windows are only about three separate five-year periods. "Beat the market in 60% of windows" is weak evidence.
- All of this history had already been looked at. A good row is an idea to watch, not a finding.
- With 61 strategies, some look good by chance.
- NSE index series begin when NSE started publishing them, so no back-filled history flatters them. The newer ones have seen one market cycle.
- Stock lists pay 0.22% to 0.87% each way and take a 30% loss on delistings that were not mergers. Fund switches pay 0.1%; index funds 0.3% a year. Before tax.
- Before February 2012 the Nifty 500 is stood in for by the Nifty 50 fund. Cash earns a rounded yearly liquid-fund yield.
- P/E and P/B switched from standalone to consolidated profits in 2021, which makes long comparisons of either rough.
- Signals trade at the next close, except the three very short-term index rules, which are given the same close.
- Index membership comes from a reconstruction of NSE notices; a handful of names could not be matched and are missing.

## What came closest
| Strategy | Windows | Beat market | Typical gap a year | Worst | Catch |
|---|---|---|---|---|---|
| Nifty 500 Value 50 index | 39 | 100% | +17.4 | +6.4 | Published only since Oct 2018; one state-company rally sits in every window |
| Alpha-Quality-Value-Low-Vol 30 index | 54 | 100% | +4.0 | +0.4 | Part momentum; since 2017 only |
| Alpha 50 index | 110 | 98% | +6.3 | -0.8 | Momentum; behind the market in the latest window and latest third |
| Nifty 50 Value 20 index | 94 | 71% | +2.5 | -2.9 | Behind in windows starting from 2020 |
| Last year's 3 worst sectors | 107 | 66% | +1.5 | -3.5 | Lower return than the market over the whole period |
| Midcap 100 index | 119 | 61% | +3.7 | -2.9 | Deeper falls (49% against 38%) |
| First dividend in three years | 109 | 59% | +4.6 | -19.2 | About 6 stocks at a time |
| Dropped from the Nifty 500, 5 years | 139 | 58% | +2.9 | -10.3 | Beat the equal-weighted universe in 77%; 76% fall in the worst stretch |

Holding every eligible stock equally beat the market in 43% of windows, so that is the bar for a stock list.

## What failed
- **Timing the market**: P/E bands, 10-month and 200-day averages, November to April, month-end only, less stock when shaky, trend breakouts. All behind in 82% or more of windows. Several fell less, which is what they are good for.
- **Buying dips**: RSI(2) on the index and on stocks, weak-close buying, weekly losers. Behind in 98% or more. Weak-close buying makes 5% a year before costs, still below the market, and loses 5% a year after them.
- **Beaten-down stocks**: worst of the Nifty 50, worst of the top 100, furthest below the three-year high, biggest one-day falls. Behind in 79% or more.
- **Events**: bonus issues, demergers, coming dividends, recent listings. Behind in 83% or more; broken listings in 99%.
- **Gold mixes** roughly match the market with 57% to 85% of the fall. Useful for a calmer ride, not for beating it.
- **Quality indices** beat the market in almost no window.

## Taken forward
List S6 in the live test: tradable stocks dropped from the Nifty 500 in the past five years. It is the only new stock-list idea with a
published reason and a clear lead over the equal-weighted universe. Limiting it to tradable names gives 56% of 112 windows, +3.8 points typical, -8.6 worst.
