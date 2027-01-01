# Should a sudden fall change the label or the portfolios? Results (1 Jan 2027)

Plan: SUDDEN_FALL_PLAN_2027-01-01.md. Script: `scripts/sudden_fall.py`. **Nothing passed, so no rule changes.**

## The label
Stocks labelled HOLD, BUY or BUY★ at the close of the fall, from the next session's close, against the others with such a label that day. Gap in percentage points.
"Gap" is the average over cases; "t by month" first averages within each month, so a month with many falls counts once. That is why the two can have opposite signs (30%, 1999-2009: most cases fell in a few good months).
The three labels are pooled. Against HOLD stocks alone the gap is a little wider, about -10 points, by the audit of 1 Jan 2027.

| Fall | List | Cases (months) | Next 63 sessions: own return | Gap | t by month | Gap after 252 |
|---|---|---|---|---|---|---|
| **30% in 2 sessions** | Total Market 2021-2026 | 2 | too few | | | |
| | Nifty 500 2010-2026 | 5 (5) | -19.7% | -25.3 | -1.98 | -20.2 |
| | Nifty 500 1999-2009 | 28 (12) | +7.8% | +5.4 | -1.35 | -12.1 |
| 20% in 2 sessions | Total Market 2021-2026 | 26 (15) | +3.2% | -8.1 | -2.05 | -25.3 |
| | Nifty 500 2010-2026 | 51 (29) | -1.4% | -9.2 | -3.54 | -26.5 |
| | Nifty 500 1999-2009 | 246 (59) | -0.6% | -4.4 | -3.66 | -14.2 |

- The mark needed a gap below -3 points on all three lists. 30% falls gave +5.4 on the early list and two cases on the newest, so it fails. The plan expected that.
- **20% falls would have met it on all three lists.** That was a neighbour, not the rule being tested, so it is a reason for a warning and not for a new label. The stocks did not go on to lose much; they stopped keeping up.
- In the first week they did better than the others on two of the three lists, so selling the next day is not obviously right.
- The t-statistics treat months as separate although the 63 and 252 sessions overlap, so they look stronger than they are. Such stocks probably swing more than the others anyway; that was not measured, so part of the gap may come from it.

## The portfolios
Middle of 20 pairs with a random fifth of the stocks left out, CAGR in points, for "30% in 2, no buying, sells".

| | Total Market | Nifty 500 | 1999-2009 |
|---|---|---|---|
| Surge | -0.04 | +0.18 | -0.40 |
| Surge weekly | -0.14 | -0.09 | -0.55 |
| BUY | +0.38 | +0.04 | -0.50 |

- With this rule no middle max drawdown became even half a point smaller. Only refusing to buy changed nearly nothing: such a stock is seldom near the top of the list again within a month.
- Selling after a 20% fall helped BUY on the Total Market (+1.4) and did nothing on the Nifty 500 (-0.1) or the early list (-0.1). Selling after 30% in five sessions gave BUY +4.0 on the early list and -1.2 on the Nifty 500. Mixed signs are what luck looks like.

## Limits
One day's fall can be news the price does not know yet; nothing here looks at the reason. The Total Market list starts in Oct 2021. Each case was not checked against company announcements.
