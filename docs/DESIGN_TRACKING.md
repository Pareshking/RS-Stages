# Following the Paresh redesign

**2 Jan 2027: this site now has its own design** (`docs/UI_SPEC.md`, v5.0). The owner approved a prototype of all pages and then its building.
It took the method and the style of writing from the Paresh work: a finding in every heading, one colour for the list, an answer on the first screen.
It did not take the layout. Of the ideas below, the headings and Surge near the top of Today are done; the other three still wait.

The owner, 29 Dec 2026: keep track of the redesign of the Paresh site, which is made with a group of experts, so this site can learn from it.
Read this before changing how a page here looks. The latest state is in the Paresh repository; this file says what to look for and what was decided for this site.

## Where it stands (30 Dec 2026, 3:20 AM IST)

- **The Dashboard is final: Design D** (owner, 29 Dec: "Dashboard final"). Twelve model judges all preferred it to A. No real readers were asked, and before its phone repairs D scored below A on a phone.
- Also final: Market, Portfolio and Actions. Waiting for the owner: Indices, Sectors, the stock page's table and the Screener's mix. The other pages are earlier in the same steps.
- None of it is in the Paresh main branch or on its live site yet. It is on the branch `claude/amazing-hopper-kwcpmz`: `docs/PAGE_MOVES.md` has the state of every page;
  `docs/archive/S350_PANEL_2026-12-28/design_d/dashboard.html` opens by itself, and `notes.md` beside it lists the repairs.
- Of the current Dashboard's 39 items the owner approved: 22 stay, 16 move to other pages, 1 goes. Nothing leaves until its new place is live.
- The other pages follow in the same way.

## What to read there

`docs/PAGE_DESIGN.md` (rules for every page), `docs/PAGE_INVENTORY.md` (what each page has), `docs/DASHBOARD_REQUIREMENTS.md` (the owner's own words), `.claude/skills/page-redesign/SKILL.md` (the steps).

## The method, which can be used here as it is

1. List everything on the page first, down to the footer.
2. Check the data behind each figure before drawing it.
3. Preview with real data, on a phone and a desktop. Show what stays, changes, moves and goes, one row each.
4. Build only after the owner approves. Nothing is dropped silently.

## What does not carry over

The Paresh Dashboard is about one list of 20 stocks and its next trade date. This site's front page is about the whole market. Take the style, wording and method, not the layout.
The terms in `docs/UI_SPEC.md` stand, and so does the rule that Surge's formula is never shown.

## Ideas for this site

| Idea | State |
|---|---|
| Surge near the top of Today: return against the Nifty 500, next review date | Waiting for the owner; does not depend on Design D |
| How close each Surge stock is to being sold, without giving the formula away | Waiting for the owner; does not depend on Design D |
| "How unusual is this?" beside market breadth, from its own history | Can start: Design D is final. Preview first |
| "How to read it" under each chart | Can start: Design D is final. Preview first |
| Headings that state the finding, with the figure in them | Can start: Design D is final. Preview first |

## What Design D does that this site can take

- The first screen answers the question in one sentence, then a small table against the Nifty 500, one line on how sure that is, and the next dates. "That is today. You can stop here."
- Every chart's heading says what it shows, with the figure in it. "Figures" and longer notes open on a touch.
- One colour for the list and one for the market, on every chart.

Not to take: its length (19 to 20 phone screens).

Next: compare each page here with it and show the owner a preview before building. Nothing is built without a yes.
