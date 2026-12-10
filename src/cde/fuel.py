"""Fuel use by make, model and year, from Natural Resources Canada's pinned ratings (cited)."""

import csv
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from statistics import mean

DATA = Path(__file__).parent / "data" / "nrcan"


class FuelLookupError(Exception):
    pass


def sources() -> dict:
    return json.loads((DATA / "SOURCES.json").read_text())


@lru_cache(maxsize=1)
def _rows() -> tuple:
    meta = sources()
    rows = []
    for f in meta["files"]:
        raw = (DATA / f["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != f["sha256"]:
            raise FuelLookupError(f"pinned file {f['file']} does not match its recorded checksum")
        for r in csv.DictReader(raw.decode(f["encoding"]).splitlines()):
            try:
                rows.append({
                    "year": int(r["Model year"]), "make": r["Make"].strip(), "model": r["Model"].strip(),
                    "engine_l": float(r["Engine size (L)"]), "transmission": r["Transmission"].strip(),
                    "combined_l100": float(r["Combined (L/100 km)"]), "file": f["file"],
                })
            except (ValueError, KeyError):
                continue
    return tuple(rows)


def lookup(make: str, model: str, year: int, engine_l: float | None = None,
           transmission: str | None = None) -> dict:
    """Combined L/100 km for the matching rows. An exact model name wins; with none, every model whose name
    starts with it ("Civic" matches "Civic Sedan" and "Civic Hatchback"); engine size and transmission prefix ("A", "M",
    "AV") narrow it. Several rows left: their mean, with every row reported."""
    mk, md = make.strip().lower(), model.strip().lower()
    same = [r for r in _rows() if r["year"] == year and r["make"].lower() == mk]
    hits = [r for r in same if r["model"].lower() == md]
    if not hits:  # no exact model name: every version whose name starts with it
        hits = [r for r in same if r["model"].lower().startswith(md)]
    if engine_l is not None:
        hits = [r for r in hits if abs(r["engine_l"] - engine_l) < 0.05]
    if transmission:
        hits = [r for r in hits if r["transmission"].upper().startswith(transmission.upper())]
    if not hits:
        raise FuelLookupError(f"no rating for {year} {make} {model}"
                              + (f" {engine_l} L" if engine_l else "") + (f" {transmission}" if transmission else "")
                              + "; give fuel_l100 yourself")
    vals = [r["combined_l100"] for r in hits]
    return {
        "l100": round(mean(vals), 2), "low": min(vals), "high": max(vals),
        "rows": [f"{r['year']} {r['make']} {r['model']} {r['engine_l']} L {r['transmission']}: "
                 f"{r['combined_l100']}" for r in hits],
        "source": f"Natural Resources Canada fuel consumption ratings ({hits[0]['file']}, retrieved "
                  f"{sources()['retrieved_on']}), combined rating"
                  + (f", mean of {len(hits)} versions" if len(hits) > 1 else ""),
    }
