# RS-Stages — Decision Log

## 2026-08-24 — Initial quantitative lock

1. Use calendar dates for RS lookbacks: 3/6/9/12 calendar months.
2. Use 30-calendar-week **30W MA**, calculated as the simple mean of all valid NSE sessions in the calendar window; not a conventional weighted moving average and not a fixed 150-row approximation.
3. Use calendar dates for the 52-week high.
4. Require at least 200 valid sessions inside the 52-calendar-week window.
5. Production volume baseline: 50 prior observations, `min_periods=50`, then `.shift(1)`.
6. Breakout setup is separate from Breakout Confirmed; confirmation requires U/D > 1.3.
7. Universe/symbols and Industry come directly from the NSE constituent CSV; no F&O filtering and no WealthStar remapping.
8. Use 20 completed sessions for U/D.
9. Use yfinance with `auto_adjust=True`, adjusted Close/High, and raw Volume.
10. Fetch sufficient calendar history; fixed row counts are implementation buffers only.
11. ₹5 crore liquidity rule is an optional UI/screener filter applied after calculations.
12. Remove arbitrary `+1` from U/D denominator and handle zero denominator explicitly.
13. v1 RS Line uses current download window only.
14. **Pre-market information boundary:** decisions are made before the upcoming session opens; all calculations terminate at the latest completed NSE session. The upcoming/incomplete session can never enter a signal.
15. 10-trading-session MA slope is locked as `(MA_today / MA_10_sessions_ago - 1) × 100`.

## 2026-08-24 — Guide v2 supersedes early Action/UI specifications

1. The supplied NSE Signal Interpretation Guide is adopted as the production interpretation/action reference.
2. RS interpretation bands are now 80–99 leadership, 50–79 adequate, and <50 lagging. The former UI thresholds RS 85/70 are retired.
3. Production Action vocabulary is now `BUY★`, `BUY`, `HOLD`, `WAIT`, `WATCH★`, `WATCH`, `REDUCE`, `SELL`, `AVOID`.
4. Stage takes precedence over RS in conflicts: Stage 4 = SELL; Stage 3 = SELL when RS <50 otherwise REDUCE; Stage 1 maps to WATCH★/WATCH/AVOID by RS band.
5. Stage 2 uses the guide's RS bands, distribution warning, >20% extension timing warning, below-50DMA timing warning, breakout and confirmed-breakout states.
6. Extension is operationalized as Close > 1.20 × 30W MA; 50DMA is the 50-session simple moving average of Close.
7. Pullback/volume-drying is not fabricated without a validated quantitative definition.
8. Action logic is implemented in `rs_stages/actions.py`, separated from the quantitative engine.
9. The UI is upgraded to a six-area research platform: Dashboard, Screener, Industries, Movers, Stock, Methodology, with subtle semantic colours and TradingView Lightweight Charts driven by repository data.
10. The Action column is the final decision column in the screener and stock pages expose the underlying evidence and exact Action reason.

Locked decisions may only be changed through a new documented decision/audit item supported by evidence.

## 2026-08-24 — v2.1 decisions

### D-2.1.1 — Snapshot was stale relative to the pipeline

**Problem.** `data/latest_research.csv` predated the commit that added the guide
timing fields to `analyze_universe`. `rs_stages/actions.py` reads
`Extended_20Pct` and `Below_50DMA` with `row.get(field, False)`, so both
evaluated `False` for all 750 stocks and the two WAIT rules in the Stage 2 /
RS ≥ 80 branch could never fire.

**Classification.** Data-quality problem with a decision-layer consequence.

**Measured impact after republishing the snapshot:** of the 137 stocks in that
branch, **111** correctly become WAIT, and **7 of the 8 previous `BUY★` labels
were wrong** — they were extended beyond 20% above the 30-week line or below
their 50-session average. One genuine `BUY★` remained.

**Resolution.** Republished via the Real Data Research Audit workflow. The
snapshot now carries `SMA_50`, `Below_50DMA`, `Extended_20Pct`, `Distribution`
and `Heavy_Distribution`.

**Prevention.** `tests/test_research_artifacts.py` asserts the timing fields are
present in the published snapshot and that Action is reproducible from the
published columns.

### D-2.1.2 — 10-week line: calendar weeks, not 50 sessions

Adopting the reference terminal's shorter trend line required a definition the
locked spec did not have. Two candidates: a 10-calendar-week SMA, or reuse of
the 50-session `SMA_50` already computed for the below-50DMA condition.

**Chosen:** the 10-calendar-week SMA, because it uses the identical construction
to the locked 30-week line and the two are therefore directly comparable. Mixing
a trading-day average with a calendar-week average on one chart would make the
pair meaningless. `SMA_50` is unchanged and still serves its own condition.

`MA_10W` does not reclassify Stage and no locked signal depends on it.

### D-2.1.3 — Calendar MA generalised, proven bit-identical

`ma_30w`/`ma_30w_series` now delegate to a shared calendar-window
implementation, and the series builder resolves window boundaries by position
instead of re-sorting per session. `tests/test_ma_calendar_independent.py`
asserts the fast builder is **bit-identical** (`np.array_equal`) to a
per-session loop over the definition, including on gapped history. Performance
was not permitted to change a numerical result.

### D-2.1.4 — Price panel stores Close only

The panel could have stored the moving averages alongside Close. It does not:
the UI recomputes them for the single symbol it draws, using the locked
functions. A stored average could silently diverge from the definition after a
later spec change; a recomputed one cannot. It also bounds repository growth,
which is the known cost of committing price history on every run.

### D-2.1.5 — Participation derived from Stage when the field is absent

`breadth_snapshot` originally counted a missing `Above_MA_30W` column as zero,
which rendered a live market as "Narrow, 0% above the 30-week line" — a
fabricated reading of exactly the kind section 3 forbids.

`Above_MA_30W` is now read from Stage when the explicit field is absent. This is
not an inference: the locked classification defines Stage 2 and Stage 3 as
exactly `Close > MA_30W`, and Stage 1 and Stage 4 as exactly `Close <= MA_30W`.
Stocks whose Stage could not be classified are excluded from the numerator *and*
the denominator. `Above_MA_10W` has no such identity and is reported as
unavailable rather than derived.

### D-2.1.6 — No Positioning tab

The reference terminal's fifth view is entirely F&O (open interest, basis,
implied volatility, put/call, max pain). The repository has no derivatives data
and locked-spec section 2 forbids F&O filtering. The view is omitted. No
substitute was invented to fill the slot.

