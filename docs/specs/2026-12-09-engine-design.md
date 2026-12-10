# Car decision engine: design

Status: design, before code. Date: 2026-12-09.

## What it answers

Keep the car you have, buy used, buy new, lease, or rent? For one person, on their own numbers, in today's
dollars, and it says plainly when the answer is too close to call. The engine has no stake in which choice wins:
no revenue, ads, lead capture, affiliate links, or ties or data deals with dealers, lenders or insurers.

An exploratory spike (an old car kept, against a used car bought with cash, a new one on a loan, and a lease)
came first. It surfaced three confusions any reader will have, and this design answers them:

1. *"Why is the gap so small when keeping the car costs so much over 5 years?"* Fuel and insurance are about half
   of every total and are paid whichever car you drive; totals hide the gap. **Lead with the yearly difference.**
2. *"Is insurance counted? Is it dearer for a newer car?"* A reader who cannot see a cost assumes it is missing.
   **Every cost is a visible line**, insurance, tax and interest included.
3. *"How can a new car cost only about $4k a year more when its price is so much higher?"* Because the true cost
   nets back what the car is worth when you are done with it, while the buyer feels the day-one cash. **Show two
   views side by side, each labelled: cash out and true cost.**

A fourth lesson: the person's own figure can move the verdict most. An average repair figure can be several times
what a well-kept old car actually costs, and so make the cheap option look worse. **Ask for their numbers first;
label every default.**

## Choices compared

| Choice | Day one | Running | End of horizon |
|---|---|---|---|
| Keep current car | nothing | fuel, insurance, repairs (rising with age), big-repair risk | its remaining value |
| Buy used / buy new, cash | price + tax | fuel, insurance, upkeep | resale value |
| Buy used / buy new, loan | down payment + tax not financed | the above + loan payments | resale value; loan balance if unpaid |
| Lease | amount at signing | payments (taxes in), fuel, insurance, upkeep | wear and km charges; nothing owned |
| Rent / car-share | none | days or hours used × rate, km fees, other trips | nothing owned |

**The current car in every replace choice:** when the person has a car, each replace choice books its sale or
trade-in as a day-one inflow (their own offer or listing first; else an estimate). Keeping it charges nothing on
day one. One treatment, in both views, so cash out stays true to the account. A trade-in at a dealer lowers the tax on the
car bought (see Tax); a private sale does not, so the engine compares both when the person gives both figures.

Rent and car-share run on usage (days a year, hours, km), not on yearly kilometres, so they get their own inputs
(below).

## Renting and car-sharing (no car owned)

A choice with `how = "rent"` owns no car. Its costs are usage, at the person's own rates, taxes included:

- rentals: days a year × daily rate (insurance as the person buys it), plus fuel for the km driven in rentals
  (their L/100 km for a rental car; without one, an `estimate` of 8.0 L/100 km, listed as missing);
- car-share: hours a year × hourly rate, plus km × the per-km rate (fuel is usually in that rate);
- other trips no longer driven: transit, taxis, a bike, as dollars a year.

At least one must be given, and the choice must cost something. Rentals need the km driven in them (0 if none).
Usage is the big unknown, so the skill asks for each as `[low, central, high]`; a single usage figure gets an
estimated band (×0.6 to ×1.5), as a single repair figure does. Rates are quotes and carry no band. Rates stay flat in today's dollars. The current car is sold on day one. Not priced
here, named in the answer: whether a car is there when it is needed, and the time spent getting to one.

## Conventions (these change the numbers, so they are fixed here)

- **Real dollars throughout.** Every figure is in today's dollars. Running costs entered at today's price stay
  flat in real terms unless the person gives a real escalation. Contract payments fixed in nominal dollars (loan,
  lease) are deflated by expected inflation, default 2% a year (the Bank of Canada's inflation target, renewed
  2026-11-05 to 2031; cited), then discounted at the real rate.
- **Discount rate:** a real rate standing for what the cash could otherwise earn. The person's own (savings or
  mortgage rate less inflation) first; the default is an estimate, labelled, and the answer says which way a
  higher rate moves the verdict (it favours paying later: loans and leases).
- **A loan's true cost is the present value of what is paid:** down payment plus every payment, deflated and
  discounted. The financing line is that present value less the amount financed; it can be negative (a loan rate
  below inflation plus the discount rate is cheap money), and it is shown as it comes out.
- **Interest is also shown as the contract states it:** total interest in nominal dollars, the number on the
  paperwork, labelled as such and kept outside the true-cost total.
