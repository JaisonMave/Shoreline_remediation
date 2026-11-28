"""Scenario Studio Stage S8: the quick scenario builder (scenario_studio.quick), without Streamlit.

These tests check software behaviour: workspace construction, origins, applicability, determinism and the separation from the
Evidence Assessment. They are not scientific validation; the starter values are illustrative assumptions.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import editor as ED, equations as EQ, quick as Q, retreat as RT, workspace as WS

ROOT = Path(__file__).resolve().parents[1]
TODAY = dt.date(2026, 11, 28)
# S8 and S8.1 tests check the first equation versions (constant rate, temporary cover change); S8.2 made recovery shapes the
# default, and its tests are at the end.
LIN = ((EQ.RETREAT_ENDPOINT, EQ.RETREAT_EQUATION), (EQ.COVER_ENDPOINT, EQ.COVER_EQUATION))


def build(lat=36.53, lon=-6.29, habitat="marsh", **kw):
    kw.setdefault("shapes", LIN)
    return Q.build(Q.QuickRequest(lat, lon, habitat, **kw), today=TODAY)


@pytest.mark.parametrize("lat,lon", [(29.30, -89.90), (36.53, -6.29), (-33.86, 151.21), (64.1, -21.9), (0.0, 179.999),
                                     (-12.5, -180.0)])
def test_any_coordinate_gives_a_valid_workspace(lat, lon):
    d = build(lat, lon)
    ws = WS.from_dict(ED.clean(d))
    assert len(ws.points) == 1
    p = ws.points[0]
    assert (p.lat, p.lon) == (lat, lon) and p.designation == "hypothetical"
    assert d["location"]["origin"] == "custom" and d["demonstration"] is False


def test_three_processes_calculated_for_salt_marsh():
    run = Q.run(build())
    by_ep = {r.scenario_id: r for r in run.results}
    assert sorted(by_ep) == ["sc-1", "sc-2", "sc-3"]
    assert all(r.calculated for r in run.results)
    d = build()
    assert {s["endpoint"] for s in d["scenarios"]} == set(Q.ENDPOINTS)
    assert all(s["cadence"] == "monthly" for s in d["scenarios"])


def test_starter_values_reproduce_the_equations():
    d = build(horizon_years=10)
    run = Q.run(d)
    ends = {}
    for s in d["scenarios"]:
        rows = run.result(s["scenario_id"]).rows
        ends[s["endpoint"]] = {r["arm"]: r["value"] for r in rows if r["date"] == s["end_date"]}
    # retreat: 1 m/yr for 10 yr; -0.3 m/yr for 5 yr of effect
    assert ends[EQ.RETREAT_ENDPOINT][RT.REFERENCE_ARM] == pytest.approx(10.0, abs=0.01)
    assert ends[EQ.RETREAT_ENDPOINT][RT.INTERVENTION_ARM] == pytest.approx(8.5, abs=0.01)
    # cover: temporary change, back to the reference after year 4
    assert ends[EQ.COVER_ENDPOINT][RT.REFERENCE_ARM] == ends[EQ.COVER_ENDPOINT][RT.INTERVENTION_ARM] == 60.0
    # concentration: background 10 + 90 * 2^-5 under the reference; half of the excess removed at year 1
    assert ends[EQ.CONC_ENDPOINT][RT.REFERENCE_ARM] == pytest.approx(10 + 90 / 32, rel=1e-3)
    assert ends[EQ.CONC_ENDPOINT][RT.INTERVENTION_ARM] == pytest.approx(10 + 45 / 32, rel=1e-3)


def test_every_value_is_a_labelled_user_assumption():
    rows = Q.assumption_rows(build())
    assert rows
    for x in rows:
        assert x["origin"] == "user_assumption"
        assert x["starter"] and Q.STARTER_SET_ID in x["note"] and "not measured" in x["note"]
    d = build()
    for s in d["scenarios"]:
        assert s["intervention"]["basis"] == Q.INTERVENTION_BASIS
        assert not s.get("evidence_refs")
    assert not d["evidence_refs"]


def test_starters_are_generic_round_values_not_site_values():
    """The starters are round numbers with a reason each. They are not the adopted Grand Bay rate or Bay Jimmy anchors."""
    for (endpoint, role, param), st in Q.STARTERS.items():
        assert st.why and endpoint in Q.ENDPOINTS and role in EQ.ROLES
        assert st.value == round(st.value, 1)
    assert 1.319758 not in {s.value for s in Q.STARTERS.values()}      # the Grand Bay BHM rate (S4 browser journey)


def test_rocky_shore_gets_no_retreat_rate_starter():
    d = build(habitat="esi_1A")
    run = Q.run(d)
    sid = Q.scenario_id(d, EQ.RETREAT_ENDPOINT)
    r = run.result(sid)
    assert r.status == "missing_inputs"
    assert any(Q.NO_STARTER_REASON in x for x in r.reasons)
    inp = ED.get_input(d, sid, "reference", Q.POINT_ID, "retreat_rate")
    assert inp["value"] is None                        # never zero-filled
    assert run.result(Q.scenario_id(d, EQ.CONC_ENDPOINT)).calculated


def test_rocky_retreat_calculates_once_the_user_enters_rates():
    over = ((EQ.RETREAT_ENDPOINT, "reference", "retreat_rate", 0.05), (EQ.RETREAT_ENDPOINT, "intervention", "rate_change", 0.0))
    d = build(habitat="esi_8A", overrides=over)
    r = Q.run(d).result(Q.scenario_id(d, EQ.RETREAT_ENDPOINT))
    assert r.calculated
    inp = ED.get_input(d, Q.scenario_id(d, EQ.RETREAT_ENDPOINT), "reference", Q.POINT_ID, "retreat_rate")
    assert inp["note"] == Q.USER_NOTE and inp["origin"] == "user_assumption"


@pytest.mark.parametrize("habitat", ["beach_fine", "beach_coarse", "beach_mixed", "beach_gravel", "esi_1A", "esi_8A"])
def test_unvegetated_shores_have_no_cover_trajectory(habitat):
    d = build(habitat=habitat)
    assert Q.scenario_id(d, EQ.COVER_ENDPOINT) is None
    assert Q.applicable_endpoints(habitat)[EQ.COVER_ENDPOINT] == Q.COVER_NOT_APPLICABLE


@pytest.mark.parametrize("habitat", ["marsh", "mangrove"])
def test_vegetated_shores_have_cover(habitat):
    assert Q.scenario_id(build(habitat=habitat), EQ.COVER_ENDPOINT) is not None


def test_override_replaces_the_starter_and_changes_identity():
    base = build()
    over = build(overrides=((EQ.RETREAT_ENDPOINT, "reference", "retreat_rate", 2.5),))
    sid = Q.scenario_id(over, EQ.RETREAT_ENDPOINT)
    inp = ED.get_input(over, sid, "reference", Q.POINT_ID, "retreat_rate")
    assert inp["value"] == 2.5 and inp["note"] == Q.USER_NOTE
    a, b = Q.run(base), Q.run(over)
    assert a.result(sid).calculation_id != b.result(sid).calculation_id
    other = Q.scenario_id(base, EQ.CONC_ENDPOINT)
    assert a.result(other).calculation_id == b.result(other).calculation_id      # processes are independent


def test_cleared_override_blocks_only_that_process():
    d = build(overrides=((EQ.COVER_ENDPOINT, "initial", "initial_cover", None),))
    run = Q.run(d)
    assert run.result(Q.scenario_id(d, EQ.COVER_ENDPOINT)).status == "missing_inputs"
    assert run.result(Q.scenario_id(d, EQ.RETREAT_ENDPOINT)).calculated


def test_out_of_domain_override_is_reported_not_clipped():
    d = build(overrides=((EQ.COVER_ENDPOINT, "intervention", "peak_change", 70.0),))
    assert Q.run(d).result(Q.scenario_id(d, EQ.COVER_ENDPOINT)).status == "domain_error"


def test_same_request_same_identity_and_bytes():
    a, b = build(), build()
    assert ED.dumps(a) == ED.dumps(b)
    assert RT.run_csv_text(Q.run(a)) == RT.run_csv_text(Q.run(b))
    assert build(lat=36.54)["workspace_id"] != a["workspace_id"]


def test_horizon_and_intervention_dates():
    d = build(horizon_years=3)
    for s in d["scenarios"]:
        assert s["start_date"] == "2026-01-01" and s["end_date"] == "2029-01-01"
        assert all(v <= s["end_date"] for k, v in s["intervention"].items() if k.endswith("_date") and v)


@pytest.mark.parametrize("bad", [dict(lat=91.0), dict(lon=181.0), dict(lat=float("nan")), dict(habitat="tidal_flat"),
                                 dict(horizon_years=2), dict(horizon_years=31),
                                 dict(overrides=(("x", "initial", "y", 1.0),)),
                                 dict(overrides=((EQ.RETREAT_ENDPOINT, "reference", "retreat_rate", float("inf")),))])
def test_invalid_requests_are_refused(bad):
    kw = dict(lat=10.0, lon=10.0, habitat="marsh")
    kw.update(bad)
    with pytest.raises(Q.QuickError):
        Q.build(Q.QuickRequest(kw.pop("lat"), kw.pop("lon"), kw.pop("habitat"), **kw), today=TODAY)


@pytest.mark.parametrize("lon,expected", [(190.0, -170.0), (-190.0, 170.0), (180.0, 180.0), (-180.0, -180.0), (0.5, 0.5)])
def test_longitude_wrap(lon, expected):
    assert Q.normalise_lon(lon) == pytest.approx(expected)


def test_habitat_mapping_uses_recognised_habitats():
    for name in Q.HABITAT_FOR_ASSESSMENT.values():
        assert WS._habitat_problem(name) == "", name


def test_quick_workspace_replays_through_the_cli(tmp_path):
    src = tmp_path / "quick.json"
    src.write_text(ED.dumps(build()), encoding="utf-8")
    out = tmp_path / "run"
    proc = subprocess.run([sys.executable, "-m", "src.shoreline_remediation.scenario_studio", "run", "--input", str(src),
                           "--output", str(out)], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (out / "results.csv").read_text(encoding="utf-8") == RT.run_csv_text(Q.run(build()))


def test_quick_calculation_never_loads_the_assessment_or_streamlit():
    code = ("import sys, datetime as dt\n"
            "from src.shoreline_remediation.scenario_studio import quick as Q\n"
            "Q.run(Q.build(Q.QuickRequest(36.5, -6.3, 'marsh'), today=dt.date(2026, 1, 1)))\n"
            "bad = [m for m in sys.modules if m.endswith(('decision_pipeline', 'assessment_screening', 'site_view', "
            "'ui_pipeline')) or m == 'streamlit']\n"
            "print(','.join(bad))\n")
    proc = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""


# ---------------------------------------------------------------------------------------------------------------------
# S8.1: treatment arms, timing, assumption ranges and the summary

ARMS = (("Manual removal", "manual_removal", ()),
        ("Planting", "planting (after mechanical cleanup)", ((EQ.RETREAT_ENDPOINT, "rate_change", -0.6),)))


def test_arms_share_the_reference_and_carry_their_own_effects():
    req = Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, arms=ARMS)
    d = Q.build(req, today=TODAY)
    smap = Q.scenario_map(req)
    assert len(smap) == 6 and sorted(smap.values()) == sorted(s["scenario_id"] for s in d["scenarios"])
    run = Q.run(d)
    a, b = run.result(smap[(0, EQ.RETREAT_ENDPOINT)]), run.result(smap[(1, EQ.RETREAT_ENDPOINT)])
    ref = lambda r: [x["value"] for x in r.rows if x["arm"] == RT.REFERENCE_ARM]
    itv = lambda r: [x["value"] for x in r.rows if x["arm"] == RT.INTERVENTION_ARM]
    assert ref(a) == ref(b)                                  # one shared reference
    assert itv(a)[-1] == pytest.approx(8.5, abs=0.01) and itv(b)[-1] == pytest.approx(7.0, abs=0.01)
    s = ED.scenario(d, smap[(1, EQ.RETREAT_ENDPOINT)])
    assert s["intervention"]["name"] == "Planting" and "planting (after mechanical cleanup)" in s["intervention"]["basis"]
    assert "still an assumption" in s["intervention"]["basis"]
    eff = ED.get_input(d, smap[(1, EQ.RETREAT_ENDPOINT)], "intervention", Q.POINT_ID, "rate_change")
    assert eff["note"] == Q.USER_NOTE and eff["origin"] == "user_assumption"


def test_generic_arm_is_unchanged_without_techniques():
    req = Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN)
    assert Q.scenario_map(req) == {(0, EQ.RETREAT_ENDPOINT): "sc-1", (0, EQ.COVER_ENDPOINT): "sc-2",
                                   (0, EQ.CONC_ENDPOINT): "sc-3"}


@pytest.mark.parametrize("arms", [ARMS * 2, (("A", "", ()), ("A", "", ())), (("", "x", ()),),
                                  (("A", "", (("nope", "rate_change", 1.0),)),)])
def test_invalid_arms_are_refused(arms):
    with pytest.raises(Q.QuickError):
        Q.build(Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, arms=arms), today=TODAY)


def test_timing_is_editable_and_checked():
    req = Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, timing=((EQ.RETREAT_ENDPOINT, "start_date", 2),
                                                      (EQ.RETREAT_ENDPOINT, "end_date", 4)))
    d = Q.build(req, today=TODAY)
    iv = ED.scenario(d, Q.scenario_id(d, EQ.RETREAT_ENDPOINT))["intervention"]
    assert (iv["start_date"], iv["end_date"]) == ("2028-01-01", "2030-01-01")
    end = [x for x in Q.run(d).result("sc-1").rows if x["arm"] == RT.INTERVENTION_ARM][-1]["value"]
    assert end == pytest.approx(10 - 0.3 * 2, abs=0.01)
    for bad in (((EQ.RETREAT_ENDPOINT, "start_date", 7), (EQ.RETREAT_ENDPOINT, "end_date", 6)),
                ((EQ.CONC_ENDPOINT, "start_date", 10),), ((EQ.COVER_ENDPOINT, "peak_date", 5),),
                ((EQ.RETREAT_ENDPOINT, "peak_date", 2),)):
        with pytest.raises(Q.QuickError):
            Q.build(Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, timing=bad), today=TODAY)


def test_ranges_bands_contain_the_central_lines():
    req = Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, arms=ARMS)
    rr = Q.ranges(req, 0.5, today=TODAY)
    assert not rr.not_evaluated
    central = Q.lines(req, Q.run(Q.build(req, today=TODAY)))
    for key, rows in central.items():
        for t, v in rows.items():
            lo, hi = rr.bands[key][t]
            assert lo <= v + 1e-12 and v <= hi + 1e-12
    retreat_ref = rr.bands[(None, EQ.RETREAT_ENDPOINT)]
    last = max(retreat_ref)
    assert retreat_ref[last] == pytest.approx((5.0, 15.0), abs=0.01)     # reference rate 0.5-1.5 m/yr over 10 yr
    params = {(d["param"], d["arm"]) for d in rr.drivers}
    assert ("retreat_rate", None) in params and ("rate_change", 0) in params and ("rate_change", 1) in params
    assert all(p.central != 0 for p, _ in rr.perturbations)               # zero-valued inputs are not varied


def test_ranges_report_failed_perturbations_instead_of_clipping():
    over = ((EQ.COVER_ENDPOINT, "initial", "initial_cover", 90.0),)
    arms = (("A", "", ((EQ.COVER_ENDPOINT, "peak_change", 8.0),)),)
    rr = Q.ranges(Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, overrides=over, arms=arms), 0.5, today=TODAY)
    failed = {(p.param, side) for p, side, _ in rr.not_evaluated}
    assert ("initial_cover", "high") in failed                            # 100 % + 8 points leaves the domain
    assert all(lo >= 0 and hi <= 100 for lo, hi in rr.bands[(0, EQ.COVER_ENDPOINT)].values())


@pytest.mark.parametrize("spread", [0, 1, -0.2, 1.5])
def test_range_spread_is_checked(spread):
    with pytest.raises(Q.QuickError):
        Q.ranges(Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN), spread, today=TODAY)


def test_summary_html_is_escaped_and_labelled():
    req = Q.QuickRequest(36.5, -6.3, "marsh", shapes=LIN, arms=(("<img src=x>", "manual_removal", ()),))
    d = Q.build(req, today=TODAY)
    html = Q.summary_html(req, d, Q.run(d), screening="<script>alert(1)</script>",
                          ranges_result=Q.ranges(req, 0.25, today=TODAY), arm_status={"manual_removal": "Conditional: x"})
    assert "<script" not in html and "<img" not in html and "&lt;img src=x&gt;" in html
    for text in ("not location-specific", "illustrative and not measured", "not a prediction interval",
                 "Conditional: x", "user_assumption"):
        assert text in html, text



# ---------------------------------------------------------------------------------------------------------------------
# S8.2: recovery-shaped equations (retreat_decaying_excess/1, cover_logistic_recovery/1), the quick-view default

from src.shoreline_remediation.scenario_studio import recovery as RC  # noqa: E402


def end_values(d, run, endpoint):
    s = ED.scenario(d, Q.scenario_id(d, endpoint))
    return {r["arm"]: r["value"] for r in run.result(s["scenario_id"]).rows if r["date"] == s["end_date"]}


def test_default_shapes_are_recovery_shaped_and_hand_calculated():
    req = Q.QuickRequest(36.5, -6.3, "marsh", horizon_years=10)
    d = Q.build(req, today=TODAY)
    eqs = {s["endpoint"]: s["equation"] for s in d["scenarios"]}
    assert eqs[EQ.RETREAT_ENDPOINT] == EQ.RETREAT_DECAY_EQUATION and eqs[EQ.COVER_ENDPOINT] == EQ.COVER_LOGISTIC_EQUATION
    run = Q.run(d)
    k = math.log(2) / 2.0
    ref = 0.5 * 10 + (2.0 / k) * (1 - 2 ** -5)                      # b tau + (E / k)(1 - exp(-k tau))
    r = end_values(d, run, EQ.RETREAT_ENDPOINT)
    assert r[RT.REFERENCE_ARM] == pytest.approx(ref, abs=1e-9) and ref == pytest.approx(10.590443, abs=1e-6)
    assert r[RT.INTERVENTION_ARM] == pytest.approx(ref - 0.3 * 5, abs=1e-9)
    u0 = math.log(30 / 50)
    c = end_values(d, run, EQ.COVER_ENDPOINT)
    assert c[RT.REFERENCE_ARM] == pytest.approx(80 / (1 + math.exp(-(u0 + 0.6 * 10))), abs=1e-9)
    assert c[RT.INTERVENTION_ARM] == pytest.approx(80 / (1 + math.exp(-(u0 + 0.6 * 10 + 0.3 * 3))), abs=1e-9)
    assert c[RT.REFERENCE_ARM] == pytest.approx(79.6709, abs=1e-4)


def test_decaying_excess_zero_reproduces_constant_rate():
    over = ((EQ.RETREAT_ENDPOINT, "reference", "excess_rate", 0.0), (EQ.RETREAT_ENDPOINT, "reference", "background_rate", 1.0))
    a = build(shapes=(), overrides=over)
    b = build()                                                      # constant rate 1.0 m/yr, same intervention
    ra, rb = Q.run(a), Q.run(b)
    va = [x["value"] for x in ra.result(Q.scenario_id(a, EQ.RETREAT_ENDPOINT)).rows]
    vb = [x["value"] for x in rb.result(Q.scenario_id(b, EQ.RETREAT_ENDPOINT)).rows]
    assert va == pytest.approx(vb, abs=1e-9)


def test_logistic_cover_is_monotone_bounded_and_zero_effect_coincides():
    d = build(shapes=(), overrides=((EQ.COVER_ENDPOINT, "intervention", "recovery_rate_change", 0.0),))
    rows = Q.run(d).result(Q.scenario_id(d, EQ.COVER_ENDPOINT)).rows
    ref = [x["value"] for x in rows if x["arm"] == RT.REFERENCE_ARM]
    itv = [x["value"] for x in rows if x["arm"] == RT.INTERVENTION_ARM]
    assert ref == itv
    assert all(b >= a for a, b in zip(ref, ref[1:])) and ref[0] == pytest.approx(30.0) and max(ref) < 80.0


def test_negative_recovery_change_slows_but_never_leaves_the_domain():
    d = build(shapes=(), overrides=((EQ.COVER_ENDPOINT, "intervention", "recovery_rate_change", -50.0),))
    rows = Q.run(d).result(Q.scenario_id(d, EQ.COVER_ENDPOINT)).rows
    assert all(0 <= x["value"] < 80 for x in rows)


def test_logistic_initial_above_target_is_a_domain_error_for_that_process_only():
    d = build(shapes=(), overrides=((EQ.COVER_ENDPOINT, "initial", "initial_cover", 90.0),))
    run = Q.run(d)
    r = run.result(Q.scenario_id(d, EQ.COVER_ENDPOINT))
    assert r.status == "domain_error" and "below the target cover" in r.reasons[0]
    assert run.result(Q.scenario_id(d, EQ.RETREAT_ENDPOINT)).calculated


def test_recovery_shapes_are_cadence_independent():
    d = build(shapes=())
    annual = json.loads(ED.dumps(d))
    for s in annual["scenarios"]:
        s["cadence"] = "annual"
    a, m = RT.run(json.dumps(annual)), Q.run(d)
    for s in annual["scenarios"]:
        av = {(x["date"], x["arm"], x["sample"]): x["value"] for x in a.result(s["scenario_id"]).rows}
        mv = {(x["date"], x["arm"], x["sample"]): x["value"] for x in m.result(s["scenario_id"]).rows}
        for k_, v in av.items():
            assert mv[k_] == pytest.approx(v, abs=1e-9)


def test_shape_switch_uses_its_own_inputs_and_rocky_keeps_no_rate_starter():
    d = build(habitat="esi_1A", shapes=())
    sid = Q.scenario_id(d, EQ.RETREAT_ENDPOINT)
    assert ED.scenario(d, sid)["equation"] == EQ.RETREAT_DECAY_EQUATION
    for k_ in ("background_rate", "excess_rate", "excess_half_life"):
        assert ED.get_input(d, sid, "reference", Q.POINT_ID, k_)["value"] is None
    assert Q.run(d).result(sid).status == "missing_inputs"


def test_editor_set_equation_clears_values():
    d = build()
    sid = Q.scenario_id(d, EQ.RETREAT_ENDPOINT)
    ED.set_equation(d, sid, EQ.RETREAT_DECAY_EQUATION)
    s = ED.scenario(d, sid)
    assert s["equation"] == EQ.RETREAT_DECAY_EQUATION and s["intervention"] is None
    assert all(v["value"] is None for v in s["reference"]["parameters"][Q.POINT_ID].values())
    with pytest.raises(KeyError):
        ED.set_equation(d, sid, EQ.COVER_LOGISTIC_EQUATION)


def test_existing_identities_are_unchanged_by_the_new_versions():
    """The first versions stay first, so defaults outside the quick view and earlier calculation IDs are unchanged."""
    assert EQ.ENDPOINT_EQUATIONS[EQ.RETREAT_ENDPOINT][0] == EQ.RETREAT_EQUATION
    assert EQ.ENDPOINT_EQUATIONS[EQ.COVER_ENDPOINT][0] == EQ.COVER_EQUATION
    assert EQ.RETREAT_PIECEWISE_RATE.runner_version == "scenario-studio-retreat-runner/1"


@pytest.mark.parametrize("shapes", [((EQ.RETREAT_ENDPOINT, EQ.COVER_LOGISTIC_EQUATION),), (("x", "y"),)])
def test_invalid_shapes_are_refused(shapes):
    with pytest.raises(Q.QuickError):
        Q.build(Q.QuickRequest(36.5, -6.3, "marsh", shapes=shapes), today=TODAY)


def test_recovery_shapes_ranges_and_cli_replay(tmp_path):
    req = Q.QuickRequest(36.5, -6.3, "marsh")
    rr = Q.ranges(req, 0.5, today=TODAY)
    params = {d["param"] for d in rr.drivers}
    assert {"excess_rate", "excess_half_life", "target_cover", "recovery_rate"} <= params
    d = Q.build(req, today=TODAY)
    src = tmp_path / "q.json"
    src.write_text(ED.dumps(d), encoding="utf-8")
    proc = subprocess.run([sys.executable, "-m", "src.shoreline_remediation.scenario_studio", "run", "--input", str(src),
                           "--output", str(tmp_path / "run")], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (tmp_path / "run" / "results.csv").read_text(encoding="utf-8") == RT.run_csv_text(Q.run(d))


def test_recovery_kernels_direct():
    assert RC.overlap(5.0, 0.0, 1.0, 3.0) == 2.0 and RC.overlap(0.5, 0.0, 1.0, 3.0) == 0.0
    assert RC.decaying_retreat(0.0, 1.5, 9.0, 9.0, 1.0) == 1.5
    assert RC.logistic_cover(0.0, 80.0) == pytest.approx(40.0)
    assert RC.logistic_cover(-1e6, 80.0) == 0.0 and RC.logistic_cover(1e6, 80.0) == pytest.approx(80.0)
