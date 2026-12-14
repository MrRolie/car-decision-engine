"""Engine checks against hand calculations and independent closed forms (not against the engine itself)."""

import json
import tomllib
import subprocess
import sys
from pathlib import Path

import pytest

from cde import defaults as D
from cde import fuel, report, scenario, tax
from cde.engine import central_values, evaluate_choice, loan_payment

ROOT = Path(__file__).resolve().parents[1]
QC = tax.GST + tax.QST  # 0.14975


def base(**over):
    raw = {
        "years": 1, "km_per_year": 12000, "fuel_price": 1.5, "province": "QC", "as_of_year": 2026,
        "discount_rate": 0.0, "inflation": 0.0,
        "current": {"make": "Honda", "model": "Accord", "year": 2024, "fuel_l100": 10, "insurance": 1200,
                    "repairs": 600, "sale_value": 10000, "end_value": 9000},
        "cars": {"b": {"make": "Honda", "model": "Civic", "year": 2026, "price": 20000, "fuel_l100": 5,
                       "insurance": 1500, "upkeep": 300, "end_value": 17000}},
        "choices": [{"name": "Buy cash", "car": "b", "how": "cash"}],
    }
    raw.update(over)
    return raw


def res(raw):
    sc = scenario.build(raw)
    v = central_values(sc)
    return sc, {ch.name: evaluate_choice(sc, ch, v) for ch in sc.choices}


def line(r, name):
    return next(x["pv"] for x in r["lines"] if x["line"].startswith(name))


def test_keep_and_cash_by_hand():
    _, r = res(base())
    keep = r["Keep the 2024 Honda Accord"]
    # fuel 12000 km * 10 L/100 * 1.5 = 1800; insurance 1200; repairs 600 (year 0: no age rise); end -9000
    assert keep["total"] == pytest.approx(1800 + 1200 + 600 - 9000)
    cash = r["Buy cash"]
    # -10000 sale + 20000 + tax + 12000*5/100*1.5 + 1500 + 300 - 17000
    assert cash["total"] == pytest.approx(-10000 + 20000 + 20000 * QC + 900 + 1500 + 300 - 17000)
    assert cash["cash_out"]["day_one"] == pytest.approx(20000 * (1 + QC) - 10000)
    assert keep["cash_out"]["day_one"] == 0


def test_loan_at_zero_rates_financing_is_the_contract_interest():
    raw = base(choices=[{"name": "Loan", "car": "b", "how": "loan", "down": 3000, "loan_rate": 0.06,
                         "loan_months": 12}])
    _, r = res(raw)
    loan = r["Loan"]
    financed = 20000 * (1 + QC) - 3000
    # independent amortization: monthly rate 0.005, 12 payments
    q = 0.005
    pay = financed * q / (1 - (1 + q) ** -12)
    assert loan["debt"]["payment_on_contract"] == pytest.approx(pay, abs=0.01)
    assert line(loan, "financing") == pytest.approx(pay * 12 - financed)
    assert loan["debt"]["interest_on_contract"] == pytest.approx(pay * 12 - financed, abs=0.01)
    assert loan["cash_out"]["day_one"] == pytest.approx(3000 - 10000)


def test_loan_present_value_matches_the_nominal_annuity_closed_form():
    d, i = 0.03, 0.025
    raw = base(years=5, discount_rate=d, inflation=i,
               choices=[{"name": "Loan", "car": "b", "how": "loan", "down": 2000, "loan_rate": 0.0649,
                         "loan_months": 60}])
    raw["current"]["end_value"] = 5000
    _, r = res(raw)
    financed = 20000 * (1 + QC) - 2000
    pay = loan_payment(financed, 0.0649, 60)
    q = ((1 + d) * (1 + i)) ** (1 / 12) - 1  # nominal monthly discount rate
    pv = pay * (1 - (1 + q) ** -60) / q
    assert line(r["Loan"], "financing") == pytest.approx(pv - financed, abs=0.01)


