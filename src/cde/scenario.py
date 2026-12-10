"""A scenario file (TOML) read into the cars, the choices and every uncertain input with its source.

The schema below is the input contract: `cde --print-schema` prints it, and the reader refuses any key it
does not name. A number may be given as [low, central, high] to state your own range.
"""

import datetime
import tomllib
from dataclasses import dataclass, field

from . import defaults as D
from . import fuel

NUM = "number or [low, central, high]"

SCHEMA = {
    "top": {
        "years": ("integer", "required", "how many years you will keep the choice (the horizon)"),
        "km_per_year": (NUM, "required when a car is driven", "kilometres you drive a year"),
        "fuel_price": (NUM, "required", "today's pump price, $ per litre"),
        "province": ("string", "required", "two letters; 'QC' has built-in tax rules, others need `tax` per car"),
        "registration_per_year": (NUM, "optional", "registration and plates, dollars a year, for any car you own or lease"),
        "parking_per_year": (NUM, "optional", "parking you pay because you have a car, dollars a year"),
        "as_of_year": ("integer", "optional", "the year 'today' means; default: this calendar year"),
        "discount_rate": (NUM, "optional", "what spare cash earns after inflation, e.g. 0.02"),
        "inflation": (NUM, "optional", "expected yearly inflation, e.g. 0.02"),
    },
    "current": {
        "_doc": "the car you have now; when given, keeping it is one of the choices",
        "make": ("string", "required", ""), "model": ("string", "required", ""),
        "year": ("integer", "required", "model year"),
        "engine_l": ("number", "optional", "narrows the fuel rating lookup"),
        "transmission": ("string", "optional", "'A' or 'M' prefix; narrows the fuel rating lookup"),
        "fuel_l100": (NUM, "optional", "your own L/100 km; default: the pinned federal rating"),
        "insurance": (NUM, "asked", "yearly premium"),
        "repairs": (NUM, "asked", "what you spend a year on repairs and upkeep (your bills)"),
        "sale_value": (NUM, "asked", "what you would get selling it today"),
        "end_value": (NUM, "optional", "its value at the end of the horizon; default: an estimate"),
    },
    "cars": {
        "_doc": "[cars.<id>]: each car you might buy or lease; choices refer to it by id",
        "make": ("string", "required", ""), "model": ("string", "required", ""),
        "year": ("integer", "required", "model year"),
        "engine_l": ("number", "optional", ""), "transmission": ("string", "optional", ""),
        "price": ("number", "required for buying", "agreed price before tax"),
        "seller": ("string", "optional", "'dealer' (default) or 'private'"),
        "tax": ("number", "optional", "the tax you were quoted; required outside QC"),
        "fuel_l100": (NUM, "optional", ""),
        "insurance": (NUM, "asked", "yearly premium quoted for this car"),
        "upkeep": (NUM, "optional", "yearly upkeep and repairs; default: an estimate by age"),
        "end_value": (NUM, "optional", "what it would sell for at the end of the horizon; default: an estimate"),
    },
    "choices": {
        "_doc": "[[choices]]: each way of getting a car",
        "name": ("string", "required", ""),
        "car": ("string", "required unless renting", "a [cars.<id>] id"),
        "how": ("string", "required", "'cash', 'loan', 'lease', or 'rent' (rentals, car-share, other trips: no car owned)"),
        "current_car": ("string", "optional", "'sell' (default when you have one) or 'trade_in' (at a dealer)"),
        "trade_in_value": (NUM, "optional", "the dealer's trade-in offer; default: your sale_value"),
        "down": ("number", "loan", "paid on day one"),
        "loan_rate": ("number", "loan", "yearly rate as quoted, e.g. 0.0649"),
        "loan_months": ("integer", "loan", ""),
        "lease_monthly": ("number", "lease", ""),
        "lease_months": ("integer", "lease", "the horizon must be a whole number of lease terms"),
        "lease_at_signing": ("number", "optional", "paid on day one of each lease"),
        "lease_end_charges": ("number", "optional", "wear and km charges expected at each lease end"),
        "lease_taxes_included": ("boolean", "lease", "required for a lease: true if the quote includes tax; false adds GST+QST (QC only)"),
        "rental_days": (NUM, "rent", "days a year you would rent a car"),
        "rental_daily_rate": (NUM, "rent", "dollars a day, taxes and the insurance you buy included"),
        "rental_km": (NUM, "rent", "km a year driven in rentals (you pay the fuel)"),
        "rental_fuel_l100": (NUM, "optional", "a rental car's L/100 km; default: an estimate"),
        "share_hours": (NUM, "rent", "car-share hours a year"),
        "share_hourly_rate": (NUM, "rent", "dollars an hour, taxes included"),
        "share_km": (NUM, "rent", "car-share km a year"),
        "share_per_km": (NUM, "rent", "dollars a km (fuel usually included)"),
        "transit_per_year": (NUM, "rent", "transit, taxis, other trips no longer driven, dollars a year"),
    },
}


