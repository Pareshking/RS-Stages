# Full expert audit

**When:** after any change to a formula file (`FORMULAS` in `scripts/data_checks.py`), once the change is merged and the night's data is
published. Whoever makes the change runs it. Until it is done, the nightly update fails with "Formulas changed since the last full expert
audit". Every night's data is checked by `scripts/data_checks.py`; this audit is for what fixed checks cannot see.

**How:** freeze one copy of the inputs, then start four agents at the same time. Each works alone, writes its own code, changes nothing, and
verifies a suspected fault a second way before reporting it. Each reports counts, findings by severity with exact symbols and numbers, and
what it could not check.

| Expert | Question |
|---|---|
| Prices | Do all stocks match NSE's own daily files? Gaps, stuck prices, splits or bonuses not adjusted for, Paresh against Screener, Nifty 500 and TRI |
| Calculations | Rebuild every published column from prices and the written rules, without importing the formula files. Any future data? Impossible values? |
| Portfolios | Rebuild Surge and the Live test: scores, purchases, costs, cash, ranks. Were recorded days or frozen lists changed? Is each backtest line up to date to its last day? |
| Website | Does every page show the published numbers, on a computer and on a phone? Dates, signs, order, text that contradicts a number |

**After:** the session that ran it rechecks each serious finding, reports to the owner worst first, fixes only what the owner approves, and
records the audit with `python scripts/record_audit.py YYYY-MM-DD` (the session's date), in a pull request.