def test_loan_longer_than_horizon_counts_the_unpaid_balance():
    raw = base(years=1, choices=[{"name": "Loan", "car": "b", "how": "loan", "down": 0, "loan_rate": 0.12,
                                  "loan_months": 24}])
    _, r = res(raw)
    financed = 20000 * (1 + QC)
    pay = loan_payment(financed, 0.12, 24)
    bal = financed
    for _ in range(12):  # amortize by hand
        bal = bal * 1.01 - pay
    assert r["Loan"]["debt"]["unpaid_at_end_of_horizon"] == pytest.approx(bal, abs=0.01)
    assert line(r["Loan"], "financing") == pytest.approx(pay * 12 + bal - financed, abs=0.01)


def test_quebec_tax_rules():
    t, _ = tax.purchase_tax("QC", 30000, "dealer", 5000)
    assert t == pytest.approx(25000 * QC)
    t, _ = tax.purchase_tax("QC", 10000, "private")
    assert t == pytest.approx(10000 * 0.09975)
    with pytest.raises(tax.TaxError):
        tax.purchase_tax("ON", 10000, "dealer")
    with pytest.raises(tax.TaxError):
        tax.purchase_tax("QC", 10000, "private", 2000)


def test_trade_in_lowers_the_tax_and_books_the_credit():
    raw = base(choices=[{"name": "Trade", "car": "b", "how": "cash", "current_car": "trade_in",
                         "trade_in_value": 8000}])  # the dealer's offer
    _, r = res(raw)
    tr = r["Trade"]
    assert line(tr, "sales tax") == pytest.approx(12000 * QC)
    assert line(tr, "trade-in credit") == pytest.approx(-8000)
    assert tr["cash_out"]["day_one"] == pytest.approx(20000 + 12000 * QC - 8000)


def test_lease_two_terms_taxes_added():
    raw = base(years=4, choices=[{"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 400,
                                  "lease_months": 24, "lease_at_signing": 1000, "lease_end_charges": 300,
                                  "lease_taxes_included": False}])
    raw["current"]["end_value"] = 5000
    _, r = res(raw)
    le = r["Lease"]
    k = 1 + QC
    assert line(le, "lease: payments") == pytest.approx(48 * 400 * k)
    assert line(le, "lease: paid at signing") == pytest.approx(2 * 1000 * k)
    assert line(le, "lease: end charges") == pytest.approx(2 * 300 * k)
    assert le["cash_out"]["day_one"] == pytest.approx(1000 * k - 10000)
    assert not any(x["line"].startswith("resale") for x in le["lines"])


def test_lease_term_must_divide_the_horizon():
    raw = base(years=5, choices=[{"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 400,
                                  "lease_months": 48, "lease_taxes_included": True}])
    with pytest.raises(scenario.ScenarioError, match="whole number"):
        scenario.build(raw)


def test_fuel_lookup_pinned_ratings():
    assert fuel.lookup("Honda", "Accord", 2003, 2.4, "A")["l100"] == 9.5
    hit = fuel.lookup("Honda", "Civic Sedan", 2026)
    assert hit["l100"] == pytest.approx((6.7 + 6.9) / 2)  # exact name: not the Hybrid or the Si
    with pytest.raises(fuel.FuelLookupError):
        fuel.lookup("Honda", "Nonexistent", 2003)


def test_schema_refuses_unknown_keys_and_missing_sale_value():
    with pytest.raises(scenario.ScenarioError, match="unknown"):
        scenario.build(base(colour="red"))
    raw = base()
    del raw["current"]["sale_value"]
    with pytest.raises(scenario.ScenarioError, match="sale_value"):
        scenario.build(raw)


def test_estimates_are_labelled_and_listed_as_missing():
    raw = base()
    del raw["cars"]["b"]["insurance"]
    del raw["cars"]["b"]["end_value"]
    sc = scenario.build(raw)
    assert sc.params["car.b.insurance"].source_class == "estimate"
    assert sc.params["car.b.insurance"].central == pytest.approx(900 + 0.03 * 20000)
    assert sc.params["car.b.end_value"].source_class == "estimate"
    assert sc.params["car.b.end_value"].central == pytest.approx(20000 * 0.80)  # year 1 loses 20%
    assert any("insurance quote" in m for m in sc.missing)


