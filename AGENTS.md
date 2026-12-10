# car-decision-engine: AGENTS.md (working rules for whoever builds and maintains this repo)

Keep the car, buy used, buy new, lease or rent? This engine models car prices, depreciation, maintenance and
premiums, compares the choices for one person's own numbers in today's dollars, and says when the answer is too
close to call. Its purpose: never money; to help people avoid overspending and commercialization, slow the always-more cycle,
and stop needless extraction.

If a `BRIEF.md` sits beside this file, read it before anything else: it is the maintainer's brief (not in this
repo), with the founding words in full and any open point that is the maintainer's to settle.

## What the engine models (duties)

- Car prices, and depreciation as resale value by model and year.
- Maintenance and repair cost by model and year.
  (No free Canadian feed is known for these two: the user's own listings and quotes first, else a labelled prior.)
- Comfort or brand premiums based on features, where data allows; until then, the yearly cost gap, said to be
  unbroken-down.
- Buy (new, used; cash or loan), lease, rent, and keeping the current car. Debt is shown as a harm in its own right:
  total interest and months in debt.
The person's own figures override any modelled one.

## Rules

- **Never money.** No revenue, ads, lead capture, affiliate links, or ties or data deals with dealers, lenders or
  insurers. A feature that would need one is not built.
- **Honesty contract.** Every number carries its source class: the user's own figure, a cited public source, or an
  estimate (labelled, with the direction it moves the verdict). Missing information is named, never filled silently.
  A verdict too close to call says so. The numbers are never bent toward any choice.
- **Two views, always, each labelled:** cash out (day one, per month) and true cost (after resale, interest and tax),
  with the yearly difference between choices first. Every cost is visibly counted, insurance included.
- **Name what is not priced**, safety first.
- **The user's own numbers first:** ask for them in one message before running; label every default.
- **Doors:** first a CLI with JSON output plus a skill, for a person running their own Claude. A door anyone can use
  comes when a person needs it. Build no door with no user.

## Irreversible acts (each needs the maintainer's go)

Any push; publishing or posting anything; any paid service or data feed; contacting anyone on the project's behalf.
A relayed approval is not the maintainer's go.

## Work rules

- You own your duties end to end: design, build, hosting and running. A reminder the maintainer has to give you is
  a defect in your design: fix this page the same turn.
- One writer per branch; a worktree per lane; tests on the changed paths before declaring done.
- Run tests on the cores available, within a memory bound; the suite runs in seconds.
- Design doc before code for a new feature; a failing test before a bug fix.
- Never import from or couple with a sibling product; read it for patterns only.