### D-2.1.7 — The local sources watcher is disabled in the deployed app

The deployment log carried `KeyError: 'rs_stages'`. Streamlit 1.62's
`LocalSourcesWatcher` responds to a source change by evicting the watched
package and every one of its submodules from `sys.modules`, so the next script
run re-imports them. CPython's `importlib._bootstrap._load` ends with an
unguarded `module = sys.modules.pop(spec.name)`; an eviction landing between the
loader's own `sys.modules[spec.name] = module` and that pop raises `KeyError`
with the bare package name in the importing thread.

This is a race, which is why it surfaced once at boot and the app then served
normally. It was reproduced deterministically rather than reasoned about: a
package evicted while another thread executes its body raises `KeyError` with
that package's name.

`rs_stages` is a PEP 420 namespace package, the case Streamlit's own eviction
comment identifies as leaving orphaned children in `sys.modules`.

The deployed source cannot change while the process is running — a new commit
rebuilds the container — so the watcher has nothing to gain. `fileWatcherType`
is set to `none`, which leaves `_watched_modules` empty, which leaves the
eviction set empty. The race becomes unreachable rather than merely unlikely.

**Corrected 27 Dec 2026.** A commit does change the source while the process is
running: the site pulls it without a restart. After the Track record update the
new `app.py` ran on the old `climb.py` and that page failed. The watcher stays
off; `app.py` drops the loaded `rs_stages` files itself, once per change and
before it imports them (`use_current_files`).

### D-2.1.8 — Charts render through `st.iframe`

Both charts embedded through `st.components.v1.html`, which Streamlit scheduled
for removal after 2026-06-01. The app was one dependency upgrade away from
losing the price chart and the participation trend at the same time, and the
charts are how Stage and participation are read. `st.iframe` is the supported
replacement and takes the same self-contained HTML string, so the vendored
charting library and the dual-axis configuration are unaffected.

### D-2.1.9 — The two publishing workflows are staggered, and neither push can lose a race

Both scheduled workflows commit to `main`: the research audit on weekdays and
the universe refresh on Fridays. Both were set to fire at 18:00 UTC, and the
audit's own schedule comment recorded that as a deliberate match. It was a
defect.

Measured from the run history, the refresh completes in about twenty seconds
and the audit takes about three minutes. On any Friday where the constituent
list changed, the refresh would therefore land first and the audit's `git push`
would be rejected non-fast-forward — at the audit's final step, after it had
already replaced `price_panel.npz` on the `data-latest` release. The published
panel would then sit one session ahead of the committed snapshot, which is
exactly the disagreement `panel_matches` refuses to draw through: the live
terminal would withhold every chart and sparkline until someone re-ran the
audit by hand. A weekly, silent loss of the price history.

Two changes, because the collision and the fragility are separate faults.

The two are separated and ordered: the refresh at 17:15 UTC (22:45 IST) and the
audit at 18:15 UTC (23:45 IST). Ordering matters beyond the collision itself:
the audit checks the repository out when it starts, so a universe published at
the same minute would not reach the audit until the following run, and Friday's
audit would analyse Thursday's constituent list. Landing an hour ahead means
Friday's audit analyses the universe published that evening.

The hour is sized against GitHub's scheduler, not against the jobs. Measured
per-step, the constituent CSV downloads in under a second and its whole job
takes 15 seconds, while the audit takes 170 seconds of which 126 are the
750-symbol price fetch. Runtime was never the constraint. `schedule:` is
best-effort and a run can start well behind its cron under load, so the gap
exists to absorb that jitter. The constituent list changes only on index
reconstitution, so moving the refresh earlier in the evening costs nothing in
freshness, which makes the margin close to free.

Both pushes now rebase and retry rather than failing. Staggering removes the
scheduled collision but not an unscheduled one — a commit pushed by hand while
a three-minute audit is running would still discard the run. The audit writes
only the three research CSVs and the refresh writes only the constituent list,
so the two can never rebase into a conflict. Both checkouts move to
`fetch-depth: 0`, since rebasing needs a merge base and the default depth-1
clone has none.

`tests/test_workflow_scheduling.py` pins both properties: the schedules are
ordered with margin and share no fire minute, and every workflow that pushes
does so through a retry with a rebase and enough history to perform it. Each
guard was verified to fail against the configuration it replaced.

## 2026-08-25 — v2.2 decisions

### D-2.2.1 — A third source authority

The screen implemented two authorities: Weinstein for stage structure and
O'Neil for relative strength and breakout. Minervini is added as a third,
covering the trend template and the volatility contraction pattern.

This is not a cosmetic citation. It introduces 25 fields and changes what the
Coiling screen means, so it carries the same obligation as the first two: every
field traces to a stated definition, and where the source states a number the
number is used rather than a value tuned here.

Attribution was initially missed. Minervini drove 25 published fields while
being cited in no signal card, no methodology section and no stock page — the
two earlier authorities were named throughout. Corrected in `source_line()`,
which now cites him for the trend template and for the contraction setup, each
guarded on the evidence actually being present in the row so the card never
claims a criterion it did not test. Three tests pin this.

### D-2.2.2 — Trend-template thresholds ship flagged as provisional

Seven of the eight trend-template criteria are structural — price above the
150- and 200-session averages, the 150 above the 200, the 200 rising, and so
on — and transfer without interpretation. The remaining two are numeric
tolerances stated for a different market and a different era.

They are implemented at the source's stated values and labelled provisional
wherever they surface, rather than retuned against NSE history here. Retuning
would require a holdout of a size this project does not yet have, and inventing
replacement values would breach the rule against supplying a definition the
source does not give. The flag is the honest position until the history exists.

### D-2.2.3 — Session averages and calendar averages are different constructions

`MA_30W` is built on calendar weeks; `SMA_150` and `SMA_200` are built on
sessions. Thirty calendar weeks is not 150 sessions, and the two must not be
described or computed as though they were interchangeable.

A related defect was found and fixed in both implementations: the session
average was being taken over N-1 observations rather than N. The error was
small in value and structural in effect — it split the deepest and tightest
readings by base length, so short and long bases were being measured on
different definitions. Both the production path and the independent
reconciliation now average over N closes that exist.

### D-2.2.4 — The information boundary skips sessions with no close

The pre-market boundary selected the latest session strictly before the
decision date, including rows carrying no close. Every calendar window then
shifted by one session: `MA_30W` came back missing, `Stage` came back `None`,
and all seventeen reconciled fields disagreed with the independent
implementation.

