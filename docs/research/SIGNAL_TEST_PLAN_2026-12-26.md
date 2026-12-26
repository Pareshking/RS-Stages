# Do this site's own signals work? Plan, fixed before any result (26 Dec 2026)

## Why this and not a new strategy search
The owner's `Paresh` repository has already read about 9,400 rule sets on this history (`docs/BACKTEST_RECORD.md`).
Another search would mostly find luck (Harvey, Liu & Zhu 2016; Bailey & López de Prado 2014). Nobody has tested the
signals RS-Stages itself shows. So: a fixed list of rules, taken as published or as this site codes them, no tuning.

## Data
- Prices, traded value, raw highs/lows/volumes and dated index lists from `Paresh` (NSE bhavcopy, adjusted; failed and
  removed companies included). Dividends under 10% are left out for books and benchmarks alike.
- Main list: Nifty 500 members of each day, Jan 2010 to 24 Dec 2026. Second list: Nifty Total Market, Nov 2021 on.
- Not used: 1998-2009. `Paresh` declares it used up.

## Part A: what happens after each label
Every 21 sessions, group members by this site's Action and by each signal. Excess return over the equal-weighted list,
next 21, 63 and 126 sessions, starting at the close AFTER the signal. Reported: mean, Newey-West t, both halves.

## Part B: accounts one could have run
20 stocks at 5%, monthly review (second-last close), filled at the next close, 0.15% a side, cap 15%, a stock that stops
trading sold at half its last price.

| # | Rule | Source |
|---|---|---|
| R | 20 at random from the list, 50 draws | chance |
| E | All members, equal weight | benchmark |
| 1 | Highest RS (3/6/9/12 months at 40/20/20/20), kept to rank 40 | Jegadeesh & Titman 1993; this site |
| 2 | 1, bought only in Stage 2, sold when Stage 3 or 4 | Weinstein, *Secrets for Profiting in Bull and Bear Markets* |
| 3 | This site's guide: buy BUY/BUY★, sell on SELL/REDUCE, highest RS first | `rs_stages/actions.py` |
| 4 | Stage 2, RS 80+, not extended, above the 50-day: the BUY rule without the breakout | this site |
| 5 | As 4, extended stocks allowed: does "do not chase" help? | this site |
| 6 | Trend template 8 of 8, sold when under 6 | Minervini, *Trade Like a Stock Market Wizard* |
| 7 | Nearest the 52-week high, kept to rank 40 | George & Hwang 2004 |
| L | "Sell later": risk-adjusted 1-3-6-9-12 score, sold under the 200-day or past rank 90 | live book in `Paresh` |

## Pass mark
A rule is called useful only if, on the Nifty 500 after costs, it
1. beats the equal-weighted list with t >= 3 on monthly excess returns,
2. beats 95% of the random books,
3. leads in both 2010-17 and 2018-26, and
4. leads on the Total Market too.
A label is called informative only with |t| >= 3 at 63 sessions and the same sign in both halves.
Stock ideas come only from rules that pass. If none passes, no list is published.
