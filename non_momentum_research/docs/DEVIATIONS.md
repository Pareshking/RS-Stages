# Changes to the plan, with reasons

1. **27 Dec 2026, before any return was computed.** NSE's machine-readable balance sheets start about 2022-23 and cash
   flow about 2020-21, so the balance-sheet and cash-flow factors could not be tested outside the lockbox.
2. **Same date, owner's instruction:** set fundamentals aside and work from price, volume and data derived from them.
   `PLAN.md` was rewritten. The split, lockbox, costs and pass marks are unchanged. The fundamental plan and code are
   in `parked/`; profit-and-loss data back to 2007 is obtainable from NSE if the owner wants it later.
3. **Same date, before any factor return.** The raw file marks a surveillance market (code `G`). Those rows keep pricing a
   holding but the stock cannot be bought: a dated surveillance filter the plan had said was unavailable.
4. **Same date.** The raw file repeats the previous session on 73 holidays from 2021 on; those are removed. Falls over 45%
   or rises over 90% in one session, with the whole day at the new level and no published action, are treated as unlisted
   share-count changes and earn nothing (Satyam, Yes Bank and similar real crashes are kept). Demerger days earn nothing.
5. **27 Dec 2026, after Stage 2, before Stage 3 and Validation.** The best mixes are near-copies of each other, so the three
   finalists are the highest-ranked mixes sharing at most two signals with one already chosen:
   F1 `DCON+DY+AC1+SYNC`, F2 `DY+AGE+SYNC`, F3 `DCON+AGE+TAIL+ZERO`.
6. **Same time.** Stage 1 was first run with a June 2009 start by mistake. It was rerun from January 2009 as planned; the
   later start had flattered low-risk signals. A company that ends trading in the normal series within 25% of the market's
   60-day move is taken as a merger (no loss), since the action list rarely names mergers.
7. **27 Dec 2026, after Stage 3, before Validation.** No setting changed the picture, so nothing was tuned. Frozen for Validation and
   the lockbox: 20 stocks, equal weight, January and July, sold when the rank falls below 40, all tiers.

## Found after the study (27 Dec 2026)
The price panel left out some real companies because they were missing from the filings list used to separate companies from funds. MCX,
SpiceJet and about 25 other current or former Nifty 500 names are affected, out of 3,085 companies kept. The study, the lucky search, the
five-year windows and the live test's comparison list were all built without them. They have not been re-run.
