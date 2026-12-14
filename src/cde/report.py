"""One run, rendered as JSON (for agents) or text (for a person). Every surface reads the same dict."""

from . import defaults as D
from .engine import central_values, evaluate_choice
from .scenario import Scenario
from . import verdict as V


def run(sc: Scenario) -> dict:
    v0 = central_values(sc)
    results = {ch.id: evaluate_choice(sc, ch, v0, strict=True) for ch in sc.choices}
    ver = V.compute(sc, results)
    ranked = sorted(results.values(), key=lambda x: x["total"])
    cheapest = ranked[0]["total"]
    rent = any(c.how == "rent" for c in sc.choices)
    return {
        "as_of_year": sc.as_of_year, "years": sc.years, "province": sc.province,
        "dollars": (f"today's dollars; contract payments deflated at {v0['shared.inflation']:.1%} inflation; "
                    f"discounted at {v0['shared.discount_rate']:.1%} a year after inflation"),
        "verdict": ver,
        "discount_rate": v0["shared.discount_rate"],
        # Present values are discounted at the discount rate, so compounding the gap forward at that rate gives
        # what the cheapest choice leaves you at the end if every dollar it saves is set aside and grown at that rate.
        "yearly_difference": [{"choice": x["name"], "more_per_year_than_cheapest": (x["total"] - cheapest) / sc.years,
                               "savings_invested_at_end": (x["total"] - cheapest)
                               * (1 + v0["shared.discount_rate"]) ** sc.years,
                               # the same, at each year end: each month's difference set aside as it happens
                               "set_aside_by_year": [(a - b) * (1 + v0["shared.discount_rate"]) ** y for y, (a, b)
                                                     in enumerate(zip(x["spent_so_far_by_year"],
                                                                      ranked[0]["spent_so_far_by_year"]))]}
                              for x in ranked],
        "choices": [_round(x) for x in ranked],
        "inputs": [{"key": k, "input": V.label(sc, k), "scope": p.scope, "low": p.low, "central": p.central,
                    "high": p.high, "source_class": p.source_class, "source": p.source,
                    "band_source": p.band_source, "if_too_high": p.if_too_high}
                   for k, p in sc.params.items()],
        "missing": sc.missing,
        "notes": sc.notes,
        "left_out_as_equal": [x for x in D.LEFT_OUT_EQUAL
                              if not (x == "registration" and ("shared.registration_per_year" in sc.params or rent))
                              and not (x == "parking" and ("shared.parking_per_year" in sc.params or rent))],
        "estimates": [{"input": V.label(sc, k), "central": p.central, "low": p.low, "high": p.high,
                       "source": p.source if p.source_class == "estimate" else p.band_source,
                       "if_too_high": p.if_too_high}
                      for k, p in sc.params.items()
                      if p.source_class == "estimate" or (p.uncertain and p.band_source not in ("", "your range"))],
        "not_priced": D.NOT_PRICED + (D.NOT_PRICED_KEEP if any(c.how == "keep" for c in sc.choices) else [])
                      + (D.NOT_PRICED_RENT if rent else []),
    }


def _round(x: dict) -> dict:
    out = dict(x)
    out["lines"] = [{**ln, "pv": round(ln["pv"], 2)} for ln in x["lines"]]
    out["total"] = round(x["total"], 2)
    out["spent_so_far_by_year"] = [round(s, 2) for s in x["spent_so_far_by_year"]]
    out["per_year"] = round(x["per_year"], 2)
    out["cash_out"] = {"day_one": round(x["cash_out"]["day_one"], 2),
                       "per_month_by_year": [round(m, 2) for m in x["cash_out"]["per_month_by_year"]],
                       "later_lump_sums": [{**ls, "amount": round(ls["amount"], 2)}
                                           for ls in x["cash_out"]["later_lump_sums"]]}
    return out


def _n(x: float) -> str:
    """A plain number: whole with separators from 1,000 up, else up to four significant digits."""
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.4g}"


def _by_year(out: dict) -> list[str]:
    yrs, best = out["years"], out["choices"][0]["name"]
    head = f"{'':<38}" + "".join(f"{('day one' if y == 0 else 'year ' + str(y)):>11}" for y in range(yrs + 1))
    L = [f"Spent so far, end of each year (today's dollars, discounted; a car's remaining value comes back only at "
         f"the end of year {yrs}):", head]
    L += [f"{c['name'][:37]:<38}" + "".join(f"{_m(s):>11}" for s in c["spent_so_far_by_year"]) for c in out["choices"]]
    L += ["", f"Set aside, end of each year: picking {best} over each, each month's difference set aside as it "
              f"happens and grown at the comparison's real rate of {out['discount_rate']:.1%}:", head]
    L += [f"{r['choice'][:37]:<38}" + "".join(f"{_m(s):>11}" for s in r["set_aside_by_year"])
          for r in out["yearly_difference"][1:]]
    return [""] + L


