---
name: cde
description: Compares keeping a car, buying used, buying new (cash or loan), leasing, and going without one (rentals, car-share, transit), on the person's own numbers, in today's dollars, with the car-decision-engine (cde) CLI. Use when someone asks whether to keep their car or replace it, buy new or used, lease or finance, whether a car is worth it, or what a car really costs them, even if cde is not named.
---

# cde: car decision engine (skill + CLI contract)

Run everything as `uv run cde …` from the repo root. Anything a command can compute is the engine's job, never
yours: do not do the arithmetic yourself, and never present a number the engine did not print.

## Order of operations

1. **Ask for their numbers in ONE message**, before running. Use `uv run cde --print-schema` for the keys; never
   describe the schema from memory. Ask for:
   - the car they have (make, model, year), what they spend a year on repairs (their bills), their insurance
     premium, and what it would sell for today;
   - each car they are considering: price (a listing), dealer or private seller, an insurance quote;
   - how they would pay: cash, a loan (down payment, quoted rate, months), or a lease quote (monthly, months,
     due at signing, expected end charges, taxes in or not);
   - whether going without a car is on the table: rental days a year and the daily rate, km driven in rentals,
     car-share hours and km with their rates, and what transit or taxis would cost a year. Ask for each usage
     figure as a range (fewest, likely, most): usage is the hardest number to know ahead;
   - what they pay a year for registration and for parking (going without a car saves both);
   - kilometres a year, today's pump price, the province (required: it sets the tax rules), how many years they
     expect to keep it;
   - which of their figures they are least sure of: give those as `[low, central, high]`.
   In the same message, name every default you will otherwise use as overridable: "2% discount rate after
   inflation and 2% inflation, an estimated depreciation curve, and estimated upkeep, unless you say otherwise".
2. **Write the scenario** to `scenarios/<slug>.toml` (git-ignored: their numbers stay theirs). Start from
   `examples/keep-or-replace.toml`. Invent no values: leave out what they did not give, so the engine labels the
   estimate and lists it as missing.
3. **Run** `uv run cde run scenarios/<slug>.toml` (add `--json` to read fields).
4. **Read back** the inputs with their source class (`user`, `cited`, `estimate`) before the verdict, so they
   can catch a wrong figure.
5. **Answer** in this order, using the engine's words and figures:
   - the yearly difference between the choices, first, with what it grows to by the end "if set aside" (the
     engine prints it; it uses the discount rate, so it is not a promise of any market return);
   - the verdict, `clear` or `too close to call`, with what decides it (break-even values, the inputs that move
     the gap most) and the estimates it rests on;
   - both views side by side, each named: **cash out** (day one, per month: what leaves the account, not the
     cost) and **true cost** (after resale, interest and tax, in today's dollars);
   - debt as its own harm: months in debt and interest on the contract;
   - every estimate and estimated range, with the way it leans if too high (the engine lists them);
   - what is missing, and what is not priced (safety first).

## Rules

- The numbers are never bent toward any choice. If a newer car honestly wins, say so plainly.
- Every number you repeat keeps its source class. An estimate is called an estimate, with the direction the engine
  gives for it.
- "Too close to call" is a complete answer: say what decides it, as the engine names it (break-even values, the
  inputs that move the gap most), and which of their own figures would narrow it. Never say a figure would
  "settle" it: the verdict also rests on the other ranges and estimates.
- Never recommend a dealer, lender, insurer or listing site, and never add a link to one.
- If the engine refuses (a missing key, a province with no tax rule, a lease term that does not divide the
  horizon), pass its message on and ask for the figure; do not work around it.
