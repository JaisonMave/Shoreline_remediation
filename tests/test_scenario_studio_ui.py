"""Scenario Studio Stage S3: the dashboard page, driven through Streamlit AppTest (in process, no browser).

These tests check UI behaviour, state handling, downloads and replay. They are not browser verification and not scientific
validation. Every workspace is a labelled synthetic fixture.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import decision_pipeline as DP, ui_scenario_studio as UI
from src.shoreline_remediation.scenario_studio import editor as ED, retreat as RT, workspace as WS

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")
CUSTOM = ROOT / "examples" / "scenario_studio" / "custom_location_no_evidence.json"
GB = "gb-retreat-temporary-change"


def to_studio(at: AppTest) -> AppTest:
    """Open Scenario Studio: since V6 Session 1 it is the "Any shoreline point" mode of the Map & Studio page."""
    from src.shoreline_remediation import ui_intl_cases as U
    at.segmented_control(key="page").set_value("landing").run()
    at.segmented_control(key=U.VIEW).set_value(U.STUDIO).run()
    return at


def studio() -> AppTest:
    """Scenario Studio in its workspace-editor mode (S3-S7). S8 made the quick view the default; its tests are at the end."""
    at = to_studio(AppTest.from_file(APP, default_timeout=300).run())
    at.segmented_control(key=UI.MODE).set_value("workspace").run()
    assert not at.exception, at.exception
    return at


def k(at: AppTest, *parts) -> str:
    return "ss" + str(at.session_state[UI.GEN]) + "|" + "|".join(str(p) for p in parts)


def ik(at: AppTest, sid, role, pid, param, part) -> str:
    """Key of an input widget, including the revisions the page adds after programmatic changes (see UI.ikey)."""
    revs = at.session_state[UI.REV] if UI.REV in at.session_state else {}
    rs, ri = revs.get(f"sc|{sid}", 0), revs.get(f"in|{sid}|{role}|{pid}|{param}", 0)
    return k(at, "in", sid, role, pid, param, part) + (f"~{rs}.{ri}" if rs or ri else "")


def sk(at: AppTest, sid, *parts) -> str:
    revs = at.session_state[UI.REV] if UI.REV in at.session_state else {}
    rs = revs.get(f"sc|{sid}", 0)
    return k(at, "sc", sid, *parts) + (f"~{rs}" if rs else "")


def pk(at: AppTest, pid, part) -> str:
    r = at.session_state[UI.REV].get(f"pt|{pid}", 0) if UI.REV in at.session_state else 0
    return k(at, "pt", pid, part) + (f"~{r}" if r else "")


def ok(at: AppTest) -> AppTest:
    assert not at.exception, [e.message for e in at.exception]
    return at


def demo() -> AppTest:
    at = studio()
    at.button(key="ss_open_demo").click().run()
    return ok(at)


def calc(at: AppTest) -> AppTest:
    at.button(key="ss_calculate").click().run()
    return ok(at)


def draft(at: AppTest) -> dict:
    return at.session_state[UI.DRAFT]


def table(at: AppTest, column: str):
    """The dataframe that has `column` (positions shift when optional tables are absent)."""
    found = [d.value for d in at.dataframe if column in d.value.columns]
    assert found, f"no table with column {column!r}"
    return found[0]


def edit(at: AppTest, sid: str, role: str, pid: str, param: str, value: float) -> AppTest:
    """Select the point (inputs are shown for the selected point only), then set one input."""
    at.selectbox(key=k(at, "point_select")).select(pid).run()
    at.number_input(key=ik(at, sid, role, pid, param, "value")).set_value(value).run()
    return ok(at)


def text(at: AppTest) -> str:
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info]
                    + [w.value for w in at.warning] + [e.value for e in at.error] + [s.value for s in at.success])


@pytest.fixture()
def no_assessment(monkeypatch):
    calls = []

    def refuse(*a, **kw):
        calls.append(a)
        raise AssertionError("Scenario Studio must not call run_decision()")
    monkeypatch.setattr(DP, "run_decision", refuse)
    return calls


# ---- navigation --------------------------------------------------------------------------------------------------

def test_studio_is_a_map_mode_and_evidence_assessment_stays_reachable():
    at = studio()
    assert "Scenario Studio" in text(at) and "Hypothetical scenario workspace" in [i.proto.title for i in at.info if i.proto.title]
    assert at.button(key="ss_open_demo") and at.button(key="ss_import_btn")
    at.button(key="ss_open_demo").click().run()
    at.button(key="ss_nav_assessment").click().run()
    ok(at)
    assert at.session_state["page"] == "site"
    at.segmented_control(key="page").set_value("landing").run()                 # back to Map & Studio: still in studio mode
    assert ok(at).session_state[UI.DRAFT]["workspace_id"] == "demo-grand-bay-three-points"
    assert at.segmented_control(key=UI.MODE).value == "workspace" and at.button(key="ss_calculate")


# ---- Grand Bay demonstration ------------------------------------------------------------------------------------

def test_grand_bay_demonstration_has_three_labelled_hypothetical_points(no_assessment):
    at = demo()
    d = draft(at)
    assert len(d["points"]) == 3 and {p["designation"] for p in d["points"]} == {"hypothetical"}
    assert "Demonstration: synthetic values" in text(at) and "not measured stations" in text(at)
    for pid in ("gb-pt-north", "gb-pt-west", "gb-pt-south"):                   # select and inspect every point
        at.selectbox(key=k(at, "point_select")).select(pid).run()
        ok(at)
        assert at.text_input(key=k(at, "pt", pid, "name")).value == ED.point(d, pid)["name"]
        assert at.number_input(key=ik(at, GB, "reference", pid, "retreat_rate", "value")).value is not None
    calc(at)
    # The trajectory follows the selected point (south, last inspected): 0.4 x 10 years, zero assumed change.
    assert [m.value for m in at.metric] == ["4.000 m", "4.000 m", "+0.000 m"]
    at.selectbox(key=k(at, "res_point", GB)).select("gb-pt-north").run()
    assert [m.value for m in ok(at).metric] == ["10.000 m", "8.500 m", "-1.500 m"]    # 1.0 x 10; minus 0.5 x 3 years
    assert no_assessment == []


def test_changing_one_point_keeps_the_others_and_recalculates(no_assessment):
    at = demo()
    at.selectbox(key=k(at, "point_select")).select("gb-pt-west").run()
    at.number_input(key=ik(at, GB, "reference", "gb-pt-west", "retreat_rate", "value")).set_value(3.0).run()
    d = draft(ok(at))
    assert ED.get_input(d, GB, "reference", "gb-pt-west", "retreat_rate")["value"] == 3.0
    assert ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")["value"] == 1.0
    assert ED.get_input(d, GB, "reference", "gb-pt-south", "retreat_rate")["value"] == 0.4
    at.selectbox(key=k(at, "point_select")).select("gb-pt-north").run()         # switching points shows that point's values
    assert at.number_input(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "value")).value == 1.0
    calc(at)
    tbl = table(at, "Difference at end (m)").set_index("Point ID")
    assert tbl.loc["gb-pt-west", "Reference at end (m)"] == 30.0 and tbl.loc["gb-pt-north", "Reference at end (m)"] == 10.0
    assert no_assessment == []


def test_input_edits_mark_results_out_of_date_and_renames_do_not():
    at = calc(demo())
    assert at.metric
    at.selectbox(key=k(at, "point_select")).select("gb-pt-north").run()
    at.text_input(key=k(at, "pt", "gb-pt-north", "name")).set_value("Renamed north").run()
    ok(at)
    assert at.metric and "Results are out of date" not in [w.proto.title for w in at.warning]   # names are display only
    assert table(at, "Difference at end (m)").set_index("Point ID").loc["gb-pt-north", "Point"] == "Renamed north"
    at.number_input(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "value")).set_value(1.2).run()
    ok(at)
    assert "Results are out of date" in [w.proto.title for w in at.warning] and not at.metric
    calc(at)
    assert at.metric and at.metric[0].value == "12.000 m"


def test_scenario_variant_is_compared_point_by_point_without_totals():
    at = demo()
    at.button(key=k(at, "sc_copy")).click().run()
    sid = ok(at).session_state[UI.SCEN]
    assert sid != GB and len(draft(at)["scenarios"]) == 2
    calc(edit(at, sid, "intervention", "gb-pt-south", "rate_change", -0.4))
    tbl = table(at, "Difference at end (m)")
    assert len(tbl) == 6 and set(tbl["Status"]) == {"Calculated"}
    south = tbl[(tbl["Point ID"] == "gb-pt-south")].set_index("Scenario")["Difference at end (m)"]
    assert sorted(south.round(6)) == [-1.2, 0.0]                              # zero effect vs -0.4 x 3 years
    assert "never summed or averaged" in text(at)
    assert "Total" not in " ".join(tbl.columns)


def test_negative_rate_is_shown_as_assumed_advance():
    at = demo()
    at.number_input(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "value")).set_value(-0.5).run()
    calc(ok(at))
    assert at.metric[0].value == "-5.000 m" and "seaward advance" in text(at)


# ---- blank custom location -------------------------------------------------------------------------------------

def test_blank_custom_location_guides_the_user_to_a_calculation(no_assessment):
    at = studio()
    at.text_input(key="ss_new_name").set_value("Test shore")
    at.number_input(key="ss_new_lat").set_value(12.5)
    at.number_input(key="ss_new_lon").set_value(-45.25)
    at.button(key="FormSubmitter:ss_new_form-Create custom location").click().run()
    d = draft(ok(at))
    assert d["location"]["origin"] == "custom" and d["points"] == [] and d["evidence_refs"] == []
    assert "Add a first shoreline point" in text(at) and at.button(key="ss_calculate").disabled
    assert "No evidence is linked" in text(at)
    for name, lat in (("A", 12.51), ("B", 12.52), ("C", 12.53)):
        at.text_input(key=k(at, "add_name")).set_value(name)
        at.number_input(key=k(at, "add_lat")).set_value(lat)
        at.number_input(key=k(at, "add_lon")).set_value(-45.2)
        at.button(key=k(at, "add_btn")).click().run()
        ok(at)
    pids = ED.point_ids(draft(at))
    assert pids == ["pt-1", "pt-2", "pt-3"] and "not entered yet" in text(at)
    # Regression (found in the browser check): the scenario's point selection must show points added after it was drawn.
    assert at.multiselect(key=k(at, "sc", "sc-1", "points")).value == pids
    calc(at)
    assert table(at, "Calculation ID")["Status"].tolist() == ["Missing inputs"]
    for pid, rate in zip(pids, (1.0, 2.0, 0.5)):
        at.selectbox(key=k(at, "point_select")).select(pid).run()
        at.number_input(key=ik(at, "sc-1", "initial", pid, "initial_cumulative_retreat", "value")).set_value(0.0).run()
        at.number_input(key=ik(at, "sc-1", "reference", pid, "retreat_rate", "value")).set_value(rate).run()
        ok(at)
    calc(at)
    tbl = table(at, "Difference at end (m)").set_index("Point ID")
    assert tbl["Reference at end (m)"].to_dict() == {"pt-1": 10.0, "pt-2": 20.0, "pt-3": 5.0}
    assert no_assessment == []


def test_point_rename_move_habitat_and_removal_keep_references_consistent():
    at = calc(demo())
    pid = "gb-pt-west"
    at.selectbox(key=k(at, "point_select")).select(pid).run()
    at.text_input(key=k(at, "pt", pid, "name")).set_value("West renamed").run()
    at.number_input(key=pk(at, pid, "lat")).set_value(30.356).run()
    at.selectbox(key=k(at, "pt", pid, "habitat")).select("mangrove").run()
    p = ED.point(draft(ok(at)), pid)
    assert (p["name"], p["lat"], p["habitat"], p["point_id"]) == ("West renamed", 30.356, "mangrove", pid)
    at.button(key=k(at, "pt", pid, "remove")).click().run()
    d = draft(ok(at))
    assert pid not in ED.point_ids(d) and all(pid not in json.dumps(s) for s in d["scenarios"])
    assert not any(pid in str(key) for key in at.session_state.to_dict())       # no stale widget state for the removed point
    assert "Results are out of date" in [w.proto.title for w in at.warning]
    calc(at)
    assert set(table(at, "Difference at end (m)")["Point ID"]) == {"gb-pt-north", "gb-pt-south"}


def test_missing_input_and_unimplemented_endpoint_get_explicit_statuses():
    at = demo()
    at.button(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "clear")).click().run()
    assert ED.get_input(draft(ok(at)), GB, "reference", "gb-pt-north", "retreat_rate")["value"] is None
    calc(at)
    status = table(at, "Calculation ID")
    assert status["Status"].tolist() == ["Missing inputs"] and "gb-pt-north" in status["Reason"].iloc[0]
    assert "No scenario could be calculated" in text(at)
    raw = json.loads(CUSTOM.read_text(encoding="utf-8"))
    veg = json.loads(json.dumps(raw["scenarios"][0]))
    veg.update(scenario_id="veg", name="Bay Jimmy tPAH (planned)", endpoint="soil_tpah", equation="tpah_bounded/1")
    raw["scenarios"].append(veg)
    at.file_uploader(key="ss_import_file").upload("w.json", json.dumps(raw).encode())
    at.button(key="ss_import_btn").click().run()
    calc(ok(at))
    status = table(at, "Calculation ID").set_index("Scenario ID")["Status"].to_dict()
    assert status == {"custom-reference-only": "Calculated", "veg": "Endpoint not implemented"}


# ---- import, export and replay --------------------------------------------------------------------------------

def test_invalid_import_keeps_the_current_workspace():
    at = demo()
    at.selectbox(key=k(at, "point_select")).select("gb-pt-west").run()
    before, gen = json.dumps(draft(at), sort_keys=True), at.session_state[UI.GEN]
    bad = json.loads(CUSTOM.read_text(encoding="utf-8"))
    bad["points"][0]["lat"] = 123.0
    at.file_uploader(key="ss_import_file").upload("bad.json", json.dumps(bad).encode())
    at.button(key="ss_import_btn").click().run()
    ok(at)
    assert any("current workspace is unchanged" in e.value for e in at.error)
    assert json.dumps(draft(at), sort_keys=True) == before and at.session_state[UI.GEN] == gen
    assert at.session_state[UI.POINT] == "gb-pt-west"


def test_valid_import_replaces_the_workspace_without_stale_widget_state():
    at = calc(demo())
    at.file_uploader(key="ss_import_file").upload("custom.json", CUSTOM.read_bytes())
    at.button(key="ss_import_btn").click().run()
    ok(at)
    d = draft(at)
    assert d["workspace_id"] == "demo-custom-location" and at.session_state[UI.RESULT] is None
    assert not any("gb-pt" in str(key) or "gb-retreat" in str(key) for key in at.session_state.to_dict())
    assert at.session_state[UI.POINT] == "custom-pt-1"
    assert at.number_input(key=ik(at, "custom-reference-only", "reference", "custom-pt-1", "retreat_rate", "value")).value == 0.8


def test_download_import_recalculate_gives_identical_outputs():
    at = demo()
    calc(edit(at, GB, "reference", "gb-pt-west", "retreat_rate", 1.75))
    res = at.session_state[UI.RESULT]
    snapshot, manifest, csv = res["workspace_text"], json.dumps(res["record"]), res["csv"]
    at.file_uploader(key="ss_import_file").upload("snapshot.json", snapshot.encode())
    at.button(key="ss_import_btn").click().run()
    calc(ok(at))
    again = at.session_state[UI.RESULT]
    assert again["csv"] == csv and again["workspace_text"] == snapshot
    assert RT.compare_record(manifest, again["run"])["status"] == "matches"
    at.file_uploader(key=k(at, "replay_file")).upload("manifest.json", manifest.encode())
    at.run()
    assert any("matches this calculation" in s.value for s in ok(at).success)


def test_result_exports_identify_their_inputs_units_and_hypothetical_status():
    at = calc(demo())
    res = at.session_state[UI.RESULT]
    header = res["csv"].splitlines()[0].split(",")
    assert header == list(RT.COLUMNS)
    rec = res["record"]
    assert rec["label"] == WS.HYPOTHETICAL_LABEL and rec["reference_label"] == WS.REFERENCE_LABEL
    r = rec["results"][0]
    assert r["calculation_id"] and r["equation"] == "retreat_piecewise_rate/1" and r["unit"] == "m"
    assert r["inputs"]["gb-pt-west"]["reference"]["retreat_rate"]["origin"] == "demonstration_fixture"
    assert {row["status_label"] for row in r["rows"]} == {WS.HYPOTHETICAL_LABEL}
    assert "runtime_provenance" in rec and "git_commit" in rec["runtime_provenance"]
    assert rec["workspace_identity"]["input_sha256"] == WS.input_identity(WS.parse_text(res["workspace_text"]).workspace)["input_sha256"]
    names = [b.proto.label for b in at.get("download_button")]
    assert {"Results CSV", "Result manifest (JSON)", "Workspace snapshot used", "Download workspace JSON"} <= set(names)


def test_stale_results_keep_their_own_snapshot_for_download():
    at = calc(demo())
    snap = at.session_state[UI.RESULT]["workspace_text"]
    edit(at, GB, "reference", "gb-pt-south", "retreat_rate", 0.9)
    assert at.session_state[UI.RESULT]["workspace_text"] == snap                 # never relabelled with current edits
    assert "earlier snapshot" in text(at)


# ---- S4: evidence inspection and adoption on the page ------------------------------------------------------------------

REC = "gb1-rate:BHM:2015-06-11:2016-11-07"


def open_records(at: AppTest, site="BHM", cutoff="2015-06-11", mode="Retreat rates") -> AppTest:
    at.segmented_control(key=k(at, "ev_mode", 2)).set_value(mode).run()          # retreat scenario: two record types
    at.selectbox(key=k(at, "ev_site")).select(site).run()
    if mode == "Retreat rates":
        at.selectbox(key=k(at, "ev_cutoff", site)).select(cutoff).run()
    return ok(at)


def test_off_site_rate_needs_an_explicit_transfer_before_it_can_be_adopted(no_assessment):
    at = calc(demo())
    before = json.loads(json.dumps(draft(at)))
    open_records(at)
    at.selectbox(key=k(at, "ev_rec", "BHM", "2015-06-11")).select(REC).run()
    ok(at)
    adopt = at.button(key=k(at, "ev_adopt", GB, "gb-pt-north", REC))
    assert adopt.disabled and "explicit transfer assumption" in text(at) and "Exact change" in text(at)
    at.checkbox(key=k(at, "ev_accept", GB, "gb-pt-north", REC)).check().run()
    at.button(key=k(at, "ev_adopt", GB, "gb-pt-north", REC)).click().run()
    d = draft(ok(at))
    inp = ED.get_input(d, GB, "reference", "gb-pt-north", "retreat_rate")
    assert inp["value"] == 1.319758 and inp["adoption"]["transfer"] == ["spatial_offsite"]
    for pid in ("gb-pt-west", "gb-pt-south"):                       # other points unchanged
        assert ED.get_input(d, GB, "reference", pid, "retreat_rate") == ED.get_input(before, GB, "reference", pid,
                                                                                     "retreat_rate")
    assert "Results are out of date" in [w.proto.title for w in at.warning]
    at.selectbox(key=k(at, "point_select")).select("gb-pt-north").run()
    assert at.number_input(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "value")).value == 1.319758
    assert at.selectbox(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "origin")).value == "evidence_adopted"
    calc(at)
    assert no_assessment == []


def test_coordinates_then_direct_rate_adoption_and_editing_changes_the_origin():
    at = demo()
    open_records(at, mode="Transect coordinates")
    at.selectbox(key=k(at, "ev_anchor", "BHM")).select("gb1-anchor:BHM-0009").run()
    at.button(key=k(at, "ev_adopt_xy", "gb-pt-north", "gb1-anchor:BHM-0009")).click().run()
    p = ED.point(draft(ok(at)), "gb-pt-north")
    assert p["designation"] == "study_context" and p["transect_id"] == "BHM-0009"
    assert at.number_input(key=pk(at, "gb-pt-north", "lat")).value == p["lat"]     # no stale coordinate widget
    assert ED.get_input(draft(at), GB, "reference", "gb-pt-north", "retreat_rate")["value"] == 1.0   # inputs untouched
    open_records(at)
    at.selectbox(key=k(at, "ev_rec", "BHM", "2015-06-11")).select(REC).run()
    at.button(key=k(at, "ev_adopt", GB, "gb-pt-north", REC)).click().run()
    inp = ED.get_input(draft(ok(at)), GB, "reference", "gb-pt-north", "retreat_rate")
    assert inp["origin"] == "evidence_adopted" and inp["adoption"]["transfer"] == []
    at.number_input(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "value")).set_value(1.6).run()
    inp = ED.get_input(draft(ok(at)), GB, "reference", "gb-pt-north", "retreat_rate")
    assert (inp["origin"], inp["adoption"]["status"]) == ("user_assumption", "user_modified")
    assert at.selectbox(key=ik(at, GB, "reference", "gb-pt-north", "retreat_rate", "origin")).value == "user_assumption"
    assert "edited after adoption" in text(at)


def test_import_of_a_workspace_with_adopted_values_reverifies_them():
    at = demo()
    open_records(at, mode="Transect coordinates")
    at.selectbox(key=k(at, "ev_anchor", "BHM")).select("gb1-anchor:BHM-0009").run()
    at.button(key=k(at, "ev_adopt_xy", "gb-pt-north", "gb1-anchor:BHM-0009")).click().run()
    text_ws = ED.dumps(draft(ok(at)))
    at.file_uploader(key="ss_import_file").upload("adopted.json", text_ws.encode())
    at.button(key="ss_import_btn").click().run()
    ok(at)
    tbl = table(at, "Source check")
    assert tbl["Source check"].tolist() == ["matches"] and tbl["Record"].tolist() == ["gb1-anchor:BHM-0009"]


def test_other_study_locations_show_context_only_and_no_adoption_controls():
    at = studio()
    at.selectbox(key="ss_study_pick").select("BENCH-GUADALETE-GV1").run()
    at.button(key="ss_open_study").click().run()
    d = draft(ok(at))
    assert d["location"]["study_ref"] == "BENCH-GUADALETE-GV1" and d["points"] == []
    assert "not a physical retreat rate" in text(at)
    assert not [b for b in at.button if str(b.key).startswith(k(at, "ev_adopt"))]
    assert not any(e.label == "Inspect and adopt Grand Bay records" for e in at.expander)


def test_custom_workspace_shows_no_evidence_and_still_calculates():
    at = studio()
    at.text_input(key="ss_new_name").set_value("Plain shore")
    at.number_input(key="ss_new_lat").set_value(10.0)
    at.number_input(key="ss_new_lon").set_value(20.0)
    at.button(key="FormSubmitter:ss_new_form-Create custom location").click().run()
    assert "none is needed" in text(ok(at))
    at.text_input(key=k(at, "add_name")).set_value("A")
    at.number_input(key=k(at, "add_lat")).set_value(10.01)
    at.number_input(key=k(at, "add_lon")).set_value(20.0)
    at.button(key=k(at, "add_btn")).click().run()
    at.number_input(key=ik(at, "sc-1", "initial", "pt-1", "initial_cumulative_retreat", "value")).set_value(0.0).run()
    at.number_input(key=ik(at, "sc-1", "reference", "pt-1", "retreat_rate", "value")).set_value(0.7).run()
    calc(ok(at))
    assert table(at, "Calculation ID")["Status"].tolist() == ["Calculated"]


# ---- S5: vegetation cover and soil concentration on the page ----------------------------------------------------------

def new_scenario(at: AppTest, endpoint: str) -> str:
    at.selectbox(key=k(at, "sc_new_ep")).select(endpoint).run()
    at.button(key=k(at, "sc_new")).click().run()
    return ok(at).session_state[UI.SCEN]


def custom_with_points(at: AppTest, n=2) -> list:
    at.text_input(key="ss_new_name").set_value("S5 shore")
    at.number_input(key="ss_new_lat").set_value(10.0)
    at.number_input(key="ss_new_lon").set_value(20.0)
    at.button(key="FormSubmitter:ss_new_form-Create custom location").click().run()
    for i in range(1, n + 1):
        at.text_input(key=k(at, "add_name")).set_value(f"P{i}")
        at.number_input(key=k(at, "add_lat")).set_value(10.0 + i / 100)
        at.number_input(key=k(at, "add_lon")).set_value(20.0)
        at.button(key=k(at, "add_btn")).click().run()
    return ED.point_ids(draft(ok(at)))


def set_in(at, sid, role, pid, param, value):
    at.selectbox(key=k(at, "point_select")).select(pid).run()
    at.number_input(key=ik(at, sid, role, pid, param, "value")).set_value(value).run()
    return ok(at)


def test_cover_scenario_with_two_points_calculates_in_percent(no_assessment):
    at = studio()
    pids = custom_with_points(at)
    sid = new_scenario(at, "total_vegetation_cover")
    assert ED.scenario(draft(at), sid)["endpoint"] == "total_vegetation_cover"
    at.toggle(key=sk(at, sid, "iv_on")).set_value(True).run()
    s = ED.scenario(draft(ok(at)), sid)
    y = int(s["start_date"][:4])                       # new scenarios start on 1 January of the current year
    iv = s["intervention"]
    assert (iv["start_date"], iv["peak_date"], iv["end_date"]) == (f"{y + 1}-01-01", f"{y + 2}-01-01", f"{y + 3}-01-01")
    for pid, c0, pk in zip(pids, (40.0, 70.0), (10.0, -20.0)):
        set_in(at, sid, "initial", pid, "initial_cover", c0)
        set_in(at, sid, "intervention", pid, "peak_change", pk)
    calc(at)
    tbl = table(at, "Reference at end (%)").set_index("Point ID")
    assert tbl.loc[pids[0], "Reference at end (%)"] == 40.0 and tbl.loc[pids[1], "Intervention at end (%)"] == 70.0
    assert "Difference at end (percentage points)" in tbl.columns and "Difference at end (m)" not in tbl.columns
    at.selectbox(key=k(at, "res_scenario")).select(sid).run()
    assert all(m.value.endswith("%") or m.value.endswith("points") for m in ok(at).metric)
    assert no_assessment == []


def test_chemistry_scenario_with_metadata_background_and_event(no_assessment):
    at = studio()
    [pid] = custom_with_points(at, 1)
    sid = new_scenario(at, "soil_contaminant_concentration")
    assert "state the analyte" in text(at)
    for field, value in (("analyte", "total PAH (43 compounds)"), ("matrix", "marsh soil")):
        at.text_input(key=sk(at, sid, "md", field)).set_value(value).run()
    at.number_input(key=sk(at, sid, "md", "depth_top")).set_value(0.0).run()
    at.number_input(key=sk(at, sid, "md", "depth_bottom")).set_value(10.0).run()
    at.selectbox(key=sk(at, sid, "md", "depth_unit")).select("cm").run()
    at.selectbox(key=sk(at, sid, "md", "mass_basis")).select("dry").run()
    at.selectbox(key=sk(at, sid, "md", "decay")).select("first_order_half_life").run()
    set_in(at, sid, "initial", pid, "initial_concentration", 100.0)
    set_in(at, sid, "reference", pid, "background", 20.0)
    set_in(at, sid, "reference", pid, "half_life", 2.0)
    at.toggle(key=sk(at, sid, "iv_on")).set_value(True).run()
    set_in(at, sid, "intervention", pid, "reduction_fraction", 0.5)
    ED.scenario(draft(at), "sc-1")                                           # the empty retreat scenario stays missing
    calc(at)
    res = at.session_state[UI.RESULT]["run"].result(sid)
    assert res.status == "calculated" and res.unit == "mg/kg"
    event = [x for x in res.rows if x["date"] == "2027-01-01" and x["arm"] == "intervention"]
    assert [x["sample"] for x in event] == ["intervention_pre", "intervention_post"]
    assert event[1]["value"] == pytest.approx(20 + 0.5 * 80 * 2 ** -0.5)
    assert "Reference at end (mg/kg)" in table(at, "Reference at end (mg/kg)").columns
    assert no_assessment == []


def test_switching_endpoint_drops_values_and_leaves_no_stale_widget():
    at = calc(demo())
    sid = GB
    at.selectbox(key=k(at, "sc_ep_new", sid)).select("total_vegetation_cover").run()
    at.button(key=k(at, "sc_ep_go", sid)).click().run()
    s = ED.scenario(draft(ok(at)), sid)
    assert s["endpoint"] == "total_vegetation_cover" and s["intervention"] is None
    assert "Results are out of date" in [w.proto.title for w in at.warning]
    at.selectbox(key=k(at, "point_select")).select("gb-pt-west").run()
    assert at.number_input(key=ik(at, sid, "initial", "gb-pt-west", "initial_cover", "value")).value is None
    assert not at.toggle(key=sk(at, sid, "iv_on")).value                       # no stale toggle from the retreat scenario
    assert "retreat_rate" not in json.dumps(s)


def test_changing_the_concentration_unit_clears_values_without_stale_widgets():
    at = studio()
    [pid] = custom_with_points(at, 1)
    sid = new_scenario(at, "soil_contaminant_concentration")
    set_in(at, sid, "initial", pid, "initial_concentration", 100.0)
    at.selectbox(key=sk(at, sid, "md", "concentration_unit")).select("µg/kg").run()
    inp = ED.get_input(draft(ok(at)), sid, "initial", pid, "initial_concentration")
    assert (inp["value"], inp["unit"]) == (None, "µg/kg")
    assert at.number_input(key=ik(at, sid, "initial", pid, "initial_concentration", "value")).value is None
    assert any("µg/kg" in n.label for n in at.number_input)


def test_cover_domain_violation_is_reported_for_that_scenario_only():
    at = studio()
    [pid] = custom_with_points(at, 1)
    sid = new_scenario(at, "total_vegetation_cover")
    at.toggle(key=sk(at, sid, "iv_on")).set_value(True).run()
    set_in(at, sid, "initial", pid, "initial_cover", 95.0)
    set_in(at, sid, "intervention", pid, "peak_change", 10.0)
    calc(at)
    status = table(at, "Calculation ID").set_index("Scenario ID")
    assert status.loc[sid, "Status"] == "Outside the equation's domain" and "0-100 %" in status.loc[sid, "Reason"]
    assert status.loc["sc-1", "Status"] == "Missing inputs"


def test_rate_evidence_is_not_offered_for_a_cover_scenario():
    at = demo()
    sid = new_scenario(at, "total_vegetation_cover")
    at.selectbox(key=k(at, "ev_site")).select("BHM").run()
    seg = at.segmented_control(key=k(at, "ev_mode", 1))
    assert list(seg.options) == ["Transect coordinates"] and "none is offered" in text(ok(at))
    assert ED.scenario(draft(at), sid)["endpoint"] == "total_vegetation_cover"


def test_mixed_endpoint_workspace_round_trips_through_import():
    at = studio()
    pids = custom_with_points(at, 1)
    cov = new_scenario(at, "total_vegetation_cover")
    set_in(at, cov, "initial", pids[0], "initial_cover", 30.0)
    chem = new_scenario(at, "soil_contaminant_concentration")
    text_ws = ED.dumps(draft(at))
    at.file_uploader(key="ss_import_file").upload("mixed.json", text_ws.encode())
    at.button(key="ss_import_btn").click().run()
    d = draft(ok(at))
    assert [s["endpoint"] for s in d["scenarios"]] == ["cumulative_shoreline_retreat", "total_vegetation_cover",
                                                       "soil_contaminant_concentration"]
    assert ED.get_input(d, cov, "initial", pids[0], "initial_cover")["value"] == 30.0
    assert ED.scenario(d, chem)["endpoint_metadata"]["concentration_unit"] == "mg/kg"


# ---- S6: sensitivity, comparisons, weighted summaries and the report ---------------------------------------------------

from src.shoreline_remediation.scenario_studio import analysis as AN  # noqa: E402


def submit(at: AppTest, label: str) -> AppTest:
    next(b for b in at.button if b.label == label).click().run()
    return ok(at)


def add_range(at: AppTest, pid: str, param: str, low: float, high: float, basis="test bounds") -> AppTest:
    at.selectbox(key=k(at, "rng_new", "point")).select(pid)
    at.selectbox(key=k(at, "rng_new", "param")).select(param)
    at.number_input(key=k(at, "rng_new", "low")).set_value(low)
    at.number_input(key=k(at, "rng_new", "high")).set_value(high)
    at.text_input(key=k(at, "rng_new", "basis")).input(basis)
    return submit(at, "Add range")


def test_sensitivity_runs_from_the_page_and_a_bound_edit_makes_it_stale(no_assessment):
    at = calc(demo())
    add_range(at, "gb-pt-north", "retreat_rate", 0.5, 2.0)
    r = at.session_state[UI.ANALYSIS]["sensitivity"]["ranges"][0]
    assert (r["range_id"], r["low"], r["high"], r["unit"], r["origin"]) == ("rng-1", 0.5, 2.0, "m/yr", "user_assumption")
    assert "2 perturbations: 2 to calculate" in text(at)
    at.button(key=k(at, "sens_run")).click().run()
    ok(at)
    assert any(AN.METHOD_LABEL in s.value and "2 evaluated" in s.value for s in at.success)
    summary = table(at, "Change at high")
    row = summary[summary["Range"] == "rng-1"].iloc[0]
    assert (row["Central"], row["At low"], row["At high"]) == pytest.approx((8.5, 3.5, 18.5))
    names = [b.proto.label for b in at.get("download_button")]
    assert {"Sensitivity results (JSON)", "Sensitivity rows (CSV)"} <= set(names)
    at.number_input(key=k(at, "rg", "rng-1", "high")).set_value(2.5).run()
    assert "Sensitivity results are out of date" in [w.proto.title for w in ok(at).warning]
    assert not [d for d in at.dataframe if "Change at high" in d.value.columns]          # old results are not drawn
    at.button(key=k(at, "sens_run")).click().run()
    row = table(ok(at), "Change at high")
    assert row[row["Range"] == "rng-1"].iloc[0]["At high"] == pytest.approx(23.5)
    edit(at, GB, "reference", "gb-pt-north", "retreat_rate", 1.2)                        # a central input edit
    assert "Sensitivity results are out of date" in [w.proto.title for w in ok(at).warning]
    assert no_assessment == []


def test_failed_perturbation_is_reported_in_text_and_marks_the_analysis_incomplete():
    at = calc(demo())
    add_range(at, "gb-pt-north", "retreat_rate", 0.5, 1e308)
    at.button(key=k(at, "sens_run")).click().run()
    ok(at)
    assert any("INCOMPLETE" in w.value and "rng-1:high" in w.value for w in at.warning)
    assert "Incomplete analysis" in [w.proto.title for w in at.warning]


def test_range_form_refuses_missing_bounds_without_defaulting():
    at = calc(demo())
    at.selectbox(key=k(at, "rng_new", "point")).select("gb-pt-north")
    at.selectbox(key=k(at, "rng_new", "param")).select("retreat_rate")
    at.number_input(key=k(at, "rng_new", "low")).set_value(0.5)
    submit(at, "Add range")
    assert at.session_state[UI.ANALYSIS]["sensitivity"]["ranges"] == []
    assert any("enter the high bound" in e.value and "explain" in e.value for e in at.error)


def test_weighted_summary_withholds_when_a_weighted_point_leaves_the_scenario():
    at = calc(demo())
    at.button(key=k(at, "agg_add")).click().run()
    assert any("Weighted mean at 2036-01-01: 11.5000 m" in s.value for s in ok(at).success)   # (8.5 + 22 + 4) / 3
    at.multiselect(key=sk(at, GB, "points")).set_value(["gb-pt-north", "gb-pt-west"]).run()
    calc(at)
    assert any("Withheld" in e.value and "gb-pt-south" in e.value for e in at.error)
    at.segmented_control(key=k(at, "agg", "agg-1", "missing_policy")).set_value("available_case").run()
    assert any("available points only" in w.value and "15.2500" in w.value for w in ok(at).warning)   # (8.5 + 22) / 2


def test_comparison_of_incompatible_endpoints_is_refused_on_the_page():
    at = calc(demo())
    at.selectbox(key=k(at, "sc_new_ep")).select("total_vegetation_cover").run()
    at.button(key=k(at, "sc_new")).click().run()
    cov = at.session_state[UI.SCEN]
    calc(at)
    at.selectbox(key=k(at, "cmp", "s1")).select(GB)
    at.selectbox(key=k(at, "cmp", "s2")).select(cov)
    at.segmented_control(key=k(at, "cmp", "a1")).set_value("reference")
    at.segmented_control(key=k(at, "cmp", "a2")).set_value("reference")
    submit(at, "Add comparison")
    assert any("Not comparable" in e.value and "never compared" in e.value for e in at.error)


def test_report_is_a_frozen_snapshot_and_the_analysis_export_replays():
    at = calc(demo())
    add_range(at, "gb-pt-west", "rate_change", -2.0, 0.0)
    at.button(key=k(at, "sens_run")).click().run()
    at.button(key=k(at, "rep_go")).click().run()
    rep = ok(at).session_state[UI.REPORT]
    assert rep["with_sensitivity"] and "<script" not in rep["html"].lower() and rep["analysis_id"] in rep["html"]
    csv_before = at.session_state[UI.SENS]["csv"]
    edit(at, GB, "reference", "gb-pt-south", "retreat_rate", 0.9)
    assert at.session_state[UI.REPORT]["html"] == rep["html"]
    assert "Report is from an earlier snapshot" in [w.proto.title for w in at.warning]
    at.file_uploader(key="ss_import_file").upload("analysis.json", rep["export"].encode())
    at.button(key="ss_import_btn").click().run()
    ok(at)
    assert at.session_state[UI.ANALYSIS]["sensitivity"]["ranges"][0]["low"] == -2.0
    assert at.session_state[UI.SENS] is None and at.session_state[UI.REPORT] is None
    calc(at)
    at.button(key=k(at, "sens_run")).click().run()
    assert ok(at).session_state[UI.SENS]["csv"] == csv_before


def test_custom_workspace_without_evidence_still_calculates_with_an_empty_analysis():
    at = studio()
    at.file_uploader(key="ss_import_file").upload("custom.json", CUSTOM.read_bytes())
    at.button(key="ss_import_btn").click().run()
    calc(ok(at))
    assert at.session_state[UI.ANALYSIS]["sensitivity"]["ranges"] == []
    assert all(r.status == "calculated" for r in at.session_state[UI.RESULT]["run"].results)


def test_report_bundle_records_the_current_snapshot_after_an_unrelated_scenario_is_added():
    """S7 browser finding: a sensitivity record evaluated before an unrelated scenario was added must not be bundled with the
    newer snapshot. The bundle is re-evaluated from the snapshot (replay.evaluate), like the command line."""
    at = calc(demo())
    add_range(at, "gb-pt-north", "retreat_rate", 0.5, 2.0)
    at.button(key=k(at, "sens_run")).click().run()
    old_input = at.session_state[UI.SENS]["result"].workspace_identity["input_sha256"]
    at.button(key=k(at, "sc_copy")).click().run()                                    # an unrelated variant scenario
    calc(at)
    assert at.session_state[UI.SENS]["sha"] == AN.identity(*_ws_and_analysis(at))["sensitivity_sha256"]   # still current
    assert "names the workspace it was evaluated on" in text(at)
    at.button(key=k(at, "rep_go")).click().run()
    rep = ok(at).session_state[UI.REPORT]
    rec = json.loads(rep["files"]["sensitivity.json"])
    current = WS.input_identity(_ws_and_analysis(at)[0])["input_sha256"]
    assert rec["workspace_identity"]["input_sha256"] == current != old_input
    assert set(rep["files"]) >= {"report.html", "analysis_export.json", "results.csv", "results_manifest.json",
                                 "sensitivity.json", "sensitivity.csv", "analysis_results.json"}


def _ws_and_analysis(at):
    ws = ED.check(draft(at))[0]
    return ws, AN.from_dict(at.session_state[UI.ANALYSIS])


# ---------------------------------------------------------------------------------------------------------------------
# S8 quick view: click a point, choose a shoreline type, see the habitat screening and three hypothetical trajectories

def quick(point=(36.53, -6.29), habitat="beach_fine") -> AppTest:
    from src.shoreline_remediation import ui_scenario_quick as QV
    at = to_studio(AppTest.from_file(APP, default_timeout=600).run())
    assert at.segmented_control(key=UI.MODE).value == "quick"           # the default view
    at.session_state[QV.POINT] = point                                 # what a map click stores (ui_click_map callback)
    at.run()
    at.selectbox(key=QV.HABITAT).set_value(habitat).run()
    return ok(at)


def test_quick_view_is_default_and_asks_for_a_point():
    at = to_studio(AppTest.from_file(APP, default_timeout=300).run())
    ok(at)
    assert at.segmented_control(key=UI.MODE).value == "quick"
    assert any("Click a shoreline on the map" in i.value for i in at.info)


def test_quick_view_shows_screening_and_three_process_tabs():
    at = quick()
    assert [t.label for t in at.tabs][:3] == ["Shoreline retreat", "Vegetation cover", "Soil contaminant concentration"]
    text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
    assert "Overall recommendation (Evidence Assessment)" in text
    assert "not location-specific" in text and "not screened" in text
    assert "Remediation assessment" in text                            # the Assessment page's results view (ui_results)
    assert any("not vegetated" in i.value for i in at.info)            # sand beach: no cover trajectory
    labels = [m.label for m in at.metric]
    assert labels.count("Reference at end") == 2                       # retreat and concentration


def test_quick_view_edit_recalculates_and_never_changes_the_screening():
    from src.shoreline_remediation import site_view as SV, ui_scenario_quick as QV
    at = quick()
    before = SV.BOARD_RUN_KEY in at.session_state and at.session_state[SV.BOARD_RUN_KEY]
    m0 = [m.value for m in at.metric if m.label == "Reference at end"][0]
    wkey = "qs_in|0|cumulative_shoreline_retreat|reference|background_rate"     # S8.2 default: decaying excess
    at.number_input(key=wkey).set_value(1.0).run()
    ok(at)
    m1 = [m.value for m in at.metric if m.label == "Reference at end"][0]
    assert m0.startswith("10.59") and m1.startswith("15.59"), (m0, m1)       # 10 b + 5.5904 m of fading extra retreat
    assert at.session_state[QV.OVER] == {("cumulative_shoreline_retreat", "reference", "background_rate"): 1.0}
    after = SV.BOARD_RUN_KEY in at.session_state and at.session_state[SV.BOARD_RUN_KEY]
    assert before == after                                             # no run record is stored by the quick view
    at.button(key="qs_reset").click().run()
    ok(at)
    assert [m.value for m in at.metric if m.label == "Reference at end"][0].startswith("10.59")


def test_quick_view_rocky_shore_asks_for_a_retreat_rate():
    at = quick(point=(43.37, -8.40), habitat="esi_1A")
    assert any("no starter value for this shoreline type" in w.value for w in at.warning)


def test_quick_view_opens_in_workspace_editor():
    at = quick()
    at.button(key="qs_open_editor").click().run()
    ok(at)
    assert at.segmented_control(key=UI.MODE).value == "workspace"
    d = draft(at)
    assert d["points"][0]["lat"] == 36.53 and d["points"][0]["designation"] == "hypothetical"
    assert {s["endpoint"] for s in d["scenarios"]} == {"cumulative_shoreline_retreat", "soil_contaminant_concentration"}



def test_quick_view_compares_techniques_with_screening_labels():
    from src.shoreline_remediation import ui_scenario_quick as QV
    at = quick(habitat="marsh")
    ms = at.multiselect(key=QV.TECHS)
    assert len(ms.options) >= 2, "the screening's technique list should be offered"
    at.multiselect(key=QV.TECHS).set_value(["manual_removal", "mechanical_removal"]).run()
    ok(at)
    lines = [d.value for d in at.dataframe if "Line" in d.value.columns]
    assert lines and {"Manual removal", "Mechanical removal"} <= set(lines[0]["Line"]), lines
    text = " ".join(c.value for c in at.caption) + " ".join(w.value for w in at.warning)
    assert "annotation only" in text
    assert any("excluded by the screening" in w.value for w in at.warning)   # mechanical removal is excluded for marsh


def test_quick_view_ranges_and_drivers_are_shown():
    at = quick()
    text = " ".join(c.value for c in at.caption) + " ".join(m.value for m in at.markdown)
    assert "not a prediction interval" in text
    assert "What drives this" in text
    assert any("End value change (m)" in d.value.columns for d in at.dataframe)


def test_quick_view_shared_link_places_the_point():
    from src.shoreline_remediation import ui_scenario_quick as QV
    at = AppTest.from_file(APP, default_timeout=600)
    at.query_params["page"] = "studio"
    at.query_params["qlat"] = "43.37"
    at.query_params["qlon"] = "-8.4"
    at.query_params["qshore"] = "esi_1A"
    at.run()
    ok(at)
    assert at.session_state["page"] == "landing" and at.query_params["page"] == "studio"   # V6 Session 1 alias
    assert at.session_state[QV.POINT] == (43.37, -8.4)
    assert at.session_state[QV.HABITAT] == "esi_1A"



def test_quick_view_curve_shape_switch():
    at = quick(habitat="marsh")
    sel = at.selectbox(key="qs_shape|cumulative_shoreline_retreat")
    assert sel.value == "retreat_decaying_excess/1"
    sel.set_value("retreat_piecewise_rate/1").run()
    ok(at)
    assert [m.value for m in at.metric if m.label == "Reference at end"][0].startswith("10.00")   # 1.0 m/yr x 10 yr
    assert at.selectbox(key="qs_shape|total_vegetation_cover").value == "cover_logistic_recovery/1"

# ---- V6 Session 2: provenance badges, identical-starter banner, curve shape, technique screening ---------------------

def test_quick_view_identical_starter_banner_and_provenance_badges():
    from src.shoreline_remediation import ui_scenario_quick as QV
    from src.shoreline_remediation.scenario_studio import badges as BG
    at = quick(habitat="marsh")
    assert not any(BG.IDENTICAL_STARTER in w.value for w in at.warning)          # one generic line: nothing coincides
    assert any('class="sr-badge sr-badge-starter"' in m.value for m in at.markdown)
    assert any(c.value.startswith("Input provenance") and "illustrative starter" in c.value for c in at.caption)
    at.multiselect(key=QV.TECHS).set_value(["manual_removal", "mechanical_removal"]).run()
    ok(at)
    assert sum(BG.IDENTICAL_STARTER in w.value for w in at.warning) == 1        # one banner above the tabs, not per tab
    at.button(key="qs_open_editor").click().run()                              # the arms' techniques travel explicitly
    d = draft(ok(at))
    assert {s["intervention"].get("technique_code") for s in d["scenarios"]} == {"manual_removal", "mechanical_removal"}
    assert BG.IDENTICAL_STARTER in text(calc(at))                                # and the editor's results say so too


def test_workspace_technique_mapping_shows_exclusion_and_keeps_results_current(no_assessment):
    from src.shoreline_remediation.scenario_studio import screening as SC
    at = calc(demo())
    sha = at.session_state[UI.RESULT]["input_sha256"]
    sel = at.selectbox(key=sk(at, GB, "iv_tech"))
    assert sel.value == "" and any("Evidence Assessment screening: Not screened." in w.value for w in at.warning)
    assert any('sr-badge-demonstration' in m.value for m in at.markdown)          # synthetic demo inputs are labelled
    sel.set_value("mechanical_removal").run()
    ok(at)
    assert ED.scenario(draft(at), GB)["intervention"]["technique_code"] == "mechanical_removal"
    errors = [e.value for e in at.error]
    assert any("Evidence Assessment screening: Excluded." in e and "does not make this technique admissible" in e
               for e in errors), errors
    assert at.metric and "Results are out of date" not in [w.proto.title for w in at.warning]   # no identity changed
    assert WS.input_identity(ED.check(draft(at))[0])["input_sha256"] == sha
    assert "Evidence Assessment screening of the intervention: Excluded (Mechanical removal)" in text(at)
    at.selectbox(key=sk(at, GB, "iv_tech")).set_value("manual_removal").run()
    ok(at)
    assert any("Not excluded (not a recommendation)" in i.value for i in at.info)
    assert SC.CAVEAT in text(at)
    assert no_assessment == []                                                   # read from the catalogue, never re-run


def test_workspace_curve_shape_switch_keeps_compatible_inputs_only_when_asked(no_assessment):
    at = demo()
    at.selectbox(key=k(at, "sc_eq_new", GB)).set_value("retreat_decaying_excess/1").run()
    at.checkbox(key=k(at, "sc_eq_keep", GB)).check().run()
    at.button(key=k(at, "sc_eq_go", GB)).click().run()
    ok(at)
    s = ED.scenario(draft(at), GB)
    assert s["equation"] == "retreat_decaying_excess/1"
    assert ED.get_input(draft(at), GB, "intervention", "gb-pt-north", "rate_change")["value"] == -0.5
    assert ED.get_input(draft(at), GB, "reference", "gb-pt-north", "background_rate")["value"] is None
    assert any("curve shape 'Fast at first" in s_.value and "kept" in s_.value for s_ in at.success)
    assert no_assessment == []


def test_bay_jimmy_records_are_adopted_one_input_at_a_time(no_assessment):
    from src.shoreline_remediation.scenario_studio import equations as EQ, evidence as EV
    at = studio()
    at.selectbox(key="ss_study_pick").select(EV.BJ_ID).run()
    at.button(key="ss_open_study").click().run()
    at.text_input(key=k(ok(at), "add_name")).set_value("Edge A")
    at.number_input(key=k(at, "add_lat")).set_value(29.44)
    at.number_input(key=k(at, "add_lon")).set_value(-89.89)
    at.button(key=k(at, "add_btn")).click().run()
    assert any(e.label == "Inspect and adopt Bay Jimmy records" for e in ok(at).expander)
    ep = EQ.RETREAT_ENDPOINT
    at.segmented_control(key=k(at, "bj_mode", ep)).set_value("coordinates").run()
    at.selectbox(key=k(at, "bj_xy_group")).select("untreated_heavy").run()
    at.selectbox(key=k(at, "ev_anchor", "untreated_heavy")).select("bj-plot-edge:3_L").run()
    at.button(key=k(at, "ev_adopt_xy", "pt-1", "bj-plot-edge:3_L")).click().run()
    assert ED.point(draft(ok(at)), "pt-1")["transect_id"] == "3_L"
    at.segmented_control(key=k(at, "bj_mode", ep)).set_value("rate").run()
    at.selectbox(key=k(at, "bj_target", "sc-1", "rate")).select("reference|retreat_rate").run()
    at.selectbox(key=k(at, "bj_group", "rate")).select("unoiled_reference").run()
    ref = "bj-rate:unoiled_reference:2016-10-05"
    at.selectbox(key=k(at, "bj_rec", "rate", "unoiled_reference")).select(ref).run()
    assert "assumes the point is in that condition" in text(ok(at))
    assert at.button(key=k(at, "bj_adopt", "sc-1", "reference", "pt-1", "retreat_rate", ref)).disabled
    at.selectbox(key=k(at, "bj_group", "rate")).select("untreated_heavy").run()
    rec = "bj-rate:untreated_heavy:2016-10-05"
    at.selectbox(key=k(at, "bj_rec", "rate", "untreated_heavy")).select(rec).run()
    before = json.loads(json.dumps(draft(ok(at))))
    at.button(key=k(at, "bj_adopt", "sc-1", "reference", "pt-1", "retreat_rate", rec)).click().run()
    d = draft(ok(at))
    inp = ED.get_input(d, "sc-1", "reference", "pt-1", "retreat_rate")
    assert inp["origin"] == "evidence_adopted" and inp["value"] == pytest.approx(2.193348067, abs=1e-8)
    assert ED.get_input(d, "sc-1", "initial", "pt-1", "initial_cumulative_retreat") == \
        ED.get_input(before, "sc-1", "initial", "pt-1", "initial_cumulative_retreat")             # nothing else changed
    assert at.number_input(key=ik(at, "sc-1", "reference", "pt-1", "retreat_rate", "value")).value == inp["value"]
    at.number_input(key=ik(at, "sc-1", "initial", "pt-1", "initial_cumulative_retreat", "value")).set_value(0.0).run()
    calc(ok(at))
    assert table(at, "Calculation ID")["Status"].tolist() == ["Calculated"]
    assert table(at, "Source check")["Source check"].tolist() == ["matches", "matches"]
    assert no_assessment == []
