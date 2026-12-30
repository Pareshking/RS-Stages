# Surge

First called Clean Climb; the folder and module keep that name so the daily job is not disturbed.

`rs_stages/climb.py` holds the score and the rules; `scripts/climb_update.py` runs the morning after each session and writes these files. Prices come from the Paresh repository (`rs_stages/prices.py`).

- `scores.csv`: every stock's score for the latest finished week. Score = 1-year return x efficiency ratio (net move over the sum of weekly moves), from 53 weekly closes.
- `holdings.csv`, `trades.csv`, `track.csv`: paper portfolios bought at the 31 Dec 2026 close. `monthly` is the portfolio, ranked at the close of the month's second-last trading day and traded at the close of its last (`data/nse_holidays.csv` tells which those are); `weekly` (top 20, changed every week), `half` (follows `monthly`, half in cash after a week that ends with the Nifty 500 below its 200-day average; the cash earns nothing) and `all` (every stock held equally) are for comparison.

- `first_list.csv`: every stock's score at the 30 Dec 2026 close, which chose the first stocks. Published before the market opened on 31 Dec and never changed.
- `diary.csv` (from 31 Dec 2026): what `monthly` and `weekly` held each evening and what each stock earned that day. With the `(costs)` line, a day's gains add up to that day's change in `track.csv`.
- `holdings.csv` shows `half` as a share of the monthly portfolio, `(monthly)`, and cash.
- `past.csv`: the same rules on old prices, made once by `scripts/surge_past.py`. A test, not a record.

Recorded days in `track.csv` never change. The one exception: the record first ran from 28 Dec 2026 and was restarted on 31 Dec 2026 (D-2.7.4 in `docs/DECISION_LOG.md`, with the dropped values). The research behind it is in `docs/research/COMPARE_4S_2026-12-27.md` and `docs/research/IMPROVE_4S_2026-12-27.md`.
A stock that stops trading leaves at its last price at the next review; the past tests assumed half of it was lost.
