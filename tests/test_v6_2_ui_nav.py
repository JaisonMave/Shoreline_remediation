"""V6.2 Session 5 (Task A and F): four-area navigation, Overview page, Evidence & Confidence page. Software behaviour only."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import ui_confidence, ui_nav, ui_overview, ui_status  # noqa: E402

OLD_IDS = ["landing", "site", "evidence", "models", "legacy"]


def app(**params) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_nav_has_four_areas_and_old_ids_stay_routable():
    assert list(ui_nav.NAV_ITEMS.values()) == ["Overview", "Explore Shorelines", "Remediation Advisor", "Evidence & Confidence"]
    assert ui_nav.DEFAULT_PAGE == "landing"
    for pid in OLD_IDS + ["overview"]:
        assert pid in ui_nav.PAGES
    assert ui_nav.nav_item("models") == "evidence" == ui_nav.nav_item("evidence") and ui_nav.nav_item("legacy") == "evidence"
    assert "legacy" not in ui_nav.NAV_ITEMS


def test_default_page_stays_the_map_and_overview_is_the_first_nav_item():
    at = app()
    assert at.session_state["page"] == "landing" and at.query_params.get("page") == "landing"
    seg = at.segmented_control(key=ui_nav.PAGE_KEY)
    assert seg.options == ["Overview", "Explore Shorelines", "Remediation Advisor", "Evidence & Confidence"]
    assert seg.value == "landing"


@pytest.mark.parametrize("pid,item", [("overview", "overview"), ("landing", "landing"), ("site", "site"), ("evidence", "evidence"),
                                      ("models", "evidence"), ("legacy", "evidence")])
def test_every_page_value_still_routes(pid, item):
    at = app(page=pid)
    assert at.session_state["page"] == item                           # models and legacy highlight Evidence & Confidence
    assert at.segmented_control(key=ui_nav.PAGE_KEY).value == item
    assert at.session_state.get(ui_nav.SUBPAGE_KEY) == (pid if pid != item else None)
    assert at.query_params.get("page") == pid


def test_studio_alias_opens_the_map_in_studio_mode_with_its_shared_point():
    from src.shoreline_remediation import ui_intl_cases as U, ui_scenario_quick as QV
    at = app(page="studio", qlat="29.4", qlon="-89.9", qshore="marsh")
    assert at.session_state["page"] == "landing" and at.session_state[U.VIEW] == U.STUDIO
    assert at.session_state[QV.POINT] == (29.4, -89.9)
    assert at.query_params.get("page") == "studio" and at.query_params.get("qlat") == "29.400000"
    assert at.segmented_control(key=ui_nav.PAGE_KEY).value == "landing"


def test_unknown_page_falls_back_to_the_map():
    assert app(page="nonsense").session_state["page"] == "landing"


@pytest.mark.parametrize("old", OLD_IDS + ["studio", "overview"])
def test_stale_session_page_values_still_resolve(old):
    at = AppTest.from_file(APP, default_timeout=300)
    at.session_state["page"] = old                                   # e.g. a callback written before V6.2
    at.run()
    assert not at.exception, at.exception
    want = {"studio": "landing", "models": "evidence", "legacy": "evidence"}.get(old, old)
    assert at.session_state["page"] == want
    assert at.session_state.get(ui_nav.SUBPAGE_KEY) == (old if old in ("models", "legacy") else None)


def test_nav_widget_changes_page_and_leaves_the_subpage():
    at = app(page="models")
    assert at.session_state[ui_nav.SUBPAGE_KEY] == "models"
    at.segmented_control(key=ui_nav.PAGE_KEY).set_value("site").run()
    assert not at.exception and at.session_state["page"] == "site" and ui_nav.SUBPAGE_KEY not in at.session_state
    assert at.query_params.get("page") == "site"
    at.segmented_control(key=ui_nav.PAGE_KEY).set_value("evidence").run()
    assert at.query_params.get("page") == "evidence"


def test_overview_renders_findings_outcomes_and_status_pills():
    at = app(page="overview")
    md = text(at)
    assert ui_overview.HEADLINE in md
    for title, body in ui_overview.FINDINGS:
        assert title in md
    for name, _what, keys in ui_overview.OUTCOMES:
        assert name in md
        assert all(ui_status.status_label(k) in md for k in keys)
    assert "Deepwater Horizon" in md and "not yet supported" in md
    assert any("status labels" in e.label for e in at.expander)
    legend = ui_overview.legend_markdown()
    for k in ui_status.STATUS_ORDER:
        assert ui_status.status_label(k) in legend
    for k in ui_status.HABITAT_ORDER:
        assert ui_status.habitat_label(k) in legend


@pytest.mark.parametrize("key,page", [("explore", "landing"), ("advisor", "site"), ("evidence", "evidence")])
def test_overview_entry_buttons_navigate(key, page):
    at = app(page="overview")
    at.button(key=f"sr_ov_go_{key}").click().run()
    assert not at.exception, at.exception
    assert at.session_state["page"] == page and at.segmented_control(key=ui_nav.PAGE_KEY).value == page


def test_overview_has_no_numeric_metrics_or_forms():
    at = app(page="overview")
    assert not at.metric and not at.number_input and not at.selectbox and not at.slider
    assert len(at.button) == 3


def test_evidence_page_leads_with_findings_and_shows_no_composite_score():
    at = app(page="evidence")
    md = text(at)
    assert "What the evidence supports" in md and "Treatment evidence" in md and "Go deeper" in md
    assert md.index("What the evidence supports") < md.index("Go deeper")
    low = md.lower()
    assert not re.search(r"composite|overall confidence|confidence score", low.replace("no single confidence score", ""))
    # validated models are named with their status pill, experimental ones sit behind an expander
    for f in ui_confidence.model_findings():
        if f["state"] == "validated":
            assert f["title"] in md
    assert any(e.label.startswith("Experimental models") for e in at.expander)
    assert "Models at a glance" in [t.label for t in at.tabs]


def test_evidence_and_models_open_different_detail_tabs_and_both_render():
    for pid in ("evidence", "models"):
        at = app(page=pid)
        labels = [t.label for t in at.tabs]
        assert ui_confidence.MODELS_TAB in labels and ui_confidence.RECORDS_TAB in labels


def test_evidence_page_links_to_research_and_legacy_is_reachable_and_returns():
    at = app(page="evidence")
    at.button(key="ec_open_legacy").click().run()
    assert not at.exception, at.exception
    assert at.session_state[ui_nav.SUBPAGE_KEY] == "legacy" and at.segmented_control(key=ui_nav.PAGE_KEY).value == "evidence"
    assert at.query_params.get("page") == "legacy"
    assert any("illustrative process model" in w.value for w in at.warning)
    at.button(key="sr_nav_evidence").click().run()
    assert at.session_state["page"] == "evidence" and ui_nav.SUBPAGE_KEY not in at.session_state


def test_treatment_section_states_no_effect_estimate_and_matrix_is_on_demand():
    at = app(page="evidence")
    assert any("No treatment-effect estimate is supported" in w.value for w in at.warning)
    assert any("Evidence matrix" in e.label for e in at.expander)
    m = ui_confidence.treatment_matrix()
    assert len(m) == ui_confidence.treatment_facts()["matrix_rows"] and "Independent studies" in m.columns
    assert "rank" not in " ".join(m.columns).lower()


def test_model_findings_come_from_the_registry_without_changing_states():
    from src.shoreline_remediation import registry
    reg = {m["model_id"]: m["state"] for m in registry.governance_table()}
    found = ui_confidence.model_findings()
    assert {f["model_id"]: f["state"] for f in found} == reg
    assert [f["state"] for f in found][:2] == ["validated", "validated"] and {f["model_id"] for f in found[:2]} == {"edge_loss_v1", "pah_decline_v1"}
    assert all(f["status_key"] == ("validated" if f["state"] == "validated" else "experimental") for f in found)


def test_regional_findings_report_texas_no_change_better():
    lines = ui_confidence.regional_findings()
    tx = next(line for line in lines if line.startswith("Texas"))
    assert "2.13" in tx and "1.95" in tx and "higher than" in tx
    gb = next(line for line in lines if line.startswith("Grand Bay"))
    assert "lower than" in gb
