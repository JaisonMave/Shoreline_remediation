"""Explore study locations (Home world view): navigation, selection, endpoint switches, routing and export (plan Stage 4).

Run from the repository root:  python -m pytest tests/test_intl_explorer.py
Dashboard rendering and wiring only; the science checks are in tests/test_intl_cases.py. Browser checks are recorded in the
handoff, not here.
"""
import json
import sys
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import intl_cases as I, map_sites as M, site_view as SV, ui_intl_cases as U  # noqa: E402

ALL = (I.LOCAL_CASE, "INTL-B120-RAMISLAND", "INTL-AMOCO-ILEGRANDE", "INTL-HEBEI-TAEAN")


def world_app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception, at.exception
    at.segmented_control(key=U.VIEW).set_value(U.WORLD).run()
    assert not at.exception, at.exception
    return at


def test_home_defaults_to_the_unchanged_louisiana_view():
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception, at.exception
    assert at.segmented_control(key=U.VIEW).value == U.LOUISIANA
    assert at.selectbox(key="map_basin").value == "barataria" and any(b.key == "home_run" for b in at.button)


def test_world_view_lists_all_four_locations_without_the_map():
    at = world_app()
    assert at.selectbox(key=U.CASE).options == [U._label(c) for c in ALL]
    assert at.selectbox(key=U.CASE).value is None
    assert at.get("deck_gl_json_chart")
    assert not any(b.key == "home_run" for b in at.button)              # the Louisiana panel is not drawn in the world view
    assert len(at.dataframe[0].value) == 4


@pytest.mark.parametrize("case_id", ALL)
def test_every_location_and_every_outcome_renders(case_id):
    at = world_app()
    at.selectbox(key=U.CASE).set_value(case_id).run()
    assert not at.exception, at.exception
    eps = I.endpoints_for(case_id)
    key = f"intl_ep_{case_id}"
    for ep in eps.endpoint_id:
        at.segmented_control(key=key).set_value(ep).run()
        assert not at.exception, (ep, at.exception)
        text = " ".join(m.value for m in at.markdown)
        assert I.STATUSES[eps.set_index("endpoint_id").at[ep, "evidence_status"]] in text
    assert [d.proto.label for d in at.get("download_button")] == ["Download case JSON", "Download case CSV"]


def test_unscored_outcome_says_exactly_what_is_missing():
    at = world_app()
    at.selectbox(key=U.CASE).set_value("INTL-HEBEI-TAEAN").run()
    at.segmented_control(key="intl_ep_INTL-HEBEI-TAEAN").set_value("HS-PAH-STATION").run()
    assert any("Not scored. Missing: station-by-date PAH records" in i.value for i in at.info)
    assert not any(b.key == "intl_screen_INTL-HEBEI-TAEAN" for b in at.button)       # screening not offered: inputs unknown


def test_map_pick_and_list_select_the_same_case(monkeypatch):
    monkeypatch.setattr(st, "session_state", {})
    assert U.handle_map_pick("INTL-AMOCO-ILEGRANDE") and st.session_state[U.CASE] == "INTL-AMOCO-ILEGRANDE"
    assert not U.handle_map_pick("INTL-AMOCO-ILEGRANDE")                               # the same event is applied once
    assert not U.handle_map_pick(None)                                                 # empty map click: nothing changes
    assert not U.handle_map_pick("8018_32612") and st.session_state[U.CASE] == "INTL-AMOCO-ILEGRANDE"


def test_screening_request_uses_the_production_pathway_and_historical_inputs():
    req, updates = U.screening_request("INTL-B120-RAMISLAND")
    kind, items, oiling, oil, season, shoreline = req["spec"]
    assert (kind, oiling, oil, season, shoreline) == ("scenario", "Heavy", "heavy", None, "salt_marsh")
    assert req["flags"] is None and req["crumb"]["cell"] is None and req["crumb"]["intl_case"] == "INTL-B120-RAMISLAND"
    assert updates["site_mode"] == "New site (enter values)" and updates["site_oil"] == "heavy"
    assert U.screening_request("INTL-AMOCO-ILEGRANDE")[0]["spec"][3] == "light"
    assert U.screening_request("INTL-HEBEI-TAEAN") is None and U.screening_request(I.LOCAL_CASE) is None


def test_case_screening_runs_through_the_assessment_then_back_to_louisiana_keeps_the_cell():
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    at.button(key="home_use_bay_jimmy").click().run()                     # a Louisiana selection to preserve
    assert at.session_state["home_cell"] == M.EXAMPLE_CELL
    at.segmented_control(key=U.VIEW).set_value(U.WORLD).run()
    at.selectbox(key=U.CASE).set_value("INTL-B120-RAMISLAND").run()
    at.button(key="intl_screen_INTL-B120-RAMISLAND").click().run()
    assert not at.exception, at.exception
    assert at.session_state["page"] == "site"
    rec = at.session_state[SV.BOARD_RUN_KEY]
    assert rec["crumb"]["intl_case"] == "INTL-B120-RAMISLAND" and "Ram Island" in rec["where"]
    assert at.session_state["home_cell"] == M.EXAMPLE_CELL                # the Louisiana selection is untouched
    at.segmented_control(key="page").set_value("landing").run()
    at.button(key="intl_back").click().run()
    assert not at.exception, at.exception
    assert at.session_state[U.VIEW] == U.LOUISIANA
    assert SV.BOARD_RUN_KEY not in at.session_state                       # stale external run dropped
    assert at.session_state["site_mode"] == SV.SITE_MODE_WORKED           # Assessment picker restored to the cell
    assert at.session_state["home_cell"] == M.EXAMPLE_CELL


def test_bay_jimmy_case_opens_the_louisiana_detail_view():
    at = world_app()
    at.selectbox(key=U.CASE).set_value(I.LOCAL_CASE).run()
    at.button(key="intl_open_bj").click().run()
    assert not at.exception, at.exception
    assert at.session_state[U.VIEW] == U.LOUISIANA and at.session_state["home_cell"] == M.EXAMPLE_CELL
    assert any(b.key == "home_run" for b in at.button)


def test_exports_carry_case_endpoint_status_provenance_and_benchmark():
    ev = I.load_evaluation()
    assert ev is not None, "run python -m validation.intl_benchmark first"
    for cid in ALL:
        p = json.loads(json.dumps(U.export_payload(cid, ev), default=str))
        assert p["case"]["case_id"] == cid and p["endpoints"]
        assert all(e["evidence_status_text"] and e["benchmark_version"] == "IV-1" for e in p["endpoints"])
        assert set(p["benchmark"]["endpoints"]) == set(I.endpoints_for(cid).endpoint_id)
        csv_text = U.export_csv(cid, ev)
        assert csv_text.splitlines()[0].startswith("case_id,case,spill") and len(csv_text.splitlines()) == len(p["endpoints"]) + 1
    assert any(s["source_id"] == "SRC-B120-INJURY" for s in U.export_payload("INTL-B120-RAMISLAND", ev)["sources"])


def test_summary_counts_only_exploratory_scores():
    rows = {r["Location"]: r for r in U.summary_rows()}
    assert rows["Ram Island, Buzzards Bay"]["Scored"] == 2
    assert rows["Île Grande, Brittany"]["Scored"] == 0
    assert rows["Taean coast, Yellow Sea"]["Scored"] == 0
    assert rows["Bay Jimmy, Louisiana"]["Scored"] == 0