def test_defaults_registry_refuses_a_band_that_misses_its_value():
    with pytest.raises(D.DefaultError):
        D.Default("x", 5, 6, 7, "estimate", "s", "d")
    with pytest.raises(D.DefaultError):
        D.Default("x", 5, 4, 7, "made-up", "s", "d")


def test_worked_case_verdict_and_break_even_holds_when_plugged_back():
    sc = scenario.load(ROOT / "examples" / "keep-or-replace.toml")
    out = report.run(sc)
    ver = out["verdict"]
    # with the no-car choice in, going without edges keeping; the usage ranges make it too close to call
    assert ver["best"] == "No car: rent and car-share"
    assert ver["runner_up"] == "Keep the 2006 Toyota Corolla"
    assert ver["state"] == "too close to call"
    kb = ver["keep_break_even"]
    keep_ch = next(c for c in sc.choices if c.id == "keep")
    rival_ch = next(c for c in sc.choices if c.name == kb["against"])
    if kb["break_even"] is None:  # keeping loses even with no repairs: check exactly that
        v = {**central_values(sc), "car.current.upkeep": 0.0}
        assert evaluate_choice(sc, keep_ch, v)["total"] > evaluate_choice(sc, rival_ch, v)["total"]
        assert "even with no repairs" in kb["reading"]
    else:
        v = {**central_values(sc), "car.current.upkeep": kb["break_even"]}
        assert evaluate_choice(sc, keep_ch, v)["total"] == pytest.approx(
            evaluate_choice(sc, rival_ch, v)["total"], abs=1.0)


def test_close_case_is_too_close_to_call_and_names_the_deciding_input():
    raw = base(years=3, discount_rate=0.02, inflation=0.02)
    raw["cars"]["b"]["end_value"] = 15000
    raw["cars"]["b2"] = {"make": "Honda", "model": "Civic", "year": 2025, "price": 18500, "fuel_l100": 5,
                         "insurance": 1500, "upkeep": 300}  # end value: an estimate with a band
    raw["choices"] = [{"name": "A", "car": "b", "how": "cash"}, {"name": "B", "car": "b2", "how": "cash"}]
    del raw["current"]
    sc = scenario.build(raw)
    out = report.run(sc)
    assert out["verdict"]["state"] == "too close to call"
    # no single input flips it here; the combination does, so the answer ranks what moves the gap most
    drivers = out["verdict"]["failures"][0]["decided_by"]
    assert drivers[0]["key"] == "car.b2.end_value"
    assert drivers == sorted(drivers, key=lambda x: -x["narrows_gap_per_year_by"])


def test_shared_car_inputs_never_set_a_loan_against_a_lease_on_the_same_car():
    raw = base(years=2)
    del raw["current"]
    raw["cars"]["b"]["upkeep"] = [100, 300, 3000]  # wide range, same car on both choices
    raw["choices"] = [{"name": "Loan", "car": "b", "how": "loan", "down": 0, "loan_rate": 0.0, "loan_months": 24},
                      {"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 600, "lease_months": 24,
                       "lease_taxes_included": True}]
    out = report.run(scenario.build(raw))
    assert not any(f["key"] == "car.b.upkeep" for f in out["verdict"]["flips"])
    assert all("upkeep" not in str(f) for f in out["verdict"]["failures"])


def test_cli_json_and_schema():
    run = lambda *a: subprocess.run([sys.executable, "-m", "cde.cli", *a], capture_output=True, text=True,  # noqa: E731
                                    cwd=ROOT)
    p = run("run", "examples/keep-or-replace.toml", "--json")
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert {"verdict", "choices", "inputs", "missing", "not_priced"} <= set(out)
    assert all(ln["class"] in ("user", "cited", "estimate") for c in out["choices"] for ln in c["lines"])
    assert json.loads(run("--print-schema").stdout)["top"]["years"]["need"] == "required"
    assert run("run", "nope.toml").returncode == 2


# ---- review findings, 2026-12-09 (each failed before its fix) ----

