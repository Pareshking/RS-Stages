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

## 2026-12-29 — Full expert audit after #19 and #22

Four experts, session 29 Dec 2026. No wrong published number: prices, 750 stocks on every calculated column, the three portfolios and about 194,000
values on the live site. PTC's 11.4% price cut on 10 Aug 2026 is right (dividend of ₹23, over the 10% rule). The owner asked for all to be fixed; done in D-2.7.3, except the late split in 8, which stays:

| # | Finding | Rechecked |
|---|---|---|
| 1 | A stock that only changes its symbol is sold by the BUY portfolio at the weekly check and by Surge at the review: a holding outside today's index list counts as gone. No holding is affected now | Code read; the expert replayed HEG to HEGAM |
| 2 | "Equal-weight universe" is never rebalanced live but monthly in the backtests. BUY backtest: 15.5% a year the live way, 12.8% as shown, so the lead is about 11 points, not 14 | Recomputed |
| 3 | Back after a menu tap needs two presses | Repeated on the live site |
| 4 | The address does not follow a tapped stock or portfolio, so a refresh or a copied link opens another page; tapping the chosen portfolio again shows Surge | No |
| 5 | Backtest table: the BUY rows end 28 Dec, the others 24 Dec, and the page does not say so | Files read |
| 6 | Wording: "In buy range" and the BUY reason leave out "no other breakout in the 10 sessions before"; VCP leaves out Stage 2 and base depth; heavy selling is 0.7 on the page, 0.6 in the spec | Page text read |
| 7 | 18 new listings show no 3- and 6-month returns although they have them; a rule they are too new for counts as failed in the template score | No |
| 8 | The day a portfolio buys shows the Nifty 500 as +0.0% without a reason; a split corrected late leaves a false dip in the record | No |

