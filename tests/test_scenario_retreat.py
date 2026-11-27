"""Scenario Studio Stage S2: deterministic multi-point retreat calculation (retreat_piecewise_rate/1).

Expected values are worked out by hand in each test, not with the module's formula. 1 January dates are whole decimal
years, so a rate r over [2026-01-01, 2030-01-01] adds exactly 4r. Other dates use day-of-year / days-in-year, written out
where used. These are software tests of the arithmetic, not scientific validation, and every workspace here is a
labelled synthetic test fixture.
"""
from __future__ import annotations

import ast
import copy
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import retreat as RT, workspace as WS

ROOT = Path(__file__).resolve().parents[1]
GRAND_BAY = ROOT / "examples" / "scenario_studio" / "grand_bay_three_hypothetical_points.json"
CUSTOM = ROOT / "examples" / "scenario_studio" / "custom_location_no_evidence.json"


def _inp(value, unit, **extra):
    d = {"value": value, "unit": unit, "origin": "user_assumption"}
    d.update(extra)
    return d


def workspace(points=(("p1", 0.0, 1.0, None),), start="2026-01-01", end="2030-01-01", cadence="annual",
              intervention=None, endpoint="cumulative_shoreline_retreat", habitats=None, scenario_id="s1") -> dict:
    """A custom-location workspace with no evidence. points: (point_id, R0 m, r m/yr, d m/yr or None)."""
    pts = [{"point_id": pid, "name": f"Point {pid}", "lat": 10.0 + i * 0.01, "lon": 20.0, "habitat":
            (habitats or {}).get(pid, "salt_marsh"), "designation": "hypothetical",
            "coordinate_provenance": {"method": "user_placed"}} for i, (pid, *_rest) in enumerate(points)]
    sc = {"scenario_id": scenario_id, "name": "Test scenario", "point_ids": [p[0] for p in points], "endpoint": endpoint,
          "equation": "retreat_piecewise_rate/1", "start_date": start, "end_date": end, "cadence": cadence,
          "initial_conditions": {pid: {"initial_cumulative_retreat": _inp(r0, "m")} for pid, r0, _r, _d in points},
          "reference": {"parameters": {pid: {"retreat_rate": _inp(r, "m/yr")} for pid, _r0, r, _d in points}}}
    if intervention:
        s, e = intervention
        sc["intervention"] = {"intervention_id": "iv1", "name": "Assumed change", "start_date": s, "end_date": e,
                              "basis": "test assumption",
                              "parameters": {pid: {"rate_change": _inp(d, "m/yr")} for pid, _r0, _r, d in points}}
    return {"schema_version": WS.SCHEMA_VERSION, "workspace_id": "test-ws", "title": "Synthetic test workspace",
            "location": {"location_id": "custom-test", "name": "Custom test location", "origin": "custom", "crs": "EPSG:4326",
                         "context": {"lat": 10.0, "lon": 20.0, "kind": "user_defined"}},
            "points": pts, "scenarios": [sc]}


def rows(ws: dict, point="p1", arm="reference", scenario="s1") -> dict:
    res = RT.run(ws).result(scenario)
    assert res.status == "calculated", res.reasons
    return {r["date"]: r for r in res.rows if r["point_id"] == point and r["arm"] == arm}


def values(ws, point="p1", arm="reference") -> dict:
    return {d: r["value"] for d, r in rows(ws, point, arm).items()}


# ---- reference arm ------------------------------------------------------------------------------------------------

def test_constant_positive_rate_from_a_nonzero_initial_condition():
    v = values(workspace(points=(("p1", 1.5, 2.0, None),)))
    assert v == {"2026-01-01": 1.5, "2027-01-01": 3.5, "2028-01-01": 5.5, "2029-01-01": 7.5, "2030-01-01": 9.5}


def test_zero_reference_rate_holds_the_initial_value():
    assert set(values(workspace(points=(("p1", 3.0, 0.0, None),))).values()) == {3.0}


def test_negative_rate_is_assumed_advance_and_not_clipped():
    ws = workspace(points=(("p1", 0.0, -0.5, None),))
    assert values(ws) == {"2026-01-01": 0.0, "2027-01-01": -0.5, "2028-01-01": -1.0, "2029-01-01": -1.5, "2030-01-01": -2.0}
    assert any("seaward advance" in n for n in RT.run(ws).result("s1").notes)