def _keep_loses():
    raw = base(years=5, discount_rate=0.02, inflation=0.02)
    raw["current"].update({"year": 2004, "repairs": 4000, "end_value": 500, "sale_value": 2600})
    raw["cars"]["b"].update({"year": 2022, "price": 15000, "end_value": 9000})
    return raw


def test_keep_break_even_is_the_crossing_when_keeping_loses():
    sc = scenario.build(_keep_loses())
    out = report.run(sc)
    kb = out["verdict"]["keep_break_even"]
    assert out["verdict"]["best"] == "Buy cash"
    assert kb["break_even"] < 4000
    v = {**central_values(sc), "car.current.upkeep": kb["break_even"]}
    keep = evaluate_choice(sc, sc.choices[0], v)["total"]
    buy = evaluate_choice(sc, sc.choices[1], v)["total"]
    assert keep == pytest.approx(buy, abs=1.0)


def test_users_own_upkeep_stays_flat_and_keeps_its_class():
    raw = base(years=3)
    _, r = res(raw)
    keep = r["Keep the 2024 Honda Accord"]
    assert line(keep, "upkeep") == pytest.approx(3 * 600)
    assert next(x for x in keep["lines"] if x["line"].startswith("upkeep"))["class"] == "user"


def test_estimated_upkeep_rises_with_age_and_is_missing():
    raw = base(years=2)
    del raw["cars"]["b"]["upkeep"]
    sc, r = res(raw)
    step = D.DEFAULTS["upkeep_per_age"].central
    assert line(r["Buy cash"], "upkeep") == pytest.approx(500 + (500 + step))
    assert any("upkeep" in m and "Civic" in m for m in sc.missing)