Not checked: the TRI against NSE (NSE's service answered with an error page), a real phone, the backtests of Surge and S1 to S6.

## 2026-12-30 — Full expert audit (after D-2.7.3 to D-2.7.5)

Four experts, frozen inputs, commit e621d23. No wrong price, RS, stage, Action, breadth or backtest figure. Both first lists (Surge and BUY, for the purchase on 31 Dec) were rebuilt independently and match.

Fixed with this record:
1. The nightly check stopped when NSE refused its daily file (HTTP 403 on 30 Dec). It now checks closes against Paresh's copy and says so.
2. The nightly check stopped on live files removed by the restart. Until the first purchase they may be missing; after it a missing one is reported.
3. Surge ranks again on the night it buys, so a corrected price could have bought something other than its published list (places 20 and 21 are 0.0004 apart). The job now stops before saving if that happens.

For the owner (4, 5 and 7 fixed on 31 Dec, D-2.7.6; 6 and 8 left as they are):
4. Fifteen stocks show a cross at "Within 5% above a pivot broken in the last 10 sessions" although that is true of them: the rule also needs no other breakout in the 10 sessions before. The flags are right, the words are short. The same words describe "All three authors" on Setups and All stocks.
5. KWIL, OMNI, CLEANMAX and FRACTAL: the template count on All stocks includes one condition the stock page calls too early to test.
6. The Live test needs NSE's file for four stocks (ASIANTILES, BIRLACABLE, MANOMAY, MARKOLINES), so a refusal delays that update to the next run. A stock without a price on 31 Dec would stay at its starting value.
7. Small: VEDPOWER's VCP says "No" where its stage is unknown; the VCP text omits two limits; "t-statistic 2.0" beside a bar of 2 is really 1.965; Today's portfolio line leaves out BUY; "23% to 37%" is 23.5% to 36.8%.
8. 29 Oct 2027 is an NSE holiday with an hour of evening trading. It counts as a trading day here because it has a close, so Surge would trade at that close.

## 2026-12-31 — Full expert audit (after D-2.7.6, first live day)

Four experts, frozen inputs, commit 9647985. No wrong price, calculation, label, purchase, cost or recorded value. Surge, Surge weekly and BUY bought exactly their published lists at NSE's 31 Dec closes; about 80,000 values on the live site match.
Fixed with this record: the nightly check stopped when the chart file was missing for the seconds in which it is replaced (HTTP 404); it now looks again.

Open, for the owner, worst first:

| # | Finding | Rechecked |
|---|---|---|
| 1 | A link to a stock outside the 750 opens another stock (Ather Energy that night) without a word: 114 of the 255 links in the Live test lists, and the contribution tables of S1 to S6 | Yes |
| 2 | The nightly check does not verify purchases: a wrong stock, missing costs or a deleted trades file would pass. It also compares only the last two saves of each file | Code read |
| 3 | "Score rank" on Surge portfolio says today but is from the last finished week (24 Dec); SONACOMS shows 30, and was 18 when chosen | Yes |
| 4 | Day-one figures that are only costs read as results: "0 of 100", "0 of 1 months", drawdown, detractors, "below" the backtest range. December counts as a full month in the significance test | Page read |
| 5 | "Nifty 500 +0.0%" on the buying day is explained on one page only | Page read |
| 6 | Rules told in part: trend health out of 5 for 18 new listings, "RS line at a new high before price" (5% limit), "RS line at a 52-week high" (0.5% tolerance), "Stage 1 ready" (-0.10%), VCP on All stocks (0.60 and 0.80), BUY★ (no other breakout) | No |
| 7 | Today names Surge alone once results are live; BUY and the Live test results are not named together | Page read |
| 8 | CUPID fell from 379.30 to 198.15 in two sessions, all real trading, and reads HOLD, "a leader pulling back". The rule has no limit for a sudden fall. Surge weekly bought it, as its list required | Yes |
| 9 | A price corrected after a session is recorded raises a false alarm until the next session | No |

Not checked: a real phone, the reason for CUPID's fall, corporate actions against an official list.

## 2027-01-01 — Full expert audit (after D-2.7.7 and D-2.7.8)

Four experts, frozen inputs, commit 9f0a6de. **No wrong published number.** All 750 closes match NSE's, the 1,042 Live test results, 103,500 table cells, 196 breadth days and 732 Surge scores were worked out again and match, and no past price changed.
The portfolios were rebuilt to 0.00001. The faults were in the code of D-2.7.7 and D-2.7.8 itself.

| # | Finding | What was done |
|---|---|---|
| 1 | The sudden-fall warning compared the last close with the one two sessions before, so CUPID's would have gone the next day, although the test behind it looks at 63 sessions. A fall of exactly 20% was missed by rounding | Fixed: it stays 63 sessions and gives the date |
| 2 | The nightly check gave two false alarms, both shown with planted data: a price corrected after a sale, and a suspended stock | Fixed: "worth a look" |
| 3 | The nightly check missed: a wrong purchase on an earlier day when one run adds two, empty cells, a sale written twice, a part sale below the 15% cap, a missing book, wrong Surge scores or week, an Action that does not fit its row, a wrong index with dividends, a changed holiday list. The three update scripts were not among the formula files | Fixed, each with a test |
| 4 | The website: a symbol in small letters opened another stock; live drawdowns began with the trading costs; a part month counted as a month; "Next check" named a week already over; the week behind "Score rank" was only in a tooltip; the Guide's buy range left out two limits; Growth hovers were rounded to fewer places than the tables | Fixed |
| 5 | The results of the sudden-fall test did not explain why gap and t can differ in sign, and said "swing more" without a measurement | Text corrected |
| 6 | GENUSPOWER: a demerger on 6 Feb 2026 is not adjusted in Paresh's file. Earlier closes are 1.87% too high (rechecked: a constant step against Screener's), so the 12-month return reads -24.06% and not -22.64%, and RS 17 and not about 18 | Left: the fix belongs in Paresh's repository |
| 7 | "Action changed" on What changed leaves out the 50-day average, and "RS line at a new high before price" leaves out its 0.5% tolerance | Left for the next change of a formula file, because each such change needs a new full audit |
| 8 | The specification says 200 sessions for a 52-week high; the code needs the full 52 weeks (8 new listings show a dash) | Left: the code is the stricter |

Still not seen by the nightly check: a price corrected the same night for a Live test stock outside the index is reported as wrong; the daily table of a Live test day that is not the newest; an index stock renamed before Paresh's list of new names has it.

Due at the close of Mon 4 Jan, ranked at the close of 1 Jan: Surge weekly sells CUPID (place 52) and buys GRWRHITECH (place 18); BUY does nothing (its lowest RS is 95); Surge waits for 29 Jan.

Not checked: a real phone, the reason for CUPID's fall, corporate actions against an official list, the inputs of the S1 to S6 backtests.