def test_start_and_end_dates_are_always_included_and_the_start_row_is_exact():
    r = rows(workspace(points=(("p1", 0.25, 1.0, None),), start="2026-03-15", end="2027-02-10"))
    dates = sorted(r)
    assert dates[0] == "2026-03-15" and dates[-1] == "2027-02-10"
    assert r["2026-03-15"]["value"] == 0.25 and r["2026-03-15"]["sample"] == "start" and r["2026-03-15"]["rate_in_effect"] is None
    assert r["2027-02-10"]["sample"] == "end"
    assert dates[1:-1] == ["2027-01-01"]                        # annual grid: 1 January strictly inside the horizon
    # 2026-03-15 is day 73 of 365 (Jan 31 + Feb 28 + 14); 2027-02-10 is day 40 of 365.
    expected = 0.25 + 1.0 * ((2027 + 40 / 365) - (2026 + 73 / 365))
    assert r["2027-02-10"]["value"] == pytest.approx(expected, abs=1e-12)


# ---- time convention and leap years -------------------------------------------------------------------------------

def test_one_calendar_year_is_exactly_one_year_in_leap_and_common_years():
    for start, end in (("2023-01-01", "2024-01-01"), ("2024-01-01", "2025-01-01")):
        r = rows(workspace(points=(("p1", 0.0, 1.0, None),), start=start, end=end))
        assert r[end]["years_since_start"] == 1.0 and r[end]["value"] == 1.0


def test_leap_year_days_count_one_366th():
    # 1 Jan to 1 Mar 2024 is 60 days (31 + 29) of a 366-day year.
    v = values(workspace(points=(("p1", 0.0, 366.0, None),), start="2024-01-01", end="2024-03-01", cadence="monthly"))
    assert v["2024-02-01"] == pytest.approx(31.0, abs=1e-9) and v["2024-03-01"] == pytest.approx(60.0, abs=1e-9)


def test_crossing_new_year_uses_each_years_own_length():
    # 2023-12-31 is day 364 of 365; 2024-01-01 is 2024.0. Elapsed = 1/365 year.
    v = values(workspace(points=(("p1", 0.0, 365.0, None),), start="2023-12-31", end="2024-01-01"))
    assert v["2024-01-01"] == pytest.approx(1.0, abs=1e-9)


def test_monthly_and_annual_cadences_agree_at_shared_dates_and_the_end():
    pts = (("p1", 0.3, 1.7, -0.6),)
    iv = ("2027-05-20", "2028-09-03")
    monthly = values(workspace(points=pts, cadence="monthly", intervention=iv), arm="intervention")
    annual = values(workspace(points=pts, cadence="annual", intervention=iv), arm="intervention")
    quarterly = values(workspace(points=pts, cadence="quarterly", intervention=iv), arm="intervention")
    assert len(monthly) > len(quarterly) > len(annual)
    for d, v in annual.items():
        assert monthly[d] == v and quarterly[d] == v
    assert monthly["2030-01-01"] == annual["2030-01-01"] == quarterly["2030-01-01"]


# ---- intervention arm ---------------------------------------------------------------------------------------------

def test_zero_effect_reproduces_the_reference_exactly_at_every_date():
    ws = workspace(points=(("p1", 0.7, 1.3, 0.0),), cadence="monthly", intervention=("2026-06-15", "2028-03-01"))
    ref, itv = rows(ws), rows(ws, arm="intervention")
    assert ref.keys() == itv.keys()
    for d in ref:
        assert itv[d]["value"] == ref[d]["value"]
        assert itv[d]["difference_from_reference"] == 0.0 and math.copysign(1, itv[d]["difference_from_reference"]) == 1


def test_negative_zero_effect_is_exported_as_plain_zero():
    ws = workspace(points=(("p1", 0.0, 1.0, -0.0),), intervention=("2027-01-01", "2028-01-01"))
    assert all(math.copysign(1, r["difference_from_reference"]) == 1 for r in rows(ws, arm="intervention").values())


def test_intervention_between_output_dates_is_integrated_at_its_own_boundaries():
    # Effect from 2026-07-02 (day 182 of 365) to 2027-07-02 (day 182 of 365): exactly 1.0 year of d = -0.8.
    ws = workspace(points=(("p1", 0.0, 2.0, -0.8),), intervention=("2026-07-02", "2027-07-02"))
    itv = rows(ws, arm="intervention")
    assert itv["2026-07-02"]["sample"] == "intervention_start" and itv["2027-07-02"]["sample"] == "intervention_end"
    # On 2027-01-01 the effect has run 1 - 182/365 years.
    assert itv["2027-01-01"]["difference_from_reference"] == pytest.approx(-0.8 * (1 - 182 / 365), abs=1e-12)
    for d in ("2028-01-01", "2029-01-01", "2030-01-01"):
        assert itv[d]["difference_from_reference"] == pytest.approx(-0.8, abs=1e-12)
    assert itv["2030-01-01"]["value"] == pytest.approx(8.0 - 0.8, abs=1e-12)


