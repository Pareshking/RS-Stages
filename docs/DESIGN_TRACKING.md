# Following the Paresh redesign

The owner, 29 Dec 2026: keep track of the redesign of the Paresh site, which is made with a group of experts, so this site can learn from it.
Read this before changing how a page here looks. The latest state is in the Paresh repository; this file says what to look for and what was decided for this site.

## Where it stands (29 Dec 2026)

- The Dashboard went through designs A, B and C. Design D is being tested and is not in the Paresh repository's main branch yet.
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
| "How unusual is this?" beside market breadth, from its own history | After Design D is approved |
| "How to read it" under each chart | After Design D is approved |
| Headings that state the finding, with the figure in them | After Design D is approved |

When Design D is approved: compare each page here with it, update this file, and show the owner a preview before building.
