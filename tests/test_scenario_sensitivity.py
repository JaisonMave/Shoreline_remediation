"""Scenario Studio Stage S6: one-input-at-a-time sensitivity, compatible comparisons, weighted summaries, analysis export/replay
and the HTML report.

Expected values are worked out by hand (1 January dates are whole decimal years). These are software tests of explicit
hypothetical arithmetic, not scientific validation; every workspace is a labelled synthetic fixture.

Grand Bay demonstration (2026-01-01 to 2036-01-01, ten years; intervention 2027-01-01 to 2030-01-01, three years):
north r = 1.0, d = -0.5; west r = 2.5, d = -1.0; south r = 0.4, d = 0.0 (m/yr, initial offsets 0). End values: reference
10 / 25 / 4 m, intervention 8.5 / 22 / 4 m, difference -1.5 / -3 / 0 m.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import math
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import (analysis as AN, compare as CP, editor as ED, equations as EQ,
                                                       report as RP, retreat as RT, sensitivity as SE, workspace as WS)

ROOT = Path(__file__).resolve().parents[1]
GRAND_BAY = ROOT / "examples" / "scenario_studio" / "grand_bay_three_hypothetical_points.json"
CUSTOM = ROOT / "examples" / "scenario_studio" / "custom_location_no_evidence.json"
GB = "gb-retreat-temporary-change"
N, W, S = "gb-pt-north", "gb-pt-west", "gb-pt-south"
END = "2036-01-01"
TODAY = dt.date(2026, 5, 1)
RUNTIME = {"python": "3.x", "exported_at": "2026-11-27T00:00:00+00:00", "git_commit": "abc", "source_tree": "clean",
           "source_tree_changes": {"staged": 0, "unstaged": 0, "untracked": 0}, "source_tree_scope": "test"}


def gb() -> WS.Workspace:
    return WS.parse_text(GRAND_BAY.read_bytes()).workspace


def rng(rid, pid, param, low, high, sid=GB, unit="m/yr", origin="demonstration_fixture", active=True, basis="test bounds"):
    return {"range_id": rid, "scenario_id": sid, "point_id": pid, "parameter": param, "unit": unit, "low": low, "high": high,
            "origin": origin, "basis": basis, "active": active}


def analysis(ws_id="gb-demo", ranges=(), comparisons=(), aggregations=()) -> dict:
    d = AN.empty(ws_id)
    d["sensitivity"]["ranges"] = list(ranges)
    d["comparisons"] = list(comparisons)
    d["aggregations"] = list(aggregations)
    return d


def gb_analysis(*ranges, **kw) -> dict:
    return analysis(gb().workspace_id, ranges, **kw)


def summ(sres, ws, rid, q):
    return next(x for x in SE.summary(sres, ws) if x["range_id"] == rid and x["quantity"] == q)


def pert(sres, run_id):
    return next(p for p in sres.perturbations if p.run_id == run_id)


# ---- builders for cover and chemistry (as in test_scenario_endpoints) --------------------------------------------------

def base(n_points=1):
    d = ED.blank("Test shore", 10.0, 20.0, token="t", today=TODAY)
    pids = [ED.add_point(d, f"P{i}", 10.0 + i / 100, 20.0, "salt_marsh") for i in range(1, n_points + 1)]
    return d, pids


def cover_ws(c0=40.0, peak=10.0):
    d, pids = base(1)
    sid = ED.add_scenario(d, "Cover", endpoint=EQ.COVER_ENDPOINT)
    ED.set_scenario_field(d, sid, "cadence", "annual")
    ED.set_input(d, sid, "initial", pids[0], "initial_cover", value=c0)
    ED.set_intervention(d, sid, True)
    for f, v in zip(("start_date", "peak_date", "end_date"), ("2027-01-01", "2029-01-01", "2031-01-01")):
        ED.set_intervention_field(d, sid, f, v)
    ED.set_input(d, sid, "intervention", pids[0], "peak_change", value=peak)
    ED.remove_scenario(d, "sc-1")
    return d, sid, pids[0]


def add_chem(d, pids, name="Chem", f=0.5, event="2027-01-01", basis="dry", depth=(0.0, 10.0), analyte="total PAH (43)",
             end=None, intervention=True):
    sid = ED.add_scenario(d, name, endpoint=EQ.CONC_ENDPOINT)
    ED.set_scenario_field(d, sid, "cadence", "annual")
    if end:
        ED.set_scenario_field(d, sid, "end_date", end)
    for k, v in (("analyte", analyte), ("matrix", "marsh soil"), ("depth_top", depth[0]), ("depth_bottom", depth[1]),
                 ("depth_unit", "cm"), ("mass_basis", basis), ("decay", "first_order_half_life")):
        ED.set_metadata(d, sid, k, v)
    for pid in pids:
        ED.set_input(d, sid, "initial", pid, "initial_concentration", value=100.0)
        ED.set_input(d, sid, "reference", pid, "background", value=20.0)
        ED.set_input(d, sid, "reference", pid, "half_life", value=2.0)
    if intervention:
        ED.set_intervention(d, sid, True)
        ED.set_intervention_field(d, sid, "start_date", event)
        for pid in pids:
            ED.set_input(d, sid, "intervention", pid, "reduction_fraction", value=f)
    return sid


def chem_ws(**kw):
    d, pids = base(1)
    sid = add_chem(d, pids, **kw)
    ED.remove_scenario(d, "sc-1")
    return d, sid, pids[0]


def valid(d) -> WS.Workspace:
    ws, problems = ED.check(d)
    assert problems == [], problems
    return ws


# =====================================================================================================================
# 1. Contract

def test_ranges_need_both_finite_explicit_bounds_in_order():
    for bad, field in ((dict(low=None), "low"), (dict(high=None), "high"), (dict(low=2.0, high=1.0), "low"),
                       (dict(origin="evidence_adopted"), "origin"), (dict(basis=""), "basis"), (dict(low="1"), "low")):
        r = {**rng("r1", N, "retreat_rate", 0.5, 1.5), **bad}
        with pytest.raises(AN.AnalysisError) as e:
            AN.from_dict(gb_analysis(r))
        assert any(p.endswith(field) for p, _m in e.value.problems), e.value.problems
    with pytest.raises(AN.AnalysisError):
        AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, math.inf)))
    missing = rng("r1", N, "retreat_rate", 0.5, 1.5)
    del missing["high"]
    with pytest.raises(AN.AnalysisError, match="high"):
        AN.from_dict(gb_analysis(missing))


def test_duplicate_targets_and_ids_are_rejected():
    with pytest.raises(AN.AnalysisError, match="same input"):
        AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 1.5), rng("r2", N, "retreat_rate", 0.0, 2.0)))
    with pytest.raises(AN.AnalysisError, match="duplicate"):
        AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 1.5), rng("r1", W, "retreat_rate", 2.0, 3.0)))


def test_workspace_relative_range_problems_are_reported_per_range_not_dropped():
    ws = gb()
    a = AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 1.5, 2.0),            # central 1.0 outside the range
                                 rng("r2", N, "retreat_rate_typo", 0.0, 1.0),
                                 rng("r3", W, "retreat_rate", 2.0, 3.0, unit="m"),
                                 rng("r4", "nope", "retreat_rate", 0.0, 1.0),
                                 rng("r5", N, "start_date", 0.0, 1.0)))
    sres = SE.run(ws, a)
    assert sres.requested == 10 and sres.evaluated == 0 and not sres.complete
    assert {p.status for p in sres.perturbations} == {"invalid_range"}
    assert "outside the range" in pert(sres, "r1:low").reasons[0]
    assert "Dates, metadata and schedules stay fixed" in pert(sres, "r5:low").reasons[0]
    assert "no conversion" in pert(sres, "r3:high").reasons[0]


def test_missing_central_value_is_never_zero():
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.set_input(d, GB, "reference", N, "retreat_rate", value=None)
    ws = valid(d)
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.0, 1.0))))
    p = pert(sres, "r1:low")
    assert p.status == "invalid_range" and "never treated as zero" in p.reasons[0]


def test_demonstration_range_origin_needs_a_demonstration_workspace():
    d, sid, pid = cover_ws()
    ws = valid(d)
    a = AN.from_dict(analysis(ws.workspace_id, [rng("r1", pid, "initial_cover", 30, 50, sid=sid, unit="%")]))
    assert pert(SE.run(ws, a), "r1:low").status == "invalid_range"


# =====================================================================================================================
# 2. One input at a time, with known numbers

def test_constant_rate_sensitivity_known_changes():
    ws = gb()
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0))))
    assert sres.complete and sres.evaluated == 2
    ref = summ(sres, ws, "r1", "reference")
    assert (ref["central"], ref["low_value"], ref["high_value"]) == pytest.approx((10.0, 5.0, 20.0))
    assert (ref["low_change"], ref["high_change"]) == pytest.approx((-5.0, 10.0))
    itv = summ(sres, ws, "r1", "intervention")
    assert (itv["low_value"], itv["high_value"]) == pytest.approx((3.5, 18.5))
    dif = summ(sres, ws, "r1", "difference")                  # the rate change does not depend on the reference rate
    assert dif["low_value"] == pytest.approx(-1.5) and dif["spread"] == pytest.approx(0.0)
    assert dif["min_from"] == "central, low, high"            # ties are listed, not broken
    assert ref["min_from"] == "low" and ref["max_from"] == "high" and ref["date"] == END and ref["unit"] == "m"


def test_signed_effect_bounds_and_evaluated_ordering():
    ws = gb()
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", W, "rate_change", -2.0, 0.0))))
    dif = summ(sres, ws, "r1", "difference")
    assert (dif["central"], dif["low_value"], dif["high_value"]) == pytest.approx((-3.0, -6.0, 0.0))
    assert (dif["low_change"], dif["high_change"]) == pytest.approx((-3.0, 3.0))
    # Chemistry: a LOW reduction fraction gives the HIGHEST intervention value. The order comes from the results.
    d, sid, pid = chem_ws(f=0.5)
    ws2 = valid(d)
    s2 = SE.run(ws2, AN.from_dict(analysis(ws2.workspace_id, [rng("f", pid, "reduction_fraction", 0.0, 1.0, sid=sid,
                                                                    unit="fraction", origin="user_assumption")])))
    itv = summ(s2, ws2, "f", "intervention")
    assert itv["max_from"] == "low" and itv["min_from"] == "high"
    assert itv["high_value"] == pytest.approx(20.0)           # f = 1: background
    e_end = 80.0 * 2 ** -5                                    # excess after 10 years with a 2-year half-life
    assert itv["low_value"] == pytest.approx(20.0 + e_end) and itv["central"] == pytest.approx(20.0 + 0.5 * e_end)


def test_zero_width_range_reuses_the_central_result_deterministically():
    ws = gb()
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 1.0, 1.0))))
    assert [p.status for p in sres.perturbations] == ["same_as_central", "same_as_central"]
    assert sres.plan.runs_to_calculate == 0 and sres.plan.reused == 2
    central = sres.central[GB]
    assert all(p.calculation_id == central.calculation_id and p.rows == central.rows for p in sres.perturbations)
    assert summ(sres, ws, "r1", "reference")["spread"] == 0.0
    # A bound equal to the central value on one side only: that side is reused, the other is calculated.
    s2 = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 1.0, 1.5))))
    assert [p.status for p in s2.perturbations] == ["same_as_central", "calculated"]


def test_only_one_field_changes_per_perturbation_and_other_points_are_unchanged():
    ws = gb()
    a = AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0), rng("r2", W, "rate_change", -2.0, 0.0)))
    before_ws, before_a = WS.dumps(ws), AN.dumps(a)
    sres = SE.run(ws, a)
    assert WS.dumps(ws) == before_ws and AN.dumps(a) == before_a           # no input mutation
    orig = WS.to_dict(ws)
    for p in sres.perturbations:
        assert p.other_points_unchanged is True
        doc, path = SE.perturbed_document(ws, next(r for r in a.ranges if r.range_id == p.range_id), p.role, p.value)
        assert path == p.field_path
        changed = _diff(orig, doc)
        assert set(changed) <= {path, path.replace(".value", ".origin")}, changed
        assert path in changed
    assert pert(sres, "r1:low").field_path == "scenarios[0].reference.parameters.gb-pt-north.retreat_rate.value"


def _diff(a, b, path=""):
    if isinstance(a, dict):
        out = []
        for k in set(a) | set(b):
            out += _diff(a.get(k), b.get(k), f"{path}.{k}" if path else k)
        return out
    if isinstance(a, list):
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += _diff(x, y, f"{path}[{i}]")
        return out
    return [] if a == b else [path]


def test_adopted_value_keeps_its_source_and_the_bound_is_a_user_assumption():
    d = ED.import_text(GRAND_BAY.read_bytes())
    d["evidence_refs"].append({"ref_id": "ev1", "kind": "citation", "citation": "Example", "target": "", "locator": "",
                               "url": ""})
    inp = ED.get_input(d, GB, "reference", N, "retreat_rate")
    inp.update(origin="evidence_adopted", source_ref="ev1", adoption={
        "candidate_id": "gb-x", "adapter": "test", "source_artifact": "results/x.csv", "source_sha256": "0" * 64,
        "hash_policy": "raw-bytes", "adopted": {"value": 1.0, "unit": "m/yr"}, "status": "as_adopted", "transfer": []})
    ws = valid(d)
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 1.5, origin="user_assumption"))))
    p = pert(sres, "r1:low")
    assert p.status == "calculated" and p.input_origin == "evidence_adopted" and p.source_ref == "ev1"
    assert p.perturbed_origin == "user_assumption"
    rec = SE.record(sres, ws, RUNTIME)["runs"][0]
    assert rec["range_origin"] == "user_assumption" and rec["input_source_ref"] == "ev1"


# =====================================================================================================================
# 3. Invalid perturbations: never clipped, never dropped

def test_invalid_vegetation_perturbation_is_a_domain_error():
    d, sid, pid = cover_ws(c0=40.0, peak=10.0)
    ws = valid(d)
    a = AN.from_dict(analysis(ws.workspace_id, [rng("pk", pid, "peak_change", -20.0, 70.0, sid=sid,
                                                    unit="percentage points", origin="user_assumption")]))
    sres = SE.run(ws, a)
    lo, hi = pert(sres, "pk:low"), pert(sres, "pk:high")
    assert lo.status == "calculated" and hi.status == "domain_error" and "110" in hi.reasons[0]
    assert sres.evaluated == 1 and sres.failed == 1 and not sres.complete
    assert "INCOMPLETE" in sres.status_text() and "pk:high" in sres.status_text()
    row = summ(sres, ws, "pk", "intervention")
    assert row["status"] == "incomplete" and row["high_value"] is None and row["low_value"] is not None
    order = SE.display_order(SE.summary(sres, ws), "intervention")
    assert order[-1]["range_id"] == "pk" and order[-1]["position"] is None
    env = SE.envelope(sres, sid, pid)
    assert env and all(not e["complete"] and e["failed"] == 1 for e in env)


def test_invalid_chemistry_perturbations_use_existing_domain_checks():
    d, sid, pid = chem_ws(f=0.5)
    ws = valid(d)
    a = AN.from_dict(analysis(ws.workspace_id, [
        rng("bg", pid, "background", 10.0, 150.0, sid=sid, unit="mg/kg", origin="user_assumption"),
        rng("hl", pid, "half_life", 0.0, 4.0, sid=sid, unit="yr", origin="user_assumption"),
        rng("f", pid, "reduction_fraction", 0.2, 1.2, sid=sid, unit="fraction", origin="user_assumption")]))
    sres = SE.run(ws, a)
    st = {p.run_id: p.status for p in sres.perturbations}
    assert st == {"bg:low": "calculated", "bg:high": "invalid_input", "f:low": "calculated", "f:high": "invalid_input",
                  "hl:low": "invalid_input", "hl:high": "calculated"}
    assert any("above the initial concentration" in r for r in pert(sres, "bg:high").reasons)
    assert any("greater than 0" in r for r in pert(sres, "hl:low").reasons)
    assert any("at most 1" in r for r in pert(sres, "f:high").reasons)
    assert sres.requested == 6 and sres.failed == 3


def test_numerical_overflow_is_a_calculation_error():
    ws = gb()
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.0, 1e308))))
    assert pert(sres, "r1:high").status == "calculation_error"


# =====================================================================================================================
# 4. Identity, workload and replay

def test_central_identities_unchanged_and_analysis_identity_tracks_bounds():
    ws = gb()
    assert WS.input_identity(ws)["input_id"] == "c7a2eb91c9a00fad"                # the pinned S1 input identity
    central_before = RT.run(ws).result(GB).calculation_id
    d0 = ED.grand_bay_demo()                                                     # the pinned S3-S5 calculation ID
    ED.set_input(d0, GB, "reference", W, "retreat_rate", value=3.0)
    w0 = valid(d0)
    s0 = SE.run(w0, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0))))
    assert s0.central[GB].calculation_id == "6e2c12769e9065d5"
    a1 = AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0)))
    s1 = SE.run(ws, a1)
    assert s1.central[GB].calculation_id == central_before
    assert WS.input_identity(ws) == WS.input_identity(gb())
    i1 = AN.identity(ws, a1)
    i_bound = AN.identity(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.5))))
    i_basis = AN.identity(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0, basis="other words"))))
    i_origin = AN.identity(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0, origin="user_assumption"))))
    i_inactive = AN.identity(ws, AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0),
                                                          rng("r2", W, "retreat_rate", 1.0, 3.0, active=False))))
    assert i_bound["sensitivity_sha256"] != i1["sensitivity_sha256"]
    assert i_origin["sensitivity_sha256"] != i1["sensitivity_sha256"]
    assert i_basis["sensitivity_sha256"] == i1["sensitivity_sha256"]             # display text
    assert i_inactive["sensitivity_sha256"] == i1["sensitivity_sha256"]          # inactive ranges evaluate nothing
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.set_input(d, GB, "reference", S, "retreat_rate", value=0.5)               # a central input of the varied scenario
    assert AN.identity(valid(d), a1)["sensitivity_sha256"] != i1["sensitivity_sha256"]


def test_workspace_without_analysis_imports_unchanged():
    for path in (GRAND_BAY, CUSTOM):
        imp = AN.parse_text(path.read_bytes())
        assert imp.workspace_identity == WS.parse_text(path.read_bytes()).identity
        assert imp.analysis.ranges == () and imp.analysis.comparisons == () and imp.analysis.aggregations == ()
        exp = json.dumps(WS.export_record(imp.workspace, RUNTIME))
        assert AN.parse_text(exp).workspace_identity == imp.workspace_identity


def test_workload_limits_are_planned_before_execution(monkeypatch):
    ws = gb()
    a = AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0), rng("r2", W, "retreat_rate", 2.0, 3.0),
                                 rng("r3", S, "retreat_rate", 0.4, 0.4)))
    pl = SE.plan(ws, a)
    assert (pl.requested, pl.runs_to_calculate, pl.reused, pl.within_limits) == (6, 4, 2, True)
    assert pl.estimated_rows == 4 * len(RT.run(ws).result(GB).rows)
    monkeypatch.setattr(AN, "MAX_RUNS", 3)
    assert not SE.plan(ws, a).within_limits
    with pytest.raises(AN.AnalysisError, match="limit"):
        SE.run(ws, a)
    monkeypatch.setattr(AN, "MAX_RUNS", 40)
    monkeypatch.setattr(AN, "MAX_ROWS", 10)
    with pytest.raises(AN.AnalysisError, match="rows"):
        SE.run(ws, a)


def test_analysis_export_import_replay_is_identical():
    ws = gb()
    a = AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.0), rng("r2", W, "rate_change", -2.0, 0.0),
                                 comparisons=[_cmp("c1", GB, "reference", GB, "intervention")],
                                 aggregations=[_agg("g1", [(N, 1), (W, 1), (S, 1)])]))
    text = AN.export_text(ws, a, RUNTIME)
    imp = AN.parse_text(text)
    assert imp.identity_matches is True
    assert AN.dumps(imp.analysis) == AN.dumps(a) and WS.dumps(imp.workspace) == WS.dumps(ws)
    s1, s2 = SE.run(ws, a), SE.run(imp.workspace, imp.analysis)
    assert SE.csv_text(s1) == SE.csv_text(s2)
    assert SE.compare_record(SE.record_text(s1, ws, RUNTIME), s2)["status"] == "matches"
    rec = SE.record(s1, ws, RUNTIME)
    assert rec["counts"] == {"requested": 4, "evaluated": 4, "failed": 0} and rec["method_label"] == AN.METHOD_LABEL
    # An edited bound no longer matches the downloaded record.
    a3 = AN.from_dict(gb_analysis(rng("r1", N, "retreat_rate", 0.5, 2.5), rng("r2", W, "rate_change", -2.0, 0.0)))
    assert SE.compare_record(SE.record_text(s1, ws, RUNTIME), SE.run(ws, a3))["status"] == "differs"
    # A tampered export is reported, and source references stay inert text.
    raw = json.loads(text)
    raw["analysis"]["sensitivity"]["ranges"][0]["high"] = 3.0
    assert AN.parse_text(json.dumps(raw)).identity_matches is False
    raw["analysis"]["workspace_id"] = "other"
    with pytest.raises(AN.AnalysisError, match="does not match"):
        AN.parse_text(json.dumps(raw))


def test_import_rejects_unsafe_or_malformed_files():
    ws = gb()
    good = AN.export_text(ws, AN.from_dict(gb_analysis()), RUNTIME)
    with pytest.raises((AN.AnalysisError, WS.WorkspaceError), match="NaN"):
        AN.parse_text(good.replace('"schema_version": "shoreline-scenario-analysis/1"',
                                   '"schema_version": "shoreline-scenario-analysis/1", "x": NaN'))
    with pytest.raises((AN.AnalysisError, WS.WorkspaceError), match="duplicate"):
        AN.parse_text('{"export_version": "a", "export_version": "b"}')
    with pytest.raises(AN.AnalysisError, match="unknown field"):
        AN.parse_text(good.replace('"label"', '"script": "x", "label"', 1))
    with pytest.raises(AN.AnalysisError, match="limit"):
        AN.parse_text(b" " * (AN.MAX_IMPORT_BYTES + 1))


# =====================================================================================================================
# 5. Comparisons

def _cmp(cid, s1, a1, s2, a2, q="value", p1="", p2=""):
    first = {"scenario_id": s1, "arm": a1, **({"point_id": p1} if p1 else {})}
    second = {"scenario_id": s2, "arm": a2, **({"point_id": p2} if p2 else {})}
    return {"comparison_id": cid, "first": first, "second": second, "quantity": q, "note": ""}


def _compare(d, *comps):
    ws = valid(d)
    a = AN.from_dict(analysis(ws.workspace_id, comparisons=list(comps)))
    wrun = RT.run(ws)
    return [CP.compare(ws, wrun, c) for c in a.comparisons]


def test_scenario_difference_at_matching_points():
    d = ED.import_text(GRAND_BAY.read_bytes())
    v = ED.add_scenario(d, "Variant", copy_from=GB)
    ED.set_input(d, v, "intervention", N, "rate_change", value=-1.0)
    [res] = _compare(d, _cmp("c1", GB, "intervention", v, "intervention"))
    assert res.status == "compared" and res.pairs == ((N, N), (S, S), (W, W))
    end = {r["first_point"]: r["difference"] for r in res.rows if r["date"] == END}
    assert end == pytest.approx({N: -1.5, W: 0.0, S: 0.0})                       # -0.5 m/yr more over 3 years; ties kept
    assert res.difference_unit == "m" and "not evidence of treatment effectiveness" in res.label


def test_cross_endpoint_and_missing_arm_comparisons_are_refused():
    d = ED.import_text(GRAND_BAY.read_bytes())
    c = ED.add_scenario(d, "Cover", endpoint=EQ.COVER_ENDPOINT)
    for pid in ED.scenario(d, c)["point_ids"]:
        ED.set_input(d, c, "initial", pid, "initial_cover", value=50.0)
    [res, res2] = _compare(d, _cmp("c1", GB, "reference", c, "reference"), _cmp("c2", GB, "reference", c, "intervention"))
    assert res.status == "incompatible" and "never compared" in res.reasons[0] and not res.rows
    assert res2.status == "incompatible" and any("no intervention arm" in x for x in res2.reasons)


def test_chemistry_compatibility_beyond_endpoint_and_unit():
    d, pids = base(1)
    a = add_chem(d, pids, "A")
    b = add_chem(d, pids, "B", basis="wet")
    c = add_chem(d, pids, "C", depth=(0.0, 5.0))
    e = add_chem(d, pids, "E", analyte="total PAH (16)")
    same = add_chem(d, pids, "Same", f=0.25)
    ED.remove_scenario(d, "sc-1")
    r_b, r_c, r_e, r_ok = _compare(d, _cmp("b", a, "intervention", b, "intervention"),
                                   _cmp("c", a, "intervention", c, "intervention"),
                                   _cmp("e", a, "intervention", e, "intervention"),
                                   _cmp("ok", a, "intervention", same, "intervention"))
    assert r_b.status == "incompatible" and "mass_basis" in r_b.reasons[0]
    assert r_c.status == "incompatible" and "depth_bottom" in r_c.reasons[0]
    assert r_e.status == "incompatible" and "analyte" in r_e.reasons[0]
    assert r_ok.status == "compared"


def test_pre_and_post_event_rows_keep_their_order_and_are_not_interpolated():
    d, pids = base(1)
    a = add_chem(d, pids, "A", f=0.5)
    ref_only = add_chem(d, pids, "R", intervention=False)
    b = add_chem(d, pids, "B", f=1.0)
    ED.remove_scenario(d, "sc-1")
    r1, r2 = _compare(d, _cmp("x", a, "intervention", ref_only, "reference"), _cmp("y", a, "intervention", b, "intervention"))
    e1 = 80.0 * 2 ** -0.5                                      # excess on the event date, one year after the start
    ev = [r for r in r1.rows if r["date"] == "2027-01-01"]
    assert [r["side"] for r in ev] == ["pre", "post"]
    assert ev[0]["first"] == pytest.approx(20 + e1) and ev[0]["difference"] == pytest.approx(0.0)
    assert ev[1]["first"] == pytest.approx(20 + 0.5 * e1) and ev[1]["difference"] == pytest.approx(0.5 * e1)
    ev2 = [r for r in r2.rows if r["date"] == "2027-01-01"]
    assert [(r["side"], round(r["second"], 6)) for r in ev2] == [("pre", round(20 + e1, 6)), ("post", 20.0)]
    assert len(r1.rows) == 12                                  # 11 annual dates + one extra event row


def test_different_horizons_and_cadences_use_shared_dates_only():
    d = ED.import_text(GRAND_BAY.read_bytes())
    v = ED.add_scenario(d, "Short", copy_from=GB)
    ED.set_scenario_field(d, v, "end_date", "2031-01-01")
    ED.set_scenario_field(d, v, "cadence", "monthly")
    [res] = _compare(d, _cmp("c", GB, "reference", v, "reference"))
    assert res.status == "compared"
    dates = sorted({r["date"] for r in res.rows})
    assert dates == [f"{y}-01-01" for y in range(2026, 2032)]                    # annual dates up to the shorter horizon
    assert any("Horizons differ" in n for n in res.notes) and any("intervals differ" in n for n in res.notes)
    assert all(r["difference"] == pytest.approx(0.0) for r in res.rows)


def test_retreat_cross_point_needs_change_from_initial_and_explains_initial_offsets():
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.set_input(d, GB, "initial", W, "initial_cumulative_retreat", value=3.0)
    bad, good = _compare(d, _cmp("a", GB, "reference", GB, "reference", "value", N, W),
                         _cmp("b", GB, "reference", GB, "reference", "change_from_initial", N, W))
    assert bad.status == "incompatible" and "different reference lines" in bad.reasons[0]
    assert good.status == "compared"
    assert [r["difference"] for r in good.rows if r["date"] == END] == pytest.approx([15.0])     # 25 - 10
    assert any("Initial conditions differ" in n for n in good.notes)


def test_vegetation_differences_are_in_percentage_points():
    d, sid, pid = cover_ws(c0=40.0, peak=10.0)
    v = ED.add_scenario(d, "Variant", copy_from=sid)
    ED.set_input(d, v, "intervention", pid, "peak_change", value=20.0)
    [res] = _compare(d, _cmp("c", sid, "intervention", v, "intervention"))
    assert res.difference_unit == "percentage points"
    assert [r["difference"] for r in res.rows if r["date"] == "2029-01-01"] == pytest.approx([10.0])


# =====================================================================================================================
# 6. Weighted summaries

def _agg(gid, weights, arm="reference", q="change_from_initial", basis=None, policy="withhold", explanation="", datum="",
         sid=GB):
    basis = basis or ("equal_points" if len({w for _p, w in weights}) == 1 else "user_stated_other")
    return {"aggregation_id": gid, "scenario_id": sid, "arm": arm, "quantity": q,
            "weights": [{"point_id": p, "weight": w} for p, w in weights], "weight_basis": basis,
            "explanation": explanation or ("stated for the test" if basis != "equal_points" else ""),
            "normalization": AN.NORMALIZATION, "missing_policy": policy, "shared_datum": datum}


def _aggregate(d_or_ws, g, sens_ranges=()):
    ws = d_or_ws if isinstance(d_or_ws, WS.Workspace) else valid(d_or_ws)
    a = AN.from_dict(analysis(ws.workspace_id, sens_ranges, aggregations=[g]))
    sres = SE.run(ws, a) if sens_ranges else None
    return CP.aggregate(ws, RT.run(ws), a.aggregations[0], sres)


def _end(res):
    return [r["value"] for r in res.rows if r["date"] == END][-1]


def test_weighted_means_with_known_answers():
    eq = _aggregate(gb(), _agg("g", [(N, 1), (W, 1), (S, 1)]))
    assert eq.status == "summarised" and _end(eq) == pytest.approx(13.0)
    assert any("not an area-weighted estimate" in n for n in eq.notes)
    wt = _aggregate(gb(), _agg("g", [(N, 1), (W, 1), (S, 2)]))
    assert _end(wt) == pytest.approx((10 + 25 + 8) / 4)
    assert [w["normalized_weight_used"] for w in wt.weights] == pytest.approx([0.25, 0.25, 0.5])
    zero = _aggregate(gb(), _agg("g", [(N, 1), (W, 0), (S, 1)], explanation="west excluded"))
    assert _end(zero) == pytest.approx(7.0) and zero.weights[1]["why"] == "weight 0: excluded"
    dif = _aggregate(gb(), _agg("g", [(N, 1), (W, 1), (S, 1)], arm="intervention", q="difference_from_reference"))
    assert _end(dif) == pytest.approx(-1.5)


@pytest.mark.parametrize("weights,match", [([(N, -1.0), (W, 1.0)], "negative"), ([(N, 0.0), (W, 0.0)], "positive"),
                                           ([(N, math.nan), (W, 1.0)], "finite"), ([(N, None), (W, 1.0)], "never treated"),
                                           ([(N, 1.0), (N, 1.0)], "duplicate")])
def test_invalid_weights_are_rejected(weights, match):
    with pytest.raises(AN.AnalysisError, match=match):
        AN.from_dict(gb_analysis(aggregations=[_agg("g", weights, basis="user_stated_other")]))


def test_weight_basis_rules():
    with pytest.raises(AN.AnalysisError, match="same positive weight"):
        AN.from_dict(gb_analysis(aggregations=[_agg("g", [(N, 1), (W, 2)], basis="equal_points")]))
    g = _agg("g", [(N, 1), (W, 2)], basis="user_stated_area")
    g["explanation"] = ""
    with pytest.raises(AN.AnalysisError, match="explain"):
        AN.from_dict(gb_analysis(aggregations=[g]))


def test_missing_positive_weight_point_withholds_and_never_renormalises_silently():
    d = ED.import_text(GRAND_BAY.read_bytes())
    ED.select_point(d, GB, S, False)
    held = _aggregate(d, _agg("g", [(N, 1), (W, 1), (S, 1)]))
    assert held.status == "withheld" and not held.rows and S in held.reasons[0]
    avail = _aggregate(d, _agg("g", [(N, 1), (W, 1), (S, 1)], policy="available_case"))
    assert avail.status == "summarised_available_case" and _end(avail) == pytest.approx(17.5)
    assert "omitted gb-pt-south" in avail.notes[0] and "from a total of 3 to 2" in avail.notes[0]
    w = {x["point_id"]: x for x in avail.weights}
    assert w[S]["normalized_weight_stated"] == pytest.approx(1 / 3) and w[S]["normalized_weight_used"] == 0.0
    assert w[N]["normalized_weight_used"] == pytest.approx(0.5)
    zero_missing = _aggregate(d, _agg("g", [(N, 1), (W, 1), (S, 0)], explanation="south excluded"))
    assert zero_missing.status == "summarised"                    # a zero-weight point is not needed


def test_retreat_absolute_values_need_a_shared_datum_and_concentration_is_not_mass():
    res = _aggregate(gb(), _agg("g", [(N, 1), (W, 1)], q="value"))
    assert res.status == "incompatible" and "own reference line" in res.reasons[0]
    ok = _aggregate(gb(), _agg("g", [(N, 1), (W, 1)], q="value", datum="Both offsets from the 2026 survey baseline."))
    assert ok.status == "summarised" and _end(ok) == pytest.approx(17.5)
    d, pids = base(2)
    sid = add_chem(d, pids)
    ED.remove_scenario(d, "sc-1")
    chem = _aggregate(d, _agg("g", [(pids[0], 1), (pids[1], 1)], arm="intervention", q="value", sid=sid))
    assert any("not a contaminant mass" in n for n in chem.notes)
    assert [r["side"] for r in chem.rows if r["date"] == "2027-01-01"] == ["pre", "post"]


def test_aggregated_sensitivity_is_computed_per_evaluated_run():
    ranges = [rng("r1", N, "retreat_rate", 0.5, 1.5), rng("r2", W, "retreat_rate", 2.0, 3.0)]
    res = _aggregate(gb(), _agg("g", [(N, 1), (W, 1), (S, 1)]), ranges)
    vals = {x["run_id"]: x["value"] for x in res.sensitivity}
    assert vals == pytest.approx({"central": 13.0, "r1:low": 34 / 3, "r1:high": 44 / 3, "r2:low": 34 / 3,
                                  "r2:high": 44 / 3})
    lo, hi = min(vals.values()), max(vals.values())
    assert lo == pytest.approx(34 / 3)                            # not (5 + 20 + 4) / 3 = 9.667 from per-point minima
    assert hi == pytest.approx(44 / 3)                            # not (15 + 30 + 4) / 3 = 16.333 from per-point maxima
    assert "recomputed for each evaluated sensitivity run" in res.sensitivity_note


def test_aggregated_sensitivity_reports_failed_runs_as_incomplete():
    d, sid, pid = cover_ws(c0=40.0, peak=10.0)
    ws = valid(d)
    res = _aggregate(ws, _agg("g", [(pid, 1)], arm="intervention", q="value", sid=sid),
                     [rng("pk", pid, "peak_change", -20.0, 70.0, sid=sid, unit="percentage points",
                          origin="user_assumption")])
    assert "INCOMPLETE" in res.sensitivity_note and "pk:high" in res.sensitivity_note
    assert next(x for x in res.sensitivity if x["run_id"] == "pk:high")["value"] is None


# =====================================================================================================================
# 7. Display order and ties

def test_ties_share_a_display_position_and_incomplete_ranges_are_unranked():
    ws = gb()
    sres = SE.run(ws, AN.from_dict(gb_analysis(rng("a", N, "retreat_rate", 0.5, 1.5),          # spread 10 m
                                               rng("b", S, "retreat_rate", -0.1, 0.9),         # spread 10 m
                                               rng("c", W, "retreat_rate", 2.4, 2.6))))        # spread 2 m
    order = SE.display_order(SE.summary(sres, ws), "reference")
    assert [(x["range_id"], x["position"], x["tied"]) for x in order] == [("a", 1, True), ("b", 1, True), ("c", 2, False)]


# =====================================================================================================================
# 8. Report

def test_report_escapes_text_and_describes_the_exact_snapshot():
    d = ED.import_text(GRAND_BAY.read_bytes())
    d["title"] = "<script>alert('t')</script> & co"
    ED.set_intervention_field(d, GB, "basis", "<img src=x onerror=alert(1)>")
    d["evidence_refs"].append({"ref_id": "ev-js", "kind": "citation", "citation": "\"><svg onload=alert(1)>",
                               "target": "", "locator": "", "url": "https://example.org/?q=<b>"})
    ws = valid(d)
    a = AN.from_dict(analysis(ws.workspace_id, [rng("r1", N, "retreat_rate", 0.5, 2.0, basis="<b>bold</b>"),
                                                rng("r2", N, "rate_change", -1.0, 0.0)],
                              comparisons=[_cmp("c1", GB, "reference", GB, "intervention")],
                              aggregations=[_agg("g1", [(N, 1), (W, 1), (S, 1)])]))
    wrun = RT.run(ws)
    sres = SE.run(ws, a)
    comps, aggs = RP.snapshot(ws, a, wrun, sres)
    html = RP.build_html(ws, a, wrun, sres, comps, aggs, [], RUNTIME)
    lower = html.lower()
    assert "<script" not in lower and "<img" not in lower and "<svg" not in lower and "href=" not in lower
    assert "&lt;script&gt;" in html and "&lt;img src=x onerror=alert(1)&gt;" in html and "&lt;b&gt;bold&lt;/b&gt;" in html
    assert AN.identity(ws, a)["analysis_id"] in html and WS.input_identity(ws)["input_id"] in html
    assert AN.METHOD_LABEL in html and "not a confidence interval" in html and "Common-time rule" in html
    assert "Equal-point mean" in html and "Limitations" in html and "Not available in this version" in html
    assert "workspace identity_policy" in html and "analysis identity_policy" in html          # neither hides the other
    assert str(ROOT) not in html and "\\Users\\" not in html
    for p in sres.perturbations:
        assert p.run_id in html
    # A later edit gives a different analysis ID, so an earlier report cannot be mistaken for the current inputs.
    a2 = AN.from_dict(analysis(ws.workspace_id, [rng("r1", N, "retreat_rate", 0.5, 3.0)]))
    assert AN.identity(ws, a2)["analysis_id"] not in html


def test_report_without_analysis_and_custom_workspace_without_evidence():
    ws = WS.parse_text(CUSTOM.read_bytes()).workspace
    a = AN.from_dict(AN.empty(ws.workspace_id))
    wrun = RT.run(ws)
    html = RP.build_html(ws, a, wrun, None, [], [], [], RUNTIME)
    assert "No sensitivity analysis was run" in html and "No adopted evidence values" in html
    assert html.startswith("<!DOCTYPE html>")


def test_modules_do_not_import_streamlit_or_the_assessment_pathway():
    import subprocess
    import sys
    code = ("import sys; import src.shoreline_remediation.scenario_studio.report, "
            "src.shoreline_remediation.scenario_studio.sensitivity, src.shoreline_remediation.scenario_studio.compare; "
            "bad=[m for m in ('streamlit','src.shoreline_remediation.decision_pipeline',"
            "'src.shoreline_remediation.assessment_screening') if m in sys.modules]; print(bad); sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_incompatibility_is_reported_even_when_a_scenario_was_not_calculated():
    d = ED.import_text(GRAND_BAY.read_bytes())
    c = ED.add_scenario(d, "Cover (not entered)", endpoint=EQ.COVER_ENDPOINT)          # inputs missing: not calculated
    v = ED.add_scenario(d, "Retreat (not entered)")
    incompatible, unavailable = _compare(d, _cmp("a", GB, "reference", c, "reference"),
                                         _cmp("b", GB, "reference", v, "reference"))
    assert incompatible.status == "incompatible"
    assert unavailable.status == "unavailable" and "was not calculated" in unavailable.reasons[0]