def test_accumulated_difference_is_kept_after_the_effect_ends_and_the_reference_rate_resumes():
    ws = workspace(points=(("p1", 0.0, 1.0, -0.5),), intervention=("2027-01-01", "2028-01-01"))
    itv = rows(ws, arm="intervention")
    assert [itv[d]["value"] for d in sorted(itv)] == [0.0, 1.0, 1.5, 2.5, 3.5]
    assert [itv[d]["difference_from_reference"] for d in sorted(itv)] == [0.0, 0.0, -0.5, -0.5, -0.5]
    # Rate in effect is over the interval ending at the row's date: in force for start < date <= end.
    assert itv["2027-01-01"]["intervention_in_effect"] is False and itv["2028-01-01"]["intervention_in_effect"] is True
    assert itv["2028-01-01"]["rate_in_effect"] == 0.5 and itv["2029-01-01"]["rate_in_effect"] == 1.0


def test_intervention_covering_the_whole_horizon_and_beyond():
    ws = workspace(points=(("p1", 2.0, 1.0, -0.25),), intervention=("2026-01-01", "2040-01-01"))
    itv = rows(ws, arm="intervention")
    assert [itv[d]["value"] for d in sorted(itv)] == [2.0, 2.75, 3.5, 4.25, 5.0]
    assert itv["2026-01-01"]["sample"] == "start"
    assert "2040-01-01" not in itv                               # event dates outside the horizon are not added


def test_treated_rate_below_zero_is_an_assumed_advance_and_not_clipped():
    ws = workspace(points=(("p1", 0.0, 0.5, -1.5),), intervention=("2027-01-01", "2029-01-01"))
    itv = rows(ws, arm="intervention")
    assert [itv[d]["value"] for d in sorted(itv)] == [0.0, 0.5, -0.5, -1.5, -1.0]
    assert any("seaward advance" in n for n in RT.run(ws).result("s1").notes)


def test_intervention_entirely_outside_the_horizon_is_refused_by_the_contract():
    for iv in (("2030-01-01", "2031-01-01"), ("2025-01-01", "2025-06-01")):
        with pytest.raises(WS.WorkspaceError):
            RT.run(workspace(points=(("p1", 0.0, 1.0, -0.5),), intervention=iv))


# ---- multiple points, identity and ordering -------------------------------------------------------------------------

def test_distinct_initial_conditions_and_rates_at_multiple_points():
    ws = workspace(points=(("a", 0.0, 1.0, -0.5), ("b", 2.0, 3.0, 1.0), ("c", -1.0, 0.0, 0.0)),
                   intervention=("2027-01-01", "2029-01-01"))
    end = {(p, arm): values(ws, p, arm)["2030-01-01"] for p in "abc" for arm in ("reference", "intervention")}
    assert end == {("a", "reference"): 4.0, ("a", "intervention"): 3.0, ("b", "reference"): 14.0,
                   ("b", "intervention"): 16.0, ("c", "reference"): -1.0, ("c", "intervention"): -1.0}


def test_grand_bay_fixture_end_values():
    res = RT.run(GRAND_BAY.read_bytes()).result("gb-retreat-temporary-change")
    end = {(r["point_id"], r["arm"]): r["value"] for r in res.rows if r["date"] == "2036-01-01"}
    # 10 years at 1.0 / 2.5 / 0.4 m/yr; 3 years (2027-2030) of -0.5 / -1.0 / 0.0 m/yr.
    assert end == {("gb-pt-north", "reference"): 10.0, ("gb-pt-north", "intervention"): 8.5,
                   ("gb-pt-west", "reference"): 25.0, ("gb-pt-west", "intervention"): 22.0,
                   ("gb-pt-south", "reference"): 4.0, ("gb-pt-south", "intervention"): 4.0}