The boundary now resolves against sessions that actually have a close. The
defect predates v2.2 and was found by the reconciliation, not by the test
suite — a case where the second implementation earned its cost.

### D-2.2.5 — The contraction setup is gated on Stage 2 and bounded on depth

`vcp_setup` tested contraction ratio and volume dry-up alone. Both conditions
are satisfied by a stock declining quietly, which is the opposite of the
pattern: the source describes a base forming after an advance, not a fade on
falling volume. 112 symbols were flagged, of which 33 were in decline.

Two conditions are added. The stock must be in Stage 2, and the base must not
be deeper than 35% peak to trough. Depth is measured across the base itself,
not from the 52-week high — a stock can sit far below a distant high while
building a shallow base, and the two readings answer different questions, so
`Base_Depth_Pct` is computed rather than reusing `Pct_From_52W_High`.

Both parameters are required arguments, not defaults. A default would have let
every existing call site keep the old behaviour silently, which is precisely
the failure being corrected.

### D-2.3.1 — The contraction count is specified but not published

The count of contractions within a base, and the footprint notation that
depends on it, are specified in LOCKED_SPEC §10.5.1 and are not implemented in
the published screen.

Four detector designs were built and measured against two of the source's own
worked examples. All four failed. Base duration, deepest correction and
tightest correction reproduce within tolerance; the count never has. The full
record, including what each attempt got wrong and why, is in §10.5.2.

The elements that validate are adopted — the adaptive base window, the depth
bounds, the pivot, the volume rule. The count is withheld. Publishing a
contraction count that cannot be reproduced against the charts the method's
author read would put a fabricated number behind a citation, which the project
does not permit regardless of how reasonable the number looks.

Two method notes are recorded because they generalise. Three of the four
attempts reached for a threshold where the source was describing a structural
property, and the fourth, which encoded the structure, was the only one that
failed safely. And every attempt passed the full local suite while being wrong:
fixtures written alongside a detector share its assumptions and can only confirm
them. Every real defect here was caught by the external check against real
prices, which is why that check runs in CI rather than being retired now that
the feature is shelved.

### D-2.2.6 — One unavailable symbol must not fail the audit, and an outage must not publish

A manually dispatched run on 25 Aug 2026 aborted with "No completed market
session exists before decision date". Three tickers timed out against the
provider and one returned no rows at all; the empty frame raised out of the
dict comprehension that built the snapshots and killed the whole 750-symbol
audit. Nothing was published, so the failure was loud and safe — but it was
also total, and the cause was a single delisted-looking symbol.

The comprehension is now a loop that records each unavailable symbol with its
reason and continues. That alone would be the wrong fix. `RS_Score` is a
cross-sectional percentile over the symbols actually analysed, so every dropped
symbol shifts the rank of every symbol that survives; a provider outage removing
a large slice of the universe would republish everything with quietly wrong
ranks and nothing in the output would look unusual. Skipping without a bound
converts a loud failure into a silent one, which is the worse trade.

So the skip is bounded. Above 2% of the universe the audit refuses to publish
and says why. The ceiling is an engineering guard, not a quantity from any
source, and is labelled as such at its definition, in the failure message and in
FORMULAS. A delisting or a stray timeout is expected and reported; an outage is
not something to publish through.

Both halves are pinned by tests, and the original failure was reproduced against
the exact comprehension that shipped before verifying the replacement survives
it.

### D-2.2.7 — Five v2.2 formulas were published with wrong numbers

The v2.2 section of FORMULAS.md, written hours earlier, misstated five
quantities. They were written from the locked spec and from memory rather than
read out of `quant.py`, and every one of them passed review here because the
prose was internally coherent.

| Documented | Actually implemented |
| --- | --- |
| `RS_Line_NH_Before_Price`: price below its 52-week high | price **5% or more** below it |
| `Volume_Dryup`: last 10 sessions over the last 50 | last 10 over the **50 preceding** them — disjoint |
| `Base_Depth_Pct`: "across the base" | the trailing **50 sessions** |
| `VCP_Pivot`: high of the final contraction | high of the **whole base** |
| `Stage1_Readiness`: 4 criteria on 0–4 | **5** criteria on **0–5**, four thresholds different |

Two were materially misleading rather than merely imprecise. A reader applying
the documented RS-divergence rule to the 24 Aug 2026 snapshot would expect 25
symbols; the published figure is 0, because all 25 sit within 4.23% of their own
price high and the real rule requires 5%. And `Stage1_Readiness` reached 4 in
that snapshot, which reads as full marks on the documented 0–4 scale and is one
short on the real 0–5 one.

The RS-divergence gap and all five readiness thresholds are ours, not the
source's, and were not labelled as such. They are now, next to the numbers
themselves.

`VCP_Pivot` is a known approximation rather than a mistake: the source puts the
pivot at the top of the final contraction, which needs the detector that failed
validation (§10.5.2). The docs now say so, and note the direction of the error —
where base high and final-contraction high differ the published pivot is too
high, so `Pct_To_Pivot` overstates the distance and is conservative.

`tests/test_docs_match_code.py` pins every documented threshold to the constant
the code uses and asserts the specific wrong forms are absent. Prose can drift
from code silently; a number cannot, once a test holds both ends. The general
lesson is the one already recorded in §10.5.2 from a different direction:
internal consistency is not evidence, and the check has to reach outside the
artefact being checked.

### D-2.3.2 — Attempt 5 asked the right question and still failed

Attempts 1-4 all asked how large a reversal must be to count as a contraction,
and answered with a threshold. Attempt 5 asked instead what event *ends* one:
price must retrace most of the decline before the next can begin, so the
counter-rallies inside a single decline cannot fragment it. That acts on the
segmentation itself rather than filtering its output, which is the flaw attempt
4 could not escape.

It worked, on the part that was ever in doubt. On a synthetic base built with
realistic recoveries and daily noise — the two properties the earlier fixtures
lacked — it reproduced the built count of three at every recovery fraction from
0.70 to 0.90. Stability across the parameter is the evidence that the structural
rule, not the parameter, is carrying the work.

It needs a 3% floor on what counts as a correction to get there. The source's
tightest reported contraction is 2%, and the tightest leg is the one that forms
the pivot, so a 3% floor makes the pivot invisible by construction. At the 1-2%
floors real contractions demand, the count fragments to between five and twelve.
That is attempt 2's wall reached from a new direction. It failed on synthetic
data and was never run against the worked examples.

