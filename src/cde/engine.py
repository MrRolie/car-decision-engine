"""Monthly flows for each choice, in today's dollars, and the two views: cash out and true cost.

Conventions (docs/specs/2026-12-09-engine-design.md, "Conventions"): every flow is in today's dollars;
running costs stay flat in real terms; contract payments fixed in nominal dollars (loan, lease) are deflated
by inflation; everything is discounted at the real rate. Month 0 is day one; running costs fall at the end of
each month.
"""

from . import tax as T
from .scenario import Scenario, Choice

CLASS_RANK = {"user": 0, "cited": 1, "estimate": 2}
CONVENTIONS = ("shared.discount_rate", "shared.inflation")


def _line_class(sc: Scenario, keys: list[str], base: str = "user") -> str:
    worst = base
    for k in keys:
        if k in CONVENTIONS:  # stated once at the top of every answer, not per line
            continue
        c = sc.params[k].source_class
        if CLASS_RANK[c] > CLASS_RANK[worst]:
            worst = c
    return worst


class _Flows:
    """Real-dollar flows by line; PV computed at the end."""

    def __init__(self, months: int):
        self.n = months
        self.lines: dict[str, list[float]] = {}
        self.keys: dict[str, list[str]] = {}
        self.base_class: dict[str, str] = {}
        self.contract: list[float] = [0.0] * (months + 1)  # contract payments (cash-out view)

    def add(self, line: str, m: int, amount: float, keys=(), base_class="user"):
        if line not in self.lines:
            self.lines[line] = [0.0] * (self.n + 1)
            self.keys[line] = []
            self.base_class[line] = base_class
        self.lines[line][m] += amount
        for k in keys:
            if k not in self.keys[line]:
                self.keys[line].append(k)


def _running(sc: Scenario, v: dict, fl: _Flows, car_id: str):
    car = sc.cars[car_id]
    pre = f"car.{car_id}."
    age_now = max(sc.as_of_year - car.year, 0)
    km, price = v["shared.km"], v["shared.fuel_price"]
    has_big = pre + "big_repair_chance" in sc.params
    for m in range(1, fl.n + 1):
        y = (m - 1) // 12
        fl.add("fuel", m, km / 12 * v[pre + "l100"] / 100 * price,
               ["shared.km", "shared.fuel_price", pre + "l100"])
        fl.add("insurance", m, v[pre + "insurance"] / 12, [pre + "insurance"])
        rise = pre + "upkeep_per_age"
        if rise in sc.params:  # an estimated upkeep rises with age; the person's own figure stays flat
            fl.add("upkeep and repairs", m, (v[pre + "upkeep"] + v[rise] * y) / 12, [pre + "upkeep", rise])
        else:
            fl.add("upkeep and repairs", m, v[pre + "upkeep"] / 12, [pre + "upkeep"])
        if has_big and age_now + y > 15:
            fl.add("big-repair risk (expected)", m,
                   v[pre + "big_repair_chance"] * v[pre + "big_repair_cost"] / 12,
                   [pre + "big_repair_chance", pre + "big_repair_cost"])


def loan_payment(principal: float, apr: float, months: int) -> float:
    if apr == 0:
        return principal / months
    r = apr / 12
    return principal * r / (1 - (1 + r) ** -months)


def loan_balance(principal: float, apr: float, months: int, paid: int) -> float:
    pay = loan_payment(principal, apr, months)
    if apr == 0:
        return principal - pay * paid
    r = apr / 12
    return principal * (1 + r) ** paid - pay * ((1 + r) ** paid - 1) / r