LOAN_KEYS = {"down", "loan_rate", "loan_months"}
LEASE_KEYS = {"lease_monthly", "lease_months", "lease_at_signing", "lease_end_charges", "lease_taxes_included"}
RENT_PAIRS = (("rental_days", "rental_daily_rate"), ("share_hours", "share_hourly_rate"), ("share_km", "share_per_km"))
RENT_KEYS = {"rental_days", "rental_daily_rate", "rental_km", "rental_fuel_l100", "share_hours",
             "share_hourly_rate", "share_km", "share_per_km", "transit_per_year"}


class ScenarioError(Exception):
    pass


@dataclass
class Param:
    key: str
    scope: str            # "shared" | "car:<id>" | "choice:<id>"
    central: float
    low: float
    high: float
    source_class: str     # "user" | "cited" | "estimate"
    source: str
    if_too_high: str = ""
    band_source: str = ""

    @property
    def uncertain(self) -> bool:
        return self.low != self.high


@dataclass
class Car:
    id: str
    make: str
    model: str
    year: int
    price: float | None
    seller: str
    tax: float | None
    is_current: bool = False

    @property
    def label(self) -> str:
        return f"{self.year} {self.make} {self.model}"


@dataclass
class Choice:
    id: str
    name: str
    how: str              # keep | cash | loan | lease
    car: str
    current_car: str      # none | sell | trade_in
    down: float = 0.0
    loan_rate: float = 0.0
    loan_months: int = 0
    lease_monthly: float = 0.0
    lease_months: int = 0
    lease_at_signing: float = 0.0
    lease_end_charges: float = 0.0
    lease_taxes_included: bool = True


@dataclass
class Scenario:
    years: int
    as_of_year: int
    province: str
    cars: dict
    choices: list
    params: dict = field(default_factory=dict)
    missing: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def value(self, key: str) -> float:
        return self.params[key].central


def _check_keys(table: dict, allowed: dict, where: str):
    unknown = set(table) - {k for k in allowed if not k.startswith("_")}
    if unknown:
        raise ScenarioError(f"unknown key(s) in {where}: {', '.join(sorted(unknown))} (see cde --print-schema)")


