"""Scenario Studio page driven through Streamlit AppTest (in process, no browser): the click-anywhere quick view.

The multi-point workspace editor UI was removed; its tests went with it. The scenario_studio package it used (workspace
contract, editor operations, analysis, report, CLI replay) keeps its own pure tests. These tests check UI behaviour and state
handling. They are not browser verification and not scientific validation.
"""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import ui_scenario_studio as UI

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")
REMOVED_LABELS = ("Workspace editor", "workspace editor", "Quick scenario: click the map", "Open in the workspace editor")


def to_studio(at: AppTest) -> AppTest:
    """Open Scenario Studio: since V6 Session 1 it is the "Any shoreline point" mode of the Map & Studio page."""
    from src.shoreline_remediation import ui_intl_cases as U
    at.segmented_control(key="page").set_value("landing").run()
    at.segmented_control(key=U.VIEW).set_value(U.STUDIO).run()
    return at


def ok(at: AppTest) -> AppTest:
    assert not at.exception, [e.message for e in at.exception]
    return at


def text(at: AppTest) -> str:
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info]
                    + [w.value for w in at.warning] + [e.value for e in at.error] + [s.value for s in at.success])


def widget_labels(at: AppTest) -> list:
    """Labels and option texts of every button and segmented control on the page."""
    out = [b.label for b in at.button]
    for sc in at.segmented_control:
        out += [sc.label] + [str(o) for o in sc.options]
    return out


# ---- navigation and the single Scenario Studio view -------------------------------------------------------------

def test_studio_renders_the_quick_view_directly_without_an_editor_switch():
    at = ok(to_studio(AppTest.from_file(APP, default_timeout=300).run()))
    assert "Scenario Studio" in text(at)
    assert "Hypothetical scenario workspace" in [i.proto.title for i in at.info if i.proto.title]
    assert any("Click a shoreline on the map" in i.value for i in at.info)         # the quick view is drawn at once
    assert "ss_mode" not in at.session_state and not hasattr(UI, "MODE") and not hasattr(UI, "MODE_LABELS")
    labels = widget_labels(at)
    assert not any(r in str(lbl) for lbl in labels for r in REMOVED_LABELS), labels
    assert "multi-point" not in UI.DESCRIPTION and "several points" not in UI.DESCRIPTION


def test_evidence_assessment_stays_reachable_from_scenario_studio():
    at = ok(to_studio(AppTest.from_file(APP, default_timeout=300).run()))
    at.button(key="ss_nav_assessment").click().run()
    assert ok(at).session_state["page"] == "site"
    at.segmented_control(key="page").set_value("landing").run()                 # back to Map & Studio: still in studio mode
    from src.shoreline_remediation import ui_intl_cases as U
    assert ok(at).session_state[U.VIEW] == U.STUDIO
    assert any("Click a shoreline on the map" in i.value for i in at.info)


def test_quick_view_has_no_workspace_editor_button_and_keeps_its_downloads():
    from src.shoreline_remediation import ui_scenario_quick as QV
    at = quick(habitat="marsh")
    assert not [b for b in at.button if b.key == "qs_open_editor"]
    assert not any("workspace editor" in str(lbl).lower() for lbl in widget_labels(at))
    assert not hasattr(QV, "_open_editor")
    keys = {d.key for d in at.get("download_button")}
    assert {"qs_dl_html", "qs_dl_ws", "qs_dl_csv"} <= keys, keys


def test_removed_editor_ui_leaves_no_callbacks_behind():
    from src.shoreline_remediation import ui_intl_cases as IC, ui_scenario_bundle as UB
    for name in ("open_study_location", "_start_panel", "_points_panel", "_save_panel", "_set_mode", "STATE_KEYS"):
        assert not hasattr(UI, name), name
    assert not hasattr(UB, "editor_panel") and not hasattr(UB, "builder")
    assert not hasattr(IC, "studio_action")
    assert {"STATUS_LABELS", "PARAM_TEXT", "_axis_title", "render_studio"} <= set(dir(UI))   # used by the quick view


# ---------------------------------------------------------------------------------------------------------------------
# S8 quick view: click a point, choose a shoreline type, see the habitat screening and three hypothetical trajectories

def quick(point=(36.53, -6.29), habitat="beach_fine") -> AppTest:
    from src.shoreline_remediation import ui_scenario_quick as QV
    at = to_studio(AppTest.from_file(APP, default_timeout=600).run())
    at.session_state[QV.POINT] = point                                 # what a map click stores (ui_click_map callback)
    at.run()
    at.selectbox(key=QV.HABITAT).set_value(habitat).run()
    return ok(at)


def test_quick_view_is_default_and_asks_for_a_point():
    at = to_studio(AppTest.from_file(APP, default_timeout=300).run())
    ok(at)
    assert "ss_mode" not in at.session_state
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
