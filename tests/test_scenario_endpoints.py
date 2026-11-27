"""Scenario Studio Stage S5: vegetation cover (cover_temporary_change/1) and soil concentration (concentration_first_order/1).

Expected values are worked out by hand here (1 January dates are whole decimal years). These are software tests of explicit
hypothetical arithmetic: neither equation is a recovery forecast, a chemical fate model or a demonstrated treatment effect.
All workspaces are labelled synthetic test fixtures.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import (cover as CV, editor as ED, equations as EQ, retreat as RT,
                                                       workspace as WS)

ROOT = Path(__file__).resolve().parents[1]
GRAND_BAY = ROOT / "examples" / "scenario_studio" / "grand_bay_three_hypothetical_points.json"
TODAY = dt.date(2026, 5, 1)                                  # new scenarios start 2026-01-01 and end 2036-01-01


def base(n_points=1):
    d = ED.blank("Test shore", 10.0, 20.0, token="t", today=TODAY)
    pids = [ED.add_point(d, f"P{i}", 10.0 + i / 100, 20.0, "salt_marsh") for i in range(1, n_points + 1)]
    return d, pids


def cover_ws(c0s=(40.0,), peaks=None, dates=("2027-01-01", "2029-01-01", "2031-01-01"), cadence="annual"):
    d, pids = base(len(c0s))
    sid = ED.add_scenario(d, "Cover", endpoint=EQ.COVER_ENDPOINT)
    ED.set_scenario_field(d, sid, "cadence", cadence)
    for pid, c0 in zip(pids, c0s):
        ED.set_input(d, sid, "initial", pid, "initial_cover", value=c0)
    if peaks is not None:
        ED.set_intervention(d, sid, True)
        for f, v in zip(("start_date", "peak_date", "end_date"), dates):
            ED.set_intervention_field(d, sid, f, v)
        for pid, pk in zip(pids, peaks):
            ED.set_input(d, sid, "intervention", pid, "peak_change", value=pk)
    ED.remove_scenario(d, "sc-1")                            # the blank workspace's empty retreat scenario
    return d, sid, pids


def chem_ws(c0=100.0, bg=20.0, half_life=2.0, decay="first_order_half_life", f=None, event="2027-01-01", cadence="annual",
            n_points=1):
    d, pids = base(n_points)
    sid = ED.add_scenario(d, "Chem", endpoint=EQ.CONC_ENDPOINT)
    ED.set_scenario_field(d, sid, "cadence", cadence)
    for k, v in (("analyte", "total PAH (43 compounds)"), ("matrix", "marsh soil"), ("depth_top", 0.0),
                 ("depth_bottom", 10.0), ("depth_unit", "cm"), ("mass_basis", "dry"), ("decay", decay)):
        ED.set_metadata(d, sid, k, v)
    for pid in pids:
        ED.set_input(d, sid, "initial", pid, "initial_concentration", value=c0)
        ED.set_input(d, sid, "reference", pid, "background", value=bg)
        if decay == "first_order_half_life":
            ED.set_input(d, sid, "reference", pid, "half_life", value=half_life)
    if f is not None:
        ED.set_intervention(d, sid, True)
        ED.set_intervention_field(d, sid, "start_date", event)
        for pid in pids:
            ED.set_input(d, sid, "intervention", pid, "reduction_fraction", value=f)
    ED.remove_scenario(d, "sc-1")
    return d, sid, pids


def run(d):
    ws, problems = ED.check(d)
    assert problems == [], problems
    return RT.run(ws)


def series(r, pid, arm):
    return [(x["date"], x["value"], x["sample"]) for x in r.rows if x["point_id"] == pid and x["arm"] == arm]


def at(r, pid, arm, date):
    vals = [v for dd, v, _s in series(r, pid, arm) if dd == date]
    return vals[-1]


# ---- vegetation cover -----------------------------------------------------------------------------------------------

def test_cover_reference_is_constant():
    d, sid, [p] = cover_ws((37.5,))
    r = run(d).result(sid)
    assert r.status == "calculated" and r.unit == "%" and {v for _d, v, _s in series(r, p, "reference")} == {37.5}


def test_cover_temporary_change_start_peak_end_and_return_to_reference():
    d, sid, [p] = cover_ws((40.0,), peaks=(10.0,))
    r = run(d).result(sid)
    # start 2027 -> peak 2029 -> end 2031: +5 at 2028, +10 at 2029, +5 at 2030, back to 40 from 2031.
    assert [v for _d, v, _s in series(r, p, "intervention")] == [40.0, 40.0, 45.0, 50.0, 45.0, 40.0, 40.0, 40.0, 40.0, 40.0,
                                                                40.0]
    samples = dict((dd, s) for dd, _v, s in series(r, p, "intervention"))
    assert (samples["2027-01-01"], samples["2029-01-01"], samples["2031-01-01"]) == ("intervention_start",
                                                                                     "intervention_peak", "intervention_end")
    assert at(r, p, "intervention", "2029-01-01") == 50.0          # percentage points: 40 % + 10 points = 50 %, not 44 %


def test_negative_and_zero_cover_effects():
    d, sid, [a, b] = cover_ws((60.0, 30.0), peaks=(-20.0, 0.0))
    r = run(d).result(sid)
    assert at(r, a, "intervention", "2029-01-01") == 40.0 and at(r, a, "intervention", "2028-01-01") == 50.0
    assert series(r, b, "intervention") == [(dd, 30.0, s) for dd, _v, s in series(r, b, "reference")]   # zero: identical
    assert all(math.copysign(1, x["difference_from_reference"]) == 1 for x in r.rows if x["point_id"] == b)


def test_multiple_points_keep_their_own_initial_cover():
    d, sid, pids = cover_ws((10.0, 55.0, 90.0), peaks=(5.0, 5.0, 5.0))
    r = run(d).result(sid)
    assert [at(r, p, "intervention", "2029-01-01") for p in pids] == [15.0, 60.0, 95.0]
    assert [at(r, p, "reference", "2036-01-01") for p in pids] == [10.0, 55.0, 90.0]


def test_cover_domain_is_checked_at_event_boundaries_not_only_output_dates():
    # Peak on 2028-07-02 with annual output: the outputs on 1 January would not show the maximum on their own.
    d, sid, [p] = cover_ws((95.0,), peaks=(8.0,), dates=("2027-01-01", "2028-07-02", "2030-01-01"))
    r = run(d).result(sid)
    assert r.status == "domain_error" and r.rows == ()
    assert "103 %" in r.reasons[0] and "at the peak date" in r.reasons[0] and "+5 percentage points" in r.reasons[0]
    msg = CV.domain_problem(95.0, 8.0, dt.date(2026, 1, 1), dt.date(2036, 1, 1), dt.date(2027, 1, 1),
                            dt.date(2028, 7, 2), dt.date(2030, 1, 1))
    assert msg and "nothing is clipped" in msg
    d, sid, [p] = cover_ws((5.0,), peaks=(-12.0,))
    r = run(d).result(sid)
    assert r.status == "domain_error" and "-7 %" in r.reasons[0] and "-5 percentage points" in r.reasons[0]


def test_peak_after_the_horizon_is_checked_at_the_horizon_end():
    # Effect 2034 -> peak 2040 -> end 2042: within the horizon (to 2036) cover reaches 90 + 2 * 20 / 6.
    d, sid, [p] = cover_ws((90.0,), peaks=(20.0,), dates=("2034-01-01", "2040-01-01", "2042-01-01"))
    r = run(d).result(sid)
    assert r.status == "calculated" and at(r, p, "intervention", "2036-01-01") == pytest.approx(90 + 20 * 2 / 6)
    d, sid, [p] = cover_ws((99.0,), peaks=(20.0,), dates=("2034-01-01", "2040-01-01", "2042-01-01"))
    assert run(d).result(sid).status == "domain_error"


@pytest.mark.parametrize("dates,where", [(("2027-01-01", "2027-01-01", "2031-01-01"), "peak_date"),
                                         (("2027-01-01", "2031-01-01", "2030-01-01"), "peak_date"),
                                         (("2027-01-01", "2029-01-01", "2026-06-01"), "end_date")])
def test_cover_event_dates_must_be_ordered(dates, where):
    d, sid, _ = cover_ws((40.0,), peaks=(10.0,), dates=dates)
    ws, problems = ED.check(d)
    assert ws is None and any(path.endswith(where) for path, _m in problems), problems


def test_cover_initial_value_domain_and_missing_peak_date():
    d, sid, [p] = cover_ws((101.0,))
    assert any("at most 100" in m for _p, m in ED.check(d)[1])
    d, sid, [p] = cover_ws((-0.5,))
    assert any("at least 0" in m for _p, m in ED.check(d)[1])
    d, sid, [p] = cover_ws((40.0,), peaks=(10.0,))
    ED.scenario(d, sid)["intervention"].pop("peak_date")
    assert any(path.endswith("peak_date") and "required" in m for path, m in ED.check(d)[1])


# ---- soil concentration ------------------------------------------------------------------------------------------------

def test_no_decay_holds_the_initial_concentration():
    d, sid, [p] = chem_ws(c0=50.0, bg=5.0, decay="none")
    r = run(d).result(sid)
    assert r.unit == "mg/kg" and {v for _d, v, _s in series(r, p, "reference")} == {50.0}
    assert "half_life" not in ED.scenario(d, sid)["reference"]["parameters"][p]       # no zero half-life overloading


def test_one_and_two_half_lives_with_background():
    d, sid, [p] = chem_ws(c0=100.0, bg=20.0, half_life=2.0)
    r = run(d).result(sid)
    assert at(r, p, "reference", "2026-01-01") == 100.0
    assert at(r, p, "reference", "2028-01-01") == pytest.approx(60.0, abs=1e-12)      # 20 + 80 / 2
    assert at(r, p, "reference", "2030-01-01") == pytest.approx(40.0, abs=1e-12)      # 20 + 80 / 4
    assert at(r, p, "reference", "2027-01-01") == pytest.approx(20 + 80 * 2 ** -0.5, abs=1e-12)


def test_initial_equal_to_background_stays_at_background():
    d, sid, [p] = chem_ws(c0=20.0, bg=20.0, f=0.5)
    r = run(d).result(sid)
    assert {v for _d, v, _s in series(r, p, "reference")} == {20.0} == {v for _d, v, _s in series(r, p, "intervention")}


def test_zero_reduction_reproduces_the_reference_exactly_and_full_reduction_gives_background():
    d, sid, [p] = chem_ws(c0=137.3, bg=11.9, half_life=3.7, f=0.0, cadence="monthly")
    r = run(d).result(sid)
    ref = {dd: v for dd, v, _s in series(r, p, "reference")}
    assert all(v == ref[dd] for dd, v, _s in series(r, p, "intervention"))
    assert all(x["difference_from_reference"] == 0.0 for x in r.rows if x["arm"] == "intervention")
    d, sid, [p] = chem_ws(c0=137.3, bg=11.9, half_life=3.7, f=1.0)
    r = run(d).result(sid)
    after = [(dd, v, s) for dd, v, s in series(r, p, "intervention") if dd >= "2027-01-01" and s != "intervention_pre"]
    assert after and all(v == 11.9 for _dd, v, _s in after)


def test_event_date_has_pre_and_post_rows_and_the_decay_law_continues():
    d, sid, [p] = chem_ws(c0=100.0, bg=20.0, half_life=2.0, f=0.5)
    r = run(d).result(sid)
    rows = [x for x in r.rows if x["date"] == "2027-01-01"]
    assert [(x["arm"], x["sample"]) for x in rows] == [("reference", "intervention_event"),
                                                        ("intervention", "intervention_pre"),
                                                        ("intervention", "intervention_post")]
    e1 = 80 * 2 ** -0.5
    assert rows[1]["value"] == pytest.approx(20 + e1) and rows[2]["value"] == pytest.approx(20 + 0.5 * e1)
    assert at(r, p, "intervention", "2028-01-01") == pytest.approx(20 + 0.5 * 40, abs=1e-12)   # same law from the event
    assert at(r, p, "intervention", "2026-01-01") == 100.0


def test_event_between_output_dates_and_on_the_start_date():
    # 2027-07-02 is day 182 of 365: elapsed 1 + 182/365 years.
    d, sid, [p] = chem_ws(c0=100.0, bg=0.0, half_life=1.0, f=0.25, event="2027-07-02")
    r = run(d).result(sid)
    e = 100 * math.exp(-math.log(2) * (1 + 182 / 365))
    pre, post = [x["value"] for x in r.rows if x["date"] == "2027-07-02" and x["arm"] == "intervention"]
    assert pre == pytest.approx(e, rel=1e-12) and post == pytest.approx(0.75 * e, rel=1e-12)
    d, sid, [p] = chem_ws(c0=100.0, bg=10.0, half_life=1.0, f=0.5, event="2026-01-01")
    r = run(d).result(sid)
    assert [x["value"] for x in r.rows if x["date"] == "2026-01-01" and x["arm"] == "intervention"] == [100.0, 55.0]


@pytest.mark.parametrize("change,where", [
    (lambda d, s, p: ED.set_input(d, s, "reference", p, "half_life", value=0.0), "half_life.value"),
    (lambda d, s, p: ED.set_input(d, s, "reference", p, "half_life", value=-1.0), "half_life.value"),
    (lambda d, s, p: ED.set_input(d, s, "intervention", p, "reduction_fraction", value=1.2), "reduction_fraction.value"),
    (lambda d, s, p: ED.set_input(d, s, "intervention", p, "reduction_fraction", value=-0.1), "reduction_fraction.value"),
    (lambda d, s, p: ED.set_input(d, s, "reference", p, "background", value=150.0), "background"),
    (lambda d, s, p: ED.get_input(d, s, "initial", p, "initial_concentration").update(unit="µg/kg"), "unit"),
    (lambda d, s, p: ED.scenario(d, s)["endpoint_metadata"].update(depth_bottom=0.0), "depth_bottom"),
    (lambda d, s, p: ED.scenario(d, s)["endpoint_metadata"].update(mass_basis="moist"), "mass_basis"),
    (lambda d, s, p: ED.scenario(d, s)["endpoint_metadata"].update(concentration_unit="ppm"), "concentration_unit"),
    (lambda d, s, p: ED.scenario(d, s)["intervention"].update(end_date="2028-01-01"), "end_date"),
])
def test_invalid_chemistry_inputs_are_refused(change, where):
    d, sid, [p] = chem_ws(f=0.5)
    change(d, sid, p)
    ws, problems = ED.check(d)
    assert ws is None and any(where in path for path, _m in problems), problems


def test_missing_metadata_is_a_per_scenario_status_not_a_workspace_error():
    d, sid, [p] = chem_ws()
    ED.set_metadata(d, sid, "analyte", "")
    ED.set_metadata(d, sid, "mass_basis", "")
    r = run(d).result(sid)
    assert r.status == "missing_inputs" and any("analyte" in m for m in r.reasons) and any("mass_basis" in m for m in r.reasons)


def test_no_automatic_unit_basis_or_analyte_conversion():
    d, sid, [p] = chem_ws()
    ED.set_metadata(d, sid, "concentration_unit", "µg/kg")              # the values are cleared, never converted
    for role, k in (("initial", "initial_concentration"), ("reference", "background")):
        inp = ED.get_input(d, sid, role, p, k)
        assert (inp["value"], inp["unit"], inp["missing_reason"]) == (None, "µg/kg", ED.UNIT_CHANGED)
    assert ED.get_input(d, sid, "reference", p, "half_life")["value"] == 2.0     # years: unaffected
    d, sid, [p] = chem_ws()
    ED.set_metadata(d, sid, "mass_basis", "wet")
    assert ED.get_input(d, sid, "initial", p, "initial_concentration")["value"] == 100.0   # basis is a label only
    r = run(d).result(sid)
    assert r.metadata["mass_basis"] == "wet" and r.metadata["analyte"] == "total PAH (43 compounds)"


def test_numerical_overflow_and_underflow_are_explicit():
    d, sid, [p] = chem_ws(half_life=1e-310)
    r = run(d).result(sid)
    assert r.status == "calculation_error" and "non-finite decay constant" in r.reasons[0]
    d, sid, [p] = chem_ws(c0=100.0, bg=7.0, half_life=1e-6)
    r = run(d).result(sid)
    assert r.status == "calculated" and at(r, p, "reference", "2027-01-01") == 7.0
    assert any("floating-point range" in n for n in r.notes)


# ---- shared behaviour ---------------------------------------------------------------------------------------------------

def test_cadence_does_not_change_values_for_either_endpoint():
    for build in (lambda c: cover_ws((40.0,), peaks=(10.0,), dates=("2027-03-15", "2028-08-01", "2031-02-10"), cadence=c),
                  lambda c: chem_ws(f=0.3, event="2027-05-20", cadence=c)):
        out = {}
        for c in ("monthly", "annual"):
            d, sid, [p] = build(c)
            out[c] = {(x["date"], x["arm"], x["sample"]): x["value"] for x in run(d).result(sid).rows}
        for k, v in out["annual"].items():
            assert out["monthly"][k] == v


def test_missing_differs_from_zero():
    d, sid, [p] = cover_ws((40.0,), peaks=(None,))
    r = run(d).result(sid)
    assert r.status == "missing_inputs" and "peak_change" in r.reasons[0]
    d, sid, [p] = cover_ws((40.0,), peaks=(0.0,))
    assert run(d).result(sid).status == "calculated"


def test_mixed_endpoint_workspace_gives_each_scenario_its_own_status():
    d, cov, [p] = cover_ws((40.0,), peaks=(10.0,))
    retreat = ED.add_scenario(d, "Retreat", endpoint=EQ.RETREAT_ENDPOINT)
    ED.set_input(d, retreat, "initial", p, "initial_cumulative_retreat", value=0.0)
    ED.set_input(d, retreat, "reference", p, "retreat_rate", value=1.0)
    chem = ED.add_scenario(d, "Chem", endpoint=EQ.CONC_ENDPOINT)                  # metadata incomplete
    bad = ED.add_scenario(d, "Too much cover", copy_from=cov)
    ED.set_input(d, bad, "intervention", p, "peak_change", value=70.0)
    raw = json.loads(ED.dumps({**d, "scenarios": [s for s in d["scenarios"] if s["scenario_id"] != chem]}))
    planned = copy.deepcopy(raw["scenarios"][1])
    planned.update(scenario_id="planned", endpoint="soil_tpah", equation="tpah_bounded/1")
    d["scenarios"].append(planned)
    res = run(d)
    assert res.statuses == {cov: "calculated", retreat: "calculated", chem: "missing_inputs", bad: "domain_error",
                            "planned": "endpoint_not_implemented"}
    units = {r.scenario_id: r.unit for r in res.results if r.calculated}
    assert units == {cov: "%", retreat: "m"}
    for r in res.results:                                                         # never mixed within a scenario
        assert len({x["unit"] for x in r.rows}) <= 1 and len({x["endpoint"] for x in r.rows}) <= 1


def test_switching_endpoint_drops_incompatible_values_and_keeps_other_scenarios():
    d = ED.grand_bay_demo()
    other = ED.add_scenario(d, "Variant", copy_from="gb-retreat-temporary-change")
    before = copy.deepcopy(ED.scenario(d, other))
    ED.set_endpoint(d, "gb-retreat-temporary-change", EQ.COVER_ENDPOINT)
    s = ED.scenario(d, "gb-retreat-temporary-change")
    assert s["endpoint"] == EQ.COVER_ENDPOINT and s["intervention"] is None and s["name"].startswith("Reference")
    assert all(i["value"] is None and i["unit"] == "%" for params in s["initial_conditions"].values() for i in params.values())
    assert "retreat_rate" not in json.dumps(s) and ED.scenario(d, other) == before
    ED.set_endpoint(d, "gb-retreat-temporary-change", EQ.CONC_ENDPOINT)
    assert ED.scenario(d, "gb-retreat-temporary-change")["endpoint_metadata"]["concentration_unit"] == "mg/kg"
    assert ED.check(d)[1] == []


def test_export_import_replay_for_both_endpoints_and_identity_follows_metadata():
    for d, sid, _ in (cover_ws((40.0, 70.0), peaks=(10.0, -15.0)), chem_ws(f=0.4, event="2027-05-20", n_points=2)):
        ws1 = ED.check(d)[0]
        run1 = RT.run(ws1)
        text = ED.dumps(d)
        run2 = RT.run(ED.check(ED.import_text(text))[0])
        assert RT.run_csv_text(run1) == RT.run_csv_text(run2)
        rec = RT.result_record(run1, runtime={})
        assert RT.compare_record(json.dumps(rec), run2)["status"] == "matches"
        if ws1.scenario(sid).endpoint == EQ.CONC_ENDPOINT:
            md = rec["results"][0]["endpoint_metadata"]
            assert (md["analyte"], md["mass_basis"], md["depth_top"], md["depth_bottom"], md["depth_unit"]) == (
                "total PAH (43 compounds)", "dry", 0.0, 10.0, "cm")
            assert rec["results"][0]["inputs"][run1.results[0].rows[0]["point_id"]]["reference"]["background"]["value"] == 20.0
            assert sum(1 for x in rec["results"][0]["rows"] if x["sample"] == "intervention_post") == 2
            ED.set_metadata(d, sid, "analyte", "benzo[a]pyrene")
            assert RT.run(ED.check(d)[0]).results[0].calculation_id != run1.results[0].calculation_id


def test_retreat_identities_and_calculation_ids_are_unchanged():
    ws = WS.parse_text(GRAND_BAY.read_bytes()).workspace
    assert WS.input_identity(ws)["input_id"] == "c7a2eb91c9a00fad"                  # S1 value
    assert "endpoint_metadata" not in WS.dumps(ws) and "peak_date" not in WS.dumps(ws)
    # Recorded before S5 in the S3 browser check: the Grand Bay demo with the west reference rate set to 3.0 m/yr had
    # calculation ID 6e2c12769e9065d5 (status table screenshot). The same inputs must give the same ID now.
    d = ED.grand_bay_demo()
    ED.set_input(d, "gb-retreat-temporary-change", "reference", "gb-pt-west", "retreat_rate", value=3.0)
    assert run(d).result("gb-retreat-temporary-change").calculation_id == "6e2c12769e9065d5"


def test_calculation_path_loads_no_assessment_screening_or_streamlit():
    code = ("import sys; import src.shoreline_remediation; before = set(sys.modules); "
            "sys.path.insert(0, 'tests'); import test_scenario_endpoints as T; "
            "d, s, _ = T.cover_ws((40.0,), peaks=(10.0,)); T.run(d); d, s, _ = T.chem_ws(f=0.5); T.run(d); "
            "added = set(sys.modules) - before; "
            "print(sorted(m for m in added if m.split('.')[-1] in ('decision_pipeline', 'decision_framework', "
            "'scenario_runner', 'dashboard', 'site_view', 'assessment_screening', 'inventory', 'whatif', 'pah') "
            "or m.startswith('streamlit') or m.split('.')[-1].startswith('ui_')))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"


def test_no_recommendation_or_confidence_fields_in_new_endpoint_records():
    d, sid, _ = chem_ws(f=0.5)
    rec = RT.result_record(run(d), runtime={})

    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k.lower()
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)
    assert not [k for k in keys(rec) if any(w in k for w in ("recommend", "confidence", "probab", "validat", "efficacy"))]
