"""Every default the engine applies when the person gives no figure, with its source class and band.

One home for defaults: the engine reads them only from here, and `cde --print-sources` prints this table.
A default with no source class, no direction, or a band that does not bracket its own value is refused at
import time.

Source classes: "user" (the person's own figure), "cited" (a pinned public source), "estimate" (a labelled
judgment, with the direction it moves the verdict when too high).
"""

from dataclasses import dataclass

SOURCE_CLASSES = ("user", "cited", "estimate")


class DefaultError(Exception):
    pass


@dataclass(frozen=True)
class Default:
    key: str
    central: float
    low: float
    high: float
    source_class: str
    source: str
    if_too_high: str  # the direction it moves the verdict when the central is too high

    def __post_init__(self):
        if self.source_class not in SOURCE_CLASSES:
            raise DefaultError(f"{self.key}: unknown source class {self.source_class!r}")
        if not self.source.strip() or not self.if_too_high.strip():
            raise DefaultError(f"{self.key}: a default needs a source and a direction")
        if not (self.low <= self.central <= self.high):
            raise DefaultError(f"{self.key}: band {self.low}..{self.high} does not bracket {self.central}")


# Relative bands (multipliers) applied around a central figure, kept beside the absolute defaults.
@dataclass(frozen=True)
class Band:
    key: str
    low_mult: float
    high_mult: float
    source: str
    if_too_high: str

    def __post_init__(self):
        if not (0 <= self.low_mult <= 1 <= self.high_mult):
            raise DefaultError(f"{self.key}: band multipliers must bracket 1")
        if not self.source.strip() or not self.if_too_high.strip():
            raise DefaultError(f"{self.key}: a band needs a source and a direction")


DEFAULTS = {d.key: d for d in [
    Default("discount_rate", 0.02, 0.00, 0.04, "estimate",
            "judgment: what spare cash might earn after inflation; give your own (savings or mortgage rate "
            "less inflation)",
            "paying later (loan, lease) looks worse than it is"),
    Default("inflation", 0.02, 0.01, 0.03, "cited",
            "Bank of Canada and Government of Canada, joint statement renewing the monetary policy framework, "
            "2026-11-05 (to 2031-12-31): 'The inflation target will continue to be 2%, the midpoint of the 1% to "
            "3% inflation-control range' - https://www.bankofcanada.ca/2026/11/joint-statement-of-the-government-"
            "of-canada-and-the-bank-of-canada-on-the-renewal-of-the-monetary-policy-framework-2026/ (read "
            "2026-12-09). The band is that control range; actual inflation can leave it",
            "fixed contract payments look dearer than they are"),
    Default("big_repair_chance", 0.10, 0.05, 0.20, "estimate",
            "judgment: yearly chance of one large repair on a car older than 15 years",
            "keeping an old car looks worse than it is"),
    Default("big_repair_cost", 3000.0, 3000.0, 3000.0, "estimate",
            "judgment: cost of one large repair (engine, transmission, suspension)",
            "keeping an old car looks worse than it is"),
    Default("upkeep_base", 500.0, 500.0, 500.0, "estimate",
            "judgment: yearly upkeep and repairs of a new car (tires, brakes, service)",
            "cars look dearer to run than they are"),
    Default("upkeep_per_age", 100.0, 50.0, 200.0, "estimate",
            "judgment: how much yearly upkeep rises with each year of age",
            "older cars look worse than they are"),
    Default("rental_fuel_l100", 8.0, 6.5, 10.0, "estimate",
            "judgment: fuel use of a typical rental car, small to mid-size",
            "renting looks dearer than it is"),
    Default("insurance_base", 900.0, 900.0, 900.0, "estimate",
            "judgment: yearly insurance floor; ask for a quote instead",
            "every car looks dearer; the gap is set by the value term"),
    Default("insurance_value_share", 0.03, 0.03, 0.03, "estimate",
            "judgment: yearly insurance rises by this share of the car's value; ask for a quote instead",
            "newer, dearer cars look worse than they are"),
]}

BANDS = {b.key: b for b in [
    Band("fuel_price", 0.80, 1.20, "judgment: pump prices move about this much over a few years",
         "thirstier cars look worse than they are"),
    Band("insurance", 0.70, 1.40, "judgment, around an estimated premium (a quote has no band)",
         "newer, dearer cars look worse than they are"),
    Band("upkeep_estimate", 0.60, 1.60, "judgment, around an estimated upkeep figure",
         "the car looks dearer to run than it is"),
    Band("upkeep_user", 0.50, 1.50, "judgment: next years' repairs can differ from past bills",
         "that car looks dearer to run than it is"),
    Band("depreciation_rate", 0.75, 1.25, "judgment, around the estimated yearly loss of value",
         "the newer the car, the worse it looks"),
    Band("usage", 0.60, 1.50, "judgment: how much you will rent, share or ride is hard to know ahead",
         "the no-car choice looks dearer than it is"),
    Band("sale_value", 0.70, 1.30, "judgment: what a buyer actually pays can differ from an asking price",
         "replacing the current car looks better than it is"),
]}


def depreciation_rate(age: int) -> float:
    """Estimated share of value lost in the year a car goes from `age` to `age + 1` (estimate, see BANDS)."""
    if age < 1:
        return 0.20
    if age < 5:
        return 0.15
    if age < 10:
        return 0.10
    return 0.07


DEPRECIATION_SOURCE = ("estimate: judgment curve, 20% in year 1, 15% years 2-5, 10% years 6-10, 7% after; "
                       "no free Canadian resale feed is known; give your own listing for the same model at "
                       "the end age")

LEFT_OUT_EQUAL = ["registration", "driver's licence", "parking"]  # when every choice owns or leases a car
LEFT_OUT_EQUAL_WITH_RENT = ["driver's licence"]

NOT_PRICED = [
    "safety: an older car lacks modern crash protection and driver aids, a real reason and not looks",
    "a breakdown day (time, towing, a missed shift)",
    "comfort, and what a newer car's features are worth to you",
    "time spent shopping, at the dealer and at the garage",
]

NOT_PRICED_KEEP = [
    "the old car wearing out and being replaced partway through the horizon (only its big-repair risk is priced)",
]

NOT_PRICED_RENT = [
    "renting or sharing: whether a car is there when you need it, and the time to get to one",
]
