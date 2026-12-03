"""Map & Studio page (V5.1 Session 2 Stage 3; unified with Scenario Studio in V6 Session 1) and placeholder pages.
Presentation only: data comes from site_view, nothing is computed here, and no value on this page is a recommendation or a
prediction.

One map-led page, three spatial modes (ui_intl_cases.render_view_switch; st.session_state[ui_nav.MAP_VIEW_KEY]):
- Mapped Louisiana marsh: the NAIP salt-marsh cells (ui_map, ui_site_panel) and the Run button to the Evidence Assessment.
- Study & benchmark locations: the external spill cases and GB-1.0 / GV-1.0 evidence panels (ui_intl_cases).
- Any shoreline point: Scenario Studio (ui_scenario_studio: the click-anywhere quick view and the multi-point workspace editor).
Each mode keeps its own point-designation line, so a clicked coordinate or a study-area marker is never shown as a station."""
from __future__ import annotations

from typing import Callable

from html import escape

import streamlit as st

from src.shoreline_remediation import ui_components as C, ui_intl_cases, ui_map, ui_site_panel, ui_theme as T
from src.shoreline_remediation.site_view import habitat_coverage

COVERAGE_LINE = "Mapped sites are historical Louisiana salt-marsh cells (Deepwater Horizon, 2010)."
WORLD_LINE = ("Bay Jimmy, external spill cases and research benchmark locations. External points are approximate study areas; "
              "outcome eligibility is set per outcome, and benchmark locations are evidence only.")
STUDIO_LINE = ("Any shoreline on Earth. A point you click or type is a hypothetical point, not a sampling station, and carries "
               "no observations; every trajectory is a hypothetical calculation from stated assumptions.")
MODE_LINES = {ui_intl_cases.LOUISIANA: COVERAGE_LINE, ui_intl_cases.WORLD: WORLD_LINE, ui_intl_cases.STUDIO: STUDIO_LINE}
COVERAGE_TITLE = "Geographic and habitat coverage"
NO_DATA = "No site data could be read from the repository."

PLACEHOLDERS = {
    "evidence": ("Evidence explorer",
                 "The evidence explorer will let you browse the evidence behind each assessment. It belongs to a later stage (Session 3).",
                 "Today: open the \"How evidence is graded\" legend (sidebar of Site assessment, or the button on Home) and the "
                 "evidence expanders inside Site assessment."),
    "models": ("Model validation",
               "The model validation page will present each model's intended use, validation status and limits. It belongs to a later stage (Session 3).",
               "Today: read docs/V5_1_VALIDATION.md and the model cards referenced in models/registry.json."),
}


def _safe(fn) -> list:
    try:
        return list(fn() or [])
    except Exception:
        return []


def render_placeholder(page_id: str, on_navigate: Callable) -> None:
    """Honest 'not built yet' page: no data, tables, metrics or numbers."""
    title, what, where = PLACEHOLDERS.get(page_id, (str(page_id), "This page will arrive in a later stage (Session 3).", ""))
    C.section_header(title, kicker="Planned")
    st.button("Back to home", key="sr_nav_home", on_click=on_navigate, args=("landing",), icon=":material/arrow_back:")
    st.info(f"This page is not yet available. {what}")
    if where:
        st.caption(where)


def coverage_rows() -> list:
    """(habitat, ESI, coverage, what exists) for the collapsed coverage section, from site_view.habitat_coverage()."""
    return [{"Shoreline type": c.label, "ESI": c.esi or "-", "Coverage": T.COVERAGE_TIERS[c.tier]["label"], "What exists": c.summary}
            for c in _safe(habitat_coverage)]


def render_landing(on_open_site: Callable, on_navigate: Callable) -> None:
    """Map & Studio page: the spatial-mode switch, one designation line, then the selected mode. Mapped Louisiana marsh draws
    the map, the place and scenario panel with the one Run button and one collapsed coverage section; Study & benchmark
    locations draws the explorer; Any shoreline point draws Scenario Studio. `on_open_site` is kept for the caller's
    signature; the panel's Run button is the only way into the assessment."""
    line, legend_btn = st.columns([6, 1.4], vertical_alignment="center")
    with line:
        view = ui_intl_cases.render_view_switch()
        cover = MODE_LINES.get(view, COVERAGE_LINE)
        st.markdown(f'<p class="sr-coverline">{escape(cover)}</p>', unsafe_allow_html=True)
    if legend_btn.button("How evidence is graded", key="sr_act_hero_platform_evidence", type="tertiary", icon=":material/info:"):
        C.evidence_dialog()

    if view == ui_intl_cases.WORLD:
        ui_intl_cases.render_explorer()
        return
    if view == ui_intl_cases.STUDIO:
        from src.shoreline_remediation.ui_scenario_studio import render_studio
        render_studio(on_navigate=on_navigate)
        return

    map_col, panel_col = st.columns([2, 1], gap="medium")
    with map_col:
        picked = ui_map.render_map(ui_site_panel.selected_row())
        ui_map.coordinate_check(ui_site_panel.select_cell)
    if ui_site_panel.handle_map_pick(picked):
        st.rerun()
    with panel_col:
        ui_site_panel.render_panel()

    with st.expander(COVERAGE_TITLE, icon=":material/public:"):
        st.markdown(f"{ui_map.LEGEND_WHAT}: a sample of at most {ui_map.M.LAYER_CAP:,} cells per basin (Terrebonne, Barataria, Breton). "
                    f"{ui_map.LEGEND_COVERAGE}")
        rows = coverage_rows()
        if rows:
            import pandas as pd
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.caption(NO_DATA)
        st.caption("One spill per dataset. Field comparisons are associations, not proven causes.")