**A reasoning error worth recording, because it was mine and it was confident.**
The pivot was argued here to be the more tractable half — locating one
contraction being a smaller problem than counting all of them. Smaller in scope,
yes, but the pivot sits at the top of the *final* contraction, which in this
pattern is the *tightest*: nearest the noise floor, where every detector built
here is weakest. The pivot is not the easy part of the count. It is the part
most exposed to the failure mode, and the argument for doing it first had the
difficulty exactly inverted.

Five attempts is enough. The count and the pivot refinement are both closed.
`vcp_pivot` continues to publish the base high, which is never below the final
contraction's high, so `Pct_To_Pivot` overstates the distance and errs toward
caution. A test asserts the recovery detector stays out of the published pivot,
and a second pins the failure so a sixth attempt starts from evidence rather
than from this prose.

### D-2.2.8 — A snapshot's date can split across the universe, and now says so

The header showed one "Validated snapshot" date, computed as the max of a
per-symbol `Date` column. That column is each symbol's own latest completed
session, not a shared clock, and the price provider updates its feed
asynchronously — larger, more liquid names first. The header's max silently
credited every symbol with the newest date present, whether or not that
symbol actually reflected it.

Found by direct request, not by routine checking: asked to manually re-run
the audit and check whether 25 Aug had arrived, the naive check (one row) said
no; the full distribution said 445 of 750 symbols had already moved to 25 Aug
while 305 had not, split cleanly along liquidity — the lagging group's median
20-session traded value was roughly a third of the leading group's. Five
specific lagging symbols (NETWEB, TVSMOTOR, GVT&D, GRASIM, NAVINFLUOR) were
verified by hand against the live provider before concluding this was the
provider's own lag rather than a defect in our fetch.

The fix is disclosure, not enforcement. Waiting for every symbol to agree
before publishing was considered and rejected: one thin, illiquid name could
then delay the other 749 indefinitely, and a stale-but-honest snapshot is
worse than a mostly-current one that says exactly which part is behind.
`Snapshot.date_coverage` computes the split; the header stamp and a Dashboard
card disclose it whenever it is not unanimous, naming every lagging symbol and
the session each is actually on. Each lagging row stays internally consistent
for its own date — nothing is fabricated to paper over the gap — but a
cross-sectional ranking comparing it to a same-day peer is comparing two
different sessions, and the disclosure says so rather than leaving that
inference to the reader.

Tests pin both directions: the disclosure appears exactly when the file on
disk is split, and never appears as a false alarm when it is not — computed
adaptively from whatever `data/latest_research.csv` currently holds, so the
test does not freeze one night's counts.

### D-2.2.9 — The Stock page scored the trend template but never itemized it

Weinstein's trend-health block on the Stock page has always shown its five
conditions individually, each with a pass/fail mark (`TREND_HEALTH_CONDITIONS`
in `screener.py`). The Minervini trend template — added later, in v2.2 —
carried the same eight-criterion structure but was only ever surfaced as one
collapsed number, "N of 8", inside the pivot evidence card. Asked directly
whether the page covered Minervini the way it covered the other two
authorities, checking the actual render found no per-criterion breakdown
anywhere: a stock scoring 4 of 8 gave no way to see which four passed.

`TREND_TEMPLATE_CONDITIONS` is added beside `TREND_HEALTH_CONDITIONS`, same
shape, driving the same `ui.checklist()` renderer the trend-health card
already uses — one code path for both authorities rather than a second,
divergent implementation. The Stock page gains a "Minervini trend-template
checklist" card with all eight items and their marks, placed beside the
existing evidence grid.

Building it surfaced a second, smaller defect in the same area: two footer
notes said "the trend-template thresholds are provisional" without
qualification, which reads as all eight when only TT6, TT7 and TT8 carry a
number invented for this project (the 52-week-low, 52-week-high and RS
cut-offs); TT1 through TT5 are structural comparisons with nothing to verify.
Both notes, on the Stock page and in Methodology, now say "three of the
eight" and name which five carry no invented number. This is the same
class of imprecision as D-2.2.7 — a true statement that overstates what it
covers — caught here before it was recorded as a defect rather than after.

UI_SPEC's Stock page requirements now name both checklists explicitly, so an
authority with a stated criteria list getting a collapsed score instead of an
itemized breakdown is a spec violation rather than something that has to be
noticed by inspection a second time.

Tests: three new tests drive the real Stock page against symbols picked
adaptively from whatever the live snapshot holds — a full pass, a partial
pass, and the footer wording — plus two new screener-level tests pinning the
eight field names and the three-of-eight provisional count.

### D-2.2.10 — Weinstein, O'Neil and Minervini each get their own box

Minervini's trend template had just been given an itemized checklist
(D-2.2.9). Asked whether Weinstein and O'Neil got the same treatment, they
did not: Weinstein's five conditions were already itemized, but O'Neil had no
box and no checklist at all — his evidence (RS leadership, volume
confirmation, U/D, the RS line) was scattered across a flat "Signal card" and
a flat "Every signal against its threshold" table that also carried
Weinstein's Stage and extension figures in the same list. A reader could not
see O'Neil's case for a stock in one place the way Minervini's or Weinstein's
could already be seen.

Checking where the RS-line evidence actually lived surfaced a second,
independent problem: `source_line()` has always attributed
`RS_Line_NH_Before_Price` to O'Neil ("the relative-strength line turning up
before price is the leading tell"), but the card displaying it sat inside the
Minervini v2.2 section. The citation text and the display disagreed with each
other. Reorganizing by author rather than by "when the field was added"
surfaced this on its own; it would not have been caught by inspecting either
side alone.

Three changes.

`signal_card.source_line()` — previously one function building one combined
sentence — is split into `weinstein_line`, `oneil_line` and `minervini_line`,
each returning only that author's fragment. `source_line` becomes their
concatenation, preserving its exact prior output so its five existing tests
needed no changes. A box's conclusion now calls only its own author's
function, which makes citing the wrong authority a type of bug the structure
itself prevents rather than one that has to be caught by review.

`oneil_checklist()` is new: three always-published threshold comparisons
(RS ≥ 80, volume ≥ 1.5×, U/D ≥ 1.3) using the exact constants
`signal_rows()` already applied — no new number is introduced, only a new
itemized presentation of an existing comparison — plus the two RS-line
conditions, included only when their v2.2 columns are actually present so an
older snapshot shows three items rather than five silently-failed ones.