def test_rows_are_ordered_by_ids_not_input_order_and_reordering_changes_nothing():
    pts = (("b", 0.0, 1.0, -0.5), ("a", 1.0, 2.0, 0.5))
    base = workspace(points=pts, intervention=("2027-01-01", "2028-01-01"))
    flipped = copy.deepcopy(base)
    flipped["points"].reverse()
    flipped["scenarios"][0]["point_ids"].reverse()
    r1, r2 = RT.run(base).result("s1"), RT.run(flipped).result("s1")
    assert r1.rows == r2.rows and r1.calculation_id == r2.calculation_id
    keys = [(r["point_id"], r["date"], r["arm"]) for r in r1.rows]
    assert keys == sorted(keys, key=lambda k: (k[0], k[1], k[2] != "reference"))


def test_scenario_results_are_ordered_by_id_and_every_request_gets_a_status():
    ws = workspace(scenario_id="z-scenario")
    extra = copy.deepcopy(ws["scenarios"][0])
    extra["scenario_id"] = "a-scenario"
    ws["scenarios"].append(extra)
    run = RT.run(ws, ["z-scenario", "missing-one", "a-scenario", "z-scenario"])
    assert [r.scenario_id for r in run.results] == ["a-scenario", "missing-one", "z-scenario"]
    assert run.statuses == {"a-scenario": "calculated", "missing-one": "unknown_scenario", "z-scenario": "calculated"}
    assert "not in workspace" in run.result("missing-one").reasons[0]


def test_renaming_keeps_calculation_identity_and_rows_carry_no_display_names():
    base = workspace(points=(("p1", 0.0, 1.0, -0.5),), intervention=("2027-01-01", "2028-01-01"))
    renamed = copy.deepcopy(base)
    renamed["points"][0]["name"] = "A new display name"
    renamed["scenarios"][0]["name"] = "Renamed scenario"
    renamed["scenarios"][0]["intervention"]["name"] = "Renamed intervention"
    a, b = RT.run(base).result("s1"), RT.run(renamed).result("s1")
    assert a.calculation_id == b.calculation_id and a.rows == b.rows
    assert "name" not in RT.COLUMNS and not any("Point p1" in json.dumps(r) for r in a.rows)
    changed = copy.deepcopy(base)
    changed["scenarios"][0]["reference"]["parameters"]["p1"]["retreat_rate"]["value"] = 1.1
    c = RT.run(changed).result("s1")
    assert c.calculation_id != a.calculation_id
    assert RT.export_filename("test-ws", c) != RT.export_filename("test-ws", a)


def test_runs_are_deterministic_and_runtime_provenance_is_separate():
    ws = workspace(points=(("p1", 0.0, 1.0, -0.5), ("p2", 0.0, 2.0, 0.0)), intervention=("2027-03-01", "2028-01-01"))
    a = RT.result_record(RT.run(ws), runtime={"python": "x"})
    b = RT.result_record(RT.run(ws), runtime={"python": "y", "git_commit": "other"})
    a.pop("runtime_provenance"), b.pop("runtime_provenance")
    assert a == b
    assert RT.csv_text(RT.run(ws).result("s1")) == RT.csv_text(RT.run(ws).result("s1"))
    assert "runtime" not in json.dumps(a["results"])


# ---- statuses for incomplete, unsupported and failing scenarios ----------------------------------------------------

def test_missing_input_returns_a_status_and_no_rows_while_other_scenarios_still_run():
    ws = workspace(points=(("p1", 0.0, 1.0, None), ("p2", 0.0, 2.0, None)), scenario_id="complete")
    gap = copy.deepcopy(ws["scenarios"][0])
    gap["scenario_id"] = "has-gap"
    gap["reference"]["parameters"]["p2"]["retreat_rate"] = {"value": None, "unit": "m/yr", "origin": "user_assumption",
                                                            "missing_reason": "rate not chosen yet"}
    ws["scenarios"].append(gap)
    run = RT.run(ws)
    assert run.statuses == {"complete": "calculated", "has-gap": "missing_inputs"}
    r = run.result("has-gap")
    assert r.rows == () and r.calculation_id == "" and "p2" in r.reasons[0] and "rate not chosen yet" in r.reasons[0]
    assert r.inputs["p2"]["reference"]["retreat_rate"]["value"] is None          # never replaced by zero
    assert set(run.frame().scenario_id) == {"complete"}


def test_recognised_but_unimplemented_endpoint_is_reported_not_calculated():
    ws = workspace(endpoint="soil_tpah")                       # planned since S5 implemented vegetation cover
    ws["scenarios"][0]["equation"] = "tpah_bounded/1"
    r = RT.run(ws).result("s1")
    assert r.status == "endpoint_not_implemented" and r.rows == () and r.unsupported.code == "endpoint_not_implemented"


