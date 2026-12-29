# RS-Stages UI Specification

**Status:** v4.0, 27 December 2026. Replaces the v3.0 design, which copied WealthStar. The owner asked for a new design
based on the data. What the site measures and publishes did not change.

The UI is a quantitative research product. Compared with screener.in and TradingView's India pages before it was drawn:
few top-level sections, a stock search on every page, company names beside symbols, readable type.

## Design system

- **One typeface**: Inter, served from `static/`, tabular figures everywhere. Sizes in `rem`.
- **White page, ink for structure.** Controls, headings and size bars are black or grey. No tinted cards or shadows.
- **Colour only carries meaning**: a Stage, a gain or loss, an Action. It never stands alone; a word, sign or tick is beside it.
- **Stage colours**: Stage 1 `#4a63c9`, Stage 2 `#12805c`, Stage 3 `#eaa800`, Stage 4 `#cf4337`. Checked for colour-blind
  separation. Chart lines use `charts.SERIES` in fixed order.
- **One scale per plot.** Two measures get two panels, never two axes. The legend shows values and follows the pointer.
- **Tables**: the stock name stays in view when a table scrolls sideways; phones show fewer columns.
- **Say the finding first.** A page opens with what the data says, in plain words. Terms are explained in the Guide.
- Industries with fewer than 5 stocks are not ranked beside the others.
- Tokens live in `rs_stages/ui/theme.py`, components in `rs_stages/ui/components.py`. Add there, not in `app.py`.

What stays ours: the universe, the NSE `Industry` classification, the Stage vocabulary, the RS bands, the nine-label Action framework.

There is no F&O/Positioning tab: the repository has no derivatives data and `docs/LOCKED_SPEC.md` section 2 forbids F&O filtering. That tab is omitted rather than filled with an invented substitute.

## Non-negotiable principles

- No file-upload workflow for normal users.
- No manual decision-date entry for production use.
- Read the validated repository snapshot automatically.
- White/light canvas with subtle semantic colour accents.
- Strong typography hierarchy and compact professional density.
- No giant cards whose only purpose is displaying raw numbers.
- Percentages, multiples, INR values and RS scores are human-formatted.
- Mobile layout must remain usable.
- Stock pages use an actual interactive financial chart driven by repository-supplied data. TradingView Lightweight Charts is the library, used for the price/10W/30W panel and the breadth trend.
- Chart lines are recomputed in the UI from the published Close series using the locked quant functions. Moving averages are never read from a stored copy, so a drawn line cannot drift from the definition it claims to show.
- When a published artifact is absent, the affected section renders an explicit named notice saying what is missing and how to publish it. It never renders a zero, a placeholder or a flat line.
- Never use an Advanced Chart widget that silently substitutes an unsupported/default symbol.
- Every important number has context: date, unit, period or formula.
- Action is the final decision-support column and is visibly separated from the quantitative evidence.

## Navigation

Five sections, a second row of pages where a section has more than one, and a stock search. The address carries the page and its
filters (`?view=Screener&industry=Healthcare`, `?view=Stock&symbol=TCS`). Older addresses must keep working.

