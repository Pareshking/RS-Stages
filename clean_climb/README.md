# Surge

First called Clean Climb; the folder and module keep that name so the daily job is not disturbed.

`rs_stages/climb.py` holds the score and the rules; `scripts/climb_update.py` runs on weekday evenings and writes these files.

- `scores.csv`: every stock's score for the latest finished week. Score = 1-year return x efficiency ratio (net move over the sum of weekly moves), from 53 weekly closes.
- `holdings.csv`, `trades.csv`, `track.csv`: paper portfolios bought at the 28 Dec 2026 close. `monthly` is the portfolio; `weekly` (top 20, changed every week) and `all` (every stock held equally) are for comparison.

Recorded days in `track.csv` never change. The research behind it is in `docs/research/COMPARE_4S_2026-12-27.md` and `docs/research/IMPROVE_4S_2026-12-27.md`.
A stock that stops trading leaves at its last price at the next review; the past tests assumed half of it was lost.