def test_lease_must_say_whether_tax_is_included():
    raw = base(choices=[{"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 400, "lease_months": 12}])
    with pytest.raises(scenario.ScenarioError, match="lease_taxes_included"):
        scenario.build(raw)


def test_trade_in_needs_the_dealers_offer():
    raw = base(choices=[{"name": "Trade", "car": "b", "how": "cash", "current_car": "trade_in"}])
    with pytest.raises(scenario.ScenarioError, match="trade_in_value"):
        scenario.build(raw)


def test_a_band_corner_that_pays_off_the_loan_does_not_crash():
    raw = base(choices=[{"name": "Loan", "car": "b", "how": "loan", "down": 1000, "loan_rate": 0.05,
                         "loan_months": 12, "current_car": "trade_in", "trade_in_value": 15000}])
    raw["cars"]["b"]["price"] = 17000
    out = report.run(scenario.build(raw))
    assert out["verdict"]["state"] in ("clear", "too close to call")


def test_lease_resigning_and_end_charges_show_in_cash_out():
    raw = base(years=2, choices=[{"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 400,
                                  "lease_months": 12, "lease_at_signing": 3000, "lease_end_charges": 1000,
                                  "lease_taxes_included": True}])
    raw["current"]["end_value"] = 8000
    _, r = res(raw)
    lumps = r["Lease"]["cash_out"]["later_lump_sums"]
    assert {(x["month"], round(x["amount"])) for x in lumps} >= {(12, 3000), (12, 1000), (24, 1000)}
    txt = report.text(report.run(scenario.build(raw)))
    assert "2 leases" in txt


def test_estimate_is_never_called_your_figure():
    raw = base()
    del raw["current"]["repairs"]
    txt = report.text(report.run(scenario.build(raw)))
    assert "you gave" not in txt


@pytest.mark.parametrize("patch, match", [
    ({"discount_rate": 2}, "discount_rate"),
    ({"discount_rate": -1.5}, "discount_rate"),
    ({"inflation": 2}, "inflation"),
    ({"fuel_price": 160}, "fuel_price"),
    ({"km_per_year": -5}, "km_per_year"),
    ({"years": True}, "years"),
])
def test_validation_refuses_nonsense_top_level(patch, match):
    with pytest.raises(scenario.ScenarioError, match=match):
        scenario.build(base(**patch))


@pytest.mark.parametrize("choice, match", [
    ({"name": "X", "car": "b", "how": "lease", "lease_monthly": 400, "lease_months": 12,
      "lease_taxes_included": "false"}, "lease_taxes_included"),
    ({"name": "X", "car": "b", "how": "loan", "down": 0, "loan_rate": 0.05, "loan_months": 60.9}, "loan_months"),
    ({"name": "X", "car": "b", "how": "cash", "current_car": "none"}, "current_car"),
    ({"name": "X", "car": "b", "how": "cash", "loan_rate": 0.05}, "loan_rate"),
    ({"name": "X", "car": "b", "how": "loan", "down": -500, "loan_rate": 0.05, "loan_months": 12}, "down"),
    ({"name": "X", "car": "b", "how": "lease", "lease_monthly": -400, "lease_months": 12,
      "lease_taxes_included": True}, "lease_monthly"),
])
def test_validation_refuses_nonsense_choices(choice, match):
    with pytest.raises(scenario.ScenarioError, match=match):
        scenario.build(base(choices=[choice]))


@pytest.mark.parametrize("field, val", [("price", -20000), ("insurance", -1), ("end_value", -5)])
def test_validation_refuses_negative_car_figures(field, val):
    raw = base()
    raw["cars"]["b"][field] = val
    with pytest.raises(scenario.ScenarioError, match=field):
        scenario.build(raw)


def test_engine_added_lease_tax_is_not_labelled_user():
    raw = base(choices=[{"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 400, "lease_months": 12,
                         "lease_taxes_included": False}])
    _, r = res(raw)
    assert next(x for x in r["Lease"]["lines"] if x["line"] == "lease: payments")["class"] == "cited"


def test_fuel_mean_of_versions_carries_their_range():
    raw = base()
    raw["cars"]["b"].update({"model": "Civic Sedan", "year": 2026})
    del raw["cars"]["b"]["fuel_l100"]
    sc = scenario.build(raw)
    p = sc.params["car.b.l100"]
    assert (p.low, p.high) == (6.7, 6.9)


# ---- renting and car-sharing (no car owned) ----

def _rent(**fields):
    ch = {"name": "Rent", "how": "rent", **fields}
    return base(choices=[ch])


def test_rent_by_hand():
    raw = _rent(rental_days=10, rental_daily_rate=80, rental_km=1000, rental_fuel_l100=8,
                share_hours=50, share_hourly_rate=10, share_km=400, share_per_km=0.4, transit_per_year=900)
    _, r = res(raw)
    rent = r["Rent"]
    fuel = 1000 * 8 / 100 * 1.5
    assert rent["total"] == pytest.approx(-10000 + 800 + fuel + 500 + 160 + 900)
    assert rent["cash_out"]["day_one"] == pytest.approx(-10000)
    assert rent["debt"] is None
    assert not any("resale" in x["line"] for x in rent["lines"])


def test_rent_without_rental_fuel_rate_uses_a_labelled_estimate():
    sc = scenario.build(_rent(rental_days=10, rental_daily_rate=80, rental_km=1000))
    p = next(p for k, p in sc.params.items() if k.endswith("rental_fuel_l100"))
    assert p.source_class == "estimate" and p.central == 8.0
    assert any("rental" in m for m in sc.missing)


def test_rent_needs_some_usage_and_refuses_car_keys():
    with pytest.raises(scenario.ScenarioError, match="usage"):
        scenario.build(_rent())
    with pytest.raises(scenario.ScenarioError, match="car"):
        scenario.build(_rent(car="b", transit_per_year=500))
    with pytest.raises(scenario.ScenarioError, match="rental_days"):
        scenario.build(base(choices=[{"name": "X", "car": "b", "how": "cash", "rental_days": 5}]))


def test_rent_usage_range_drives_the_verdict():
    raw = _rent(share_hours=[50, 150, 600], share_hourly_rate=10, transit_per_year=600)
    raw["years"] = 3
    out = report.run(scenario.build(raw))
    v = out["verdict"]
    # by hand: rent = -10000 + 3*(150*10 + 600) = -3700; keep = 3*(1800+1200+600) - 9000 = 1800
    assert v["best"] == "Rent" and v["gap_per_year"] == pytest.approx(5500 / 3)
    assert v["state"] == "too close to call"
    flip = next(f for f in v["flips"] if f["key"].endswith("share_hours"))
    assert flip["break_even"] == pytest.approx(150 + 5500 / (3 * 10), abs=0.01)


def test_worked_case_without_the_no_car_choice_is_clear_for_keeping():
    import tomllib
    raw = tomllib.loads((ROOT / "examples" / "keep-or-replace.toml").read_text())
    raw["choices"] = [c for c in raw["choices"] if c["how"] != "rent"]
    sc = scenario.build(raw)
    ver = report.run(sc)["verdict"]
    assert ver["best"] == "Keep the 2006 Toyota Corolla" and ver["state"] == "clear"
    kb = ver["keep_break_even"]
    v = {**central_values(sc), "car.current.upkeep": kb["break_even"]}
    keep = evaluate_choice(sc, sc.choices[0], v)["total"]
    rival = evaluate_choice(sc, next(c for c in sc.choices if c.name == kb["against"]), v)["total"]
    assert keep == pytest.approx(rival, abs=1.0)


def test_readme_figures_match_the_engine():
    """The README quotes the worked example; this fails when the engine and the page disagree."""
    import tomllib
    readme = (ROOT / "README.md").read_text()
    out = report.run(scenario.load(ROOT / "examples" / "keep-or-replace.toml"))
    for c in out["choices"]:
        assert f"${c['per_year']:,.0f}" in readme, c["name"]
    assert f"${out['verdict']['gap_per_year']:,.0f} a year apart" in readme
    assert out["verdict"]["state"] in readme
    story = (ROOT / "docs" / "story" / "STORY.md").read_text()
    raw = tomllib.loads((ROOT / "examples" / "keep-or-replace.toml").read_text())
    raw["choices"] = [c for c in raw["choices"] if c["how"] != "rent"]
    kb = report.run(scenario.build(raw))["verdict"]["keep_break_even"]
    assert f"${kb['break_even']:,.0f} a year" in story  # regenerate with scripts/story.py if this fails


# ---- review round 2, 2026-12-09 (each failed before its fix) ----

def test_registration_and_parking_are_counted_for_owned_cars_only():
    raw = base(registration_per_year=300, parking_per_year=600,
               choices=[{"name": "Buy cash", "car": "b", "how": "cash"},
                        {"name": "Rent", "how": "rent", "transit_per_year": 1000}])
    _, r = res(raw)
    keep = r["Keep the 2024 Honda Accord"]
    assert line(keep, "registration") == pytest.approx(300)
    assert line(keep, "parking") == pytest.approx(600)
    assert not any(x["line"] in ("registration", "parking") for x in r["Rent"]["lines"])


def test_with_a_rent_choice_registration_and_parking_are_never_called_equal():
    raw = base(choices=[{"name": "Rent", "how": "rent", "transit_per_year": 1000}])
    sc = scenario.build(raw)
    out = report.run(sc)
    assert "registration" not in " ".join(out["left_out_as_equal"])
    assert "parking" not in " ".join(out["left_out_as_equal"])
    assert any("registration" in m for m in out["missing"]) and any("parking" in m for m in out["missing"])


def test_rental_days_need_rental_km():
    with pytest.raises(scenario.ScenarioError, match="rental_km"):
        scenario.build(_rent(rental_days=30, rental_daily_rate=70))


def test_report_keeps_later_lump_sums():
    raw = base(years=2, choices=[{"name": "Lease", "car": "b", "how": "lease", "lease_monthly": 400,
                                  "lease_months": 12, "lease_at_signing": 3000, "lease_taxes_included": True}])
    raw["current"]["end_value"] = 8000
    out = report.run(scenario.build(raw))
    lease = next(c for c in out["choices"] if c["name"] == "Lease")
    assert [round(x["amount"]) for x in lease["cash_out"]["later_lump_sums"]] == [3000]
    assert "Later cash out, month 12" in report.text(out)


def test_rests_on_names_estimates_behind_every_failing_rival():
    out = report.run(scenario.load(ROOT / "examples" / "keep-or-replace.toml"))
    rests = " ".join(out["verdict"]["rests_on_estimates"])
    failing = {f["rival"] for f in out["verdict"]["failures"]}
    if "Used 2022 Civic, cash" in failing:
        assert "2022 Honda Civic" in rests


def test_province_is_required():
    raw = base()
    del raw["province"]
    with pytest.raises(scenario.ScenarioError, match="province"):
        scenario.build(raw)


def test_single_usage_figure_gets_an_estimate_band():
    sc = scenario.build(_rent(share_hours=100, share_hourly_rate=10))
    p = next(p for k, p in sc.params.items() if k.endswith("share_hours"))
    assert p.low < 100 < p.high and p.band_source


def test_rent_that_costs_nothing_is_refused():
    with pytest.raises(scenario.ScenarioError, match="nothing"):
        scenario.build(_rent(transit_per_year=0))


def test_km_not_required_when_no_car_is_driven():
    raw = base(choices=[{"name": "Rent", "how": "rent", "transit_per_year": 900},
                        {"name": "Rent more", "how": "rent", "transit_per_year": 1500}])
    del raw["current"], raw["km_per_year"]
    report.run(scenario.build(raw))


def test_break_even_below_now_reads_as_below():
    out = report.run(scenario.load(ROOT / "examples" / "keep-or-replace.toml"))
    txt = report.text(out)
    assert "wins past" not in txt
    assert "if it falls below" in txt or "if it rises above" in txt


@pytest.mark.parametrize("mutate, match", [
    (lambda r: r["current"].update(engine_l="2.4"), "engine_l"),
    (lambda r: r["current"].update(transmission=1), "transmission"),
    (lambda r: r.update(choices={"name": "x"}), "choices"),
])
def test_wrong_types_give_a_message_not_a_traceback(mutate, match):
    raw = base()
    mutate(raw)
    with pytest.raises(scenario.ScenarioError, match=match):
        scenario.build(raw)


def test_no_n_a_dollars_in_text():
    raw = _keep_loses()
    raw["current"]["repairs"] = 0
    raw["current"]["end_value"] = 0
    raw["cars"]["b"]["end_value"] = 15000
    txt = report.text(report.run(scenario.build(raw)))
    assert "n/a a year" not in txt


# ---- review round 3, 2026-12-09 (each failed before its fix) ----

def test_counted_costs_are_never_called_left_out():
    out = report.run(scenario.build(base(registration_per_year=300, parking_per_year=500)))
    left = " ".join(out["left_out_as_equal"])
    assert "registration" not in left and "parking" not in left


def test_keep_names_the_old_car_wearing_out_as_not_priced():
    out = report.run(scenario.build(base()))
    assert any("wearing out" in n for n in out["not_priced"])


def test_rent_only_scenario_does_not_ask_for_registration():
    raw = base(choices=[{"name": "Rent", "how": "rent", "transit_per_year": 900}])
    del raw["current"], raw["km_per_year"]
    sc = scenario.build(raw)
    assert not any("registration" in m for m in sc.missing)


def test_zero_rental_km_adds_no_fuel_estimate():
    sc = scenario.build(_rent(rental_days=5, rental_daily_rate=70, rental_km=0))
    assert not any(k.endswith("rental_fuel_l100") for k in sc.params)
    assert not any("fuel use" in m for m in sc.missing)


@pytest.mark.parametrize("mutate, match", [
    (lambda r: r.update(as_of_year=[1, 2, 3]), "as_of_year"),
    (lambda r: r.update(as_of_year="x"), "as_of_year"),
    (lambda r: r.update(as_of_year=2026.7), "as_of_year"),
    (lambda r: r.update(choices=[{"name": ["x"], "car": "b", "how": "cash"}]), "name"),
    (lambda r: r.update(choices=[{"name": "x", "car": ["b"], "how": "cash"}]), "car"),
])
def test_more_wrong_types_give_messages(mutate, match):
    raw = base()
    mutate(raw)
    with pytest.raises(scenario.ScenarioError, match=match):
        scenario.build(raw)


def test_text_has_no_scientific_notation_or_raw_keys():
    raw = base(years=5, registration_per_year=300, parking_per_year=[0, 300, 900], km_per_year=15000)
    raw["choices"] = [{"name": "Loan", "car": "b", "how": "loan", "down": 0, "loan_rate": 0.07, "loan_months": 84}]
    out = report.run(scenario.build(raw))
    txt = report.text(out)
    assert "e+0" not in txt and "shared." not in txt
    assert "today's dollars" in next(ln for ln in txt.splitlines() if "Still owed" in ln)


# ---- what the money saved grows to (his card 2026-12-10) ----

def test_savings_invested_grow_at_the_discount_rate():
    # Two cars identical but for price: the dearer one costs the price gap plus its tax on day one, nothing else.
    # Investing that day-one difference for the whole horizon at the discount rate is the independent answer.
    raw = base(years=2, discount_rate=0.03)
    raw["cars"]["c"] = {**raw["cars"]["b"], "price": 23000}
    raw["choices"].append({"name": "Buy dearer", "car": "c", "how": "cash"})
    out = report.run(scenario.build(raw))
    rows = {r["choice"]: r["savings_invested_at_end"] for r in out["yearly_difference"]}
    assert rows["Buy dearer"] - rows["Buy cash"] == pytest.approx(3000 * (1 + QC) * 1.03 ** 2, abs=0.01)
    assert min(rows.values()) == 0.0  # the cheapest choice is the baseline
    txt = report.text(out)
    assert "by the end of year 2 if set aside" in txt
    assert "invest" not in txt and "earns" not in txt  # a real rate the comparison uses, not a promised return


def test_readme_savings_figure_matches_the_example():
    readme = (ROOT / "README.md").read_text()
    out = report.run(scenario.build(tomllib.loads((ROOT / "examples" / "keep-or-replace.toml").read_text())))
    by = {c["how"]: c for c in out["choices"]}
    grow = (by["loan"]["total"] - by["keep"]["total"]) * (1 + out["discount_rate"]) ** out["years"]
    assert f"about ${round(grow, -3):,.0f} after five years" in readme


# ---- year by year (the showcase's line chart, 2026-12-13) ----

def test_spent_so_far_by_year_hand_calc():
    # Discount and inflation 0: the kept car spends fuel 1,800 + insurance 1,200 + repairs 600 a year; its value
    # at the end (9,000) comes back only at the end of the horizon.
    raw = base(years=2)
    out = report.run(scenario.build(raw))
    keep = next(c for c in out["choices"] if c["how"] == "keep")
    assert keep["spent_so_far_by_year"] == pytest.approx([0, 3600, 7200 - 9000], abs=0.01)
    assert keep["spent_so_far_by_year"][-1] == pytest.approx(keep["total"], abs=0.01)


def test_set_aside_by_year_grows_a_day_one_gap():
    # Two cars identical but for price: the whole gap is paid on day one, so the set-aside balance is that gap
    # grown at the real rate, year by year.
    raw = base(years=2, discount_rate=0.03)
    raw["cars"]["c"] = {**raw["cars"]["b"], "price": 23000}
    raw["choices"].append({"name": "Buy dearer", "car": "c", "how": "cash"})
    out = report.run(scenario.build(raw))
    rows = {r["choice"]: r["set_aside_by_year"] for r in out["yearly_difference"]}
    gap = 3000 * (1 + QC)
    diff = [a - b for a, b in zip(rows["Buy dearer"], rows["Buy cash"])]
    assert diff == pytest.approx([gap, gap * 1.03, gap * 1.03 ** 2], abs=0.01)
    assert rows["Buy dearer"][-1] == pytest.approx(
        next(r for r in out["yearly_difference"] if r["choice"] == "Buy dearer")["savings_invested_at_end"], abs=0.01)


def test_by_year_flag_prints_the_table():
    r = subprocess.run([sys.executable, "-m", "cde.cli", "run", str(ROOT / "examples" / "keep-or-replace.toml"),
                        "--by-year"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "Spent so far, end of each year" in r.stdout and "$45,186" in r.stdout and "$50,093" in r.stdout