| Section | Page (`view`) | Answers |
| --- | --- | --- |
| Today | `Dashboard` | Is the market healthy, which BUY stocks are strongest, what changed? |
| Stocks | All stocks (`Screener`) | The full list, with filters and three column sets. Action is the last column. |
| | `Setups` | Lists whose pattern may come before a move. |
| Market | Overview (`Market`) | How many stocks take part, and how that moved. |
| | `Industries` | Industries by median RS. |
| | What changed (`Movers`) | Stocks that crossed a line between the last two closes, one kind at a time. |
| Portfolios | `Track record` | How every paper portfolio is doing: by period, day, week, month, quarter and year. One choice, live record or backtest, applies to the whole page; the two are never joined into one figure. All portfolios start on 28 Dec 2026, except the BUY portfolio, which starts a day later and says so. Surge carries the "Main" tag and comes first; The Surge variants, the BUY portfolio and S1 to S6 are called experiments. Beside any backtest figure the page says how the rule was chosen. |
| | `Surge portfolio` | The 20-stock paper portfolio picked by surge score. |
| | Surge scores (`Surge`) | Every stock's score. |
| | `BUY portfolio` | The 20-stock paper portfolio that follows the site's BUY list and sells below RS 50. |
| | `Live test` | Six fixed lists followed for a year. |
| Guide | `Methodology` | What the numbers mean, what Surge is (never its formula, nor Next in line's), and the published stage, RS and signal formulas, and a glossary. |
| (search, or any stock name) | `Stock` | One stock. |

## Terminology

One idea has one name on every page, and it is the name investment sites use. A short plain meaning goes in the tooltip, a
note beside the figure, or the Guide's glossary (phones have no tooltips, so never only in a tooltip).
`tests/test_terminology.py` fails if an old wording returns.

| Term | Meaning | Old wording |
| --- | --- | --- |
| Backtest / Live | Rule tried on past prices / followed day by day on paper | Past test |
| Benchmark | What a portfolio is measured against | Compare with, Comparison |
| Excess return (pp) | Portfolio return minus benchmark return, in percentage points. Not alpha: it is not adjusted for risk | Lead, points ahead |
| CAGR | Compound annual growth rate | A year, since the start |
| Since inception, MTD, YTD | From the first day, month to date, year to date | Since the start, Month so far, Year so far |
| Max drawdown, Current drawdown | Deepest fall from a peak, and the one now | Largest fall, Below its peak now |
| Volatility, Beta, Tracking error | All annualised except beta | Yearly swing, Move per 1%, Usual gap |
| Months beating benchmark | Months with a positive excess return | Months ahead |
| Trailing returns, Returns by period | Look-backs to the last close, and each day, month or year | By period, Return record |
| Equal-weight universe | Every stock the portfolio could have picked, in equal amounts | All stocks equally |
| Nifty 500 TRI / Nifty 500 (price return) | With / without dividends | With / without dividends |
| Contribution to return, Top contributors, Top detractors | Points each stock added or took away | Which stocks made it, Helped most, Hurt most |
| Rebalance, Weight, Win rate, Closed trades | | Review, Share, Sold at a profit, Sold |
| 10-week MA, 30-week MA, 50-DMA, 200-DMA | Moving averages | 10-week line, 50-session average |
| RS line new high before price | RS line at a 52-week high, price not | RS leading price |
| VCP | Volatility contraction pattern | Contracting base, Tightening range |
| Pivot | Price a stock must close above to break out | Next breakout level, Level it broke out of |
| Relative volume, Up/down volume, Volume dry-up | | Volume ratio, U/D ratio, Volume now |
| Avg daily turnover, Distribution, Extended | | Traded a day, Heavy selling, Far above the line |

Ours, with no standard name, so kept and explained: Surge and its zones, S1 to S6, Next in line, Stage 1 ready, Trend health,
Tighter steps and the nine Action labels. Portfolio keys used in links (`Surge weekly`, `Half cash`) did not change.

## Action framework

The previous five-label UI is retired. Production uses:

`BUY★`, `BUY`, `HOLD`, `WAIT`, `WATCH★`, `WATCH`, `REDUCE`, `SELL`, `AVOID`.

The detailed deterministic rules live in `docs/ACTION_SPEC.md` and `rs_stages/actions.py`.

The screener's **Action column must be the final column** so the table reads as evidence → decision.

## Stock page requirements

The stock page must present, in order:

1. Symbol/company/industry.
2. Large semantic Action treatment and exact reason.
3. Stage + RS + RS band.
4. Breakout/confirmation and timing warnings.
5. Price + 30W MA interactive chart.
6. Evidence checklist(s), **one box per authority, never one flat mixed
   list**. Weinstein (trend-health, 5 conditions), O'Neil (leadership and
   confirmation, 3-5 conditions depending on whether v2.2 fields are
   published) and Minervini (trend template, 8 conditions, §5.1) each get
   their own itemized checklist with a pass/fail mark per item, followed by
   that authority's own conclusion sentence — a deterministic line built
   from the row's values, never free text, and never naming a criterion the
   checklist above it does not already show as met. A summary count is a
   supplementary total on top of the itemized list, never a replacement for
   it. Content is filed under the authority it actually belongs to, not the
   order it was added in: the relative-strength-line evidence is O'Neil's
   per the attribution text and lives in his box, not Minervini's, even
   though it shipped in the same v2.2 release as the trend template.
   Content that describes how two authorities' readings interact — a WAIT's
   exact gap, a Stage/RS conflict, an extension timing risk — belongs to
   neither box alone and is shown separately, after all three.
   Found incomplete twice: the trend template had only a collapsed "N of 8"
   score on 26 Aug 2026 while trend-health was already itemized, and O'Neil
   had no box or checklist of his own at all, his evidence scattered across
   a flat "Signal card" and a flat threshold table shared with Weinstein's.
7. Calculation detail with properly formatted values.
8. Method/source note.
9. **Bottom line** — the same Action and reason from item 2, restated after
   all three boxes, with each authority's own conclusion sentence quoted
   beneath it (omitted per authority when that authority has nothing to
   say). This is presentation only: it computes nothing, calling the same
   `weinstein_line` / `oneil_line` / `minervini_line` functions the boxes
   already call. Minervini's line is explicitly labelled context, not a
   vote — `action_for()` never reads a v2.2 field, so a full trend-template
   pass can and does sit beside a plain HOLD. A second, independently
   computed verdict must never be built here: that would let two "final
   answers" disagree on one page, which defeats the reason Action is
   locked to begin with.

