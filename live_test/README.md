# Live test, 31 Dec 2026 to 31 Dec 2027

Six stock-picking rules, frozen before the first trade and followed
on paper. Nothing here is a recommendation.

- Lists: `picks.csv`, 20 stocks per rule (S6: 155), from the 24 Dec 2026 close. Bought equally at the 31 Dec 2026 close, held unchanged. The start was first 28 Dec 2026 and was moved with the other portfolios (D-2.7.4 in `docs/DECISION_LOG.md`); the lists did not change.
- S1 to S5 were chosen **because they looked luckiest on past data**: 3,886 rules were tried and the five are the best by their weakest period, sharing at most one signal with each other.
- S6 is a published idea (Research Affiliates, "Nixed"): every eligible stock removed from the Nifty 500 in the past five years.
  In the past it beat all eligible stocks in 77% of five-year windows and the Nifty 500 in 58%; its worst window was 10 points a year behind.
- Costs: 0.12% plus 0.10% to 0.75% slippage by size, each way, both taken off from day one. Dividends left out. Before tax.
- Prices: NSE closes, or Screener's for stocks that file lacks, both from the Paresh repository and adjusted for splits. Changed from Yahoo on
  27 Dec 2026, before the first trade, because Yahoo missed splits. It had included dividends, so S4 (high dividend yield) loses most by the change.
- Compared with every eligible stock held equally (`universe.csv`, 1,042 stocks) and 1,000 random portfolios of the same size from
  that list, with the same costs. A rule's *rank* is the share of random portfolios it beats.
- `track.csv` holds each list's value and rank by day, `daily.csv` each listed stock's by day, `stocks.csv` only the latest for all 1,042.
- `past.csv`: the same six rules on old prices from 29 Oct 2021, picked again once a year, made once by `scripts/lists_past.py`. A test, not a record, and it flatters S1 to S5 a great deal.
- `track.csv` and `daily.csv` only grow: a day once written is never rewritten. The lists must not be edited.

**How to judge it on 31 Dec 2027, fixed now.** Beating 95 of 100 random portfolios counts as encouraging. With six rules,
there is up to about a 26% chance that at least one gets there by luck alone, so a single winner earns a second year, not money.
Below 50 means the rule is dropped. Several lists share stocks, so their results will move together.