# Plausible ranges: a figure outside them is a typo (a percent for a fraction, cents for dollars), refused.
RANGES = {
    "km_per_year": (1, 200_000, "kilometres a year"),
    "fuel_price": (0.3, 5.0, "dollars per litre, e.g. 1.60"),
    "discount_rate": (-0.05, 0.15, "a fraction after inflation, e.g. 0.02 for 2%"),
    "inflation": (-0.05, 0.15, "a fraction, e.g. 0.02 for 2%"),
    "fuel_l100": (1.0, 40.0, "litres per 100 km"),
    "insurance": (0, 50_000, "dollars a year"), "repairs": (0, 100_000, "dollars a year"),
    "upkeep": (0, 100_000, "dollars a year"), "sale_value": (0, 2_000_000, "dollars"),
    "end_value": (0, 2_000_000, "dollars"), "trade_in_value": (0, 2_000_000, "dollars"),
    "rental_days": (0, 366, "days a year"), "rental_daily_rate": (0, 2_000, "dollars a day"),
    "rental_km": (0, 200_000, "km a year"), "rental_fuel_l100": (1.0, 40.0, "litres per 100 km"),
    "share_hours": (0, 8_784, "hours a year"), "share_hourly_rate": (0, 500, "dollars an hour"),
    "share_km": (0, 200_000, "km a year"), "share_per_km": (0, 10, "dollars a km"),
    "transit_per_year": (0, 100_000, "dollars a year"),
    "registration_per_year": (0, 20_000, "dollars a year"), "parking_per_year": (0, 50_000, "dollars a year"),
}
USAGE_KEYS = ("rental_days", "rental_km", "share_hours", "share_km", "transit_per_year")


def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num(raw, where: str, field: str | None = None):
    """(central, low, high, ranged) from a number or a [low, central, high] list, range-checked."""
    if _is_num(raw):
        vals, ranged = (float(raw),) * 3, False
    elif isinstance(raw, list) and len(raw) == 3 and all(_is_num(x) for x in raw):
        vals, ranged = tuple(map(float, raw)), True
        if not vals[0] <= vals[1] <= vals[2]:
            raise ScenarioError(f"{where}: [low, central, high] must be in order")
    else:
        raise ScenarioError(f"{where}: expected {NUM}")
    lim = RANGES.get(field or where.split()[-1])
    if lim and not all(lim[0] <= x <= lim[1] for x in vals):
        raise ScenarioError(f"{where}: {raw} is outside {lim[0]:,}..{lim[1]:,} ({lim[2]})")
    lo, c, hi = vals
    return c, lo, hi, ranged


def _money(t: dict, k: str, where: str, default=None) -> float:
    if k not in t:
        if default is None:
            raise ScenarioError(f"{where}: missing `{k}`")
        return default
    if not _is_num(t[k]) or t[k] < 0:
        raise ScenarioError(f"{where}: `{k}` must be a number, zero or more (got {t[k]!r})")
    return float(t[k])


def _whole(t: dict, k: str, where: str, lo: int, hi: int) -> int:
    x = t.get(k)
    if not isinstance(x, int) or isinstance(x, bool) or not lo <= x <= hi:
        raise ScenarioError(f"{where}: `{k}` must be a whole number from {lo} to {hi} (got {x!r})")
    return x


class _Builder:
    def __init__(self, sc: Scenario):
        self.sc = sc

    def add(self, p: Param):
        self.sc.params[p.key] = p

    def user(self, key, scope, raw, where, band: D.Band | None = None):
        c, lo, hi, ranged = _num(raw, where)
        band_source = "your range" if ranged else ""
        if not ranged and band is not None:
            lo, hi, band_source = c * band.low_mult, c * band.high_mult, band.source
        self.add(Param(key, scope, c, lo, hi, "user", "your figure",
                       band.if_too_high if band else "", band_source))

    def default(self, key, scope, d: D.Default):
        band = "" if d.low == d.high else ("the cited range" if d.source_class == "cited" else "estimate band")
        self.add(Param(key, scope, d.central, d.low, d.high, d.source_class, d.source, d.if_too_high, band))

    def estimate(self, key, scope, central, band: D.Band, source):
        self.add(Param(key, scope, central, central * band.low_mult, central * band.high_mult,
                       "estimate", source, band.if_too_high, band.source))


def _end_value(value_now: float, age_now: int, years: int, mult: float) -> float:
    v = value_now
    for k in range(years):
        v *= 1 - min(D.depreciation_rate(age_now + k) * mult, 0.95)
    return v


def load(path) -> Scenario:
    with open(path, "rb") as f:
        try:
            raw = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ScenarioError(f"{path}: not valid TOML: {e}") from None
    return build(raw)


