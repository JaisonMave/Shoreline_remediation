"""V6 Session 2: provenance badges, the identical-starter disclosure, the curve-shape switch and read-only Evidence Assessment
screening of an explicitly mapped technique.

Software tests of labelling and record-keeping, not scientific validation. The guarantees tested here:
- a technique code never changes an input identity or a calculation_id, and a workspace without one is byte-identical;
- an excluded technique is announced as excluded, never as usable, and an unmapped intervention is "not screened";
- the screening catalogue still matches decision_pipeline.run_decision() on sampled combinations (drift guard);
- the report, the run manifest and the command-line replay carry the same annotations.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import (__main__ as CLI, analysis as AN, badges as BG, editor as ED,
                                                       equations as EQ, quick as Q, replay as RY, retreat as RT,
                                                       screening as SC, workspace as WS)

ROOT = Path(__file__).resolve().parents[1]
GRAND_BAY = ROOT / "examples" / "scenario_studio" / "grand_bay_three_hypothetical_points.json"
GB = "gb-retreat-temporary-change"
TODAY = dt.date(2025, 1, 1)
RUNTIME = {"python": "3.11.0", "exported_at": "2026-11-27T10:00:00+00:00", "git_commit": "abc", "source_tree": "modified",
           "source_tree_changes": {"staged": 0, "unstaged": 1, "untracked": 0}, "source_tree_scope": "test scope"}


def gb_draft() -> dict:
    return ED.import_text(GRAND_BAY.read_bytes())


def checked(d: dict) -> WS.Workspace:
    ws, problems = ED.check(d)
    assert ws is not None, problems
    return ws


def identities(ws: WS.Workspace) -> dict:
    run = RT.run(ws)
    return {"input": WS.input_identity(ws)["input_sha256"],
            "scenarios": {s.scenario_id: WS.scenario_input_sha256(ws, s.scenario_id) for s in ws.scenarios},
            "points": {p.point_id: WS.point_input_sha256(ws, p.point_id) for p in ws.points},
            "calculations": {s.scenario_id: run.result(s.scenario_id).calculation_id for s in ws.scenarios}}


def builder():
    spec = importlib.util.spec_from_file_location("build_technique_screening", ROOT / "scripts" / "build_technique_screening.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =====================================================================================================================
# Identity and the optional technique code

def test_technique_code_changes_no_identity_or_calculation_and_is_omitted_when_unset():
    d = gb_draft()
    ws0 = checked(d)
    ED.set_technique(d, GB, "mechanical_removal")
    ws1 = checked(d)
    assert ws1.scenario(GB).intervention.technique_code == "mechanical_removal"
    assert identities(ws1) == identities(ws0)
    assert WS.input_identity(ws1)["document_sha256"] != WS.input_identity(ws0)["document_sha256"]
    assert '"technique_code": "mechanical_removal"' in WS.dumps(ws1)
    ED.set_technique(d, GB, None)                                   # removing the mapping restores the exact document
    ws2 = checked(d)
    assert WS.dumps(ws2) == WS.dumps(ws0) and "technique_code" not in WS.dumps(ws2)
    assert WS.dumps(WS.parse_text(GRAND_BAY.read_bytes()).workspace) == WS.dumps(ws0)


def test_quick_arms_map_their_technique_without_changing_identities():
    arms = (("Arm A", "mechanical_removal", ()), ("Arm B", "manual_removal", ()))
    d = Q.build(Q.QuickRequest(29.45, -89.9, "marsh", arms=arms), today=TODAY)
    codes = [s["intervention"].get("technique_code") for s in d["scenarios"]]
    assert codes == ["mechanical_removal"] * 3 + ["manual_removal"] * 3
    ws = checked(d)
    stripped = json.loads(json.dumps(d))
    for s in stripped["scenarios"]:
        s["intervention"].pop("technique_code")
    assert identities(checked(stripped)) == identities(ws)


@pytest.mark.parametrize("code", ["Mechanical_Removal", "natural_recovery", "chemical_magic", " manual_removal"])
def test_unknown_technique_code_is_rejected_with_the_valid_codes(code):
    d = gb_draft()
    with pytest.raises(KeyError):
        ED.set_technique(d, GB, code)
    d["scenarios"][0]["intervention"]["technique_code"] = code       # a hand-edited file is refused by validation
    ws, problems = ED.check(d)
    assert ws is None and any("technique_code" in str(p) and "manual_removal" in str(p) for p in problems)


def test_set_technique_needs_an_intervention():
    d = gb_draft()
    ED.set_intervention(d, GB, False)
    with pytest.raises(KeyError):
        ED.set_technique(d, GB, "manual_removal")


# =====================================================================================================================
# Curve-shape switch

def test_equation_switch_clears_by_default_and_can_keep_compatible_inputs():
    d = gb_draft()
    ED.set_technique(d, GB, "manual_removal")
    before = ED.scenario(d, GB)
    keep = ED.compatible_inputs(before, "retreat_decaying_excess/1")
    assert set(keep) >= {("initial", "initial_cumulative_retreat"), ("intervention", "rate_change")}
    kept = json.loads(json.dumps(d))
    assert ED.set_equation(kept, GB, "retreat_decaying_excess/1", keep_compatible=True) == keep
    s = ED.scenario(kept, GB)
    assert s["equation"] == "retreat_decaying_excess/1"
    for role, k in keep:
        for pid in s["point_ids"]:
            assert ED.get_input(kept, GB, role, pid, k) == ED.get_input(d, GB, role, pid, k)
    iv0, iv1 = before["intervention"], s["intervention"]
    fields = ("intervention_id", "name", "basis", "technique_code", "start_date", "end_date")
    assert {f: iv1[f] for f in fields} == {f: iv0[f] for f in fields}
    cleared = json.loads(json.dumps(d))
    assert ED.set_equation(cleared, GB, "retreat_decaying_excess/1") == []      # default unchanged: everything cleared
    s2 = ED.scenario(cleared, GB)
    assert all(i.get("value") is None for params in s2["initial_conditions"].values() for i in params.values())
    assert not s2.get("intervention")                                         # S8.2: the intervention is not carried


def test_shape_needing_a_peak_date_is_flagged_after_a_kept_switch():
    d = Q.build(Q.QuickRequest(29.45, -89.9, "marsh"), today=TODAY)
    sid = Q.scenario_id(d, EQ.COVER_ENDPOINT)
    assert ED.scenario(d, sid)["equation"] == "cover_logistic_recovery/1"            # the quick view's default shape
    ED.set_equation(d, sid, "cover_temporary_change/1", keep_compatible=True)
    assert ED.get_input(d, sid, "initial", d["points"][0]["point_id"], "initial_cover")["value"] is not None
    assert ED.scenario(d, sid)["intervention"]["peak_date"] == ""
    ws, problems = ED.check(d)
    assert ws is None and any("peak" in str(p) for p in problems)


# =====================================================================================================================
# Provenance badges and the identical-starter banner

@pytest.mark.parametrize("inp,key", [
    ({"value": 2.0, "origin": "observed"}, "observed"),
    ({"value": 2.0, "origin": "derived"}, "derived"),
    ({"value": 2.0, "origin": "evidence_adopted"}, "evidence_adopted"),
    ({"value": 2.0, "origin": "user_assumption", "note": Q.STARTER_NOTE}, "starter"),
    ({"value": 2.0, "origin": "user_assumption", "note": "my value"}, "user_assumption"),
    ({"value": 2.0, "origin": "demonstration_fixture"}, "demonstration"),
    ({"value": None, "origin": "observed"}, "unavailable"),
])
def test_badge_of_every_origin(inp, key):
    assert BG.badge_of(inp) == key
    assert BG.label(key) and BG.explanation(key)


def test_identical_starter_banner_only_for_untouched_coinciding_arms():
    one = Q.build(Q.QuickRequest(29.45, -89.9, "marsh"), today=TODAY)
    assert BG.coinciding_starter_groups(one) == []
    arms = (("Arm A", "mechanical_removal", ()), ("Arm B", "manual_removal", ()))
    two = Q.build(Q.QuickRequest(29.45, -89.9, "marsh", arms=arms), today=TODAY)
    assert BG.coinciding_starter_groups(two) == [["sc-1", "sc-4"], ["sc-2", "sc-5"], ["sc-3", "sc-6"]]
    assert "does not infer numerical efficacy from a technique name" in BG.IDENTICAL_STARTER
    edited = (("Arm A", "mechanical_removal", ((EQ.RETREAT_ENDPOINT, "rate_change", -0.5),)),
              ("Arm B", "manual_removal", ()))
    three = Q.build(Q.QuickRequest(29.45, -89.9, "marsh", arms=edited), today=TODAY)
    assert ["sc-1", "sc-4"] not in BG.coinciding_starter_groups(three)          # a user-entered effect ends the banner
    assert BG.summary_text(BG.scenario_badges(two["scenarios"][0])).startswith("Inputs: ")
    req_two = Q.QuickRequest(29.45, -89.9, "marsh", arms=arms)
    html = Q.summary_html(req_two, two, Q.run(two))                             # the HTML export discloses it too
    assert BG.IDENTICAL_STARTER in html and "<td>Illustrative starter</td>" in html and "Input provenance: " in html
    assert BG.IDENTICAL_STARTER not in Q.summary_html(Q.QuickRequest(29.45, -89.9, "marsh"), one, Q.run(one))


# =====================================================================================================================
# Screening wording

def test_excluded_technique_is_never_worded_as_usable():
    a = SC.annotate_intervention("mechanical_removal", ["salt_marsh"])
    assert a["state"] == "excluded" and a["state_label"] == "Excluded"
    assert "Excluded by the Evidence Assessment" in a["message"] and "does not make this technique admissible" in a["message"]
    for word in ("recommended", "suitable", "safe", "approved", "admissible."):
        assert word not in a["message"].replace("not make this technique admissible", "")


def test_partial_harm_and_clear_states_keep_their_caveats():
    some = SC.annotate_intervention("solidifiers", ["salt_marsh"])
    assert some["state"] == "excluded_some" and "when the oil category is" in some["message"]
    assert "does not know your oil" in some["message"]
    clear = SC.annotate_intervention("manual_removal", ["salt_marsh"])
    assert clear["state"] == "not_excluded" and "not a recommendation" in clear["message"]
    assert clear["state_label"] == "Not excluded (not a recommendation)"
    harm = SC.annotate_intervention("vegetation_cutting", ["sand_beach"])
    assert harm["state"] == "harm_flagged" and "Harm warning" in harm["message"]


def test_unmapped_and_unscreened_habitats_are_unknown_not_absent():
    assert SC.annotate_intervention("", ["salt_marsh"])["state"] == "not_mapped"
    assert SC.NOT_MAPPED.startswith("Not screened") and "may be excluded" in SC.NOT_MAPPED
    flat = SC.annotate_intervention("manual_removal", ["tidal_flat"])
    assert flat["state"] == "not_screened" and "unknown, not absent" in flat["message"]
    mixed = SC.annotate_intervention("manual_removal", ["salt_marsh", "tidal_flat"])
    assert mixed["state"] == "not_screened"                          # unknown outranks "not excluded"
    worst = SC.annotate_intervention("mechanical_removal", ["salt_marsh", "sand_beach"])
    assert worst["state"] == "excluded"


def test_mappable_codes_are_the_assessment_options_without_natural_recovery():
    from src.shoreline_remediation.decision_pipeline import DEFAULT_OPTIONS, NATURAL
    assert list(SC.technique_codes()) == [o for o in DEFAULT_OPTIONS if o != NATURAL]


# =====================================================================================================================
# Report, manifest and command-line replay

def _export(d: dict) -> str:
    ws = checked(d)
    return AN.export_text(ws, AN.from_dict(AN.empty(ws.workspace_id)), RUNTIME)


def test_report_and_manifest_carry_the_annotation_and_cli_verifies_the_bundle(tmp_path):
    d = gb_draft()
    ED.set_technique(d, GB, "mechanical_removal")
    text = _export(d)
    imp = AN.parse_text(text)
    ev = RY.evaluate(imp.workspace, imp.analysis)
    files = RY.artifacts(imp.workspace, imp.analysis, ev, {**RUNTIME, "exported_at": "2026-11-28T11:00:00+00:00"},
                         RY.source_checks(imp.workspace))
    html = files["report.html"]
    assert "Evidence Assessment screening: Excluded." in html and "mechanical_removal" in html
    assert SC.catalogue_sha256() in html and "Provenance" in html and "planned annotation" not in html
    inp = tmp_path / "in.json"
    inp.write_text(text, encoding="utf-8")
    refs = []
    for name, body in files.items():
        p = tmp_path / f"dl__{name}"
        p.write_bytes(body.encode("utf-8") if isinstance(body, str) else body)
        refs.append(p)
    out = tmp_path / "run"
    assert CLI.main(["run", "--input", str(inp), "--output", str(out), "--reference", *map(str, refs)]) == CLI.EXIT_OK
    m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    scr = m["screening"]
    assert scr["record_version"] == SC.RECORD_VERSION and scr["catalogue_sha256"] == SC.catalogue_sha256()
    assert [(a["scenario_id"], a["technique_code"], a["state"]) for a in scr["annotations"]] == \
           [(GB, "mechanical_removal", "excluded")]
    assert "screening" not in json.dumps(m["identities"])
    assert m["identities"]["scenarios"][GB]["calculation_id"] == RT.run(checked(gb_draft())).result(GB).calculation_id
    assert json.loads((out / "verification.json").read_text(encoding="utf-8"))["status"] == "matches"
    assert CLI.main(["verify", "--run", str(out), "--reference", *map(str, refs)]) == CLI.EXIT_OK


def test_report_without_a_code_says_not_screened(tmp_path):
    d = gb_draft()
    imp = AN.parse_text(_export(d))
    ev = RY.evaluate(imp.workspace, imp.analysis)
    html = RY.artifacts(imp.workspace, imp.analysis, ev, RUNTIME, RY.source_checks(imp.workspace))["report.html"]
    assert "Evidence Assessment screening: Not screened." in html and "may be excluded there" in html


# =====================================================================================================================
# Catalogue integrity and drift against the live Evidence Assessment

def test_catalogue_is_complete_and_deterministic():
    b = builder()
    cat = SC.catalogue()
    assert cat["catalogue_version"] == SC.CATALOGUE_VERSION and cat["season"] is None
    grid = b.habitat_grid()
    assert set(cat["habitats"]) == set(grid)
    for esi, h in cat["habitats"].items():
        assert h["combinations"] == grid[esi]["combinations"]
        for code, t in h["techniques"].items():
            assert len(t["status"]) == len(h["combinations"]) and set(t["status"]) <= {"E", "F", "."}
            assert t["excluded"] == t["status"].count("E") and t["harm_flagged"] == t["status"].count("F")
    assert SC.CATALOGUE_PATH.read_text(encoding="utf-8") == b.dumps(cat)
    assert b"\r\n" not in SC.CATALOGUE_PATH.read_bytes()


def test_catalogue_grid_matches_the_assessment_page_options():
    from src.shoreline_remediation import site_view as SV, ui_theme as T
    b = builder()
    assert tuple(b.OIL_CATEGORIES) == tuple(SV.OIL_CATEGORIES)
    assert tuple(b.EXPOSURES) == tuple(SV.EXPOSURES)
    assert tuple(b.OILING_CLASSES) == tuple(T.OILING_LABELS)


@pytest.mark.parametrize("esi,index", [("10A", 0), ("10A", 9), ("10D", 0), ("3A", 41), ("5", 7), ("6A", 66), ("1A", 23),
                                       ("8A", 78)])
def test_catalogue_matches_run_decision_on_sampled_combinations(esi, index):
    b = builder()
    h = SC.catalogue()["habitats"][esi]
    live = b.statuses(b.run_combination(esi, h["combinations"][index]))
    assert {c: t["status"][index] for c, t in h["techniques"].items()} == live, \
        "technique_screening.json is stale: run python scripts/build_technique_screening.py"
