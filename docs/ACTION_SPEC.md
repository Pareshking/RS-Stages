# RS-Stages — Production Action Specification

**Status:** LOCKED — v2.4 action layer  
**Date:** 2026-08-24  
**Authority:** `docs/NSE_SIGNAL_INTERPRETATION_GUIDE.md`

The supplied NSE Signal Interpretation Guide is now the production specification for the interpretation/action layer. The earlier five-label Action overlay is retired.

## 1. Action vocabulary

The production vocabulary is:

`BUY★`, `BUY`, `HOLD`, `WAIT`, `WATCH★`, `WATCH`, `REDUCE`, `SELL`, `AVOID`.

The star marks RS 80+ on WATCH and a nearby pivot on BUY. It is not a performance claim: in the tests BUY★ did not clearly beat BUY.

## 2. Precedence

1. Stage 4 → `SELL`.
2. Stage 3 → `HOLD` when RS ≥ 80; `SELL` when RS < 50; otherwise `REDUCE`.
3. Stage 1 → `WATCH★` when RS ≥ 80; `WATCH` when RS 50–79; `AVOID` when RS < 50.
4. No stage or no RS → `WAIT` (`REDUCE` in Stage 3, `AVOID` in Stage 1).
5. Stage 2 → RS band, then the 50-session average, then buy range.

Stage therefore has precedence over RS when the two conflict.

## 3. Stage 2 rules

- RS ≥ 80 and Close < SMA50 → `HOLD`.
- RS ≥ 80 and in buy range → `BUY★`.
- RS ≥ 80 otherwise → `BUY`.
- RS 50–79 → `HOLD`.
- RS < 50 → `WAIT`.

Distribution and extension are shown as cautions and change no Action. Evidence: `docs/research/FORMULA_AUDIT_RESULTS_2026-12-27.md`.

## 4. Operational definitions

These definitions convert the guide's directly stated practical conditions into deterministic fields:

- **RS 80–99:** leadership band.
- **RS 50–79:** adequate but not leadership.
- **RS <50:** lagging.
- **Distribution:** U/D < 0.7.
- **Heavy distribution:** U/D < 0.6.
- **Extended >20%:** latest Close > 1.20 × latest 30-calendar-week MA.
- **50DMA:** 50 completed-session simple moving average of Close; `Below_50DMA` is Close < SMA50.
- **Breakout, Breakout Confirmed, buy range:** LOCKED_SPEC section 9.

The project does not fabricate a pullback/volume-drying state unless a separately validated quantitative field exists. This prevents the Action layer from inventing evidence.

## 5. Transparency requirement

Every stock Action must expose:

- Action
- Stage
- RS Score and RS band
- 30W MA and slope
- 52W high/proximity
- Volume Ratio
- U/D and distribution state
- Breakout
- Breakout Confirmed
- Buy range
- 50DMA state
- Extension state
- exact Action reason
- source/design note

The Action is an interpretation layer. It never replaces or hides the underlying calculations.

## 6. Source attribution

- Stage structure and 30-week MA concept: Stan Weinstein.
- RS leadership and breakout principles: William O'Neil.
- Trend template and the volatility-contraction pattern: Mark Minervini (v2.2).
  The template's criteria are numeric in the source and implemented verbatim;
  the contraction detector is an RS-Stages operationalization of a pattern the
  source describes by example, and is labelled as ours wherever it appears. No
  Action label reads any Minervini-derived field.
- The combined nine-label mechanical action mapping is a project specification adopted from the supplied guide; it is not represented as a verbatim rule from either book.
