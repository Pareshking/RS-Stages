# Tight base after a fast rise: results (27 Dec 2026)

Plan: TIGHT_BASE_TEST_PLAN_2026-12-27.md. Script: `scripts/tight_base_test.py`. 2% stop, 0.25% a side.

| History | Trades | Won, worst / best case | Per trade, worst / best | Account a year, worst / best | List a year |
|---|---|---|---|---|---|
| Nifty 500 1999-2009 | about 2,200 | 15% / 23% | -0.45% / +0.53% | -6.4% / +9.1% | 26.3% |
| Nifty 500 2010-2026 | about 2,200 | 15% / 20% | -0.54% / +0.23% | -6.2% / +2.4% | 10.9% |
| Total Market 2021-2026 | about 1,050 | 16% / 20% | -0.36% / +0.15% | -4.5% / +4.3% | 12.9% |

**It fails the pass mark**: the worst case loses on every history, and the best case earns less than holding the list. Winners are about four times the size of losers (+10% against -2.4%), but only one
trade in five or six wins. A 1% stop is worse in the worst case, a 3% stop better; the index filter changes little.

**What does hold up:** in the worst case the tight day roughly halves the loss per trade against the same strong stocks on days that are not tight (-0.45 / -0.54 / -0.36 against -1.00 / -1.03 / -1.15). In the best case it does not help reliably.

**What this cannot say.** The method's own edge is claimed for the first 15 minutes, for choosing among candidates by eye, and for adding to winners. Daily prices show none of these, and the
truth lies between the two cases. It says that the daily pattern alone is not enough, not that the trader does not make money. No audited record of his returns was found.