- **"Per year" means the true-cost total divided by the years of the horizon,** in today's dollars. Plain, and the
  same divisor for every choice, so differences between choices are exact.
- **Debt is a harm in its own right:** months in debt and total interest are shown on every loan or lease line,
  outside the cost totals, never netted away.
- **Same horizon for every choice.** A lease shorter than the horizon is assumed re-signed at the same real price
  (labelled). A loan longer than the horizon shows its unpaid balance, subtracted from resale.
- **Items equal for every choice are left out of the totals and named**, so a reader sees they were considered:
  the driver's licence always; registration and parking only when every choice owns or leases a car. With a
  no-car choice they are not equal: given (`registration_per_year`, `parking_per_year`) they are counted on every
  owned or leased car; not given, each is listed as missing, with its direction (the no-car choice looks dearer).
- **`province` is required** (it sets the tax rules); `km_per_year` is required whenever a car is driven.

## The two views (every answer)

1. **Cash out:** what leaves the account on day one, per month in each year of the horizon, and any later lump
   sum (a lease re-signed, end charges, a loan balance still owed). This is the view a
   seller quotes ("only $688 a month"); the engine shows it and says it is not the cost.
2. **True cost:** present value over the horizon after resale, interest and tax, in today's dollars, shown as a
   total and as a yearly figure.

The first line of every answer is **the yearly difference between the choices**, then both views, then every line.

## Provenance (the honesty contract, as code)

Every number carries one source class, visible in the output:

- `user`: the person's own figure (a listing, a quote, a bill). Always overrides any other.
- `cited`: a public source pinned in the repo (URL, licence, retrieved date, the figure as quoted, a checksum).
- `estimate`: a labelled default, with the direction it moves the verdict (for example: "repair estimate; if too
  high, keeping the old car looks worse than it is").

A registry holds every default with its class, source and low/central/high band, and refuses at import time a
default with no source class, or a band that does not bracket its own value. Missing information is named in the
output, never filled silently.

## What the engine models, and where each number comes from

| Duty | Default source | Status |
|---|---|---|
| Fuel use by make, model, year | Natural Resources Canada fuel consumption ratings, pinned CSVs | **checked**, see Data |
| Fuel price | Statistics Canada table 18-10-0001-01, monthly retail gasoline by city | title and end date checked; content not yet read |
| Sales tax on a purchase | provincial rule table; Quebec first | **checked** for Quebec, see Tax |
| Insurance | the person's quote; else an estimate rising with the car's value | no free source; estimate |
| Depreciation (resale by model and year) | the person's own listings for the same model at the end age; else an estimate curve by age | no free Canadian feed known; estimate |
| Maintenance and repair by model and year | the person's own bills; else an estimate rising with age, plus a yearly big-repair chance | no free source; estimate |
| Comfort or brand premium | not broken down: the yearly gap between two cars, said to be unbroken-down | by design until data allows |

**Depreciation, repairs and insurance are the centre of the uncertainty and have no free feed.** Searched so far
and not found: a public Canadian age-shaped aggregate for any of the three. CAA's driving-cost calculator excludes
vehicles older than 2015 and publishes no depreciation schedule; AAA's driving-cost study is US-only and covers new
cars over five years. So the person's figure sets the level, and a labelled estimate gives the shape by age where
they have none. Before the build, one more pass for a citable shape (Statistics Canada consumer price and
household-spending series for vehicle parts, maintenance and repairs; provincial fleet statistics); anything found
becomes `cited`, otherwise the curves stay `estimate` with their direction stated.

**Complaint counts are not repair costs.** US complaint data (NHTSA) has no denominator and is US-only: it can show
which components fail on a model, as context, and is never converted to dollars.

## Tax (Quebec first; read at Revenu Québec 2026-12-09)

Rates: GST 5%, QST 9.975%, both on the same price (Revenu Québec, *Calcul des taxes*). Rules, from Revenu Québec's
pages for individuals (`https://www.revenuquebec.ca/fr/citoyens/taxes/biens-et-services-taxables-detaxes-ou-exoneres/tps-et-tvq/transport-et-vehicules-routiers/vehicules-routiers-citoyens/`, subpages named below):

- **New car, or used from a dealer:** GST on the agreed price; QST on the higher of the agreed price and the car's
  estimated value (*achat d'un véhicule routier usagé d'un commerçant*).
- **Used from a private seller:** no GST when the seller is not registered for it; QST paid to the SAAQ at
  registration, on the higher of the estimated value and the price (*achat … usagé d'un particulier*).
- **Estimated value:** the average wholesale price in a named paid trade guide, less $500; a car no longer listed
  in that guide is taxed on the agreed price (*valeur estimative d'un véhicule routier usagé*). The engine cannot
  read the paid guide, so it taxes the agreed price and says that the tax is higher if the price is below the
  guide's estimated value (a private bargain), asking for the figure on the seller's paperwork when there is one.
- **Trade-in at a dealer:** the credit for the traded car lowers the base of both taxes: GST on price less credit;
  QST on the higher of estimated value and price, less credit (*échange … entre un commerçant et un particulier*).
  A private sale of the current car gives no such credit, so trading in and selling privately are compared at their
  after-tax figures.
- **Lease:** GST and QST on every monthly payment and on any sum paid at the end of the contract, and again on the
  purchase price if the buy-out option is used (*location d'un véhicule routier*). A lease quote "taxes in" is
  taken as it is; one quoted before tax gets 14.975% added.
- **Tax is never recovered at resale,** and the output says so.

Other provinces follow in a later slice; until then a run outside Quebec asks for the tax quoted.

## Uncertainty and the verdict

Inputs the person is unsure of, and every `estimate`, carry low / central / high values. These are plausible
bounds, not a probability distribution, so the engine does not simulate invented distributions and does not
report a probability of winning.

Every uncertain input has a scope, and the scope decides how it moves in the check:

- **Shared** (fuel price, kilometres, discount rate, inflation): one value for every choice. Swept together, low,
  central and high, never set against each other.
- **Per car** (its insurance, upkeep, repairs, resale): common to every choice on that car, so a loan and a lease
  on the same car share them.
- **Per choice** (loan rate, lease charges, sale price of the current car where it differs by choice).

**Verdict rule:**

- **Clear:** in every combination of the shared inputs' low / central / high values, the central winner stays cheapest in true cost with every per-car
  and per-choice input set against it (its high case, each rival's low case; inputs a rival shares with the
  winner held common).
- **Too close to call:** otherwise. The answer names the inputs whose range alone flips the ranking and, for each,
  the **break-even value** ("keeping stays cheapest unless repairs exceed $X a year"). When no single input flips
  it and only the combination does, it ranks the inputs by how far each narrows the gap.

The check is pessimistic (every input it may move is adverse at once), so it errs toward "too close to call"; the
answer says so. The verdict line names every `estimate` the verdict rests on, so the person sees which of their own
numbers would firm it up. Break-even values turn the person's judgment of their own car into the decision; each holds the other
inputs at their central values and says so.

## Defaults and their bands (all `estimate` unless marked)

Low / central / high, with the direction each moves the verdict. These are the figures slice 1 ships with; each is
replaced by the person's own figure when given, and one marked *asked* is always requested in the intake.

| Input | Low / central / high | If the central is too high |
|---|---|---|
| Real discount rate | 0% / 2% / 4% | paying later (loan, lease) looks worse than it is |
| Inflation (`cited`) | 1% / 2% / 3% (the Bank of Canada's target and control range) | nominal payments look dearer than they are |
| Depreciation, yearly share of value lost | central 20% in year 1, 15% years 2–5, 10% years 6–10, 7% after; low and high ×0.75 and ×1.25 | new cars look worse, the kept car better |
| Upkeep and repairs, a candidate car | $500 + $100 per year of age, rising $100 (band $50 to $200) each year of the horizon; low ×0.6, high ×1.6 | older candidates look worse |
| Repairs, the current car | *asked* (last one to three years of bills); held flat, band ±50% | keeping looks worse |
| Upkeep the person gives for any car | held flat in real terms; band ±50% | that car looks worse |
| Big-repair chance, a car over 15 years | 5% / 10% / 20% a year, of $3,000 | keeping looks worse |
| Insurance | *asked* (a quote per car); if refused, $900 + 3% of the car's value, low ×0.7, high ×1.4 | newer cars look worse |
| Sale value of the current car | *asked*; band ±30% | the replace choices look better |
| Trade-in offer | *required* for a trade-in (the dealer's figure; never defaulted to the sale value); band ±30% | trading in looks better |
| Lease figures include tax or not | *required* (no default) | — |

These bands are judgment, not measurement; the doc and the output say so.

## The old car wearing out inside the horizon

Slice 1 prices a yearly chance of a big repair (expected cost, with a band) and reports the break-even big-repair
rate. It does not yet model the car becoming uneconomic and being replaced mid-horizon; the output names that as
not priced. Slice 3 adds a replacement event (when, and with which of the other choices).

## Not priced, named in every answer

Safety first: an older car lacks modern crash protection and driver aids, a real reason and not looks. Also a
breakdown day's cost, the value of comfort, and (for every choice) time spent shopping and at the garage. The
engine shows the price of each choice and leaves these to the person, naming them every time.

## Presentation choices still open

The numbers never change with these; only the framing does. They are open until the maintainer settles them; the
defaults below are the neutral ones.

| Choice | Neutral default (slice 1) | Alternative |
|---|---|---|
| Baseline for "per year more" | the cheapest choice | the car you already have |
| Order of choices | by true cost | current car first |
| What the difference is shown as | dollars a year | also what it becomes saved over ten years |
| A no-car option (rent / share + transit) | only when the person gives usage | offered by default |

## Doors

First door: a command-line tool, `cde`, with JSON output, plus a skill for a person running their own Claude.

- Input: one TOML file per scenario (Python's standard library reads TOML, so the engine has no dependencies).
- `cde run scenario.toml [--json]`; `cde --print-schema` (the input contract); `cde --print-sources` (every
  default with its source class and band); `cde fuel MAKE MODEL YEAR` (the pinned ratings lookup).
- The skill's order: elicit → missing-information gate (one message, every default named as overridable) →
  scenario file → run → read-back of every input with its source class → verdict → both views → lines → not
  priced.
- Everything a correct answer depends on lives in the repo: pinned data, the schema, the skill. Nothing on a
  user's path depends on the maintainer.

A door anyone can use (a web page, a connector) comes when a person needs it.

## Answer shape

What `uv run cde run examples/keep-or-replace.toml` prints, in this order: the yearly difference between the
choices; the verdict, with what decides it and the estimates it rests on; cash out and true cost side by side;
every line of every choice with its source class; debt; later lump sums; estimates and their direction; what is
missing; what is left out as equal; what is not priced. `docs/story/STORY.md` shows it on the worked example.

## Data (checked 2026-12-09)

| Source | Licence | What was confirmed |
|---|---|---|
| Natural Resources Canada, Fuel consumption ratings (open.canada.ca dataset 98f1a129-f628-4ce4-b24d-6f16bf24dd64) | Open Government Licence – Canada | CSV per model year: 1995–2014 (pin the 5-cycle file, not the original 2-cycle one), 2015–2024, 2025, 2026; separate battery-electric and plug-in hybrid files 2012–2026. Columns: year, make, model, class, engine, transmission, fuel type, city / highway / combined L/100 km. A 2006 Corolla 1.8 L automatic reads 8.0 combined; a 2026 Civic Sedan 6.7. |
| Transport Canada, Vehicle Recalls Database (dataset 1ec92326-47ef-4110-b7ca-959fab03f96d) | Open Government Licence – Canada | Full monthly CSV downloads without a key (recall number, year, make, model, units affected, system, comment, date). Whether the JSON API needs a key: unchecked. Use: context (open recalls), not cost. |
| NHTSA complaints (api.nhtsa.gov/complaints/complaintsByVehicle) | US government data (terms unchecked) | Keyless JSON by make, model, year (thousands for one popular model year; components, crash and fire flags). US-only, no denominator: context, never dollars. |
| Statistics Canada table 18-10-0001-01 | Statistics Canada Open Licence (unchecked) | Monthly retail gasoline by geography, through 2026-10. Content not yet read. |

Unchecked, recorded so nothing depends on them: Canadian Black Book and Consumer Reports being paid; listing
sites' terms forbidding scraping. Revenu Québec's pages refuse
automated fetches; they were read in a browser, and the build pins each rule's quoted sentence with its URL.

## What's next, by urgency

1. **Slice 1:** keep / used / new (cash or loan) / lease on the conventions above; both views; every line with
   its source class; debt shown; low/central/high with the verdict rule and break-even values; fuel from the
   pinned ratings; Quebec tax as read at the source; `cde` CLI, schema, sources, skill;
   tests that reproduce the worked case by hand calculation.
4. The old car's replacement event.
5. Other provinces' tax.
6. Recalls and complaint context on the answer.
7. Electric and plug-in hybrid running costs (electricity rate, the pinned ratings already hold kWh/100 km).
8. Comfort or brand premium broken down by feature, where data allows.
9. A door anyone can use, when a person needs it.
