# Car Decision Engine

Keep the car you have, buy used, buy new, lease, or go without one? This tool compares those choices on your own
numbers, in today's dollars, and shows what each one costs per year more than the cheapest. When the answer is too
close to call, it says so, and names what decides it.

It has no stake in the answer: no ads, no affiliate links, no ties to dealers, lenders or insurers. It exists to
help people avoid overspending on a car: for looks, on a monthly payment that hides the real cost, or into debt.

Built with Claude Code under my direction.

![Horizontal bars of true cost per year over five years for a made-up Quebec driver: no car (rentals and car-share) $3,207, keep a 2006 Corolla $3,829, a used 2022 Civic bought with cash $7,435, a new 2026 Civic leased $9,577 or on a loan $9,668. Verdict: too close to call; the two cheapest are $622 a year apart.](docs/story/act1_the_yearly_cost.png)

*Example output for a made-up driver; every figure is invented (`examples/keep-or-replace.toml`). The four charts
of this example, with every input and its source, are in [docs/story/STORY.md](docs/story/STORY.md).*

## What it shows

- **The yearly difference first.** Fuel and insurance are paid whichever car you drive, so five-year totals hide
  the gap. The answer opens with how much more each choice costs per year than the cheapest, and what that money
  would grow to by the end if set aside as it is saved (in the example, keeping the old car instead of a new one
  on a loan comes to about $32,000 after five years, in today's dollars).
- **Two views, side by side.** *Cash out*: what leaves your account on day one and each month. *True cost*: what
  the choice costs after resale, interest and tax. A seller quotes the first; the second is what you pay.
- **Debt as a harm in its own right.** Months in debt and the interest on the contract, shown on their own line.
- **Every number's source.** Each figure is labelled `user` (yours), `cited` (a public source pinned in this repo)
  or `estimate` (a labelled judgment). Every estimate, and every range the engine puts around one of your figures,
  is listed with the way it leans if too high. Missing information is listed, never filled in silently.
- **A verdict that can say "I can't tell".** *Clear* means the cheapest choice stays cheapest with every uncertain
  input set against it at once. Otherwise it is *too close to call*, with the inputs that decide it and, where one
  input can flip it, the value at which it flips ("keeping stays cheapest while yearly repairs stay below $X").
- **What it cannot price, named every time.** Safety first: an older car lacks modern crash protection and driver
  aids, which is a real reason to replace one, not a matter of looks.

## Get it and run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) (it fetches the right Python itself) and git.
No other dependencies, and nothing to install beyond those two.

```
git clone https://github.com/MrRolie/car-decision-engine
cd car-decision-engine
uv run cde run examples/keep-or-replace.toml          # the answer, as text
uv run cde run examples/keep-or-replace.toml --json   # the same, for an agent
uv run cde run examples/keep-or-replace.toml --by-year   # also: spent so far and set aside, year by year
uv run cde --print-schema                             # every key a scenario file takes
uv run cde --print-sources                            # every default, its band and its source
uv run cde fuel Toyota Corolla 2006 --engine-l 1.8     # a car's federal fuel rating
```

Copy `examples/keep-or-replace.toml` into a `scenarios/` folder (`mkdir scenarios`; git ignores it, so your numbers
stay yours) and put in your own figures. Figures you cannot know for sure (kilometres, fuel price, repairs,
insurance, values, usage) can be given as `[low, central, high]`; prices and contract terms are single numbers.

**With your own Claude:** the engine is this code plus a skill (`.claude/skills/cde/`) that tells Claude how to run
it. Claude asks for your numbers in one message, writes the scenario, runs the engine and reads the answer back with
every source. Two ways in:

- *Claude Code:* after the two lines above, start Claude Code in the `car-decision-engine` folder (`claude`) and ask
  in plain words ("should I keep my 2012 Corolla or lease a new one?"). The skill loads with the folder.
- *The claude.ai app:* download this repo as a ZIP (the green Code button, then Download ZIP), attach it to a chat
  and write "Unzip this, read .claude/skills/cde/SKILL.md, follow it and use its engine to answer:" followed by your
  question. Claude runs the engine in the app's own code sandbox. Tested once, on 2026-12-14; installing it as a
  claude.ai Skill is not tested.

## What it compares

| Choice | What it counts |
|---|---|
| Keep your car | fuel, insurance, your repair bills, the chance of a big repair on a car over 15, its value at the end, registration and parking if given |
| Buy, used or new, cash or loan | price, sales tax (never recovered at resale), loan interest, fuel, insurance, upkeep, resale; your current car sold or traded in |
| Lease | at signing, payments, end charges, fuel, insurance, upkeep; nothing owned at the end |
| No car | rental days and rates, rental fuel, car-share hours and km, transit and other trips |

All in today's dollars: running costs stay flat after inflation, fixed contract payments are deflated by the Bank
of Canada's 2% target, and everything is discounted at a real rate you can set (default 2%).

## Data and its limits

- **Fuel use:** Natural Resources Canada fuel consumption ratings, model years 1995 to 2026, pinned in
  `src/cde/data/nrcan/` with checksums. Contains information licensed under the Open Government Licence – Canada.
- **Sales tax:** Quebec's rules (dealer, private sale, trade-in, lease), each cited to Revenu Québec. Elsewhere,
  give the tax you were quoted.
- **Inflation:** the Bank of Canada's 2% target, renewed in November 2026.
- **Resale value, repairs and insurance have no free Canadian source.** Your own listings, bills and quotes come
  first; without them the engine uses labelled estimates, with their ranges, and lists each one as missing.

Not built yet: tax rules outside Quebec, electric and plug-in hybrid running costs, an old car wearing out and
being replaced partway through, and a price for comfort or brand broken down by feature (today the engine shows
the yearly gap between two cars and says it is not broken down).

## How it was built

The design, with every convention that changes a number, is in
[docs/specs/2026-12-09-engine-design.md](docs/specs/2026-12-09-engine-design.md). Tests check the engine against
hand calculations and closed-form formulas: `uv run --with pytest pytest`.

It does not advise. It shows its work.

## Licence

MIT. See [LICENSE](LICENSE).
