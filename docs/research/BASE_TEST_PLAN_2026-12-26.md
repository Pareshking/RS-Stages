# Can we buy after a firm base, before the momentum book does? Plan, fixed before any result (26 Dec 2026)

## The question
The owner runs a momentum book (`Paresh`: 20 stocks, bought in its top 20, kept to place 90). This is a second book that
buys stocks turning up out of a base **while they are outside the momentum book's top 90**. `Paresh`'s record of about 9,400
rule sets has none on bases or early entry, so the question is open. The simplest objection to it: momentum works because
strength persists, so buying before the strength shows may only buy average stocks.

## Data
As in `SIGNAL_TEST_PLAN_2026-12-26.md`: Nifty 500 of each day from 2010, Nifty Total Market from Nov 2021, failed companies included.

## What is searched, on 2010-2017 only
Momentum place = place by the live score among members within 20% of their 52-week high. Pool = members outside place 90.

| Family | Entry | Settings | Source |
|---|---|---|---|
| A Box | First close above the high of the last L sessions, within 10 sessions, still above it and under 10% past it; the box no deeper than D | L 60, 120, 250; D 25, 35, 50%; volume any or 1.5x | Darvas; O'Neil |
| B Stage 1 to 2 | Stage 2 now, in Stage 2 under a quarter of the last W sessions, 30-week line moved less than F over W | W 60, 120, 250; F 10, 20%; volume any or 1.5x | Weinstein |
| C Squeeze | 20-session over 120-session volatility in the lowest fifth or third, within 10 or 20% of the L-session high, above the 30-week line | L 120, 250 | Minervini; Bollinger |
| D Early RS | 1- or 3-month return in the top 10 or 20%, return of the nine months before those three in the lower half or 65% | | rank acceleration |
| E Cross | 50-day average crossed above the 200-day within 20 or 60 sessions, close above both | | Brock, Lakonishok & LeBaron 1992 |

Each with: buys ranked by 3-month return or by the tightest 60-session range; review monthly or every 5 sessions; exits
(X1) under the 200-day EMA, (X2) X1 or 10% below cost, (X3) X1 or on entering the momentum top 20, (X4) X1 or after 126 sessions.
20 places of 5%, next close, 0.15% a side; empty places stay in cash at nothing.

**Choice:** in each family, the setting with the best average lead of itself and its one-step neighbours on 2010-2017. Five finalists.

## Two models, no choosing
Walk-forward: every January, fitted only on outcomes finished by then, on pool stocks, to the rank of the next 126-session
return. Ridge and gradient trees at fixed settings, on depth of base, distance to highs and averages, slopes, volatility squeeze,
volume, RS of 1/3/6/12 months, momentum place and its change. Monthly, top 20 above the 30-week line, exit X1. From 2013.

## Judged on 2018 to 2026, which the choice never saw, and on the Total Market
A finalist or model **passes** only if, after costs:
1. it beats all members held equally on the Nifty 500 in 2018-2026 with t >= 2.5 (seven tried), and on the Total Market;
2. it beats 95% of 100 random books from the same pool with the same exit and review;
3. half in it and half in the momentum book is better than the momentum book alone: a higher return per unit of volatility and a
   smaller worst fall in 2018-2026.
**Near pass:** 2 and 3 on both lists, but not t. Such a list may be shown as watch-first ideas, never as proven.

Also told, pass or fail: how many buys later reach the momentum top 20 against the pool's own rate, how many days earlier, and what
of the stock's rise came before that. All settings' results are saved, and whether 2010-2017 leads predict 2018-2026 leads.

## 1998-2009, added on the owner's request before any result
The owner asked for the Nifty 500's long history. All five finalists run there once, as chosen on 2010-2017, against all members and
random books from the same pool. It confirms or contradicts; nothing is chosen or changed on it, so `Paresh`'s "do not search it" holds.
Costs then were higher (1.5% a side to 2000, 0.6% to Sep 2004, 0.5% after): both those and 0.15% are told.