def build(raw: dict) -> Scenario:
    raw = dict(raw)
    current = raw.pop("current", None)
    cars_raw = raw.pop("cars", {})
    choices_raw = raw.pop("choices", [])
    if current is not None and not isinstance(current, dict):
        raise ScenarioError("[current] must be a table")
    if not isinstance(cars_raw, dict) or not all(isinstance(t, dict) for t in cars_raw.values()):
        raise ScenarioError("cars must be [cars.<id>] tables")
    if not isinstance(choices_raw, list) or not all(isinstance(t, dict) for t in choices_raw):
        raise ScenarioError("choices must be [[choices]] tables (two brackets), one per choice")
    _check_keys(raw, SCHEMA["top"], "the top level")
    drives = current is not None or any(t.get("how") != "rent" for t in choices_raw)
    for k, (_, req, _) in SCHEMA["top"].items():
        if (req == "required" or (k == "km_per_year" and drives)) and k not in raw:
            raise ScenarioError(f"missing required key `{k}`: {SCHEMA['top'][k][2]}")
    if not isinstance(raw["province"], str) or len(raw["province"]) != 2:
        raise ScenarioError("`province` must be two letters, e.g. 'QC'")
    years = _whole(raw, "years", "the top level", 1, 30)
    as_of = _whole(raw, "as_of_year", "the top level", 1990, 2100) if "as_of_year" in raw \
        else datetime.date.today().year
    sc = Scenario(years=years, as_of_year=as_of,
                  province=raw["province"].upper(), cars={}, choices=[])
    b = _Builder(sc)
    if "km_per_year" in raw:
        b.user("shared.km", "shared", raw["km_per_year"], "km_per_year")
    for k in ("registration_per_year", "parking_per_year"):
        if k in raw:
            b.user(f"shared.{k}", "shared", raw[k], k)
    if any(t.get("how") == "rent" for t in choices_raw) and drives:
        for k, what in (("registration_per_year", "registration"), ("parking_per_year", "parking")):
            if k not in raw:
                sc.missing.append(f"what you pay a year for {what} (`{k}`): going without a car saves it, so "
                                  "leaving it out makes the no-car choice look dearer than it is")
    b.user("shared.fuel_price", "shared", raw["fuel_price"], "fuel_price", D.BANDS["fuel_price"])
    for k in ("discount_rate", "inflation"):
        if k in raw:
            b.user(f"shared.{k}", "shared", raw[k], k)
        else:
            b.default(f"shared.{k}", "shared", D.DEFAULTS[k])

    if current is not None:
        _check_keys(current, SCHEMA["current"], "[current]")
        sc.cars["current"] = _car("current", current, is_current=True)
    if not isinstance(cars_raw, dict):
        raise ScenarioError("[cars.<id>] tables expected")
    for cid, t in cars_raw.items():
        if cid == "current":
            raise ScenarioError("'current' is reserved for [current]")
        _check_keys(t, SCHEMA["cars"], f"[cars.{cid}]")
        sc.cars[cid] = _car(cid, t)
    if not choices_raw and current is None:
        raise ScenarioError("nothing to compare: give [current] and/or [[choices]]")

    used_cars = {}  # car id -> set of how
    if current is not None:
        label = sc.cars["current"].label
        sc.choices.append(Choice("keep", f"Keep the {label}", "keep", "current", "none"))
        used_cars.setdefault("current", set()).add("keep")
    seen = set()
    for i, t in enumerate(choices_raw):
        _check_keys(t, SCHEMA["choices"], f"choice {i + 1}")
        for k in ("name", "how"):
            if k not in t:
                raise ScenarioError(f"choice {i + 1}: missing `{k}`")
        for k in ("name", "how", "car"):
            if k in t and not isinstance(t[k], str):
                raise ScenarioError(f"choice {i + 1}: `{k}` must be text")
        how = t["how"]
        if how not in ("cash", "loan", "lease", "rent"):
            raise ScenarioError(f"choice {t['name']!r}: how must be cash, loan, lease or rent")
        if how == "rent":
            if "car" in t:
                raise ScenarioError(f"choice {t['name']!r}: renting owns no car; remove `car`")
        elif "car" not in t:
            raise ScenarioError(f"choice {t['name']!r}: missing `car`")
        elif t["car"] not in sc.cars or t["car"] == "current":
            raise ScenarioError(f"choice {t['name']!r}: car {t['car']!r} is not a [cars.<id>] id")
        cid = f"c{i + 1}"
        if t["name"] in seen:
            raise ScenarioError(f"two choices are named {t['name']!r}")
        seen.add(t["name"])
        where = f"choice {t['name']!r}"
        if current is None:
            if "current_car" in t:
                raise ScenarioError(f"{where}: current_car needs a [current] car")
            cur = "none"
        else:
            cur = t.get("current_car", "sell")
            if cur not in ("sell", "trade_in"):
                raise ScenarioError(f"{where}: current_car must be 'sell' or 'trade_in' (got {cur!r})")
        own = {"loan": LOAN_KEYS, "lease": LEASE_KEYS, "rent": RENT_KEYS}.get(how, set())
        stray = (set(t) & (LOAN_KEYS | LEASE_KEYS | RENT_KEYS)) - own
        if stray:
            raise ScenarioError(f"{where}: {', '.join(sorted(stray))} do not apply to how = {how!r}")
        car = sc.cars.get(t.get("car"))
        if cur == "trade_in" and how == "rent":
            raise ScenarioError(f"{where}: renting owns no car to trade in against; use current_car = 'sell'")
        if cur == "trade_in" and (how == "lease" or car.seller != "dealer"):
            raise ScenarioError(f"{where}: a trade-in is modelled only when buying from a dealer; "
                                "for a lease, use current_car = 'sell' and the lease quote without a trade-in")
        ch = Choice(cid, t["name"], how, t.get("car", ""), cur)
        if how == "rent":
            _rent_params(sc, b, cid, t, where)
        if how == "loan":
            ch.down = _money(t, "down", where)
            if "loan_rate" not in t or not _is_num(t["loan_rate"]) or not 0 <= t["loan_rate"] < 0.5:
                raise ScenarioError(f"{where}: `loan_rate` must be a fraction, e.g. 0.0649 for 6.49%")
            ch.loan_rate = float(t["loan_rate"])
            ch.loan_months = _whole(t, "loan_months", where, 1, 120)
        if how == "lease":
            ch.lease_monthly = _money(t, "lease_monthly", where)
            ch.lease_months = _whole(t, "lease_months", where, 1, 120)
            if (years * 12) % ch.lease_months:
                raise ScenarioError(f"{where}: set `years` to a whole number of {ch.lease_months}-month "
                                    "lease terms")
            ch.lease_at_signing = _money(t, "lease_at_signing", where, 0.0)
            ch.lease_end_charges = _money(t, "lease_end_charges", where, 0.0)
            if not isinstance(t.get("lease_taxes_included"), bool):
                raise ScenarioError(f"{where}: say whether the lease figures include tax: "
                                    "lease_taxes_included = true or false")
            ch.lease_taxes_included = t["lease_taxes_included"]
            if not ch.lease_taxes_included and sc.province != "QC":
                raise ScenarioError(f"{where}: give the lease figures taxes included outside QC")
        if how in ("cash", "loan") and car.price is None:
            raise ScenarioError(f"car {car.id!r}: buying it needs `price`")
        if cur == "trade_in":
            if "trade_in_value" not in t:
                raise ScenarioError(f"{where}: give the dealer's offer as trade_in_value (a trade-in is often "
                                    "below a private sale; the engine does not guess it)")
            b.user(f"choice.{cid}.trade_in_value", f"choice:{cid}", t["trade_in_value"],
                   f"{where} trade_in_value", D.BANDS["sale_value"])
        elif "trade_in_value" in t:
            raise ScenarioError(f"{where}: trade_in_value needs current_car = 'trade_in'")
        sc.choices.append(ch)
        if how != "rent":
            used_cars.setdefault(t["car"], set()).add(how)

    for cid, hows in used_cars.items():
        _car_params(sc, b, sc.cars[cid], current if cid == "current" else cars_raw[cid], hows)
    return sc