def evaluate_choice(sc: Scenario, ch: Choice, v: dict, strict: bool = False) -> dict:
    """strict: refuse a loan whose down payment covers the price (the central case). In a verdict corner
    (strict=False) such a loan is simply paid off on day one: no financing."""
    n = sc.years * 12
    infl = v["shared.inflation"]
    deflate = lambda m: (1 + infl) ** (-m / 12)  # noqa: E731
    fl = _Flows(n)
    lumps = []  # cash-out view: sums paid after day one that are not monthly
    debt = None
    tax_note = None
    car = sc.cars.get(ch.car)
    pre = f"car.{ch.car}."
    infl_keys = ["shared.inflation"]

    # the current car, on a replace choice
    credit = 0.0
    if ch.current_car == "sell":
        fl.add("sale of your current car", 0, -v["car.current.sale_value"], ["car.current.sale_value"])
    elif ch.current_car == "trade_in":
        k = f"choice.{ch.id}.trade_in_value"
        credit = v[k]
        fl.add("trade-in credit", 0, -credit, [k])

    if ch.how in ("cash", "loan"):
        fl.add("price", 0, car.price)
        if car.tax is not None:
            tax_amt, tax_note, tax_class = car.tax, "the tax you were quoted", "user"
        else:
            tax_amt, tax_note = T.purchase_tax(sc.province, car.price, car.seller, credit)
            tax_class = "cited"
        fl.add("sales tax (not recovered at resale)", 0, tax_amt, base_class=tax_class)
        due = car.price + tax_amt - credit
        if ch.how == "loan":
            financed = due - ch.down
            if financed <= 0 and strict:
                raise ValueError(f"{ch.name}: the down payment covers the whole price; use how = 'cash'")
        if ch.how == "loan" and financed > 0:
            pay = loan_payment(financed, ch.loan_rate, ch.loan_months)
            # financing line = PV(payments, deflated) + PV(unpaid balance at the end) - amount financed
            fl.add("financing (payments' present value less amount borrowed)", 0, -financed)
            for m in range(1, min(ch.loan_months, n) + 1):
                fl.add("financing (payments' present value less amount borrowed)", m, pay * deflate(m), infl_keys)
                fl.contract[m] += pay * deflate(m)
            unpaid = 0.0
            if ch.loan_months > n:
                unpaid = loan_balance(financed, ch.loan_rate, ch.loan_months, n)
                fl.add("financing (payments' present value less amount borrowed)", n, unpaid * deflate(n), infl_keys)
                lumps.append({"month": n, "amount": unpaid * deflate(n),
                              "what": "loan still owed, in today's dollars, paid from the sale"})
            debt = {"months_in_debt": ch.loan_months, "payment_on_contract": round(pay, 2),
                    "interest_on_contract": round(pay * ch.loan_months - financed, 2),
                    "amount_borrowed": round(financed, 2),
                    "unpaid_at_end_of_horizon": round(unpaid, 2),
                    "dollars": "nominal, as the contract states them"}
        _running(sc, v, fl, ch.car)
        fl.add("resale at the end (credit)", n, -v[pre + "end_value"], [pre + "end_value"])
    elif ch.how == "keep":
        _running(sc, v, fl, ch.car)
        fl.add("its value at the end (credit)", n, -v[pre + "end_value"], [pre + "end_value"])
    elif ch.how == "lease":
        mult = 1.0 if ch.lease_taxes_included else 1 + T.GST + T.QST
        if mult != 1.0:
            tax_note = "Revenu Québec: " + T.CITATIONS["lease"][0]
        cls = "user" if mult == 1.0 else "cited"  # tax added by the engine is a cited rule
        L = ch.lease_months
        for s in range(0, n, L):
            fl.add("lease: paid at signing", s, ch.lease_at_signing * mult, base_class=cls)
            if s and ch.lease_at_signing:
                lumps.append({"month": s, "amount": ch.lease_at_signing * mult, "what": "lease re-signed: paid at signing"})
            for m in range(s + 1, s + L + 1):
                amt = ch.lease_monthly * mult * deflate(m - s)
                fl.add("lease: payments", m, amt, infl_keys, base_class=cls)
                fl.contract[m] += amt
            if ch.lease_end_charges:
                amt = ch.lease_end_charges * mult * deflate(L)
                fl.add("lease: end charges", s + L, amt, infl_keys, base_class=cls)
                lumps.append({"month": s + L, "amount": amt, "what": "lease end charges"})
        debt = {"months_under_contract": n, "payment_on_contract": round(ch.lease_monthly * mult, 2),
                "leases_signed": n // L, "dollars": "nominal, as the contract states them",
                "note": "a lease is a debt-like contract: the payments are owed whatever happens; nothing is owned at the end"}
        _running(sc, v, fl, ch.car)

    if ch.how == "rent":
        pre_c = f"choice.{ch.id}."
        g = lambda k: v.get(pre_c + k, 0.0)  # noqa: E731
        k = lambda *names: [pre_c + x for x in names if pre_c + x in sc.params]  # noqa: E731
        for m in range(1, n + 1):
            if pre_c + "rental_days" in sc.params:
                fl.add("rentals", m, g("rental_days") * g("rental_daily_rate") / 12, k("rental_days", "rental_daily_rate"))
            if pre_c + "rental_km" in sc.params:
                if pre_c + "rental_fuel_l100" not in sc.params:
                    continue
                fl.add("rental fuel", m, g("rental_km") * g("rental_fuel_l100") / 100 * v["shared.fuel_price"] / 12,
                       k("rental_km", "rental_fuel_l100") + ["shared.fuel_price"])
            if pre_c + "share_hours" in sc.params:
                fl.add("car-share hours", m, g("share_hours") * g("share_hourly_rate") / 12, k("share_hours", "share_hourly_rate"))
            if pre_c + "share_km" in sc.params:
                fl.add("car-share km", m, g("share_km") * g("share_per_km") / 12, k("share_km", "share_per_km"))
            if pre_c + "transit_per_year" in sc.params:
                fl.add("transit and other trips", m, g("transit_per_year") / 12, k("transit_per_year"))

    if ch.how != "rent":  # owning or leasing a car: registration and parking, if given
        for k, ln in (("shared.registration_per_year", "registration"), ("shared.parking_per_year", "parking")):
            if k in sc.params:
                for m in range(1, n + 1):
                    fl.add(ln, m, v[k] / 12, [k])

    # present values
    r = (1 + v["shared.discount_rate"]) ** (1 / 12) - 1
    disc = [(1 + r) ** -m for m in range(n + 1)]
    lines = []
    for name, flows in fl.lines.items():
        pv = sum(a * disc[m] for m, a in enumerate(flows))
        keys = fl.keys[name] + (["shared.discount_rate"] if any(flows[1:]) else [])
        lines.append({"line": name, "pv": pv, "class": _line_class(sc, keys, fl.base_class[name]), "keys": keys})
    total = sum(x["pv"] for x in lines)
    # spent so far: the same discounted flows, summed to the end of each year (a car's remaining value is
    # credited only at the end of the horizon, so a bought car's path drops in the last year)
    flow = [sum(f[m] for f in fl.lines.values()) for m in range(n + 1)]
    spent_by_year = [sum(flow[m] * disc[m] for m in range(12 * y + 1)) for y in range(sc.years + 1)]

    # cash out: day one, and the average month of each year, in today's dollars
    # day one: every month-0 flow; on a loan the borrowed amount (a negative month-0 financing flow) nets
    # the price down to the down payment
    day_one = sum(flows[0] for flows in fl.lines.values())
    running_lines = [n_ for n_ in fl.lines if n_ in ("fuel", "insurance", "upkeep and repairs",
                                                      "big-repair risk (expected)", "rentals", "rental fuel",
                                                      "car-share hours", "car-share km", "transit and other trips",
                                                      "registration", "parking")]
    per_month = []
    for y in range(sc.years):
        months = range(12 * y + 1, 12 * y + 13)
        tot = sum(fl.contract[m] for m in months)
        tot += sum(fl.lines[ln][m] for ln in running_lines for m in months)
        per_month.append(tot / 12)
    return {
        "id": ch.id, "name": ch.name, "how": ch.how, "car": car.label if car else None,
        "lines": lines, "total": total, "per_year": total / sc.years, "spent_so_far_by_year": spent_by_year,
        "cash_out": {"day_one": day_one, "per_month_by_year": per_month, "later_lump_sums": lumps},
        "debt": debt, "tax_note": tax_note,
    }


def central_values(sc: Scenario) -> dict:
    return {k: p.central for k, p in sc.params.items()}


def costs(sc: Scenario, v: dict) -> dict:
    """True cost (present value) of every choice under one set of input values."""
    return {ch.id: evaluate_choice(sc, ch, v)["total"] for ch in sc.choices}
