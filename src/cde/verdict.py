"""The verdict: clear, or too close to call, with the inputs that decide it and their break-even values.

Rule (design doc, "Uncertainty and the verdict"): uncertain inputs carry low / central / high bounds, not
probabilities. Shared inputs (fuel price, km, discount rate, inflation) take every combination of their
bounds and are never set against each other. In each such world the central winner must stay cheapest with
every per-car and per-choice input set against it (one value per input, so a loan and a lease on the same car
share that car's inputs). If it does, the verdict is clear; otherwise too close to call.
"""

import itertools

from .engine import evaluate_choice
from .scenario import Scenario

PARAM_LABELS = {
    "shared.km": "kilometres a year", "shared.fuel_price": "fuel price",
    "shared.discount_rate": "discount rate", "shared.inflation": "inflation",
    "shared.registration_per_year": "registration a year", "shared.parking_per_year": "parking a year",
}
CAR_LABELS = {
    "l100": "fuel use", "insurance": "insurance", "upkeep": "upkeep and repairs",
    "upkeep_per_age": "rise in upkeep per year of age", "big_repair_chance": "yearly chance of a big repair",
    "big_repair_cost": "cost of a big repair", "end_value": "value at the end", "sale_value": "sale value today",
}


CHOICE_LABELS = {
    "trade_in_value": "trade-in offer", "rental_days": "rental days a year", "rental_daily_rate": "rental daily rate",
    "rental_km": "km driven in rentals", "rental_fuel_l100": "a rental car's fuel use",
    "share_hours": "car-share hours a year", "share_hourly_rate": "car-share hourly rate",
    "share_km": "car-share km a year", "share_per_km": "car-share rate per km", "transit_per_year": "transit and other trips",
}


def label(sc: Scenario, key: str) -> str:
    if key in PARAM_LABELS:
        return PARAM_LABELS[key]
    parts = key.split(".")
    if parts[0] == "car":
        car = sc.cars[parts[1]]
        what = "repairs" if car.is_current and parts[2] == "upkeep" else CAR_LABELS.get(parts[2], parts[2])
        return f"{what}, {car.label}"
    if parts[0] == "choice":
        name = next(c.name for c in sc.choices if c.id == parts[1])
        return f"{CHOICE_LABELS.get(parts[2], parts[2].replace('_', ' '))}, {name}"
    return key


def _cost(sc, cid, v):
    ch = next(c for c in sc.choices if c.id == cid)
    return evaluate_choice(sc, ch, v)["total"]


def _diff(sc, w, r, v):
    return _cost(sc, w, v) - _cost(sc, r, v)


def _relevant(sc, w, r, v):
    keys = set()
    for cid in (w, r):
        ch = next(c for c in sc.choices if c.id == cid)
        for ln in evaluate_choice(sc, ch, v)["lines"]:
            keys.update(ln["keys"])
    return keys


