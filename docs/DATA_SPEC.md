# RS-Stages — Data Specification

**Authority:** `docs/LOCKED_SPEC.md` + approved project decisions

## Universe

RS-Stages now uses the official **Nifty Total Market constituent CSV** as its production universe source:

`https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv`

The Nifty Total Market is intended by NSE Indices to cover the broad Indian equity market across large, mid, small and microcap segments; the official index description states 750 stocks. The actual downloaded CSV is authoritative for the live constituent count and must not be hard-coded to exactly 750 if the official file temporarily contains a different count.

- Repository path: `data/ind_niftytotalmarket_list.csv`
- Symbols come from this CSV.
- Use the CSV's `Industry` field exactly.
- No F&O filtering.
- Do not silently remap symbols or industries.
- NSE CSV symbols are preserved exactly in the source file.
- **Any symbol beginning with the literal prefix `DUMMY` is excluded from the analytical universe.** These are reserved for upcoming corporate-action processing and must not be acquired, ranked, staged, or included in research outputs.
- The downloaded CSV remains unchanged as the official source snapshot; the `DUMMY` exclusion is applied at analytical ingestion.
- The committed CSV is a versioned snapshot of the official source used by the application.

### Weekly universe refresh

GitHub Actions workflow: `.github/workflows/update_nse_universe.yml`

- Schedule: every Friday at **23:30 IST** (`18:00 UTC`).
- Manual `workflow_dispatch` is also enabled.
- The workflow downloads the official CSV with an explicit browser User-Agent and Referer.
- It validates required columns (`Symbol`, `Industry`), missing values, duplicate symbols, and a minimum-size sanity check before committing.
- If the downloaded file has not changed, no commit is created.
- If it has changed, the workflow commits the refreshed CSV to `main`.
- The workflow must fail rather than commit an empty, malformed, or unexpectedly tiny universe.

The official Nifty Total Market index is reviewed semi-annually according to NSE Indices methodology, but the repository refreshes the source CSV weekly so the stored source remains current and auditable.

## Market Data

`rs_stages/prices.py` reads every price. All but the newest NSE days come from the Paresh repository:

- NSE's daily file (bhavcopy) gives high, low and volume as printed: `nse_raw_pack.parquet`, Paresh's Saturday copy, and NSE itself for newer days.
- `nse_long_close.parquet` holds the adjusted closes. Paresh's close / NSE's close is that day's adjustment, applied to high and low, and its inverse to volume.
  The run stops when more than 2% of stocks differ on the newest day.
- `nse_long_close.parquet`, and `screener_prices.parquet` for stocks it lacks: closes for the paper portfolios.
- `data/benchmarks.csv`: the Nifty 500, without dividends.
- `data/nifty500_tri.csv` in this repository: the Nifty 500 with dividends, from niftyindices.com, for the Track record page only.

Prices are adjusted for splits, bonuses, demergers, rights issues and dividends of 10% or more; volume by the inverse. A job stops when
more than one weekday of prices is missing. Nothing is forward-filled or interpolated.

Known limit: volume is also raised before a demerger, rights issue or large dividend, though the number of shares did not change. Close x volume stays
the rupees actually traded, but volume compared across such a date looks lower after it. Five of 750 stocks had one in the year to 24 Dec 2026.

## Decision Boundary

The system makes decisions before the upcoming NSE session opens.

For decision session `D`, only data through the latest completed session `T` is permitted. `T` is the latest available session **strictly before D**. If a provider already contains D because its market data was downloaded after the close, D is still excluded from the pre-market snapshot.

The production boundary is implemented by `build_decision_snapshot()` in `rs_stages/data.py` and must run before quantitative signal calculations.

## Integration Boundary

`build_universe_snapshots()` in `rs_stages/pipeline.py` is the deterministic integration boundary between the NSE universe and market histories.

`acquire_universe_histories()` now connects that universe directly to the price file. `acquire_and_build_universe_snapshots()` then passes the complete acquired set through the pre-market boundary.

The production sequence is:

**Nifty Total Market CSV → DUMMY exclusion → Paresh price file → market-data validation → pre-market snapshot → quantitative calculations**

A symbol the file lacks is reported, and the run stops when more than 2% are missing.

## Calendar Windows

All specified lookbacks are calendar-date based unless explicitly defined as session-based:

- RS: 3/6/9/12 calendar months
- Stage MA: 30 calendar weeks
- 52W high: 52 calendar weeks

If a calendar reference date is not an NSE session, use the last available NSE session on or before that date.

A calendar window is determined by dates, not by an arbitrary fixed number of rows.

## History

Download sufficient calendar history to cover the longest required calendar lookback plus all session-based warm-up requirements. Fixed row counts may be implementation buffers only and must not replace the mathematical definitions.

## Data Integrity

Audit missing observations, duplicates, timestamps, market holidays, stale values, corporate actions, symbol changes, delisted securities, volume anomalies, inconsistent frequencies, and calendar mismatches.

Duplicate sessions are rejected. Timestamps are normalized to session dates only after duplicate validation. Insufficient history remains explicitly insufficient.

## NSE CSV Ingestion

`load_nse_constituents_csv()` requires `Symbol` and `Industry`, rejects missing values and duplicate symbols, trims surrounding whitespace, and excludes every symbol beginning with the literal `DUMMY` prefix. No F&O filtering or Industry rewriting is performed.

## Validation

The data/integration layer is tested independently for:

1. Calendar reference-date resolution.
2. Latest-completed-session selection.
3. Strict pre-market exclusion of the upcoming session even when provider data contains it.
4. Missing/duplicate observations.
5. Holiday and non-trading-day handling.
6. Minimum-history requirements.
7. Adjusted-price versus volume handling.
8. Nifty Total Market universe/Industry ingestion from the official CSV.
9. Exclusion of `DUMMY` corporate-action symbols.
11. Required market-column validation.
14. Preservation of Close/High/Volume values through acquisition.
15. Complete Nifty Total Market-universe-to-snapshot integration.
16. Rejection when any non-DUMMY universe symbol has no supplied market history.
18. Weekly refresh workflow validation before committing a new constituent snapshot.
