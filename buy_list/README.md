# BUY portfolio

An experiment beside Surge, on paper. 20 stocks from the site's BUY list (Stage 2, RS 80 or more, above the 50-DMA), highest RS first, about 5% each.
Each week's last close decides and the next session's close trades. A stock is sold when its RS is below 50 or when it leaves the Nifty Total Market. 0.15% a side, no dividends, before tax.

`rs_stages/buy_list.py` holds the rule; `scripts/buy_list_update.py` runs the morning after each session, inside the Climb Update workflow.

- `first_list.csv`: RS and BUY of every stock at the 30 Dec 2026 close, saved by the nightly run before the market opened on 31 Dec. Never changed. All its stocks held in equal amounts are the benchmark, `all`.
- `holdings.csv`, `trades.csv`, `track.csv`: what it holds, what it sold, its value each day. Bought at the 31 Dec 2026 close.
- `diary.csv`: what each stock was worth and earned each day. With the `(costs)` line, a day's gains add up to that day's change in `track.csv`.
- `past.csv`: the same code on old prices, made once by `scripts/buy_list_past.py`. A test, not a record.

A stock that only changes its symbol is followed under the new one (`rs_stages.prices.renamed`). In the diary its earlier days keep the old symbol.

Recorded days never change. The one exception: the record first ran for one day, 29 Dec 2026, and was restarted on 31 Dec 2026 (D-2.7.4 in `docs/DECISION_LOG.md`).