The Stock page now shows three boxes — Weinstein beside the returns/range
card, O'Neil and Minervini below — each an itemized checklist plus that
authority's own conclusion sentence. The flat Signal Card and threshold
table are removed; `wait_note`, `conflict_note` and `caution_note` survive
under "Where the readings interact", since a Stage/RS conflict or a WAIT's
exact gap is a statement about two authorities disagreeing and belongs to
neither box alone. The numeric values the threshold table used to carry
(volume ratio, U/D, 30-week slope, the RS line and its 52-week high) are not
lost — they move into the Calculation-detail grid, in a new "Volume and
momentum" card and two added rows on "Trend structure", so removing the flat
table did not remove the numbers themselves.

Tests: 345 passing, 16 new — signal_card-level tests that each author's line
function names only that author, that `oneil_checklist` grows from three to
five items exactly when the v2.2 columns appear, and that its marks agree
with the same thresholds `signal_rows()` used; app-level tests driven against
the live snapshot confirming all three boxes render, the old flat sections
are gone, the RS-line evidence is no longer inside Minervini's section, the
interaction notes appear only when there is something to say, and a
five-symbol sample renders every box without exception.

### D-2.2.11 — A closing "Bottom line" card, and why it restates rather than recomputes

Asked for an overall conclusion card synthesizing the three author boxes —
described as "basically an action card." Two designs were on the table: a
new combined score (e.g. counting how many of the three authorities agree),
or restating the existing Action label as a closing summary once all three
boxes have been read.

The combined-score design was examined first because it was the one
initially chosen, and rejecting it surfaced something worth recording in its
own right: `action_for()` (`rs_stages/actions.py`) already synthesizes
Weinstein (Stage, as the gate) and O'Neil (RS, U/D, breakout, extension) —
Minervini reads nothing, by the design recorded when v2.2 shipped. A "3 of 3
agree" tally would therefore not be a new reading of the same evidence; it
would need an invented weight for how much Minervini's template or
contraction setup should count, which is exactly the kind of undefined
number this project refuses to introduce. Worse, it would sit on the page
as a second verdict that need not agree with the locked Action — Action
could read WAIT while a naive tally read "2 of 3 bullish" — which
reintroduces the confusion the whole three-box redesign (D-2.2.10) was
built to remove.

Separately, a live report of zero BUY/BUY★ across the entire 750-symbol
universe for two consecutive sessions was investigated in full before any
of this was built, in case the finding was itself evidence of a defect. It
is not. The funnel step-by-step: 410 Stage 2, 143 also RS >= 80, 133 also
clear of distribution, 31 also not extended — the point of collapse — 23
also above the 50-session average, 0 also breaking out today. Every RS>=80
stock currently breaking out is 22-44% above its 30-week line, meaning the
market's strongest performers have already made their move. PTCIL was
BUY* on 21 Aug at 18.2% extension; by 25 Aug, still breaking out with RS
improved 84->87, its extension crossed to 24.0% and Action correctly
flipped to WAIT — the extension gate (locked, predating this session)
working exactly as specified, not a defect.

The closing card restates rather than recomputes. It reuses
`row.get("Action")` and `row.get("Action_Reason")` verbatim, and quotes
`weinstein_line`, `oneil_line` and `minervini_line` — the same three
functions the boxes already call — omitting any authority with nothing to
say. Minervini's line is explicitly labelled context, not a vote. ABB is
the clean illustration on the live snapshot: Trend_Template_Score 8/8,
Action HOLD, both shown side by side without contradiction, because the
card never claims Minervini's evidence decided anything.

Tests: 349 passing, 4 new — the card is checked to reproduce the same
Action already shown at the top, ABB's 8/8-yet-HOLD case is pinned by
name, the "not a vote" wording is asserted present, and all three line
functions are confirmed to return empty strings together on a row with no
classifiable evidence at all.

### D-2.2.12 — The audit moves to the morning after each session

Three consecutive real trading-day transitions (24->25, 25->26, 26->27 Aug
2026) landed the audit one session behind: run at 23:45 IST the same evening,
the price provider still had not posted that day's close, even up to ten
hours after the 15:30 IST NSE close. The information boundary logic was never
wrong — it correctly refused to fabricate a session the provider had not
actually published, stepping back to the last one it had — but a same-evening
run gave the provider too little time to have posted in the first place.

The schedule moves to 01:00 UTC, 6:30 IST the *next* calendar day, roughly
doubling the buffer after close from about 8 hours to about 15. Day-of-week
shifts by one to match: a Monday session is now picked up Tuesday morning
through a Friday session picked up Saturday morning, so Mon-Fri sessions map
to Tue-Sat runs.

This moves the audit off Friday entirely in the old sense — its Friday-morning
slot now catches *Thursday's* close, and it is the *Saturday* run that lands
after the weekly universe refresh (Friday 17:15 UTC) with margin, not a
same-day Friday run. `tests/test_workflow_scheduling.py`'s ordering test is
rewritten to check "the very next audit run after the refresh, wrapping the
week if needed" rather than assuming they share a calendar day, so it states
the actual invariant rather than one specific schedule that happened to
satisfy it.

### D-2.2.13 — A watchdog, and a manual trigger, after the schedule silently skipped a day

Separately from the provider's lag, 27 Aug 2026's scheduled run did not fire
at all — not late, absent. The workflow showed `state: active`, and a manual
`workflow_dispatch` queued and completed normally seconds after being fired,
which rules out anything wrong with the pipeline, the token permissions, or
the workflow file itself. GitHub's own documentation states plainly that
`schedule:` triggers are best-effort and can be dropped outright, not merely
delayed — this is a platform characteristic to build around, not a defect to
root-cause further in this repository's own code.

Two additions, addressing the two different failure classes directly rather
than one mechanism trying to cover both.

`audit_watchdog.yml` runs an hour after the audit's own target time, on the
same days. It lists the audit workflow's recent runs (a read, needing only
the automatic token) and, finding none successful in the last 6 hours,
dispatches the audit itself using a personal access token stored as the
repository secret `WORKFLOW_TRIGGER_PAT` — the automatic `GITHUB_TOKEN`
cannot dispatch another workflow run by design, to prevent an Actions run
from spawning further Actions runs unbounded. If that secret is absent, the
watchdog fails loudly (`::error::`, non-zero exit) rather than silently
concluding there was nothing to do, since a watchdog that quietly no-ops
when unconfigured is worse than no watchdog: it looks like protection that
was never actually wired up.

A "Trigger audit now" control is added to the bottom of the Dashboard view
only, in `rs_stages/ui/dispatch.py`, for the case a human notices staleness
before either automated mechanism does. Two guards, because the site is
public with no login and this fires a real workflow run and a real git push:
the control needs a Streamlit secret (`GITHUB_DISPATCH_TOKEN`) that only the
site's owner can set, and is entirely absent from the Dashboard without it —
never a button that silently does nothing; and it is rate-limited by reading
the audit workflow's own run history from GitHub, not any per-browser or
per-session state, so the limit holds across every visitor combined rather
than being trivially defeated by opening a new browser session.

