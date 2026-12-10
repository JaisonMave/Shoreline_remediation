"""Shoreline Remediation Decision Support: Streamlit entry point (decision D40).

Run: streamlit run src/shoreline_remediation/dashboard.py
Pages (V6.2 Session 5: four nav areas, ui_nav.NAV_ITEMS: Overview (ui_overview; Explore Shorelines stays the default), Explore Shorelines, Remediation Advisor,
Evidence & Confidence (ui_confidence; page ids evidence and models; legacy is linked from it)). Explore Shorelines (landing, V6 Session 1: one
map-led page with three spatial modes, ui_landing: mapped Louisiana marsh with the site and spill scenario panel; study and
benchmark locations; any shoreline point, i.e. Scenario Studio's click-anywhere quick view, which never calls
the assessment; ?page=studio and ui_nav.go("studio") are aliases for that mode), Site assessment (real data, habitat switcher,
decision pipeline), Evidence explorer and Model validation (V5.2: ui_evidence_explorer, ui_models), Legacy and research (legacy rule
screening and illustrative process model, kept for comparison; it does not drive production recommendations).
Only the selected page runs on each click.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

st.set_page_config(page_title="Shoreline Remediation Decision Support", page_icon=":material/water:", layout="wide",
                   initial_sidebar_state="auto")

from src.shoreline_remediation import ui_components as C, ui_confidence, ui_evidence_explorer, ui_intl_cases, ui_landing, ui_map, ui_models, ui_nav, ui_overview, ui_site_panel  # noqa: E402
from src.shoreline_remediation.site_view import HABITAT_BY_KEY, render_site_evidence, scenario_state_keys, select_site  # noqa: E402
from src.shoreline_remediation.ui_scenario import render_scenario_view  # noqa: E402
from src.shoreline_remediation import ui_scenario_quick, ui_v8_3_validation  # noqa: E402

LEGACY_WARNING = ("This is the legacy scenario screening and illustrative process model. It is kept for comparison and research "
                  "and does not drive production recommendations.")


SITE_PICKER_KEYS = ("pick_basin", "pick_oil", "pick_scope", "pick_seg", "pick_cell", "new_oil")  # site_view's cell picker; kept across pages


def open_site(site_id: str) -> None:
    """Card buttons: switch to the site page and hand the choice to the existing site selection. Unknown ids change nothing."""
    if site_id not in HABITAT_BY_KEY:
        return
    ui_nav.go("site")
    select_site(site_id)


def _back_home() -> None:
    st.button("Back to home", key="sr_nav_home", on_click=ui_nav.go, args=("landing",), icon=":material/arrow_back:", type="tertiary")


def _back_to_evidence() -> None:
    st.button("Back to Evidence & Confidence", key="sr_nav_evidence", on_click=ui_nav.go, args=("evidence",),
              icon=":material/arrow_back:", type="tertiary")


def main() -> None:
    C.inject_css()
    ui_nav.keep_alive(("site_habitat", "site_mode") + SITE_PICKER_KEYS + ui_map.STATE_KEYS + ui_site_panel.STATE_KEYS + scenario_state_keys() + ui_evidence_explorer.STATE_KEYS
                      + ui_models.STATE_KEYS + ui_intl_cases.STATE_KEYS + ui_scenario_quick.STATE_KEYS + ui_v8_3_validation.STATE_KEYS)
    page = ui_nav.render_nav()
    if page == "overview":
        ui_overview.render_overview(on_navigate=ui_nav.go)
    elif page == "landing":
        ui_landing.render_landing(on_open_site=open_site, on_navigate=ui_nav.go)
    elif page == "site":
        st.markdown('<div id="assessment"></div>', unsafe_allow_html=True)
        with st.sidebar:
            C.evidence_legend()
        render_site_evidence(lead=_back_home)
    elif page == "legacy":
        C.section_header("Legacy and research", kicker="Comparison", anchor="legacy",
                         description="Historical scenario screening, kept for comparison and research.")
        _back_to_evidence()
        st.warning(LEGACY_WARNING)
        with st.sidebar:
            C.evidence_legend()
        render_scenario_view()
    elif page == ui_v8_3_validation.PAGE_ID:
        # V8.3 WP11: secondary, read-only view of committed held-out results (a sub-page of Evidence & Confidence).
        _back_to_evidence()
        ui_v8_3_validation.render_validation_v8_3()
    elif page in ("evidence", "models"):
        # One Evidence & Confidence area; "models" opens its Models tab, "evidence" its evidence-records tab (?page= values unchanged).
        with st.sidebar:
            C.evidence_legend()
        ui_confidence.render_confidence(page, on_navigate=ui_nav.go)
        st.button(ui_v8_3_validation.PAGE_LABEL, key="ec_open_v83_validation", on_click=ui_nav.go, args=(ui_v8_3_validation.PAGE_ID,),
                  icon=":material/query_stats:", help="Held-out validation results of the V8.3 benchmarks (read-only).")
    else:
        ui_landing.render_placeholder(page, ui_nav.go)


main()
