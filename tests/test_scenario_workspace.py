"""Scenario Studio Stage S1: workspace contract shoreline-scenario-workspace/1.

Software-contract tests only: they show the document is validated, serialised and identified as specified. They are not
scientific validation of any value, and no hypothetical calculation exists yet (Stage S2). Invalid cases below are labelled
mutations of the demonstration fixtures in examples/scenario_studio/.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation.projections import catalogue as PC, runner as R, spec as S
from src.shoreline_remediation.scenario_studio import equations as EQ, workspace as WS

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples" / "scenario_studio"
GRAND_BAY = EX / "grand_bay_three_hypothetical_points.json"
CUSTOM = EX / "custom_location_no_evidence.json"
PROJ_EX = ROOT / "examples" / "projections"
SCEN = "gb-retreat-temporary-change"


def raw(path=GRAND_BAY) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def problems_of(d) -> list:
    with pytest.raises(WS.WorkspaceError) as err:
        WS.from_dict(d)
    return err.value.problems


def has(problems, path_prefix, text="") -> bool:
    return any(p.startswith(path_prefix) and text in m for p, m in problems)


# ---- fixtures, round trip and determinism ------------------------------------------------------------------------

@pytest.mark.parametrize("path", [GRAND_BAY, CUSTOM])
def test_fixtures_load_round_trip_and_serialise_deterministically(path):
    ws = WS.parse_text(path.read_bytes()).workspace
    text = WS.dumps(ws)
    again = WS.parse_text(text).workspace
    assert again == ws
    assert WS.dumps(again) == text and text.endswith("\n") and "\r" not in text
    assert WS.input_identity(again) == WS.input_identity(ws)
    assert ws.demonstration is True                                   # synthetic values are labelled


def test_grand_bay_fixture_has_three_hypothetical_points_and_a_reference_plus_intervention():
    ws = WS.from_dict(raw())
    assert [p.designation for p in ws.points] == ["hypothetical"] * 3
    assert all(p.coordinate_provenance.method == "user_placed" and not p.station_id for p in ws.points)
    assert ws.location.context_kind == "study_area_centroid" and ws.location.study_ref == "BENCH-GRANDBAY-GB1"
    s = ws.scenario(SCEN)
    assert s.reference_label == "User-defined no-intervention reference" and s.intervention is not None
    assert s.intervention.parameters["gb-pt-south"]["rate_change"].value == 0.0
    [r] = WS.readiness(ws)
    assert r.status == "inputs_complete" and any("not measured natural recovery" in n for n in r.notes)


def test_custom_location_without_observations_or_evidence_is_valid():
    ws = WS.from_dict(raw(CUSTOM))
    assert ws.location.origin == "custom" and not ws.location.study_ref and ws.evidence_refs == ()
    assert all(i.origin == "user_assumption" and not i.source_ref
               for s in ws.scenarios for m in (s.initial_conditions, s.reference) for params in m.values()
               for i in params.values())
    assert {p.habitat for p in ws.points} == {"salt_marsh", "mangrove"}
    assert [r.status for r in WS.readiness(ws)] == ["inputs_complete"]


def test_no_recommendation_fields_anywhere_in_the_contract_or_export():
    rec = WS.export_record(WS.from_dict(raw()), runtime={"python": "test"})

    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k.lower()
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)
    for k in keys(rec):
        assert not any(w in k for w in ("recommend", "category", "rank", "screening", "what_if_allowed")), k
    assert rec["label"] == WS.HYPOTHETICAL_LABEL and "not" in rec["label"].lower()
    d = raw()
    d["scenarios"][0]["recommendation"] = "recommended"
    assert has(problems_of(d), "scenarios[0].recommendation", "unknown field")


# ---- identity ------------------------------------------------------------------------------------------------------

def test_point_and_input_identity_survive_rename_and_reorder():
    base = WS.from_dict(raw())
    d = raw()
    d["points"].reverse()
    d["points"][0]["name"] = "Renamed point"
    d["scenarios"][0]["point_ids"].reverse()
    d["title"] = "Renamed workspace"
    edited = WS.from_dict(d)
    assert [p.point_id for p in edited.points] != [p.point_id for p in base.points]      # display order is kept
    assert WS.input_identity(edited)["input_sha256"] == WS.input_identity(base)["input_sha256"]
    assert WS.input_identity(edited)["document_sha256"] != WS.input_identity(base)["document_sha256"]
    for p in base.points:
        assert WS.point_input_sha256(edited, p.point_id) == WS.point_input_sha256(base, p.point_id)


def test_identity_changes_with_calculation_inputs_and_only_for_the_affected_point():
    base = WS.from_dict(raw())
    d = raw()
    d["scenarios"][0]["reference"]["parameters"]["gb-pt-west"]["retreat_rate"]["value"] = 2.6
    edited = WS.from_dict(d)
    assert WS.input_identity(edited)["input_id"] != WS.input_identity(base)["input_id"]
    assert WS.point_input_sha256(edited, "gb-pt-west") != WS.point_input_sha256(base, "gb-pt-west")
    assert WS.point_input_sha256(edited, "gb-pt-north") == WS.point_input_sha256(base, "gb-pt-north")


def test_identity_is_deterministic_and_excludes_runtime_provenance():
    a = WS.export_record(WS.from_dict(raw()), runtime={"python": "x", "git_commit": "a"})
    b = WS.export_record(WS.from_dict(raw()), runtime={"python": "y", "git_commit": "b"})
    assert a["identity"] == b["identity"] and a["workspace"] == b["workspace"]
    ident = WS.input_identity(WS.from_dict(raw()))
    canonical = json.dumps(WS.identity_dict(WS.from_dict(raw())), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    assert ident["input_sha256"] == hashlib.sha256(canonical.encode()).hexdigest() and ident["input_id"] == ident["input_sha256"][:16]
    d = raw()
    d["scenarios"][0]["initial_conditions"]["gb-pt-west"]["initial_cumulative_retreat"]["value"] = 0     # int 0 == 0.0
    assert WS.input_identity(WS.from_dict(d)) == WS.input_identity(WS.from_dict(raw()))


def test_export_record_imports_and_reports_edits_after_export():
    ws = WS.from_dict(raw())
    rec = WS.export_record(ws, runtime={"python": "test"})
    back = WS.parse_text(json.dumps(rec))
    assert back.workspace == ws and back.identity_matches is True
    rec["workspace"]["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"]["value"] = 1.1
    edited = WS.parse_text(json.dumps(rec))
    assert edited.identity_matches is False and any("edited after export" in n for n in edited.notes)
    rec["unexpected"] = 1
    with pytest.raises(WS.WorkspaceError, match="unknown field"):
        WS.parse_text(json.dumps(rec))


# ---- missing versus zero -------------------------------------------------------------------------------------------

def test_missing_value_is_kept_as_missing_and_never_becomes_zero():
    d = raw()
    d["scenarios"][0]["reference"]["parameters"]["gb-pt-south"]["retreat_rate"] = {
        "value": None, "unit": "m/yr", "origin": "user_assumption", "missing_reason": "no local rate chosen yet"}
    ws = WS.from_dict(d)
    inp = ws.scenario(SCEN).reference["gb-pt-south"]["retreat_rate"]
    assert inp.value is None and inp.missing_reason
    [r] = WS.readiness(ws)
    assert r.status == "missing_inputs" and "gb-pt-south" in r.missing[0] and "m/yr" in r.missing[0]
    assert WS.dumps(ws).count('"value": null') == 1
    zero = raw()
    zero["scenarios"][0]["reference"]["parameters"]["gb-pt-south"]["retreat_rate"]["value"] = 0
    assert WS.input_identity(WS.from_dict(zero)) != WS.input_identity(ws)
    assert WS.readiness(WS.from_dict(zero))[0].status == "inputs_complete"


def test_null_without_reason_and_reason_with_value_are_rejected():
    d = raw()
    d["scenarios"][0]["reference"]["parameters"]["gb-pt-south"]["retreat_rate"]["value"] = None
    assert has(problems_of(d), "scenarios[0].reference.parameters.gb-pt-south.retreat_rate.missing_reason", "needs")
    d = raw()
    d["scenarios"][0]["reference"]["parameters"]["gb-pt-south"]["retreat_rate"]["missing_reason"] = "x"
    assert has(problems_of(d), "scenarios[0].reference.parameters.gb-pt-south.retreat_rate.missing_reason", "only allowed")


def test_absent_required_parameter_or_point_is_an_error_not_a_default():
    d = raw()
    del d["scenarios"][0]["reference"]["parameters"]["gb-pt-west"]["retreat_rate"]
    assert has(problems_of(d), "scenarios[0].reference.parameters.gb-pt-west.retreat_rate", "required")
    d = raw()
    del d["scenarios"][0]["intervention"]["parameters"]["gb-pt-west"]
    assert has(problems_of(d), "scenarios[0].intervention.parameters.gb-pt-west", "nothing is filled in")


# ---- invalid input cases (labelled mutations) ----------------------------------------------------------------------

def _mut(fn):
    d = raw()
    fn(d)
    return d


INVALID = {
    "duplicate point id": (lambda d: d["points"][1].update(point_id="gb-pt-north"), "points", "duplicate point_id"),
    "duplicate scenario id": (lambda d: d["scenarios"].append(copy.deepcopy(d["scenarios"][0])), "scenarios", "duplicate"),
    "duplicate evidence ref": (lambda d: d["evidence_refs"].append(copy.deepcopy(d["evidence_refs"][0])), "evidence_refs",
                               "duplicate"),
    "unknown point reference": (lambda d: d["scenarios"][0]["point_ids"].append("gb-pt-ghost"), "scenarios[0].point_ids",
                                "unknown point"),
    "inputs for unselected point": (lambda d: d["scenarios"][0]["point_ids"].remove("gb-pt-south"),
                                    "scenarios[0].initial_conditions.gb-pt-south", "not one of"),
    "unknown evidence ref": (lambda d: d["scenarios"][0]["evidence_refs"].append("nope"), "scenarios[0].evidence_refs", "nope"),
    "latitude out of range": (lambda d: d["points"][0].update(lat=91.0), "points[0].lat", "outside"),
    "longitude not a number": (lambda d: d["points"][0].update(lon="-88.4"), "points[0].lon", "number"),
    "boolean coordinate": (lambda d: d["points"][0].update(lat=True), "points[0].lat", "number"),
    "unsupported crs": (lambda d: d["location"].update(crs="EPSG:26916"), "location.crs", "EPSG:4326"),
    "wrong centroid": (lambda d: d["location"]["context"].update(lat=30.5), "location.context", "does not match"),
    "point outside bbox": (lambda d: d["location"].update(bbox=[-88.43, 30.34, -88.40, 30.38]), "points.gb-pt-west",
                           "outside the location bbox"),
    "end before start": (lambda d: d["scenarios"][0].update(end_date="2025-01-01"), "scenarios[0].end_date", "after"),
    "malformed date": (lambda d: d["scenarios"][0].update(start_date="2026-13-01"), "scenarios[0].start_date", "ISO"),
    "horizon too long": (lambda d: d["scenarios"][0].update(end_date="2200-01-01"), "scenarios[0].end_date", "limit"),
    "intervention ends before it starts": (lambda d: d["scenarios"][0]["intervention"].update(end_date="2026-06-01"),
                                           "scenarios[0].intervention.end_date", "after"),
    "intervention before scenario": (lambda d: d["scenarios"][0]["intervention"].update(start_date="2025-01-01"),
                                     "scenarios[0].intervention.start_date", "before"),
    "intervention after scenario end": (lambda d: d["scenarios"][0]["intervention"].update(start_date="2036-01-01",
                                                                                          end_date="2037-01-01"),
                                        "scenarios[0].intervention.start_date", "on or after"),
    "incompatible unit": (lambda d: d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"].update(
        unit="cm/yr"), "scenarios[0].reference.parameters.gb-pt-north.retreat_rate.unit", "no unit conversion"),
    "unknown parameter": (lambda d: d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"].update(
        decay_rate={"value": 1.0, "unit": "1/yr", "origin": "user_assumption"}),
        "scenarios[0].reference.parameters.gb-pt-north.decay_rate", "unknown reference parameter"),
    "unsupported equation version": (lambda d: d["scenarios"][0].update(equation="retreat_piecewise_rate/9"),
                                     "scenarios[0].equation", "not a supported equation version"),
    "unknown endpoint": (lambda d: d["scenarios"][0].update(endpoint="sea_level"), "scenarios[0].endpoint",
                         "not a Scenario Studio endpoint"),
    "unknown cadence": (lambda d: d["scenarios"][0].update(cadence="weekly"), "scenarios[0].cadence", "not one of"),
    "unknown origin": (lambda d: d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"].update(
        origin="guess"), "scenarios[0].reference.parameters.gb-pt-north.retreat_rate.origin", "not one of"),
    "observed value at hypothetical point": (
        lambda d: d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"].update(
            origin="observed", source_ref="gb-benchmark-context", as_of="2020-11-13"),
        "scenarios[0].reference.parameters.gb-pt-north.retreat_rate.origin", "evidence_adopted"),
    "adopted value without source": (
        lambda d: d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"].update(origin="evidence_adopted"),
        "scenarios[0].reference.parameters.gb-pt-north.retreat_rate.source_ref", "needs a source_ref"),
    "source not in evidence refs": (
        lambda d: d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"].update(source_ref="elsewhere"),
        "scenarios[0].reference.parameters.gb-pt-north.retreat_rate.source_ref", "not in this workspace"),
    "observed intervention effect": (
        lambda d: d["scenarios"][0]["intervention"]["parameters"]["gb-pt-north"]["rate_change"].update(
            origin="derived", source_ref="gb-benchmark-context"),
        "scenarios[0].intervention.parameters.gb-pt-north.rate_change.origin", "assumption"),
    "fixture outside demonstration": (lambda d: d.update(demonstration=False),
                                      "scenarios[0].initial_conditions.gb-pt-north.initial_cumulative_retreat.origin",
                                      "demonstration"),
    "centroid labelled as station": (lambda d: d["points"][0].update(designation="observed_station", station_id="GB-1",
                                                                    coordinate_provenance={"method": "study_area_centroid",
                                                                                           "source_ref": "gb-benchmark-context"}),
                                     "points[0].coordinate_provenance.method", "not a sampling station"),
    "station id on hypothetical point": (lambda d: d["points"][0].update(station_id="GB-07"), "points[0].station_id",
                                         "not a sampling station"),
    "transect on hypothetical point": (lambda d: d["points"][0].update(transect_id="T12"), "points[0].transect_id",
                                       "no measured transect"),
    "unknown habitat": (lambda d: d["points"][0].update(habitat="moon_dust"), "points[0].habitat", "not a recognised"),
    "unknown study": (lambda d: d["location"].update(study_ref="BENCH-NOWHERE"), "location.study_ref", "known study"),
    "custom with study ref": (lambda d: d["location"].update(origin="custom"), "location.study_ref", "custom location"),
    "unknown field": (lambda d: d.update(app_config={"theme": "light"}), "(root).app_config", "unknown field"),
    "bad id": (lambda d: d["points"][0].update(point_id="../etc"), "points[0].point_id", "not a valid ID"),
    "intervention without basis": (lambda d: d["scenarios"][0]["intervention"].update(basis=""),
                                   "scenarios[0].intervention.basis", "non-empty"),
}


@pytest.mark.parametrize("case", sorted(INVALID))
def test_invalid_inputs_fail_with_actionable_messages(case):
    fn, path, text = INVALID[case]
    probs = problems_of(_mut(fn))
    assert has(probs, path, text), probs


def test_every_problem_is_listed_not_only_the_first():
    d = raw()
    d["points"][0]["lat"] = 200
    d["scenarios"][0]["cadence"] = "weekly"
    d["location"]["crs"] = "EPSG:3857"
    assert len(problems_of(d)) >= 3


def test_non_finite_numbers_are_rejected_in_files_and_dicts():
    text = GRAND_BAY.read_text(encoding="utf-8").replace('"value": 2.5', '"value": NaN')
    with pytest.raises(WS.WorkspaceError, match="NaN"):
        WS.parse_text(text)
    d = raw()
    d["scenarios"][0]["reference"]["parameters"]["gb-pt-west"]["retreat_rate"]["value"] = float("inf")
    assert has(problems_of(d), "scenarios[0].reference.parameters.gb-pt-west.retreat_rate.value", "finite")


# ---- versions and endpoints not implemented yet ------------------------------------------------------------------

def test_unsupported_schema_versions_are_refused_with_a_hint_for_projection_specs():
    d = raw()
    d["schema_version"] = "shoreline-scenario-workspace/2"
    assert has(problems_of(d), "schema_version", "not supported")
    proj = json.loads((PROJ_EX / "bay_jimmy_retreat_2030.json").read_text(encoding="utf-8"))
    assert has(problems_of(proj), "schema_version", "projections.spec")
    with pytest.raises(S.SpecError, match="schema_version"):                 # and the projection parser refuses a workspace
        S.from_dict(raw())


def test_planned_endpoint_is_well_formed_but_not_implemented():
    d = raw()
    sc = d["scenarios"][0]
    # S5 implemented vegetation cover; the Bay Jimmy-specific soil_tpah endpoint stays planned.
    sc.update(endpoint="soil_tpah", equation="tpah_bounded/1")
    ws = WS.from_dict(d)                                                      # not an input error
    [r] = WS.readiness(ws)
    assert r.status == "endpoint_not_implemented" and r.unsupported.code == "endpoint_not_implemented"
    assert "soil_contaminant_concentration" in r.unsupported.reason


def test_negative_rates_are_documented_as_assumed_advance():
    d = raw()
    d["scenarios"][0]["intervention"]["parameters"]["gb-pt-south"]["rate_change"]["value"] = -1.0
    [r] = WS.readiness(WS.from_dict(d))
    assert any("gb-pt-south" in n and "seaward advance" in n for n in r.notes)
    assert "positive = landward retreat" in EQ.CONTRACTS[EQ.RETREAT_EQUATION].sign_convention


def test_evidence_is_optional_and_adoption_keeps_its_source():
    d = raw()
    d.pop("evidence_refs")
    d["scenarios"][0].pop("evidence_refs")
    assert WS.from_dict(d).evidence_refs == ()
    d = raw()
    d["evidence_refs"].append({"ref_id": "zengel-rates", "kind": "projection_evidence",
                               "target": "zengel2022_griidc_aerial_rates", "citation": "Zengel et al. 2022"})
    d["scenarios"][0]["reference"]["parameters"]["gb-pt-north"]["retreat_rate"].update(
        origin="evidence_adopted", source_ref="zengel-rates", support="Bay Jimmy aerial rates; not a Grand Bay observation")
    inp = WS.from_dict(d).scenario(SCEN).reference["gb-pt-north"]["retreat_rate"]
    assert inp.origin == "evidence_adopted" and inp.source_ref == "zengel-rates"


# ---- import safety and limits ----------------------------------------------------------------------------------------

def test_import_size_and_count_limits_give_clear_errors():
    with pytest.raises(WS.WorkspaceError, match="import limit"):
        WS.parse_text(b" " * (WS.MAX_IMPORT_BYTES + 1))
    d = raw()
    d["points"] = [dict(d["points"][0], point_id=f"p{i}") for i in range(WS.MAX_POINTS + 1)]
    assert has(problems_of(d), "points", "the limit is")
    d = raw()
    d["description"] = "x" * (WS.MAX_LONG_TEXT + 1)
    assert has(problems_of(d), "description", "limit")


def test_malformed_files_are_refused_safely():
    for data, text in ((b"\xff\xfe", "UTF-8"), (b"{", "not valid JSON"), (b"[" * 100_000 + b"]" * 100_000, "nested too deeply"),
                       (b'{"a": 1, "a": 2}', "duplicate JSON keys"), (b"[]", "must be an object")):
        with pytest.raises(WS.WorkspaceError, match=text):
            WS.parse_text(data)


def test_source_references_are_inert_text():
    d = raw()
    ref = d["evidence_refs"][0]
    for bad, field in (({"url": "file:///etc/passwd"}, "url"), ({"url": "javascript:alert(1)"}, "url"),
                       ({"locator": "C:\\Users\\x\\secret.xlsx"}, "locator"), ({"locator": "/etc/passwd"}, "locator"),
                       ({"locator": "../../data/raw/x.csv"}, "locator"), ({"citation": "bad\x00text"}, "citation")):
        d2 = raw()
        d2["evidence_refs"][0] = {**ref, **bad}
        assert has(problems_of(d2), f"evidence_refs[0].{field}"), bad
    d["evidence_refs"][0].update(url="https://example.org/record", locator="sheet 'DSAS lumped', page 4")
    ws = WS.from_dict(d)
    assert ws.evidence_refs[0].url == "https://example.org/record"


def test_import_does_not_open_paths_fetch_urls_or_run_code(monkeypatch):
    import builtins
    import socket
    import urllib.request
    WS.study_catalogue()                                                       # warm the catalogue reads it is allowed to do
    d = raw()
    d["evidence_refs"][0]["url"] = "https://example.org/never-fetched"
    text = json.dumps(d)

    def refuse(*a, **k):
        raise AssertionError("import tried to open a socket or fetch a URL")
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    opened = []
    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: opened.append(str(f)) or real_open(f, *a, **k))
    WS.parse_text(text)
    assert not any("never-fetched" in f or "passwd" in f for f in opened)
    tree = ast.parse((ROOT / "src/shoreline_remediation/scenario_studio/workspace.py").read_text(encoding="utf-8"))
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not calls & {"eval", "exec", "compile", "open", "__import__"}


# ---- architectural boundaries and v1/v2 compatibility --------------------------------------------------------------

def _imports(path: Path) -> set:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    return names


def test_scenario_studio_does_not_import_assessment_dashboard_or_streamlit():
    banned = ("streamlit", "decision_pipeline", "decision_framework", "scenario_runner", "dashboard", "site_view", "ui_",
              "assessment_screening", "inventory")
    for p in (ROOT / "src/shoreline_remediation/scenario_studio").glob("*.py"):
        bad = [n for n in _imports(p) if any(b in n for b in banned)]
        assert bad == [], (p.name, bad)
    code = ("import sys; import src.shoreline_remediation; before = set(sys.modules); "
            "from src.shoreline_remediation.scenario_studio import workspace as W; "
            "W.parse_text(open(sys.argv[1], 'rb').read()); added = set(sys.modules) - before; "
            "print(sorted(m for m in added if m.split('.')[-1] in ('decision_pipeline', 'decision_framework', 'scenario_runner', "
            "'dashboard', 'site_view', 'assessment_screening') or m.startswith('streamlit') or m.split('.')[-1].startswith('ui_')))")
    out = subprocess.run([sys.executable, "-c", code, str(GRAND_BAY)], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"


def test_projection_package_and_code_hash_are_untouched_by_scenario_studio():
    assert all(p.parent.name != "scenario_studio" for p in R.CODE_FILES)
    for p in (ROOT / "src/shoreline_remediation/projections").glob("*.py"):
        assert not any("scenario_studio" in n for n in _imports(p)), p.name
    assert PC.SCHEMA_VERSIONS == ("shoreline-projection-spec/1", "shoreline-projection-spec/2")
    # One name per shared quantity. S5 added a generic soil endpoint on purpose: the catalogue's soil_tpah is the Bay Jimmy
    # 0-10 cm quantity, which stays planned rather than being widened to any analyte.
    assert set(EQ.ENDPOINT_EQUATIONS) | set(EQ.PLANNED_ENDPOINTS) <= set(PC.ENDPOINTS) | {EQ.CONC_ENDPOINT}


# Recorded at S1 (27 Nov 2026) with projections/ unchanged; matches tests/test_whatif_replay.py V1_RUN_IDS for version 1.
V1_RUN_IDS = {"bay_jimmy_observed": "a10afcdc134a1a08", "bay_jimmy_retreat_2030": "8dd6de47e97a8527",
              "rocky_retreat_unsupported": "70d70f5f3d326524"}
V2_FIELDS = {   # a fixed version-2 retreat what-if built on the version-1 example (as tests/test_whatif_replay.py does)
    "schema_version": "shoreline-projection-spec/2", "model_version": "retreat_whatif/1", "scenario_id": "s1_compat_v2",
    "end_date": "2050-01-01", "technique": "manual_removal",
    "assessment_context": {"entry": "mapped_site", "cell": "8018_32612", "habitat": "salt_marsh", "oil": "light", "season": None,
                           "n_draws": 3000, "site_sha256": "0" * 64},
    "treatment_effect": {"intervention_start": "2030-01-01", "effect_end": "2040-01-01", "rate_change": -0.5, "unit": "m/yr",
                         "origin": "user_assumption", "source": "test"},
}
V2_RUN_ID = "cb0b3f83db00eb27"


def _v2_dict() -> dict:
    d = json.loads((PROJ_EX / "bay_jimmy_retreat_2030.json").read_text(encoding="utf-8"))
    d.pop("comparator_group_id", None)
    d.update(copy.deepcopy(V2_FIELDS))
    return d


def _run_id(spec) -> str:
    return hashlib.sha256(json.dumps(spec.to_dict(), sort_keys=True, allow_nan=False).encode()).hexdigest()[:16]


def test_existing_version_1_and_version_2_identities_are_unchanged():
    for stem, rid in V1_RUN_IDS.items():
        assert _run_id(S.load(PROJ_EX / f"{stem}.json")) == rid
    v2 = S.from_dict(_v2_dict())
    assert v2.version == 2 and _run_id(v2) == V2_RUN_ID
    assert v2.technique == "manual_removal" and v2.assessment_context["entry"] == "mapped_site"   # screening inputs retained


def test_version_1_unsupported_screening_is_unchanged():
    out = S.check_scope(S.load(PROJ_EX / "rocky_retreat_unsupported.json"))
    assert out is not None and out.code == "habitat_unsupported"