Both secrets are the same underlying token, stored twice because a GitHub
Actions secret and a Streamlit secret are different stores on different
platforms; README.md's new Operations section gives the exact one-time setup
steps, since generating a credential is a human action neither an agent nor a
workflow can perform on the owner's behalf.

Tests: 366 passing, 17 new — 7 pinning the watchdog's schedule relationship
to the audit and its loud-failure behaviour, 10 driving `dispatch.py`'s
decision logic (configured/unconfigured, cooldown active/clear, network
failure, a rejected token) directly against a mocked `urllib`, with no real
network call and no real token required to verify the logic.

### D-2.2.14 — The watchdog's own freshness check was wrong on its first day

Both new schedules missed their first real day. 28 Aug's audit target
(01:00 UTC) was 117 minutes late with nothing fired — past the ~110-minute
jitter ceiling observed before, a genuine second miss rather than normal
delay. The watchdog (target 02:00 UTC) never fired even once, zero runs
total.

Checking what the watchdog would have concluded even if it had fired
surfaced a real defect in its own logic, independent of whether GitHub's
scheduler cooperates. Its freshness check was `created since 6 hours ago`
— a rolling window. The most recent successful run at that point was a
manual dispatch from 23:05 UTC the evening before, sitting comfortably
inside that 6-hour window at a 02:00 UTC check. The watchdog would have
read that as "an audit succeeded recently" and done nothing, never
noticing that the run it found was yesterday's manual trigger, not
today's scheduled attempt.

The check is now anchored to today's own calendar date at the audit's
target time (`date -u +%Y-%m-%dT01:00:00Z`) rather than a rolling window
measured back from whenever the watchdog happens to run. A run from
before that boundary — however recent — no longer counts, closing the
exact gap a rolling window leaves open by construction.

This is tightly coupled to the audit's own cron hour and minute by
design, and now says so in a comment naming that coupling explicitly, so
a future change to one schedule is a visible prompt to check the other
rather than a silent divergence.

Tests: 367 passing, 1 new, asserting both that the literal "hours ago"
pattern is absent and that the anchor time is read from the audit
workflow's own cron rather than hardcoded a second time.

### D-2.2.15 — A half-delivered session no longer splits the ranking

Amends D-2.2.8, which disclosed a split universe but still ranked it. The split
was routine rather than rare: 297, 338 and 383 symbols lagged on the October
2026 runs, so nearly half the RS percentiles compared different days.

D-2.2.8 rejected waiting for unanimity because one thin name could delay the
rest. This rule does not wait. If more than 2% of symbols (the existing
`MAX_UNIVERSE_LOSS_PCT` guard, an engineering choice) lack the newest session,
every symbol is cut back to the session before it, and never further. The cost
is explicit: on such a day the published snapshot is one session older. The
disclosure from D-2.2.8 remains for the stragglers.

### D-2.3.1 — A Next in line list, and no list of base breakouts

The owner asked for stocks leaving a firm base before momentum finds them. Tests over 1999-2026 found no such rule
that beats 95% of random picks from the same pool (`docs/research/EARLY_ENTRY_RESULTS_2026-12-26.md`), so none is shown as an
idea. RS places 21 to 90 led all members in all four histories tested, short of the pass mark. They are listed in
Setups with their record and faults.

The same work found that Stage 1 and Stage 3 (section 5) carry the wrong names: 88% of Stage 1 spells begin in Stage 2
and 88% of Stage 3 spells in Stage 4. **Not changed here.** The actions tied to them fit what followed: "Stage 3" stocks
did trail the list. Swapping the names without new actions would turn WATCH into REDUCE on pullbacks, which did not
trail. The owner decides.

### D-2.4.0 — Every formula corrected, and the Actions with them

The owner answered D-2.3.1 with "I want to correct every formula", then asked for each of the three authors' rules to be right.
Definitions that could not mean what they said were corrected whatever their returns: Stages 1 and 3, the pivot, the breakout, the comfort
band. Up/down volume moved to its source's 50 sessions. Correct Stage names needed new Actions, chosen from eight maps by a rule fixed beforehand.
Weinstein's own strength and volume tests were missing and are added as evidence.

The new BUY is broad (118 of 749 stocks on 27 Dec) and close to momentum. It is honest about what worked, not a new edge.
Until the first audit after the merge, the site keeps the old snapshot's labels and says so. A change to the calculation files now starts an audit.

### D-2.4.1 — No reversal list

The owner's setup (52-week mark, 10-week base, back over the 100- and 200-day averages, held one or three months) was tested in 1,080
versions and passed in none (`docs/research/REVERSAL_TEST_RESULTS_2026-12-27.md`). It is not added to the site.

### D-2.5.0 — New design, and "Climb" becomes "Surge"

The owner called the site old, cluttered and wrong in places, and asked for a new design. Calculations and published data are unchanged,
except that the share above the 10-week line is now taken over stocks that have one. `docs/UI_SPEC.md` v4.0 replaces the WealthStar design source.

Mistakes corrected on the way: two typefaces mixed, marks drawn in an undefined colour, colour names printed as text, "above the 30-week line"
said of stocks below it, 748 stocks said to have a stage when 741 do, one-company industries ranked as leaders, two scales on one plot,
and Setups described as stocks that had not moved. `tests/test_site_wording.py` guards them.

Clean Climb is renamed Surge at the owner's request. The module `climb.py` and folder `clean_climb/` keep their names; old addresses redirect.

The site itself is also named Surge, with "By Paresh Patel" beneath it. The repository, package and published file names stay RS-Stages.

### D-2.5.1 — A track record page

The owner asked how the paper portfolios are to be followed, with their own momentum site's portfolio page as the example. Values were already saved
daily; nothing showed them by period. `rs_stages/record.py` works out every return from the saved values. A diary of holdings and daily gains per stock
is saved from the first session, because what was held on a past day could otherwise only be rebuilt. The past test is shown apart from the live record.
The Nifty 500 line now starts at the buying close; it had started one session earlier than the portfolios.

### D-2.6.0 — One source of prices: NSE's daily file on Paresh's closes