def _m(x: float | None) -> str:
    if x is None:
        return "n/a"
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def text(out: dict, by_year: bool = False) -> str:
    ver, yrs = out["verdict"], out["years"]
    L = []
    if ver["state"] == "single":
        L.append(f"Only one choice: {ver['best']}.")
    else:
        L.append(f"{ver['best']} is cheapest. Per year, in today's dollars, over {yrs} years:")
        for row in out["yearly_difference"][1:]:
            L.append(f"  {row['choice']:<40} +{_m(row['more_per_year_than_cheapest'])} a year; "
                     f"{_m(row['savings_invested_at_end'])} by the end of year {yrs} if set aside")
        L.append(f"  (\"If set aside\": what picking {ver['best']} leaves you at the end, in today's dollars, setting aside")
        L.append(f"  each dollar it saves as it is saved, grown at the comparison's real rate of {out['discount_rate']:.1%} a year.)")
        L.append("")
        L.append(f"Verdict: {ver['state']}. ({ver['how_read']}.)")
        for f in ver["failures"]:
            g = f["worst_gap_per_year"]
            L.append(f"  Against {f['rival']}: with every uncertain input set against the cheapest, "
                     + (f"{f['rival']} becomes cheaper by {_m(-g)} a year." if g < 0 else "the two cost the same.")
                     + " What moves it most:")
            for sw in f["decided_by"][:5]:
                L.append(f"    {sw['input']} [{sw['source_class']}]: narrows the gap by up to "
                         f"{_m(sw['narrows_gap_per_year_by'])} a year")
        for f in ver["flips"]:
            if f["break_even"] is None:
                continue
            way = "rises above" if f["break_even"] > f["central"] else "falls below"
            L.append(f"  Decided by {f['input']} ({f['source_class']}): {_n(f['central'])} now; "
                     f"{f['against']} wins if it {way} {_n(f['break_even'])}.")
        kb = ver.get("keep_break_even")
        if kb:
            given = ("you gave" if kb["central_source_class"] == "user" else "estimated at")
            if kb["break_even"] is None:
                L.append(f"  Repairs on the car you have: {kb['reading']} ({given} {_m(kb['central'])}; "
                         f"against {kb['against']}).")
            else:
                L.append(f"  Repairs on the car you have: {kb['reading']}: {_m(kb['break_even'])} a year ({given} "
                         f"{_m(kb['central'])}; against {kb['against']}).")
        if ver["rests_on_estimates"]:
            L.append("  Rests on estimates or estimated ranges (your own figures would firm it up): "
                     + "; ".join(ver["rests_on_estimates"]))
    L.append("")
    L.append(f"{'':<40} {'CASH OUT':^24} {'TRUE COST (after resale)':^26}")
    L.append(f"{'':<40} {'day one':>11} {'per month, yr 1':>15} {'total':>11} {'per year':>11}")
    for c in out["choices"]:
        L.append(f"{c['name']:<40} {_m(c['cash_out']['day_one']):>11} {_m(c['cash_out']['per_month_by_year'][0]):>15} "
                 f"{_m(c['total']):>11} {_m(c['per_year']):>11}")
    L.append(f"({out['dollars']}.) Cash out is what leaves your account; it is not the cost.")
    for c in out["choices"]:
        L.append("")
        L.append(f"{c['name']}:")
        for ln in c["lines"]:
            L.append(f"  {ln['line']:<58} {_m(ln['pv']):>10}  [{ln['class']}]")
        d = c["debt"]
        if d and "months_in_debt" in d:
            L.append(f"  Debt: {d['months_in_debt']} months; ${d['payment_on_contract']:,.2f} a month; "
                     f"${d['interest_on_contract']:,.0f} interest on the contract ({d['dollars']}).")
            if d["unpaid_at_end_of_horizon"]:
                L.append(f"  Still owed at the end of the horizon: ${d['unpaid_at_end_of_horizon']:,.0f} on the contract "
                         "(nominal); the later cash-out line below gives it in today's dollars.")
        elif d:
            signed = (f"{d['leases_signed']} leases signed in a row, each at the same price after inflation"
                      if d["leases_signed"] > 1 else "one lease")
            L.append(f"  Under contract {d['months_under_contract']} months at ${d['payment_on_contract']:,.2f} a month "
                     f"({signed}); {d['note']}.")
        for lump in c["cash_out"].get("later_lump_sums", []):
            L.append(f"  Later cash out, month {lump['month']}: {_m(lump['amount'])} ({lump['what']}).")
        if c.get("tax_note"):
            L.append(f"  Tax: {c['tax_note']}")
    if out["missing"]:
        L.append("")
        L.append("Missing (an estimate stands in; your figure would replace it):")
        L += [f"  - {m}" for m in out["missing"]]
    if out["estimates"]:
        L.append("")
        L.append("Estimates and estimated ranges, and which way each leans if too high:")
        for e in out["estimates"]:
            rng = f" (range {_n(e['low'])} to {_n(e['high'])})" if e["low"] != e["high"] else ""
            L.append(f"  - {e['input']}: {_n(e['central'])}{rng}; if too high, {e['if_too_high'] or 'see its source'}")
    if out["notes"]:
        L.append("")
        L += [f"Note: {n}" for n in out["notes"]]
    L.append("")
    L.append("Left out as equal for every choice: " + ", ".join(out["left_out_as_equal"]) + ".")
    L.append("Not priced (weigh these yourself):")
    L += [f"  - {n}" for n in out["not_priced"]]
    if by_year:
        L += _by_year(out)
    return "\n".join(L)