def _rent_params(sc: Scenario, b: _Builder, cid: str, t: dict, where: str):
    scope, pre = f"choice:{cid}", f"choice.{cid}."
    for a, r in RENT_PAIRS:
        if (a in t) != (r in t):
            raise ScenarioError(f"{where}: give both `{a}` and `{r}`")
    if not any(a in t for a, _ in RENT_PAIRS) and "transit_per_year" not in t:
        raise ScenarioError(f"{where}: give some usage: rental days, car-share hours or km, or transit_per_year")
    if "rental_km" in t and "rental_days" not in t:
        raise ScenarioError(f"{where}: rental_km needs rental_days and rental_daily_rate")
    if "rental_days" in t and "rental_km" not in t:
        raise ScenarioError(f"{where}: give rental_km, the km a year driven in rentals (you pay the fuel; 0 if none)")
    for k in sorted(RENT_KEYS - {"rental_fuel_l100"}):
        if k in t:
            b.user(pre + k, scope, t[k], f"{where} {k}", D.BANDS["usage"] if k in USAGE_KEYS else None)
    cost = sum(sc.value(pre + a) * sc.value(pre + r) for a, r in RENT_PAIRS if pre + a in sc.params)
    cost += sc.value(pre + "transit_per_year") if pre + "transit_per_year" in sc.params else 0.0
    if cost <= 0:
        raise ScenarioError(f"{where}: this choice costs nothing a year; give the usage and rates it would take")
    if "rental_km" in t and sc.params[pre + "rental_km"].high > 0:
        if "rental_fuel_l100" in t:
            b.user(pre + "rental_fuel_l100", scope, t["rental_fuel_l100"], f"{where} rental_fuel_l100")
        else:
            b.default(pre + "rental_fuel_l100", scope, D.DEFAULTS["rental_fuel_l100"])
            sc.missing.append(f"a rental car's fuel use ({t['name']}: an estimate is used)")
    elif "rental_fuel_l100" in t:
        raise ScenarioError(f"{where}: rental_fuel_l100 needs rental_km above zero")