The owner asked for every price to come from Paresh, then for NSE's bhavcopy adjusted by comparing it with Paresh's closes. Paresh's NSE closes are
used for that comparison, not its Screener closes, which lack about 25 older sessions and PTC's adjustment of 10 Aug 2026 (about 11%). Paresh checks
the two against each other nightly. Yahoo had left old prices unadjusted for INDIAGLYCO, VEDL, TRENT, SMLMAH and PTC; on the first four Paresh's two
files agree within 3%. Yahoo's code is removed. Ordinary dividends are no longer added back, so high-dividend stocks and trusts
rank a little lower than before. On the 24 Dec 2026 close, 24 of 748 action labels and 21 stages changed.

### D-2.6.1 — Nifty 500 TRI, and what to expect from each setup

The owner asked for the Nifty 500 TRI as the comparison on the Track record page. `scripts/tri_update.py` takes it daily from NSE's index site into `data/nifty500_tri.csv`; it matched the
index factsheet of 30 Nov 2026 on all four periods. Portfolio figures leave out ordinary dividends, and the page says so. Each Setups list now says what its stocks did over the
next three months (docs/research/SETUP_TEST_RESULTS_2026-12-27.md). RS leading price failed its test on 1999-2009 and stays a watch list.

### D-2.6.2 — Smaller falls and no large companies: tested, Surge unchanged

The owner asked how Surge could fall less, and whether leaving out the Nifty 100 helps every strategy. A quarter in gold was the only one of about 20 remedies to pass its pass mark, and leaving out the
Nifty 100 added about 2.6 points a year on the Nifty 500 since 2010 but only about 1 on the Total Market (docs/research/SURGE_FALLS_TEST_RESULTS_2026-12-27.md, NO_LARGE_CAPS_TEST_2026-12-27.md).
Surge's own rule stays as it is, because its live record starts on 28 Dec 2026. Either change would be a separate experiment beside it.

### D-2.6.3 — Two experiments beside Surge

The owner chose two to follow live from 28 Dec 2026: Surge without the Nifty 100, and Surge with half its money in cash while the Nifty 500 is below its 200-day average. Gold was left out. Past test from
29 Oct 2021, cash earning nothing: 30.3% a year with a 33% largest fall, and 25.0% with 24%, against Surge's 30.6% and 31%. So on this history the first did not help; its case rests on the Nifty 500 since 2010.
Before the start the daily job was also given 1,500 days of prices instead of 560: with 560 the 200-day average was not settled, and in a two-year replay one borderline stock was sold a month apart,
which moved the result by 2.8%. With the longer history and the same review weeks, the daily code and the past test agree exactly. This changes how Surge's own rule is computed, not the rule.

### D-2.6.4 — "Without the Nifty 100" dropped before it started

The owner decided it is not needed: on the Total Market the gain was about 1 point a year. Nothing had been recorded for it. The research stays in docs/research/NO_LARGE_CAPS_TEST_2026-12-27.md.

### D-2.6.5 — Standard investment terms

The owner asked for the words other investment sites use, the same on every page. docs/UI_SPEC.md has the table; `tests/test_terminology.py` stops the old words coming back. No calculation changed.
RS leading price (now "RS line new high before price") was searched again for its holding period and exits (docs/research/RS_LEADING_RESULTS_2026-12-27.md). The owner decided not to follow it live.

### D-2.6.6 — "All three authors": a list, not a new signal

The owner asked for a filter of stocks that meet Weinstein's, O'Neil's and Minervini's rules together, and for a backtest by company size and period. The rule was fixed before the test and lives in
`signal_card.all_three`. It beat the average stock of the same size over three months to a year, except in large companies, and did no better than the site's BUY
(docs/research/ALL_THREE_TEST_RESULTS_2026-12-28.md). So it is a list on Setups and All stocks that says so, and Actions do not change.

### D-2.6.7 — Removing the authors' overlap did not find a better signal

The owner asked for the three authors to be tested again without their shared rules, mainly after 2020. Each kept one job: Weinstein the trend, O'Neil strength and the breakout, Minervini the contracting base. It beat
the average stock but not BUY, and 2023 made much of it (docs/research/NO_OVERLAP_TEST_RESULTS_2026-12-29.md). The site is unchanged.

### D-2.6.8 — Exits on weekly bars: RS under 50 for BUY, nothing for the three authors

The owner asked for weekly data and clear exits. Of 17 exits, "sell when weekly RS falls under 50" was chosen on 2010-2020 for every list. On later years it passed for BUY and failed for the three-author lists. Holding six months to
a year did about as well, and tight stops did worse (docs/research/WEEKLY_EXIT_TEST_RESULTS_2026-12-29.md). The site is unchanged.

### D-2.7.0 — The BUY portfolio, an experiment beside Surge

The owner asked for a paper portfolio of the BUY list with the exit that passed (D-2.6.8), and whether to sell at RS 70 instead of 50. It holds 20 BUY stocks, highest RS first, and sells when the RS at a week's last close
is below 50. RS 70 stayed out: with every BUY stock held it was about a point a year better at 0.15% a side and equal at 0.5%, worse on 1999-2009, and it trades a third more; with 20 stocks it did worse.
The live code run on old prices gives 26.9% a year from 29 Oct 2021 with a 34% max drawdown, against 12.8% for every stock and 30.6% for Surge. Taking BUY stocks in random order gave 16% to 26% in eight tries, so much of the
gap can be luck. 15 of its first 20 stocks are also in Surge and the two moved alike in the backtest (monthly correlation 0.90), so it is no independent confirmation of Surge. The first list was committed on 29 Dec 2026 before the market opened and is bought at that day's close, a day after the other portfolios. Its own files and its own step in the daily job keep Surge's record untouched.

### D-2.7.1 — The BUY portfolio keeps one selling rule, RS below 50

The owner asked for a worst rank held, a limit on the distance from the 52-week high, or a moving average, tested first. Of 30 rules, a worst rank held of 60 was best on 2010-2020 and then lost to today's rule in all 25 runs on the Total Market
since 2021. No rule passed (docs/research/BUY_EXIT_TEST_RESULTS_2026-12-29.md). Selling 20% below the high kept the return with smaller falls, but 18% and 22% did not on the Total Market, so it was not adopted. The site is unchanged.

### D-2.7.2 — No cash rule for the BUY portfolio

The owner asked for Surge's cash rule to be tested on the BUY portfolio: half in cash while the Nifty 500 is below its 200-day average. On the Total Market since 2021 it cost about 7 points a year for a max drawdown 3 points smaller, and always keeping
11% in cash did better. It helped only in 1999-2009 (docs/research/BUY_CASH_TEST_RESULTS_2026-12-29.md). A limit of 25% below the 52-week high, also asked for, had already failed in D-2.7.1. The site is unchanged.

