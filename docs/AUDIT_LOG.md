# RS-Stages — Audit Log

## 2026-08-24 — Initial quantitative foundation

### Finding 1 — Calendar-window enforcement
- **Class:** Mathematical / testing gap
- **Finding:** Calendar-based 30W MA and 52W high must not degrade into arbitrary row-count windows.
- **Resolution:** Pure calculation layer enforces complete calendar windows; 52W high also requires at least 200 valid sessions.
- **Validation:** Synthetic tests added for insufficient and sufficient history.

### Finding 2 — Pre-market information boundary
- **Class:** Time-series / look-ahead control
- **Finding:** The upcoming decision session must never enter a signal calculation.
- **Resolution:** Latest completed session is explicitly selected as the terminal information date; tests cover exclusion of a later session.

### Finding 3 — Volume baseline boundary
- **Class:** Mathematical
- **Finding:** Latest completed-session volume must not contaminate its own 50-observation baseline.
- **Resolution:** Production definition is 50 prior observations with `min_periods=50`, followed by `shift(1)`.

### Finding 4 — U/D boundary and unchanged sessions
- **Class:** Mathematical / time-series
- **Finding:** U/D must use 20 completed sessions, include the latest completed session, exclude the upcoming session, and assign unchanged closes to neither side.
- **Resolution:** Explicit implementation and synthetic tests added.

### Finding 5 — CI evidence
- **Class:** Testing gap
- **Finding:** Repository CI is configured, but tests are not considered passed until GitHub produces actual execution evidence.
- **Resolution:** Maintain explicit unverified status until workflow execution is observed.

## 2026-12-24 — Audit blocked by a recent listing

### Finding 6 — Padded history failed the independent reconciliation
- **Class:** Audit defect (published values were not affected)
- **Finding:** TRIVENIPT's empty pre-listing rows made the independent pivot NaN while production returned the correct high, and made both volume ratios NaN, which compared as unequal. Either one stopped publication for the whole universe.
- **Resolution:** The independent pivot skips empty rows; pivot and volume-ratio comparisons treat NaN on both sides as agreement. NaN on one side still fails.
- **Validation:** `tests/test_audit_new_listing.py` runs the complete audit over listings 1 to 340 sessions old.

### Finding 7 — The watchdog could not dispatch a recovery run
- **Class:** Operations
- **Finding:** `gh workflow run` ran without a checkout or `--repo` and exited with "not a git repository".
- **Resolution:** The repository is named explicitly.