def test_overflowing_values_return_a_calculation_error_with_no_rows():
    r = RT.run(workspace(points=(("p1", 0.0, 1e308, None),), end="2126-01-01")).result("s1")
    assert r.status == "calculation_error" and r.rows == () and "not finite" in r.reasons[0]
    r = RT.run(workspace(points=(("p1", 1.7e308, 1e308, None),), end="2027-01-01")).result("s1")   # finite step, overflowing sum
    assert r.status == "calculation_error" and r.rows == ()


def test_invalid_workspaces_and_requests_raise_before_any_calculation():
    bad = workspace()
    bad["points"][0]["lat"] = 95.0
    with pytest.raises(WS.WorkspaceError, match="lat"):
        RT.run(bad)
    ws = WS.from_dict(workspace())
    forged = WS.Workspace(**{**ws.__dict__, "points": (WS.Point(**{**ws.points[0].__dict__, "lat": math.nan}),)})
    with pytest.raises(WS.WorkspaceError):                       # objects built without from_dict() are re-validated
        RT.run(forged)
    for req in ("s1", [], [1]):
        with pytest.raises(WS.WorkspaceError, match="scenario_ids"):
            RT.run(workspace(), req)


def test_inputs_are_not_mutated():
    raw = workspace(points=(("p1", 0.0, 1.0, -0.5),), intervention=("2027-01-01", "2028-01-01"))
    before = copy.deepcopy(raw)
    RT.run(raw)
    assert raw == before
    ws = WS.from_dict(raw)
    snapshot = WS.dumps(ws)
    RT.run(ws)
    assert WS.dumps(ws) == snapshot


# ---- scope, metadata and boundaries ----------------------------------------------------------------------------------

def test_custom_salt_marsh_and_mangrove_points_run_the_same_hypothetical_equation():
    run = RT.run(CUSTOM.read_bytes())
    r = run.result("custom-reference-only")
    assert r.status == "calculated" and {x["point_id"] for x in r.rows} == {"custom-pt-1", "custom-pt-2"}
    end = {x["point_id"]: x["value"] for x in r.rows if x["date"] == "2046-06-01"}
    assert end == {"custom-pt-1": pytest.approx(16.0, abs=1e-12), "custom-pt-2": pytest.approx(6.0, abs=1e-12)}   # 20 years
    assert all(x["status_label"] == WS.HYPOTHETICAL_LABEL for x in r.rows)
    assert WS.SCOPE_NOTE in r.notes
    assert r.inputs["custom-pt-2"]["reference"]["retreat_rate"]["origin"] == "user_assumption"


def test_input_origins_and_sources_are_kept_in_result_metadata():
    res = RT.run(GRAND_BAY.read_bytes()).result("gb-retreat-temporary-change")
    meta = res.inputs["gb-pt-west"]
    assert meta["reference"]["retreat_rate"] == {"value": 2.5, "unit": "m/yr", "origin": "demonstration_fixture",
                                                 "source_ref": "", "as_of": "", "support": "", "missing_reason": ""}
    assert meta["intervention"]["rate_change"]["value"] == -1.0


def test_no_recommendation_probability_or_validation_fields():
    rec = RT.result_record(RT.run(GRAND_BAY.read_bytes()), runtime={})

    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k.lower()
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)
    for k in keys(rec):
        assert not any(w in k for w in ("recommend", "category", "rank", "probab", "confidence", "validat", "interval")), k


def test_calculation_path_never_loads_assessment_screening_or_streamlit():
    tree = ast.parse((ROOT / "src/shoreline_remediation/scenario_studio/retreat.py").read_text(encoding="utf-8"))
    names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not any(b in (n or "") for n in names for b in ("decision", "screening", "inventory", "whatif", "streamlit", "ui_"))
    code = ("import sys; import src.shoreline_remediation; before = set(sys.modules); "
            "from src.shoreline_remediation.scenario_studio import retreat as RT; "
            "run = RT.run(open(sys.argv[1], 'rb').read()); assert run.statuses; added = set(sys.modules) - before; "
            "print(sorted(m for m in added if m.split('.')[-1] in ('decision_pipeline', 'decision_framework', 'scenario_runner', "
            "'dashboard', 'site_view', 'assessment_screening', 'inventory', 'whatif') or m.startswith('streamlit') "
            "or m.split('.')[-1].startswith('ui_')))")
    out = subprocess.run([sys.executable, "-c", code, str(GRAND_BAY)], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"