def _car(cid: str, t: dict, is_current: bool = False) -> Car:
    for k in ("make", "model", "year"):
        if k not in t:
            raise ScenarioError(f"{'[current]' if is_current else f'[cars.{cid}]'}: missing `{k}`")
    w = "[current]" if is_current else f"[cars.{cid}]"
    for k in ("make", "model"):
        if not isinstance(t[k], str):
            raise ScenarioError(f"{w}: `{k}` must be text")
    if "engine_l" in t and not _is_num(t["engine_l"]):
        raise ScenarioError(f"{w}: `engine_l` must be a number, e.g. 2.4")
    if "transmission" in t and not isinstance(t["transmission"], str):
        raise ScenarioError(f"{w}: `transmission` must be text, e.g. 'A' or 'M'")
    seller = t.get("seller", "dealer")
    if seller not in ("dealer", "private"):
        raise ScenarioError(f"[cars.{cid}]: seller must be 'dealer' or 'private'")
    where = "[current]" if is_current else f"[cars.{cid}]"
    year = _whole(t, "year", where, 1950, 2100)
    return Car(cid, str(t["make"]), str(t["model"]), year,
               _money(t, "price", where) if "price" in t else None, seller,
               _money(t, "tax", where) if "tax" in t else None, is_current)


def _car_params(sc: Scenario, b: _Builder, car: Car, t: dict, hows: set):
    scope, pre = f"car:{car.id}", f"car.{car.id}."
    where = "[current]" if car.is_current else f"[cars.{car.id}]"
    age_now = max(sc.as_of_year - car.year, 0)
    # fuel
    if "fuel_l100" in t:
        b.user(pre + "l100", scope, t["fuel_l100"], where + " fuel_l100")
    else:
        try:
            hit = fuel.lookup(car.make, car.model, car.year, t.get("engine_l"), t.get("transmission"))
        except fuel.FuelLookupError as e:
            raise ScenarioError(f"{where}: {e}") from None
        b.add(Param(pre + "l100", scope, hit["l100"], hit["low"], hit["high"], "cited", hit["source"],
                    "thirstier cars look worse than they are",
                    "the range of the versions matched" if hit["low"] != hit["high"] else ""))
        if len(hit["rows"]) > 1:
            sc.notes.append(f"{car.label} fuel: mean of {len(hit['rows'])} versions ({'; '.join(hit['rows'])}); "
                            "give engine_l or transmission, or fuel_l100, to pick yours")
    # value today: the current car's sale value, else the price
    if car.is_current:
        if "sale_value" in t:
            b.user(pre + "sale_value", scope, t["sale_value"], where + " sale_value", D.BANDS["sale_value"])
        else:
            raise ScenarioError("[current]: give `sale_value` (what you would get selling it today); "
                                "the engine has no free source for used-car prices")
        value_now = sc.value(pre + "sale_value")
    else:
        value_now = car.price
    # insurance
    if "insurance" in t:
        b.user(pre + "insurance", scope, t["insurance"], where + " insurance")
    else:
        if value_now is None:
            raise ScenarioError(f"{where}: give `insurance` (a quote) or `price`")
        ib, ish = D.DEFAULTS["insurance_base"], D.DEFAULTS["insurance_value_share"]
        b.estimate(pre + "insurance", scope, ib.central + ish.central * value_now, D.BANDS["insurance"],
                   f"estimate: ${ib.central:,.0f} + {ish.central:.0%} of the car's value; a quote replaces it")
        sc.missing.append(f"an insurance quote for the {car.label} (an estimate is used)")
    # upkeep
    # upkeep: the person's own figure stays flat in real terms (its band covers change); an estimate
    # starts from the car's age and rises with each year of the horizon
    key = "repairs" if car.is_current else "upkeep"
    if key in t:
        b.user(pre + "upkeep", scope, t[key], f"{where} {key}", D.BANDS["upkeep_user"])
    else:
        what = "repairs" if car.is_current else "upkeep and repairs"
        sc.missing.append(f"what you spend (or expect) a year on {what} for the {car.label} (an estimate is used)")
        base, per = D.DEFAULTS["upkeep_base"], D.DEFAULTS["upkeep_per_age"]
        b.estimate(pre + "upkeep", scope, base.central + per.central * age_now, D.BANDS["upkeep_estimate"],
                   f"estimate: ${base.central:,.0f} + ${per.central:,.0f} per year of age, rising each year")
        b.default(pre + "upkeep_per_age", scope, D.DEFAULTS["upkeep_per_age"])
    # big-repair risk: any car older than 15 at some point in the horizon
    if age_now + sc.years - 1 > 15:
        b.default(pre + "big_repair_chance", scope, D.DEFAULTS["big_repair_chance"])
        b.default(pre + "big_repair_cost", scope, D.DEFAULTS["big_repair_cost"])
    # end value, for a car that is owned
    if hows - {"lease"}:
        if "end_value" in t:
            b.user(pre + "end_value", scope, t["end_value"], where + " end_value")
        else:
            band = D.BANDS["depreciation_rate"]
            c = _end_value(value_now, age_now, sc.years, 1.0)
            lo = _end_value(value_now, age_now, sc.years, band.high_mult)
            hi = _end_value(value_now, age_now, sc.years, band.low_mult)
            b.add(Param(pre + "end_value", scope, c, lo, hi, "estimate", D.DEPRECIATION_SOURCE,
                        band.if_too_high, band.source))
            sc.missing.append(f"a listing for the {car.make} {car.model} at {age_now + sc.years} years old "
                              f"(its end value is an estimate)")
