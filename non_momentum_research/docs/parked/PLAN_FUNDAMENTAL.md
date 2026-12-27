# Non-momentum stock selection for India: plan fixed before any result

Written 27 Dec 2026, before any factor return was computed. Changes after this commit go in `DEVIATIONS.md` with the
reason and date. This folder is self-contained: it imports nothing from the rest of the repository and uses none of its
rankings, rules or settings.

## 1. What data exists, and what it cannot do

| Need | Source | Reach |
|---|---|---|
| Results as first filed, with broadcast time | NSE results archive (HTML to 2017, XBRL after, Integrated Filing from 2025) | FY2007 on |
| Profit and loss, share capital, reserves, pledge | same | FY2007 on |
| Balance sheet, cash flow | same, XBRL only | about FY2018 on |
| Raw prices, every NSE symbol incl. delisted | NSE bhavcopy | Jan 2008 on |
| Dividends, splits, bonuses, rights | NSE corporate actions | 2007 on |

Known limits, stated up front:
- **EV, free cash flow, accruals, ROIC, Piotroski, Beneish, Altman, asset growth cannot be tested before about 2018**,
  because NSE did not publish machine-readable balance sheets. They form Track B, with weaker evidence.
- Companies whose filings NSE's archive no longer serves are missing. The share of priced companies with no filing is
  reported by year, and dead against living.
- Survivor-only sites (Screener and similar) are not used for any historical figure.
- The researcher knows how Indian markets behaved to 2026 and has read the factor literature. The lockbox is unseen by
  this code, not by the person choosing hypotheses.

## 2. Split, fixed

Portfolio history: Jul 2008 to Dec 2026, 18.5 years.

| Block | Track A (profit and loss, net worth) | Track B (balance sheet, cash flow) |
|---|---|---|
| Discovery | Jul 2008 - Dec 2018 (57%) | Jul 2018 - Jun 2022, no separate validation |
| Validation | Jan 2019 - Jun 2022 (19%) | none: reported as weaker |
| **Lockbox** | **Jul 2022 - Dec 2026 (24%)** | same dates |

The lockbox is guarded in code: return functions refuse dates after 30 Jun 2022 unless given the unlock flag, and each
unlock is written to `results/LOCKBOX_LOG.md`. It is opened once, on the final shortlist.

## 3. Point-in-time rules

- A figure is usable from the first session after its broadcast time. No broadcast time: 75 days after period end for
  years, 60 for quarters. Sensitivity: every date pushed to 120 days after period end if later.
- First filing only. Revisions are ignored. Growth compares two first filings, never a restated comparative.
- Consolidated figures when filed, else standalone. Growth and stability always use one basis for both dates.
- Shares = paid-up capital / face value from the latest usable filing, adjusted for splits and bonuses since. Checked
  against NSE's published market caps.

## 4. Universe

At each date: a company with a usable annual filing under 18 months old; normal `EQ` series (not BE/BZ trade-to-trade);
at least 120 sessions of trading; price at least Rs 10; median daily traded value over 60 sessions at least
Rs 0.5 crore in 2008 rising 10% a year (about Rs 2.8 crore in 2026). SME board excluded.
Size tiers by market-cap rank: Large 1-100, Mid 101-250, Small 251-500, Micro 501 on.
ASM/GSM lists have no clean history and are not applied; the BE/BZ filter catches the worst cases.

- **U1**: non-financial companies. **U2**: all companies, financials ranked within financials and others within others.

## 5. Trading and costs

- Signal at the close of the rebalance date; trade at the next session's close. A stock locked at its circuit
  (high = low) or not traded waits for the next tradable day, up to 20 sessions; a buy is then dropped.
- One-way cost: 0.12% charges and taxes, plus slippage of 0.10% Large, 0.20% Mid, 0.40% Small, 0.75% Micro. Also doubled.
- Dividends reinvested on the ex-date. Capital-gains tax at the rates then in force (short 15%, then 20% from
  23 Jul 2024; long nil to Mar 2018, then 10%, then 12.5% from 23 Jul 2024), reported separately.