### D-2.7.3 — The faults of the 29 Dec 2026 audit, fixed

The owner asked for all of them. (1) A holding that only changed its symbol was sold as if it had left the index; the three daily jobs now follow Paresh's list of renames. A symbol the index file changes before that list does is still sold.
(2) The backtests of Surge and BUY put their benchmark, every stock in equal amounts, back to equal each month; the live records buy it once. Both now buy it once: 15.5% a year since 29 Oct 2021 instead of 12.8%, so BUY leads it by about 12 points
a year and Surge by 15. No portfolio's own figures changed. The figures in D-2.7.0 and in docs/research keep the monthly benchmark. (3) On Streamlit's hosting each change of page went into the browser's history twice and links followed in
the frame never reached the address; a small script (`theme.ADDRESS_JS`) corrects both. It rewrites how the hosting page keeps its history, so a change at Streamlit could undo it; the site itself would still work. (4) Every backtest ends on 24 Dec 2026,
where the live record begins. (5) Pages now give the whole rule for "In buy range", VCP and heavy distribution. (6) New listings show the returns they have, and their template score counts only the conditions that can be tested. The labels, RS and stages are unchanged.

### D-2.7.4 — Every paper portfolio starts again on 31 Dec 2026, and Surge trades on the month's last trading day

The owner asked for one start for all: ranked at the 30 Dec 2026 close, bought at the 31 Dec close, and from then on ranked one session before the month's last and traded on the last.
**Surge** and its half-in-cash version follow that every month; the days come from NSE's holiday list (`data/nse_holidays.csv`, to be extended each December), and an unplanned closure moves the trade to the next session. The weekly version and **BUY**
start on the same day and are still checked every week: checking BUY monthly was tested and was no better. **S1 to S6** keep their lists of 24 Dec, because ranking them again needs company filings that were not kept; they are bought on 31 Dec, which
makes the test one calendar year. The test (docs/research/MONTH_END_TIMING_RESULTS_2026-12-30.md) found the new day no better and no worse than others. It did not choose the day.

The records of 28 and 29 Dec were dropped. This breaks the promise that recorded days never change, once, two days in. Every dropped value was a small loss, mostly trading costs. At the 29 Dec close, from 100:
Surge 99.69, Surge weekly 99.70, half in cash 99.69, equal-weight universe 99.55, Nifty 500 99.66; BUY 99.85; S1 97.88, S2 97.96, S3 97.88, S4 97.77, S5 97.53, S6 98.00, their universe 98.26. The files are in git before this change.

### D-2.7.5 — The weekly portfolios keep trading on Mondays

The owner asked for Surge weekly and BUY to trade every Monday or every Friday, tested first. They already trade at the close of the week's first session, ranked at the close of the week before. Friday did not beat it by the mark set in advance
(docs/research/WEEKDAY_RESULTS_2026-12-30.md), so nothing changes. When Monday is a holiday they trade on the next session.

### D-2.7.6 — The wording and count faults of the 30 Dec 2026 audit, fixed

The buy-range line on the stock page and the "All three authors" text now give the whole rule, no other breakout in the 10 sessions before included; the VCP texts give the base depth and the two tighter steps, and a stock without a stage shows no VCP answer. The template
count is out of the conditions a new stock can be tested on, in the tables and in the boxes of the stock page. Today names the BUY portfolio, the t-statistic has two decimals, and Surge's range over trading days reads 24% to 37%. No label, RS, stage or portfolio changes.

### D-2.7.7 — The faults of the 31 Dec 2026 audit, fixed

The owner asked for all of them. (1) A stock outside the Nifty Total Market has no page here: its name is written without a link, and its address says "not covered here" instead of opening another stock. (2) The nightly check works out every purchase
and sale again from the diary: the day, equal amounts, costs, cash left and the trades file. It chooses the stocks of the first and the newest trading day again, and recomputes the half-in-cash line, the comparison lines and the Live test's random lists.
It compares every save since the restart of 30 Dec, not only the last two, and the frozen backtests. Replayed on old prices it gave no false alarm in 342 sessions. The choice and the random lists use the site's own code, so a wrong formula is still for the expert audit
to find. (3) "Score rank" names the week it is from. (4) On the evening of the purchase, figures that are only costs show a dash, and the purchase day no longer counts as a month. (5) Every portfolio page then says why the index stands at 0%. (6) Rules are told
whole: trend health out of the conditions that can be tested, the limits behind the RS line, Stage 1 ready, VCP, BUY★ and the buy range. (7) Today names the BUY portfolio. (8) The stock page warns when a HOLD or BUY stock has fallen 20% or more in two
sessions (D-2.7.8). (9) A price corrected after it was recorded is "worth a look", not wrong. No label, RS, stage, score or portfolio changes.

### D-2.7.8 — No limit on sudden falls; a warning instead

CUPID lost 48% in two sessions and still read HOLD, so the owner asked for a limit to be tested. Falls of 30% in two sessions were too rare to judge (2 on the Total Market since 2021, 5 on the Nifty 500 since 2010), and neither selling after such a fall nor
refusing to buy helped the portfolios by the mark set in advance (docs/research/SUDDEN_FALL_RESULTS_2027-01-01.md). Labels and portfolios keep their rules. Falls of 20% were followed by three weaker months than other stocks with the same label had, on all three lists, so the stock page says so.

### D-2.7.9 — The faults of the 1 Jan 2027 audit, fixed

Found in D-2.7.7 and D-2.7.8 (docs/AUDIT_LOG.md, 2027-01-01). The sudden-fall warning stays on the stock page for 63 sessions, the stretch that was tested, with the date of the fall. Live drawdowns count from the evening of the purchase and only whole months count as months.
The nightly check no longer calls a later price correction or a suspended stock wrong, checks the choices of every day a run adds, and looks for empty cells, double sales, wrong scores, Actions and index values. The three update scripts now count as formula files.
Two wording faults sit in formula files and wait for the next change there. No label, RS, stage, score or portfolio changes.

### D-2.7.10 — Quantpedia strategies tested; nothing changes

The owner asked for high-return strategies from quantpedia.com that make 1.5 times the Nifty and fall less. Fourteen strategies and five ways of mixing them with Surge were run against a mark set first (docs/research/QUANTPEDIA_RESULTS_2027-01-02.md). None met it alone.
Surge already has the return; its falls are the problem, and a part in gold mends most of them, as the test of 27 Dec 2026 also found. No portfolio is added or changed.