def _break_even(sc, w, r, v, key, toward):
    """Value of `key` at which w and r cost the same, searching from the central toward `toward` and,
    if the order has not flipped there, further in that direction (never below zero). None if it never
    flips."""
    c = v[key]
    f = lambda x: _diff(sc, w, r, {**v, key: x})  # noqa: E731
    if f(c) >= 0:
        return c
    step = (toward - c) or (abs(c) or 1.0)
    hi = toward
    for _ in range(30):
        if hi < 0:
            hi = 0.0
        if f(hi) >= 0:
            break
        if hi == 0.0 and step < 0:
            return None
        step *= 2
        hi = c + step
    else:
        return None
    lo = c
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def compute(sc: Scenario, results: dict) -> dict:
    v0 = {k: p.central for k, p in sc.params.items()}
    ranked = sorted(results.values(), key=lambda x: x["total"])
    best = ranked[0]
    if len(ranked) == 1:
        return {"state": "single", "best": best["name"], "reason": "only one choice: nothing to compare"}
    w = best["id"]
    shared = [k for k, p in sc.params.items() if p.scope == "shared" and p.uncertain]
    others = [k for k, p in sc.params.items() if p.scope != "shared" and p.uncertain]

    failures = []
    for res in ranked[1:]:
        r = res["id"]
        rel = _relevant(sc, w, r, v0)
        adverse = {}
        for k in others:
            if k not in rel:
                continue
            p = sc.params[k]
            adverse[k] = p.high if _diff(sc, w, r, {**v0, k: p.high}) >= _diff(sc, w, r, {**v0, k: p.low}) else p.low
        bounds = [(sc.params[k].low, sc.params[k].central, sc.params[k].high) for k in shared if k in rel]
        names = [k for k in shared if k in rel]
        worst = None
        for combo in itertools.product(*bounds) if bounds else [()]:
            v = {**v0, **dict(zip(names, combo)), **adverse}
            d = _diff(sc, w, r, v)
            if worst is None or d > worst[0]:
                worst = (d, dict(zip(names, combo)))
        if worst[0] >= 0:
            d0 = _diff(sc, w, r, v0)
            swings = []
            for k in [k for k in shared if k in rel] + list(adverse):
                p = sc.params[k]
                d = max(_diff(sc, w, r, {**v0, k: p.low}), _diff(sc, w, r, {**v0, k: p.high}))
                if d > d0:
                    swings.append({"input": label(sc, k), "key": k, "source_class": p.source_class,
                                   "narrows_gap_per_year_by": (d - d0) / sc.years})
            swings.sort(key=lambda x: -x["narrows_gap_per_year_by"])
            failures.append({"rival": res["name"], "rival_id": r, "worst_gap_per_year": -worst[0] / sc.years,
                             "shared_world": {label(sc, k): x for k, x in worst[1].items()},
                             "decided_by": swings})

    # one input at a time: which inputs flip the order against the runner-up or any failing rival
    flips = []
    rivals = [ranked[1]["id"]] + [f["rival_id"] for f in failures if f["rival_id"] != ranked[1]["id"]]
    for r in rivals:
        rel = _relevant(sc, w, r, v0)
        for k, p in sc.params.items():
            if not p.uncertain or k not in rel:
                continue
            bound = p.high if _diff(sc, w, r, {**v0, k: p.high}) >= _diff(sc, w, r, {**v0, k: p.low}) else p.low
            if _diff(sc, w, r, {**v0, k: bound}) >= 0:
                be = _break_even(sc, w, r, v0, k, bound)
                flips.append({"input": label(sc, k), "key": k, "central": p.central, "bound": bound,
                              "break_even": be, "against": results[r]["name"], "source_class": p.source_class})

    # the person's own judgment of their car: keeping's break-even repair figure, always reported
    keep_be = None
    if "keep" in results and "car.current.upkeep" in sc.params:
        k = "car.current.upkeep"
        if w == "keep":
            r = ranked[1]["id"]
            be = _break_even(sc, w, r, v0, k, v0[k] * 2 + 1000)
            keep_be = {"against": results[r]["name"], "central": v0[k], "break_even": be,
                       "central_source_class": sc.params[k].source_class,
                       "reading": "keeping stays cheapest while yearly repairs stay below this"}
        else:
            be = _break_even(sc, w, "keep", v0, k, 0.0)
            keep_be = {"against": best["name"], "central": v0[k], "break_even": be,
                       "central_source_class": sc.params[k].source_class,
                       "reading": ("keeping would be cheapest if yearly repairs fell below this" if be is not None
                                   else "keeping costs more even with no repairs at all (its big-repair risk still "
                                        "counted)")}

    rel = set()
    for r in {ranked[1]["id"], *(f["rival_id"] for f in failures)}:
        rel |= _relevant(sc, w, r, v0)
    rests_on = sorted({label(sc, k) for k in rel if sc.params[k].source_class == "estimate"
                       or (sc.params[k].band_source and sc.params[k].band_source != "your range" and sc.params[k].uncertain)})
    return {
        "state": "clear" if not failures else "too close to call",
        "best": best["name"],
        "runner_up": ranked[1]["name"],
        "gap_per_year": (ranked[1]["total"] - best["total"]) / sc.years,
        "failures": failures,
        "flips": flips,
        "keep_break_even": keep_be,
        "rests_on_estimates": rests_on,
        "how_read": ("clear means the cheapest choice stays cheapest with every uncertain input set against it at "
                     "once, in every combination of the shared inputs; this errs toward 'too close to call'"),
    }
