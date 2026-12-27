# Non-momentum stock selection from price and volume: plan fixed before any result

Written 27 Dec 2026, before any factor return was computed. This folder imports nothing from the rest of the repository.

## 1. What "non-momentum" means here

Barred as signals: returns over 1-12 months bought because they are high, relative strength, moving averages, 52-week
highs or lows, breakouts, stages. Allowed: risk, liquidity, trading behaviour, dividends and corporate events, and
**reversal** (buying what fell), which is the opposite of momentum and is labelled as such.

Because price-based signals can hide momentum, each finalist is also checked against 12-month momentum (skipping the last
month): its rank correlation, and whether it still works inside momentum thirds. That is a check, never an input.

## 2. Data

- NSE daily prices, high, low, volume and value for every symbol, Jan 2008 to 24 Dec 2026, delisted ones included.
- NSE corporate actions: dividends, splits, bonuses, rights, buybacks. Adjustments are rebuilt here from the raw file
  and compared with an independent adjusted series for about 1,500 stocks.
- Funds and ETFs are removed by keeping only companies that file results.
- Missing: market value (no reliable share counts), delivery percentage, sector history for dead companies. Size is
  therefore measured by rupees traded.
- The researcher knows the literature and the period to 2026. The lockbox is unseen by this code, not by the person.

## 3. Split, fixed

First rebalance Jan 2009, once a year of history exists.

| Discovery | Validation | Lockbox |
|---|---|---|
| Jan 2009 - Dec 2018 (10.0 y, 56%) | Jan 2019 - Jun 2022 (3.5 y, 19%) | Jul 2022 - Dec 2026 (4.5 y, 25%) |

Code refuses later dates without an unlock flag, and each unlock is written to `results/LOCKBOX_LOG.md`.

## 4. Universe

`EQ` series on the date; at least 240 sessions traded in the last 260; price at least Rs 10; median daily traded value
over 60 sessions at least Rs 0.5 crore in 2008, rising 10% a year (about Rs 2.8 crore in 2026).
Tiers by that traded value: Large 1-100, Mid 101-250, Small 251-500, Micro 501 on.

## 5. Trading and costs

- Signal at the close; trade at the next session's close. High = low, or no trade: wait up to 20 sessions, then drop.
- One way: 0.12% charges and taxes, plus slippage 0.10% Large, 0.20% Mid, 0.40% Small, 0.75% Micro. Also doubled.
- Dividends counted on the ex-date. Capital-gains tax at the rates of the day, reported separately.
- A stock that stops trading: last price if a merger or scheme explains it, else 30% below. Sensitivity 0% and 100%.

## 6. Factors, all with their direction fixed now

| Group | Factor | Formula | Buy |
|---|---|---|---|
| Risk | VOL | st. dev. of daily returns, 250 sessions | low |
| | VOL60 | same, 60 sessions | low |
| | VOLCHG | VOL60 / VOL | low |
| | BETA | on the equal-weighted universe, 250 sessions | low |
| | DBETA | beta on the market's down days only | low |
| | IVOL | st. dev. of what beta does not explain | low |
| | TAIL | mean of the worst 5% of days, 250 sessions (as a loss) | low |
| | MAXR | mean of the 5 best days in 20 sessions | low |
| | SKEW | skewness of daily returns, 250 sessions | low |
| | RANGE | mean of log(high/low), 60 sessions | low |
| | SYNC | R-squared with the market | low |
| Liquidity | AMI | mean of absolute return / rupees traded, 250 sessions | high |
| | SIZE | median rupees traded, 250 sessions | low |
| | ABV | mean value 20 sessions / 250 sessions | high |
| | ABV120 | mean value 60 sessions / 250 sessions | low |
| | VCV | st. dev. / mean of daily value, 250 sessions | low |
| | ZERO | share of days with no price change | low |
| Reversal | REV1 | return, 20 sessions | low |
| | REV5 | return from 60 to 12 months ago | low |
| | REV3 | return from 36 to 12 months ago | low |
| Behaviour | CLV | mean of (close - low)/(high - low), 60 sessions | high |
| | VPC | correlation of daily return and value change, 120 sessions | low |
| | AC1 | day-to-day autocorrelation, 250 sessions | low |
| | UPV | share of value on up days less share of up days, 120 sessions | high |
| | SEAS | mean return in the coming calendar month, 2 to 5 years ago (month holds only) | high |
| | PRICE | share price | low |
| | AGE | sessions since first trade (capped by the data) | high |
| Payout | DY | dividends in 12 months / price | high |
| | DCON | years with a dividend in the last 5 | high |
| | DGR | dividends in the last 12 months over those of 3 years ago | high |
| | BUYB | buyback in the last 12 months | yes |
| | BON | bonus or split in the last 12 months | yes |
| | RIGHT | rights issue in the last 24 months | no |

Values become percentile ranks within the universe on each date.

## 7. Stages and pass marks

Benchmark: the equal-weighted universe, same dates and costs. Also Nifty 50 and Nifty 500.

1. **Single factors, Discovery.** Month-end rank correlation with the next 6 months' return (SEAS: next month). Advances
   if Newey-West t is at least 2, the sign is the same in both halves, the top fifth beats the universe after half-yearly
   costs, and the sign holds in at least three of four tiers.
2. **Mixes, Discovery.** Factors correlated above 0.7 are grouped and the highest t kept, at most 8. Every equal-weighted
   mix of 1 to 4 is run: top 20, half-yearly, hold until rank 40. Ranked by net return over the universe divided by its
   own variability, averaged over 15, 20 and 30 stocks and both January/July and April/October starts, never one best cell.
3. **Construction, Discovery**, on at most 3 finalists: 10-50 stocks; quarterly, half-yearly, yearly; rank buffers; equal
   or inverse-volatility weights; by tier; market-wide only.
4. **Validation.** A finalist fails if its net return does not beat the universe.
5. **Lockbox, once. Success means all of:** net return above the universe in the lockbox; block-bootstrap 90% interval for
   the full-history gap above zero; Deflated Sharpe above 0.95 at the logged number of trials; probability of backtest
   overfitting under 0.3. Otherwise the answer is "not proven", with the numbers.

Every run is appended to `results/trials.csv`.