- A stock that stops trading is sold at its last price if a merger or scheme explains it, else at 30% below.
  Sensitivity: 0% and 100% loss.

## 6. Benchmark and pass marks

Primary: the equal-weighted investable universe, same dates, same costs. Also Nifty 50, 500 and others with dividends.

Stage 1, single factors on Discovery. Monthly rank correlation with the next 6 months' return, Newey-West t.
A factor advances only if: t at least 2; same sign in both halves of Discovery; the top fifth beats the universe after
costs; the sign holds in at least three of four size tiers.

Stage 2, combinations. Advancing factors are grouped by rank correlation above 0.7 and one is kept per group, at most 8.
Every equal-weighted mix of 2 to 4 is run (at most 154), top 20, half-yearly. Choice is by average result across the
neighbouring settings, never the single best number. A signal stays in only if removing it makes the mix worse.

Stage 3, building the portfolio, on at most 3 finalists: 10 to 50 stocks; quarterly, half-yearly, yearly; other months;
hold until rank 35-50; equal, score or inverse-volatility weights; sector cap 25%; by size tier; red-flag exits.

Stage 4, Validation. A finalist fails if its net return is not above the universe's.

Stage 5, lockbox, once. **Success means all of:** net return above the equal-weighted universe; block-bootstrap 90%
interval for that gap over the full history above zero; Deflated Sharpe above 0.95 using the logged number of trials;
probability of backtest overfitting under 0.3. Anything less is reported as "not proven", with the numbers.

Every backtest run is appended to `results/trials.csv`; its row count is the trial number used above.

## 7. Track A factors (all fixed here)

| Group | Factor | Formula | Good |
|---|---|---|---|
| Value | EP | net profit to owners / market cap | high |
| | OPP | (PBT + interest - other income, before exceptionals) / market cap | high |
| | BP | (capital + reserves) / market cap | high |
| | SP | sales / market cap | high |
| | EP3 | mean of 3 years' net profit / market cap | high |
| | DY | dividends in the last 12 months / market cap | high |
| Quality | ROE | net profit / net worth | high |
| | ROE3 | 3-year mean ROE | high |
| | ROEsd | spread of ROE over 3-5 years | low |
| | OPM | operating margin | high |
| | dOPM | change in operating margin over a year | high |
| | COV | operating profit / interest, capped at 50 | high |
| | OI | other income / PBT | low |
| | TAX | tax / PBT, distance from the statutory rate | low |
| | EMP | change in sales per rupee of staff cost | high |
| | DEP | depreciation / sales, change | low |
| Growth | SG1, SG3 | sales growth, 1 year and 3-year rate | high |
| | OG1 | operating profit growth, 1 year, over net worth | high |
| | EG1 | net profit growth over net worth, 1 year | high |
| | GCON | share of the last 3-5 years with rising sales and profit | high |
| | SUE | latest quarter's profit less same quarter a year ago, over its own past spread | high |
| | SUR | the same for sales | high |
| Capital | ISS1, ISS3 | growth in split-adjusted shares | low |
| | PAY | dividend / profit, stable and 10-70% | high |
| | RET | growth in net worth | low |
| Governance | PLG | promoter shares pledged | low |
| Risk overlay only | VOL, BETA | 1-year volatility, beta | low |

Banks, lenders and insurers use only EP, BP, EP3, DY, ROE, ROE3, ROEsd, SG1, EG1, SUE, ISS1, ISS3, PLG.
VOL and BETA are never part of a "fundamental" result; they are shown as a labelled extra.
All ratios are winsorised at 1% and 99% and used as percentile ranks. A negative denominator gives no value, not a rank.

## 8. Track B factors

EBIT/EV, FCF/EV, CFO/EV, gross profit/assets, ROIC, ROCE, cash-flow accruals, balance-sheet accruals, CFO/EBITDA,
asset growth, debt/equity and its change, net debt/EBITDA, receivable days change, inventory days change, cash cycle
change, asset-turnover change, capex/depreciation, CWIP/gross block, incremental ROIC, Piotroski F, Beneish M, Altman Z''.
