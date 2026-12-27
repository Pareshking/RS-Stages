# Every formula, checked: plan, fixed before any result (27 Dec 2026)

The owner: "I want to correct every formula." Each published formula gets one verdict: right, wrong by logic, or different from its source.

**Wrong by logic: corrected whatever the returns say.**
| Formula | Fault | Correction |
|---|---|---|
| Stage 1 and 3 | named by geometry; 88% of each begins on the wrong side | between Stages 2 and 4 the stock remembers the last of the two: after 2, Stage 3; after 4, Stage 1 |
| `VCP_Pivot`, `Pct_To_Pivot` | the pivot includes the session itself, so no stock can be through it | highest high of the 50 sessions BEFORE this one |
| `Breakout` | "within 3% of the high" is not a break | close above that pivot, on volume over 1.5 times, in Stage 2 |
| `Stage1_Readiness` | R1 (slope at least -0.10%) always holds under the old Stage 1 | right again once Stage 1 is a real one; checked |
| Extension row on the signal card | a stock 10% under its line reads as in the comfort band | needs 0 to 20% |
| Volume "raw/unadjusted" (text) | Yahoo's volume is already split-adjusted | text only |

**Different from the source: tested, and changed only if not worse.**
| Formula | Now | Candidate |
|---|---|---|
| Up/down volume | 20 sessions | 50 sessions (Investor's Business Daily), same marks |
| Extended | over 20% above the 30-week line | over 5% past the pivot of a breakout in the last 10 sessions (O'Neil's buy range) |
| BUY | breakout on the very day | B1: a breakout in the last 10 sessions, still above its pivot and within 5% of it. B2: any Stage 2 leader (RS 80+) above its 50-day average; the star for B1 |
| Stage 3 | SELL under RS 50, else REDUCE | P1: as now. P2: HOLD at RS 80+, REDUCE at 50-79, SELL under 50 |
| Distribution | REDUCE | D1: as now. D2: a caution in words, no action |

Eight maps (B x P x D). Account: 20 places, highest RS first, bought on BUY or BUY★, sold on SELL or REDUCE, reviewed weekly and monthly, next close, 0.15% a side.
**The map is chosen on 2010-2017 (Nifty 500, mean of weekly and monthly) and adopted only if it beats today's map on 2018-2026, 1999-2009 and the Total Market.**
If it does not, the present map stays with the corrected names.

**Checked and expected to stay:** RS returns, blend and score; 30- and 10-week lines; slope; 52-week high and low; volume ratio; trend template; RS line;
ATR; liquidity; trend health. `VCP_Setup` is ours: its record is told.