## Visual language

Use subtle semantic accents:

- Green: BUY / BUY★ and positive confirmation.
- Blue: HOLD / neutral leadership.
- Amber: WAIT / WATCH.
- Orange: REDUCE.
- Red: SELL / AVOID.

Accents should be restrained; the page must remain predominantly white/light neutral.

## Quantitative integrity

UI filters are presentation-only and must never recompute the RS ranking universe. The Action layer consumes validated outputs and cannot fabricate missing quantitative evidence.

## v2.2 — the Setups view and pre-breakout presentation

### Why this view exists

Setups sits beside the full list because it answers the question the
rest of the terminal cannot: not what a stock is, but whether its structure says
a move may be near. Everything in it is anticipatory and must be worded as such.
No copy in this view may assert that a move will happen.

### The four sections

Each section is one published condition, named for its source and section:

1. **Trend template** — all eight criteria satisfied (§5.1).
2. **RS line new high before price** — relative strength at a 52-week high while price is
   still meaningfully below its own (§4.1). The ordering is the signal.
3. **VCP** — contracting range on drying volume within a Stage 2 base
   (§10.5).
4. **Stage 1 ready** — a count in [0, 5] over stocks coming out of a decline. Its text must say that
   high counts did not lead to better returns in the tests. The section
   selects 4 or better.

A fifth section, **Next in line** (LOCKED_SPEC 11.2), is a ranking and not a pre-breakout condition: it does not
enter the evidence count. It opens in place order, shows Action beside the place because the two can disagree, and
its text must state the tested rule, the max drawdown, the losing year and that the rule was found by searching.

### The sections are evidence to combine, not a menu to choose from

Read in the order above they are one move at four distances: earliest and least
certain (a base that has merely stopped falling) through to latest and most
confirmed (a trend already established). None is better than another, and the
view must not imply a ranking between them.

What does rank is how many a name satisfies at once. Every row therefore carries
an **evidence count** over the four conditions, a **Multiple setups (2+)** section
selects the names carrying more than one, and "Most conditions met" is a sort. The default sort is RS, which the table shows.
Without it each condition is a separate list and the reader has no way to see
that a name appears on several — which is the one thing the four lists jointly
know and none of them can say alone.

The count is composed from published fields and introduces no new rule, exactly
as the Screener presets do. It is presentation, not a published field: it never
enters the snapshot and no Action reads it.

### Screener presets

One-click lists, each a composition of already-published fields in the
source books' terms. A preset may **never** introduce a rule that does not
already exist as a published field:

`BUY`, `SELL`, `VCP`, `RS line new high before price`, `Trend template`.

Each carries a one-line description saying what it holds. `Trend
template` must additionally state that its thresholds are provisional.

### Provisional thresholds must stay labelled

Three trend-template thresholds are the source's stated values for a different
market and era and have not been validated against NSE history. Every surface
that displays a trend-template result — the Setups view, the preset
description, the Stock page block, the signal card and the Methodology page —
must mark them provisional. Removing that label requires validation evidence,
not a UI decision.

### Degrading against a pre-v2.2 snapshot

A snapshot published before v2.2 carries none of these fields. The UI must
detect their absence through the declared `V22_FIELDS` list and say so plainly,
naming what is missing and how to regenerate it. It must not render an empty
Setups view, substitute a default, or let a preset silently return zero rows as
though nothing qualified — an absent field and an unsatisfied condition are
different facts and must read differently.

### Attribution

Signal cards cite the specific authority for the specific evidence present in
that row, guarded on the evidence existing. A card must never name an authority
for a criterion it did not test. All three authorities carry equal citation
obligation; the newest is the easiest to omit and was in fact omitted across
every surface in the first v2.2 pass.

On the Stock page this obligation is structural, not just textual: each
authority's evidence lives in that authority's own box (§ Stock page
requirements, item 6), so a criterion cannot be silently shown without its
citation the way a flat mixed list allowed. `signal_card.py` exposes
`weinstein_line`, `oneil_line` and `minervini_line` as the three disjoint
fragments `source_line` concatenates; a box's conclusion calls its own
fragment only, so it is structurally impossible for one box to cite a
different authority.

### Not presented

The contraction count and its footprint notation are specified but failed
validation and are not published. No UI surface may display, approximate or
imply them. See LOCKED_SPEC §10.5.2.
