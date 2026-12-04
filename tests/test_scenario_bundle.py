"""V6 Session 7: the multi-endpoint scenario bundle (three outcomes side by side).

Checks the pure bundle module (builder, per-endpoint independence, checkpoints, ledger, exports), its run-folder and command-line
replay contract, that it leaves every existing identity and single-endpoint run folder unchanged, and the Scenario Studio page
(quick view and workspace editor) through Streamlit AppTest. Hypothetical synthetic inputs only; not scientific validation.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import (analysis as AN, bundle as BD, editor as ED, equations as EQ,
                                                       quick as Q, replay as RY, retreat as RT, workspace as WS)

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / "examples" / "scenario_studio" / "custom_location_no_evidence.json"
TODAY = dt.date(2025, 1, 1)
R, C, K = EQ.RETREAT_ENDPOINT, EQ.COVER_ENDPOINT, EQ.CONC_ENDPOINT


def quick_ws(habitat_key="marsh", arms=()):
    d = Q.build(Q.QuickRequest(29.4, -89.9, habitat_key, arms=arms), today=TODAY)
    return d, WS.from_dict(json.loads(ED.dumps(d)))


def two_point_draft(starters=True, **kw):
    d = ED.blank("Bundle test", 29.45, -89.9, token="b7b7b7b7", today=TODAY)
    d["scenarios"] = []
    marsh = ED.add_point(d, "Marsh", 29.45, -89.90, "salt_marsh")
    beach = ED.add_point(d, "Beach", 29.30, -89.80, "sand_beach")
    spec = BD.BundleSpec((marsh, beach), "2025-01-01", 10, kw.pop("name", "Planting"), 1, 6, starters=starters, **kw)
    return d, marsh, beach, BD.add_to_draft(d, spec)


def cells(b):
    return {(c.point_id, c.arm_id, c.endpoint): c for c in b.cells}


# ---- view and independence -------------------------------------------------------------------------------------------

def test_quick_marsh_bundle_has_three_calculated_outcomes_on_one_horizon():
    _d, ws = quick_ws("marsh")
    b = BD.bundle_of(ws)
    assert BD.applies(ws) and b.horizon["shared"] and b.status_counts() == {"calculated": 3}
    [arm] = b.arms
    run = RT.run(ws)
    for e in BD.ENDPOINTS:
        c = b.cell("pt-1", arm.arm_id, e)
        r = run.result(c.scenario_id)
        assert c.calculation_id == r.calculation_id and c.scenario_input_sha256 == r.scenario_input_sha256
        last = [x for x in r.rows if x["date"] == r.rows[-1]["date"]]
        assert c.end()["reference"] == next(x["value"] for x in last if x["arm"] == RT.REFERENCE_ARM)
    conc = b.cell("pt-1", arm.arm_id, K)
    assert conc.unit == "mg/kg" and conc.quantity == ("total PAH (illustrative analyte) in shoreline soil, 0-10 cm, dry mass "
                                                      "basis, mg/kg")


def test_sand_beach_cover_is_not_applicable_and_the_other_two_are_calculated():
    _d, ws = quick_ws("beach_fine")
    b = BD.bundle_of(ws)
    [arm] = b.arms
    got = {e: b.cell("pt-1", arm.arm_id, e).status for e in BD.ENDPOINTS}
    assert got == {R: "calculated", C: "not_applicable", K: "calculated"}
    assert b.cell("pt-1", arm.arm_id, C).rows == () and b.cell("pt-1", arm.arm_id, C).end()["reference"] is None


def test_rocky_shore_missing_retreat_starter_never_blocks_concentration():
    _d, ws = quick_ws("esi_1A")
    b = BD.bundle_of(ws)
    [arm] = b.arms
    got = {e: b.cell("pt-1", arm.arm_id, e).status for e in BD.ENDPOINTS}
    assert got == {R: "missing_inputs", C: "not_applicable", K: "calculated"}
    rows = list(csv.DictReader(io.StringIO(BD.csv_text(b))))
    assert rows and all(r["retreat_reference_m"] == "" and r["retreat_status"] == "missing_inputs" for r in rows)
    assert all(r["concentration_reference"] != "" for r in rows)                  # nothing missing is set to zero


def test_domain_error_and_invalid_scenario_are_isolated_from_the_other_outcomes():
    d, marsh, beach, out = two_point_draft()
    before = BD.from_draft(d)
    retreat_before = before.cell(marsh, "arm-1", R).end()
    ED.set_input(d, out[C], "intervention", marsh, "peak_change", value=500.0, origin="user_assumption")   # leaves 0-100 %
    ED.set_input(d, out[K], "reference", marsh, "background", value=1000.0, origin="user_assumption")   # fails validation
    assert ED.check(d)[0] is None                                                   # the whole workspace is not valid
    b = BD.from_draft(d)
    cs = cells(b)
    assert cs[(marsh, "arm-1", C)].status == "domain_error"
    assert cs[(marsh, "arm-1", K)].status == "invalid_input" and cs[(beach, "arm-1", K)].status == "invalid_input"
    assert "background 1000" in " ".join(cs[(marsh, "arm-1", K)].reasons)
    assert cs[(marsh, "arm-1", R)].status == "calculated" and cs[(marsh, "arm-1", R)].end() == retreat_before
    assert cs[(beach, "arm-1", C)].status == "not_applicable" and cs[(beach, "arm-1", R)].calculated
    assert any(x["endpoint"] == K and "fails validation" in x["note"] for x in b.ledger)


def test_cover_on_a_non_vegetated_point_is_never_shown_even_when_calculated():
    d, marsh, beach, out = two_point_draft()
    ED.select_point(d, out[C], beach, True)
    for role, block in ED._blocks(ED.scenario(d, out[C])):
        for param in list(block.get(beach, {})):
            ED.set_input(d, out[C], role, beach, param, value=ED.get_input(d, out[C], role, marsh, param)["value"],
                         origin="user_assumption")
    ws, _ = ED.check(d)
    assert RT.run(ws).result(out[C]).calculated                                     # the runner does calculate it
    c = BD.bundle_of(ws).cell(beach, "arm-1", C)
    assert c.status == "not_applicable" and c.rows == () and "not shown" in " ".join(c.reasons)


def test_shared_part_problem_blocks_every_outcome_without_fabricating_any():
    d, *_ = two_point_draft()
    d["points"][0]["lat"] = 123.0                                                   # a shared input: invalid coordinate
    b = BD.from_draft(d)
    assert b.global_problems and {c.status for c in b.cells} <= {"invalid_input", "not_applicable", "not_configured"}
    assert not any(c.rows for c in b.cells)


def test_two_scenarios_for_the_same_point_arm_and_outcome_are_ambiguous():
    d, marsh, _beach, out = two_point_draft()
    sid = ED.add_scenario(d, "Duplicate retreat", copy_from=out[R])
    assert ED.scenario(d, sid)["intervention"]["name"] == "Planting"
    c = BD.from_draft(d).cell(marsh, "arm-1", R)
    assert c.status == "ambiguous" and out[R] in c.reasons[0] and sid in c.reasons[0]


def test_checkpoints_are_synchronized_and_never_extrapolated():
    d, marsh, _beach, out = two_point_draft()
    ED.set_scenario_field(d, out[K], "end_date", "2030-01-01")                    # concentration: a shorter horizon
    ws, _ = ED.check(d)
    b = BD.bundle_of(ws)
    assert not b.horizon["shared"]
    rows = [r for r in BD.checkpoint_rows(b) if r["point_id"] == marsh]
    assert [r["date"] for r in rows] == [f"{y}-01-01" for y in range(2025, 2036)]
    for r in rows:
        assert r["values"][R] is not None and r["values"][C] is not None
        assert (r["values"][K] is None) == (r["date"] > "2030-01-01")
    event = next(r for r in rows if r["date"] == "2026-01-01")["values"][K]       # the event date: the post-event value
    run = RT.run(ws).result(out[K])
    post = next(x for x in run.rows if x["point_id"] == marsh and x["sample"] == "intervention_post")
    assert event["intervention"] == post["value"]


# ---- builder -------------------------------------------------------------------------------------------------------

def test_builder_writes_ordinary_scenarios_with_one_shared_schedule():
    d, marsh, beach, out = two_point_draft(starters=False, technique_code="manual_removal")
    assert set(out) == {R, C, K}
    for e, sid in out.items():
        s = ED.scenario(d, sid)
        assert s["endpoint"] == e and (s["start_date"], s["end_date"]) == ("2025-01-01", "2035-01-01")
        assert s["intervention"]["name"] == "Planting" and s["intervention"]["technique_code"] == "manual_removal"
        assert s["intervention"]["start_date"] == "2026-01-01"
    assert ED.scenario(d, out[C])["point_ids"] == [marsh]                          # cover only where vegetated
    assert sorted(ED.scenario(d, out[R])["point_ids"]) == sorted([marsh, beach])
    assert ED.scenario(d, out[C])["intervention"]["peak_date"] == "2028-07-02"     # midway between 2026 and 2031
    values = [inp["value"] for s in d["scenarios"] for _r, block in ED._blocks(s) for params in block.values()
              for inp in params.values()]
    assert values and all(v is None for v in values)                              # nothing entered is filled in
    statuses = {c.status for c in BD.from_draft(d).cells}
    assert "calculated" not in statuses and statuses <= {"missing_inputs", "invalid_input", "not_applicable"}


def test_builder_starters_are_labelled_and_reference_only_has_no_intervention():
    d, marsh, _beach, out = two_point_draft(starters=True, name="")
    assert all(ED.scenario(d, sid)["intervention"] is None for sid in out.values())
    b = BD.from_draft(d)
    assert [a.arm_id for a in b.arms] == [BD.REFERENCE_ONLY]
    assert {x["badge"] for x in b.ledger if x["role"] != "metadata"} == {"starter"}
    assert b.cell(marsh, BD.REFERENCE_ONLY, R).calculated


def test_builder_rejects_an_invalid_request_and_changes_nothing():
    d, *_ = two_point_draft()
    before = json.dumps(d, sort_keys=True)
    for bad in (dict(point_ids=("pt-9",)), dict(horizon_years=0), dict(technique_code="not_a_code"),
                dict(effect_start_years=5, effect_end_years=3), dict(intervention_name="", technique_code="manual_removal")):
        spec = {**dict(point_ids=("pt-1",), start_date="2025-01-01", intervention_name="X"), **bad}
        with pytest.raises(BD.BundleError):
            BD.add_to_draft(d, BD.BundleSpec(**spec))
    assert json.dumps(d, sort_keys=True) == before


def test_builder_on_a_sand_beach_only_reports_cover_not_applicable():
    d = ED.blank("Beach only", 36.5, -6.3, token="c1c1c1c1", today=TODAY)
    d["scenarios"] = []
    p = ED.add_point(d, "Beach", 36.5, -6.3, "sand_beach")
    out = BD.add_to_draft(d, BD.BundleSpec((p,), "2025-01-01", 5, "Cleanup", 1, 3, starters=True))
    assert out[C] == Q.COVER_NOT_APPLICABLE and len(d["scenarios"]) == 2


# ---- ledger, screening and exports ------------------------------------------------------------------------------------

def test_ledger_carries_every_input_with_provenance_and_the_screening_annotation():
    _d, ws = quick_ws("marsh", arms=(("Mechanical removal", "mechanical_removal", ()), ("Manual", "manual_removal", ())))
    b = BD.bundle_of(ws)
    n_inputs = sum(len(p) for s in ws.scenarios for blk in [s.initial_conditions, s.reference,
                                                              s.intervention.parameters] for p in blk.values())
    assert len([x for x in b.ledger if x["role"] != "metadata"]) == n_inputs
    assert all(x["badge_label"] for x in b.ledger)
    mech = next(a for a in b.arms if a.technique_code == "mechanical_removal")
    assert mech.screening["state"] == "excluded" and "admissible" in mech.screening["message"]
    rec = json.loads(BD.json_text(b, {"exported_at": "x"}))
    assert rec["record_version"] == BD.RECORD_VERSION and rec["coupling"].startswith("Uncoupled")
    assert {a["arm_id"]: a["screening"]["state"] for a in rec["arms"]}[mech.arm_id] == "excluded"
    html = BD.html_text(b, {"exported_at": "x"})
    assert "<script" not in html.lower() and "Excluded" in html and BD.BUNDLE_VERSION in html


def test_user_text_is_escaped_in_the_outcomes_page():
    _d, ws = quick_ws("marsh", arms=(("<script>alert(1)</script>", "", ()),))
    html = BD.html_text(BD.bundle_of(ws), {})
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_csv_is_deterministic_wide_and_uses_the_declared_precision():
    _d, ws = quick_ws("beach_fine")
    b = BD.bundle_of(ws)
    text = BD.csv_text(b)
    assert text == BD.csv_text(BD.bundle_of(ws)) and text.splitlines()[0] == ",".join(BD.CSV_COLUMNS)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 11 and all(r["cover_status"] == "not_applicable" and r["cover_reference_pct"] == "" for r in rows)
    assert all(len(r["retreat_reference_m"].split(".")[1]) == 6 for r in rows)


# ---- identities and the run-folder contract --------------------------------------------------------------------------

def test_bundle_changes_no_identity_and_single_endpoint_run_folders_are_unchanged(tmp_path):
    _d, ws = quick_ws("marsh")
    ident = WS.input_identity(ws)
    ids = {r.scenario_id: r.calculation_id for r in RT.run(ws).results}
    BD.bundle_of(ws)
    assert WS.input_identity(ws) == ident and {r.scenario_id: r.calculation_id for r in RT.run(ws).results} == ids
    imp = RY.load_input(CUSTOM.read_bytes())
    assert not BD.applies(imp.workspace)
    files = RY.artifacts(imp.workspace, imp.analysis, RY.evaluate(imp.workspace, imp.analysis), {}, [])
    assert not any(n.startswith("outcomes.") for n in files)
    res = RY.write_run(CUSTOM.read_bytes(), tmp_path / "run")
    assert "bundle" not in res.manifest
    assert "bundle" not in res.manifest["versions"] and "bundle" not in json.dumps(res.manifest["identities"])


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "src.shoreline_remediation.scenario_studio", *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True, timeout=600)


def test_cli_run_and_verify_reproduce_the_downloaded_outcomes_files(tmp_path):
    d, ws = quick_ws("marsh", arms=(("Planting", "", ()), ("Cutting", "mechanical_removal", ())))
    text = ED.dumps(d)
    (tmp_path / "ws.json").write_text(text, encoding="utf-8")
    run = RT.run(WS.parse_text(text).workspace)
    downloads = BD.artifacts(ws, run, WS.runtime_provenance())                    # exactly what the page offers
    assert list(downloads) == ["outcomes.json", "outcomes.csv", "outcomes.html"]
    refs = []
    for n, t in downloads.items():
        p = tmp_path / f"quick_scenario__{n}"
        p.write_bytes(t.encode("utf-8"))
        refs.append(p)
    out = _cli("run", "--input", tmp_path / "ws.json", "--output", tmp_path / "run", "--reference", *refs)
    assert out.returncode == 0, out.stdout + out.stderr
    m = json.loads((tmp_path / "run" / "manifest.json").read_text(encoding="utf-8"))
    assert m["status"] == "completed" and m["verification"]["status"] == "matches"
    assert m["bundle"]["bundle_version"] == BD.BUNDLE_VERSION and m["bundle"]["cell_status_counts"] == {"calculated": 6}
    assert {a["path"] for a in m["artifacts"]} >= {"outcomes.json", "outcomes.csv", "outcomes.html"}
    out = _cli("verify", "--run", tmp_path / "run", "--reference", *refs)
    assert out.returncode == 0 and '"status": "matches"' in out.stdout, out.stdout + out.stderr
    tampered = tmp_path / "tampered.csv"
    lines = downloads["outcomes.csv"].split("\n")
    cols = lines[2].split(",")
    cols[7] = "9" + cols[7]                                                       # one retreat reference value
    lines[2] = ",".join(cols)
    tampered.write_bytes("\n".join(lines).encode("utf-8"))
    out = _cli("verify", "--run", tmp_path / "run", "--reference", tampered)
    assert out.returncode != 0 and "differs" in out.stdout


def test_reference_kinds_recognise_the_outcomes_files():
    _d, ws = quick_ws("marsh")
    files = BD.artifacts(ws, RT.run(ws), {})
    for n, t in files.items():
        assert RY.reference_kind(f"download-{n}", t.encode("utf-8")) == n
        assert RY.verify_file(n, t, t)["status"] == "matches"


# ---- Scenario Studio page (Streamlit AppTest; in process, no browser) -------------------------------------------------

APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")


def _quick(habitat):
    from streamlit.testing.v1 import AppTest
    from src.shoreline_remediation import ui_intl_cases as U, ui_scenario_quick as QV, ui_scenario_studio as UI
    at = AppTest.from_file(APP, default_timeout=600).run()
    at.segmented_control(key="page").set_value("landing").run()
    at.segmented_control(key=U.VIEW).set_value(U.STUDIO).run()
    assert at.segmented_control(key=UI.MODE).value == "quick"
    at.session_state[QV.POINT] = (29.45, -89.9)
    at.run()
    at.selectbox(key=QV.HABITAT).set_value(habitat).run()
    assert not at.exception, [e.message for e in at.exception]
    return at


def _text(at) -> str:
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [w.value for w in at.warning])


def test_quick_view_shows_three_outcomes_side_by_side_with_matching_downloads():
    at = _quick("marsh")
    t = _text(at)
    assert "Three outcomes side by side" in t and BD.INDEPENDENCE_NOTE in t
    status = next(d.value for d in at.dataframe if BD.TITLES[C] in d.value.columns)
    assert list(status.columns) == ["Point", "Arm", BD.TITLES[R], BD.TITLES[C], BD.TITLES[K]]
    assert set(status.iloc[0, 2:]) == {"Calculated"}
    assert any("Retreat reference" in d.value.columns and "Concentration difference" in d.value.columns for d in at.dataframe)
    assert [m.label for m in at.metric].count("Reference at end") == 3                 # unchanged: no metric was added
    labels = [b.proto.label for b in at.get("download_button")]
    assert {"Three outcomes (HTML)", "Three outcomes (CSV)", "Three outcomes and ledger (JSON)"} <= set(labels)


def test_quick_view_sand_beach_shows_cover_as_not_applicable_beside_the_others():
    at = _quick("beach_fine")
    status = next(d.value for d in at.dataframe if BD.TITLES[C] in d.value.columns)
    assert status.iloc[0][BD.TITLES[C]] == "Not applicable here"
    assert status.iloc[0][BD.TITLES[R]] == status.iloc[0][BD.TITLES[K]] == "Calculated"
    assert [m.label for m in at.metric].count("Reference at end") == 2


def test_workspace_editor_builder_and_independent_live_view():
    from streamlit.testing.v1 import AppTest
    from src.shoreline_remediation import ui_intl_cases as U, ui_scenario_studio as UI
    at = AppTest.from_file(APP, default_timeout=600).run()
    at.segmented_control(key="page").set_value("landing").run()
    at.segmented_control(key=U.VIEW).set_value(U.STUDIO).run()
    at.segmented_control(key=UI.MODE).set_value("workspace").run()
    at.text_input(key="ss_new_name").set_value("Bundle shore")
    at.number_input(key="ss_new_lat").set_value(29.45)
    at.number_input(key="ss_new_lon").set_value(-89.9)
    at.button(key="FormSubmitter:ss_new_form-Create custom location").click().run()
    k = lambda *p: "ss" + str(at.session_state[UI.GEN]) + "|" + "|".join(p)        # noqa: E731
    at.text_input(key=k("add_name")).set_value("Marsh")
    at.number_input(key=k("add_lat")).set_value(29.45)
    at.number_input(key=k("add_lon")).set_value(-89.9)
    at.button(key=k("add_btn")).click().run()
    assert not at.exception, [e.message for e in at.exception]
    d = at.session_state[UI.DRAFT]
    [pid] = ED.point_ids(d)
    ED.point(d, pid)["habitat"] = "salt_marsh"
    at.toggle(key=k("bundle", "starters")).set_value(True)
    at.text_input(key=k("bundle", "name")).set_value("Planting")
    at.button(key=k("bundle", "go")).click().run()
    assert not at.exception, [e.message for e in at.exception]
    d = at.session_state[UI.DRAFT]
    eps = [s["endpoint"] for s in d["scenarios"] if (s.get("intervention") or {}).get("name") == "Planting"]
    assert sorted(eps) == sorted(BD.ENDPOINTS)
    t = _text(at)
    assert "Three outcomes side by side" in t
    status = next(x.value for x in at.dataframe if BD.TITLES[C] in x.value.columns)
    row = status[status["Arm"] == "Planting"].iloc[0]
    assert row[BD.TITLES[R]] == row[BD.TITLES[C]] == row[BD.TITLES[K]] == "Calculated"
    # A concentration input that fails validation: retreat and cover are still calculated, concentration is reported.
    conc = next(s["scenario_id"] for s in d["scenarios"] if s["endpoint"] == K and s.get("intervention"))
    ED.set_input(d, conc, "reference", pid, "background", value=1000.0, origin="user_assumption")
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    status = next(x.value for x in at.dataframe if BD.TITLES[C] in x.value.columns)
    row = status[status["Arm"] == "Planting"].iloc[0]
    assert (row[BD.TITLES[R]], row[BD.TITLES[C]], row[BD.TITLES[K]]) == ("Calculated", "Calculated", "Invalid input")
