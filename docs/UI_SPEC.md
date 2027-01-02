# RS-Stages UI Specification

**Status:** v5.0, 2 January 2027. Replaces v4.0 (27 December 2026). The owner approved a clickable prototype of every page
before it was built. What the site measures and publishes did not change.

## How it is built

- The browser draws every page except the full record. `rs_stages/ui/site.py` prepares the numbers and **every sentence that changes
  with them**; `site.js` and `site.css` draw them; `words.py` has the fixed texts and `books.py` the paper portfolios.
- Two components share the work. `surge_store` brings the day's data and the script, once per visit. `surge_site` shows the pages and
  receives only the route and the open stock, so a click is drawn at once and costs about 20 KB.
- The address decides the page. A click is drawn first, then reported to Python, which changes the address. Back, bookmarks and links all work.
- The full record (`Track record`) is still built from Streamlit's own widgets, with `components.py` and `theme.py`.
- After changing `site.js`, run `tests/browser/check.js`. It clicks every page, tries rare days and checks accessibility at four widths. The
  tests on GitHub run it too. pytest reads only what the pages are given (`tests/pages.py`).

## Design system

- **Two typefaces**, both served from `static/`: Mona Sans, narrow and heavy, for headings; Inter with tabular figures for the rest.
- **White page, no cards or shadows.** Space and headings separate the parts.
- **Colour only carries meaning**, and never stands alone; a word, sign or tick is beside it. Teal and green: above the 30-week MA, or up.
  Orange and red: below, or down. **Blue is Surge**, everywhere.
- **Every heading says the finding**, with the figure in it: "Two in three stocks are weak". The sentence is written from the data, so it must stay
  true on any day: with a tie, with nothing bought, and with no earlier data.
- **The map** on Today: one tile per stock, grouped by industry. One press colours it by trend, by the last day or by three months.
- **One scale per plot.** Two measures get two panels, never two axes. The line under a chart shows its values and follows the pointer.
- **No sideways scrolling** on a phone, except the table of monthly returns. Phones show fewer columns.
- Industries with fewer than 5 stocks are not ranked beside the others.
- Accessibility: WCAG 2.1 AA, checked with axe at 320, 390, 800 and 1300 px.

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
- Stock pages use an actual interactive financial chart driven by repository-supplied data. The site draws them itself; the full record uses TradingView Lightweight Charts.
- Chart lines are recomputed in the UI from the published Close series using the locked quant functions. Moving averages are never read from a stored copy, so a drawn line cannot drift from the definition it claims to show.
- When a published artifact is absent, the affected section renders an explicit named notice saying what is missing and how to publish it. It never renders a zero, a placeholder or a flat line.
- Never use an Advanced Chart widget that silently substitutes an unsupported/default symbol.
- Every important number has context: date, unit, period or formula.
- Action is the final decision-support column and is visibly separated from the quantitative evidence.

## Navigation

Five sections and a stock search, on every page. The address carries the page and its filters (`?view=Stocks&industry=Healthcare`,
`?view=Stock&symbol=TCS`). **Every address the site has ever used must keep working** (`site.VIEWS`).

| Section (`view`) | Answers | Older addresses |
| --- | --- | --- |
| `Today` | How many stocks are strong, how is Surge doing, what changed, which BUY stocks does Surge not hold? | `Dashboard` |
| `Stocks` | Every stock, by label, ready-made list, industry, stage or name. Action is the last column. | `Screener`, `Setups`, `Surge` (the top 50 scores), `Clean Climb` |
| `Market` | The four stages, how many stocks take part over time, industries, and every stock that crossed a line. | `Industries`, `Movers` |
| `Portfolios` | Every paper portfolio, its stocks and its closed trades. One choice, live record or backtest, applies to the whole page; the two are never joined. Surge is the main one and comes first; the others are experiments, opened with a button. Beside any backtest figure the page says how the rule was chosen and how deep it fell. | `Surge portfolio`, `Climb portfolio`, `BUY portfolio`, `Live test` |
| `Track record` | The full record of one portfolio: by day, week, month, quarter and year, risk, costs and downloads. Opened from Portfolios. | |
| `Guide` | The map, the stages, RS, the labels, what Surge is (never its formula, nor Next in line's), how far to trust BUY, a glossary and the exact rules. | `Methodology` |
| `Stock` (search, or any stock's name) | One stock. | |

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

1. Company, symbol, industry, price and the date of the close.
2. Action and its exact reason, and whether a paper portfolio holds the stock.
3. A warning when it fell fast or stands far above its 30-week MA.
4. An interactive price chart with the 10-week and 30-week MA.
5. Stage, RS and returns, and its place among the stocks of its industry.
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
7. Every published number with its meaning, folded away under "All numbers for this stock".

The page has one verdict: the published Action, shown once at the top. A second, independently computed verdict must never be built:
two "final answers" could then disagree on one page. Minervini's reading is explicitly labelled context, not a vote, because `action_for()`
never reads a v2.2 field: a full trend-template pass can and does sit beside a plain HOLD. (Until January 2027 a "Bottom line" card repeated
the Action at the end of the page. The new page is shorter and keeps it in the first screen.)

## Action colours

Green: BUY and BUY★. Red: REDUCE, SELL and AVOID. Everything else is black. The word is always there.

## Quantitative integrity

UI filters are presentation-only and must never recompute the RS ranking universe. The Action layer consumes validated outputs and cannot fabricate missing quantitative evidence.

## v2.2: the ready-made lists (formerly the Setups view)

### Why this view exists

These lists sit beside the full list because they answer the question the
rest of the site cannot: not what a stock is, but whether its structure says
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
an evidence count over the four conditions, and the list **Multiple setups (2+)**
holds the names carrying more than one. Every list opens strongest first, by RS.
Without it each condition is a separate list and the reader has no way to see
that a name appears on several — which is the one thing the four lists jointly
know and none of them can say alone.

The count is composed from published fields and introduces no new rule, exactly
as the Screener presets do. It is presentation, not a published field: it never
enters the snapshot and no Action reads it.

### Ready-made lists

Each is a composition of already-published fields in the source books' terms. A list may **never** introduce a rule that does not
already exist as a published field. Each says what it holds, and, for the chart patterns, what such stocks did next in the test.

### Provisional thresholds must stay labelled

Three trend-template thresholds are the source's stated values for a different
market and era and have not been validated against NSE history. Every surface
that displays a trend-template result (the list, the stock page and the Guide)
must mark them provisional. Removing that label requires validation evidence,
not a UI decision.

### Degrading against a pre-v2.2 snapshot

A snapshot published before v2.2 carries none of these fields. The UI must
detect their absence through the declared `V22_FIELDS` list and say so plainly,
naming what is missing and how to regenerate it. It must not render an empty
list, substitute a default, or let a list silently return zero rows as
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
