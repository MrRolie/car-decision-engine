"""cde: keep the car, buy used, buy new or lease, compared on your own numbers."""

import argparse
import json
import os
import sys

from . import defaults as D
from . import fuel, report, scenario, tax


def _schema() -> dict:
    out = {}
    for section, keys in scenario.SCHEMA.items():
        out[section] = {k: ({"_doc": v} if k == "_doc" else {"type": v[0], "need": v[1], "doc": v[2]})
                        for k, v in keys.items()}
        out[section] = {k: (v["_doc"] if k == "_doc" else v) for k, v in out[section].items()}
    out["_rules"] = ["unknown keys are refused", "figures marked 'number or [low, central, high]' may be given as a range; prices and contract terms may not",
                     "'asked' keys: give them; if left out, an estimate stands in and is listed as missing"]
    return out


def _sources() -> dict:
    return {
        "defaults": [vars(d) for d in D.DEFAULTS.values()],
        "bands": [vars(b) for b in D.BANDS.values()],
        "depreciation": D.DEPRECIATION_SOURCE,
        "fuel_data": fuel.sources(),
        "tax_quebec": {k: {"rule": v[0], "url": v[1]} for k, v in tax.CITATIONS.items()},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cde", description=__doc__)
    ap.add_argument("--print-schema", action="store_true", help="the scenario file's keys")
    ap.add_argument("--print-sources", action="store_true", help="every default, band and pinned source")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="compare the choices in a scenario file")
    r.add_argument("scenario")
    r.add_argument("--json", action="store_true")
    r.add_argument("--by-year", action="store_true", help="also print what each choice has spent by each year end")
    f = sub.add_parser("fuel", help="look up a car's federal fuel rating")
    f.add_argument("make")
    f.add_argument("model")
    f.add_argument("year", type=int)
    f.add_argument("--engine-l", type=float)
    f.add_argument("--transmission")
    a = ap.parse_args(argv)

    if a.print_schema:
        print(json.dumps(_schema(), indent=1))
        return 0
    if a.print_sources:
        print(json.dumps(_sources(), indent=1))
        return 0
    if a.cmd == "fuel":
        try:
            print(json.dumps(fuel.lookup(a.make, a.model, a.year, a.engine_l, a.transmission), indent=1))
        except fuel.FuelLookupError as e:
            print(f"cde: {e}", file=sys.stderr)
            return 2
        return 0
    if a.cmd == "run":
        try:
            sc = scenario.load(a.scenario)
            out = report.run(sc)
        except (scenario.ScenarioError, tax.TaxError, ValueError, OSError) as e:
            print(f"cde: {e}", file=sys.stderr)
            return 2
        try:
            print(json.dumps(out, indent=1) if a.json else report.text(out, by_year=a.by_year))
            sys.stdout.flush()
        except BrokenPipeError:  # output piped into head or similar: stop quietly
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
