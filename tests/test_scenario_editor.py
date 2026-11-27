"""Scenario Studio Stage S3: draft-editing operations (scenario_studio.editor), without Streamlit.

Software tests of editing behaviour and referential integrity. All workspaces are labelled synthetic fixtures; no value here
is an observation.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from pathlib import Path

import pytest

from src.shoreline_remediation.scenario_studio import editor as ED, retreat as RT, workspace as WS

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / "examples" / "scenario_studio" / "custom_location_no_evidence.json"
GB_SCEN = "gb-retreat-temporary-change"


def blank():
    return ED.blank("Test shore", 12.5, -45.25, token="t0", today=dt.date(2026, 5, 17))


def fill(draft, sid, pid, r0=0.0, rate=1.0, change=None):
    ED.set_input(draft, sid, "initial", pid, "initial_cumulative_retreat", value=r0)
    ED.set_input(draft, sid, "reference", pid, "retreat_rate", value=rate)
    if change is not None:
        ED.set_input(draft, sid, "intervention", pid, "rate_change", value=change)


def test_blank_custom_workspace_starts_empty_and_guides_the_user():
    d = blank()
    assert d["location"]["origin"] == "custom" and d["points"] == [] and d["evidence_refs"] == []
    assert d["scenarios"][0]["start_date"] == "2026-01-01" and d["scenarios"][0]["end_date"] == "2036-01-01"
    ws, problems = ED.check(d)
    assert ws is None and any("at least one point" in m for _p, m in problems)
    assert any("Add a first shoreline point" in g for g in ED.guidance(d))


def test_added_points_are_hypothetical_with_null_inputs_never_zero_or_borrowed():
    d = blank()
    pid = ED.add_point(d, "East edge", 12.51, -45.2, "mangrove")
    p = ED.point(d, pid)
    assert p["designation"] == "hypothetical" and p["coordinate_provenance"]["method"] == "user_placed" and not p["station_id"]
    s = d["scenarios"][0]
    assert s["point_ids"] == [pid]
    for role, param in (("initial", "initial_cumulative_retreat"), ("reference", "retreat_rate")):
        inp = ED.get_input(d, "sc-1", role, pid, param)
        assert inp["value"] is None and inp["missing_reason"] == ED.NOT_ENTERED and inp["origin"] == "user_assumption"
    ws, problems = ED.check(d)
    assert problems == [] and RT.run(ws).statuses == {"sc-1": "missing_inputs"}
    assert any("required value(s) not entered" in g for g in ED.guidance(d))


def test_custom_workspace_without_evidence_calculates_after_inputs_are_entered():
    d = blank()
    a = ED.add_point(d, "A", 12.51, -45.2, "salt_marsh")
    b = ED.add_point(d, "B", 12.52, -45.21, "mangrove")
    c = ED.add_point(d, "C", 12.53, -45.22, "salt_marsh")
    for pid, rate in ((a, 1.0), (b, 0.5), (c, -0.2)):
        fill(d, "sc-1", pid, rate=rate)
    ws, problems = ED.check(d)
    assert problems == []
    r = RT.run(ws).result("sc-1")
    end = {x["point_id"]: x["value"] for x in r.rows if x["date"] == "2036-01-01"}
    assert end == {a: 10.0, b: 5.0, c: pytest.approx(-2.0)}          # 10 years at each point's own rate


def test_ids_are_stable_under_rename_and_move_and_not_reused_after_delete():
    d = blank()
    a = ED.add_point(d, "A", 12.51, -45.2, "salt_marsh")
    b = ED.add_point(d, "B", 12.52, -45.2, "salt_marsh")
    ED.rename_point(d, a, "Renamed")
    ED.move_point(d, a, 12.6, -45.3)
    assert ED.point(d, a)["name"] == "Renamed" and ED.point(d, a)["lat"] == 12.6 and a == "pt-1"
    ED.remove_point(d, b)
    assert ED.add_point(d, "C", 12.5, -45.2, "salt_marsh") not in (a, b)


def test_removing_a_point_removes_it_and_its_inputs_from_every_scenario():
    d = ED.grand_bay_demo()
    sid2 = ED.add_scenario(d, "Variant", copy_from=GB_SCEN)
    affected = ED.remove_point(d, "gb-pt-west")
    assert sorted(affected) == sorted([GB_SCEN, sid2])
    for s in d["scenarios"]:
        assert "gb-pt-west" not in s["point_ids"]
        assert "gb-pt-west" not in json.dumps(s)
    ws, problems = ED.check(d)
    assert problems == [] and len(ws.points) == 2


def test_removing_the_last_point_of_a_scenario_is_reported_not_hidden():
    d = blank()
    pid = ED.add_point(d, "A", 12.5, -45.2, "salt_marsh")
    ED.remove_point(d, pid)
    assert any("Select at least one point" in g or "Add a first" in g for g in ED.guidance(d))


def test_variant_copies_assumptions_and_edits_stay_separate():
    d = ED.grand_bay_demo()
    sid = ED.add_scenario(d, "Faster west", copy_from=GB_SCEN)
    ED.set_input(d, sid, "reference", "gb-pt-west", "retreat_rate", value=3.0)
    assert ED.get_input(d, GB_SCEN, "reference", "gb-pt-west", "retreat_rate")["value"] == 2.5
    assert ED.scenario(d, sid)["intervention"]["intervention_id"] == f"iv-{sid}"
    ws, _ = ED.check(d)
    run = RT.run(ws)
    assert run.statuses == {GB_SCEN: "calculated", sid: "calculated"}
    end = {(r.scenario_id, x["point_id"]): x["value"] for r in run.results for x in r.rows
           if x["date"] == "2036-01-01" and x["arm"] == "reference"}
    assert end[(GB_SCEN, "gb-pt-west")] == 25.0 and end[(sid, "gb-pt-west")] == 30.0
    assert end[(GB_SCEN, "gb-pt-north")] == end[(sid, "gb-pt-north")] == 10.0       # other points keep their inputs


def test_empty_scenario_has_null_inputs_for_every_point():
    d = ED.grand_bay_demo()
    sid = ED.add_scenario(d, "Empty")
    s = ED.scenario(d, sid)
    assert sorted(s["point_ids"]) == sorted(ED.point_ids(d)) and s["intervention"] is None
    assert all(ED.get_input(d, sid, "reference", p, "retreat_rate")["value"] is None for p in s["point_ids"])


def test_one_intervention_per_scenario_with_null_rate_changes():
    d = blank()
    pid = ED.add_point(d, "A", 12.5, -45.2, "salt_marsh")
    fill(d, "sc-1", pid)
    ED.set_intervention(d, "sc-1", True)
    iv = ED.scenario(d, "sc-1")["intervention"]
    assert (iv["start_date"], iv["end_date"]) == ("2027-01-01", "2029-01-01")
    assert ED.get_input(d, "sc-1", "intervention", pid, "rate_change")["value"] is None
    ED.set_intervention(d, "sc-1", True)                                      # enabling twice keeps one intervention
    assert ED.scenario(d, "sc-1")["intervention"] is iv
    ED.set_input(d, "sc-1", "intervention", pid, "rate_change", value=0.0)
    ws, _ = ED.check(d)
    rows = RT.run(ws).result("sc-1").rows
    assert all(x["difference_from_reference"] == 0.0 for x in rows if x["arm"] == "intervention")
    ED.set_intervention(d, "sc-1", False)
    assert ED.scenario(d, "sc-1")["intervention"] is None


def test_clearing_a_value_makes_it_missing_and_entering_one_clears_the_reason():
    d = ED.grand_bay_demo()
    ED.set_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate", value=None)
    inp = ED.get_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate")
    assert inp["value"] is None and inp["missing_reason"] == ED.NOT_ENTERED
    ED.set_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate", missing_reason="waiting for a site visit")
    ws, _ = ED.check(d)
    assert "waiting for a site visit" in RT.run(ws).result(GB_SCEN).reasons[0]
    ED.set_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate", value=0.0)
    inp = ED.get_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate")
    assert inp["value"] == 0.0 and "missing_reason" not in inp


def test_origin_and_source_edits_follow_the_contract():
    d = ED.grand_bay_demo()
    ED.set_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate", origin="evidence_adopted")
    ws, problems = ED.check(d)
    assert ws is None and any("needs a source_ref" in m for _p, m in problems)
    ED.set_input(d, GB_SCEN, "reference", "gb-pt-north", "retreat_rate", source_ref="gb-benchmark-context")
    ws, problems = ED.check(d)
    assert problems == [] and ws.scenario(GB_SCEN).reference["gb-pt-north"]["retreat_rate"].source_ref == "gb-benchmark-context"


def test_import_is_transactional_and_strips_nothing_but_bookkeeping():
    good = ED.import_text(CUSTOM.read_bytes())
    assert ED.clean(good) == WS.to_dict(WS.from_dict(json.loads(CUSTOM.read_text(encoding="utf-8"))))
    with pytest.raises(WS.WorkspaceError):
        ED.import_text(b'{"schema_version": "shoreline-scenario-workspace/1"}')
    assert "_studio_next_id" not in ED.dumps(good)


def test_download_import_recalculate_is_equivalent():
    d = ED.grand_bay_demo()
    ED.set_input(d, GB_SCEN, "reference", "gb-pt-west", "retreat_rate", value=-0.75)       # an assumed advance
    text = ED.dumps(d)
    ws1, _ = ED.check(d)
    run1 = RT.run(ws1)
    record = json.dumps(RT.result_record(run1, runtime={"python": "test"}))
    again = ED.import_text(text)
    ws2, _ = ED.check(again)
    run2 = RT.run(ws2)
    assert RT.run_csv_text(run1) == RT.run_csv_text(run2)
    cmp = RT.compare_record(record, run2)
    assert cmp["status"] == "matches" and cmp["same_inputs"] and all(s["match"] for s in cmp["scenarios"])
    ED.set_input(again, GB_SCEN, "reference", "gb-pt-west", "retreat_rate", value=1.0)
    ws3, _ = ED.check(again)
    assert RT.compare_record(record, RT.run(ws3))["status"] == "differs"
    assert RT.compare_record(b"not json", run2)["status"] == "unreadable"


def test_editor_does_not_change_the_supplied_fixture_or_the_s1_identity():
    raw = json.loads(CUSTOM.read_text(encoding="utf-8"))
    before = copy.deepcopy(raw)
    d = ED.import_text(json.dumps(raw))
    ED.add_point(d, "New", 44.6, -63.5, "salt_marsh")
    assert raw == before
    assert WS.input_identity(WS.from_dict(raw))["input_id"] == "8e08f5e503ffd74c"
