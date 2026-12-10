"""Map & Studio page (V5.1 Session 2 Stage 3; unified with Scenario Studio in V6 Session 1) and placeholder pages.
Presentation only: data comes from site_view, nothing is computed here, and no value on this page is a recommendation or a
prediction.

One map-led page, two spatial modes (ui_intl_cases.render_view_switch; st.session_state[ui_nav.MAP_VIEW_KEY]):
- Comprehensive map (V6.1; merges the former "Mapped Louisiana marsh" and "Study & benchmark locations" modes): every
  location (ui_atlas), the Louisiana place panel with the Run button to the Evidence Assessment (ui_site_panel), the
  external spill-case and GB-1.0 / GV-1.0 evidence panels (ui_intl_cases) and the forecast tables.
- Any shoreline point: Scenario Studio (ui_scenario_studio: the click-anywhere quick view, ui_scenario_quick).
Each mode keeps its own point-designation line, so a clicked coordinate or a study-area marker is never shown as a station."""
from __future__ import annotations

from typing import Callable

from html import escape

import streamlit as st

from src.shoreline_remediation import ui_components as C, ui_intl_cases, ui_map, ui_site_panel, ui_theme as T
from src.shoreline_remediation.site_view import habitat_coverage

COVERAGE_LINE = ("Every location on one map: Louisiana basins, the Texas coast and shoreline points around each external study "
                 "location. Only Louisiana marsh-edge cells inside the validated scope show a validated number; every other point "
                 "shows what is known and keeps model estimates in a research section.")
WORLD_LINE = ("Bay Jimmy, external spill cases and research benchmark locations. External points are approximate study areas; "
              "outcome eligibility is set per outcome, and benchmark locations are evidence only.")
STUDIO_LINE = ("Any shoreline on Earth. A point you click or type is a hypothetical point, not a sampling station, and carries "
               "no observations; every trajectory is a hypothetical calculation from stated assumptions.")
MULTISITE_LINE = ("Several sites side by side: profiles, model applicability, evidence and monitoring availability. Missing "
                  "data is shown as missing, never as low risk, and sites are listed in your order, not ranked.")
MODE_LINES = {ui_intl_cases.LOUISIANA: COVERAGE_LINE, ui_intl_cases.STUDIO: STUDIO_LINE,
              ui_intl_cases.MULTISITE: MULTISITE_LINE}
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
    """Map & Studio page: the spatial-mode switch, one designation line, then the selected mode. The comprehensive map
    (V6.1) draws every location, the panel of the selected point (a Louisiana cell keeps the place and scenario panel with
    the one Run button into the Evidence Assessment), the study-location evidence and the forecast tables; Any shoreline
    point draws Scenario Studio. `on_open_site` is kept for the caller's signature."""
    line, legend_btn = st.columns([6, 1.4], vertical_alignment="center")
    with line:
        view = ui_intl_cases.render_view_switch()
        cover = MODE_LINES.get(view, COVERAGE_LINE)
        st.markdown(f'<p class="sr-coverline">{escape(cover)}</p>', unsafe_allow_html=True)
    if legend_btn.button("How evidence is graded", key="sr_act_hero_platform_evidence", type="tertiary", icon=":material/info:"):
        C.evidence_dialog()

    if view == ui_intl_cases.STUDIO:
        from src.shoreline_remediation.ui_scenario_studio import render_studio
        render_studio(on_navigate=on_navigate)
        return
    if view == ui_intl_cases.MULTISITE:
        from src.shoreline_remediation.ui_multisite import render_multisite
        render_multisite()
        return
    render_comprehensive()


def render_comprehensive() -> None:
    """The merged map: every location on one map, the selected point's panel, study evidence, tables and coverage."""
    from src.shoreline_remediation import atlas_points as AP, ui_atlas
    map_col, panel_col = st.columns([2, 1], gap="medium")
    ui_atlas.apply_focus_param()                   # optional ?focus=<point or cell id> deep link, applied once per value
    with map_col:
        ui_atlas.focus_notice()
        pick = ui_atlas.render_map()
        ui_atlas.coordinate_check()
    if ui_atlas.handle_pick(pick):
        st.rerun()
    focus = st.session_state.get(ui_atlas.FOCUS)
    sel = ui_atlas.selected_point() if focus == "point" else None
    with panel_col:
        if sel is not None and not sel.get("cell"):
            ui_atlas.render_point_panel(sel)
        else:
            ui_site_panel.render_panel()
            row = ui_site_panel.selected_row()
            p = AP.point_by_id(f"la:{row['cell']}") if row else None
            if p is not None:
                with st.container(border=True, key="atlas_la_forecast"):
                    ui_atlas.forecast_card(p)
    _study_evidence(focus)
    ui_atlas.render_tables()
    with st.expander(COVERAGE_TITLE, icon=":material/public:"):
        st.markdown(f"{ui_map.LEGEND_WHAT}: a sample of at most {ui_map.M.LAYER_CAP:,} cells per basin (Terrebonne, Barataria, "
                    "Breton). Texas: the 350 TXY-3.0 cells. Around each external study location: shoreline points at the "
                    "land/water edge of ESA WorldCover 2021, with Landsat 8 trends. Each point's colour is its habitat check "
                    "(qualified, uncertain, not applicable or missing: an input check from the Session 2 habitat gate, not "
                    "forecast confidence; the gate's 80 percent precision target was not demonstrated). Study locations are the "
                    "large white markers.")
        rows = coverage_rows()
        if rows:
            import pandas as pd
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.caption(NO_DATA)
        st.caption("One spill per dataset. Field comparisons are associations, not proven causes.")


def _study_evidence(focus: str | None) -> None:
    """Study-location evidence (the former Study & benchmark locations mode): chosen by a white marker click, a point
    panel's button or the list (one selection: ui_intl_cases.CASE)."""
    with st.expander("Study locations: outcomes and evidence", icon=":material/menu_book:", expanded=focus == "case"):
        try:
            ids = ui_intl_cases.location_ids()
            rows = ui_intl_cases.summary_rows()
        except Exception as exc:          # a broken case file must not take down the page
            st.error(f"The study-location files could not be read ({exc}).")
            return
        if st.session_state.get(ui_intl_cases.CASE) not in ids:
            st.session_state[ui_intl_cases.CASE] = None
        st.selectbox("Study location", ids, index=None, key=ui_intl_cases.CASE, format_func=ui_intl_cases._label,
                     placeholder="Choose a study location", help="The same choice as clicking a white study marker on the map.")
        import pandas as pd
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     alt="Spill-case study locations with the number of outcomes listed and scored")
        st.caption("Scored: exploratory external comparisons with no agreed acceptance criterion. None is a validation.")
        case = st.session_state.get(ui_intl_cases.CASE)
        if case:
            st.button("Back to the Louisiana cells", key="intl_back", icon=":material/arrow_back:",
                      on_click=ui_intl_cases.return_to_louisiana, type="tertiary")
        if case and ui_intl_cases.is_benchmark(case):
            ui_intl_cases.render_benchmark_panel(case)
        elif case:
            ui_intl_cases.render_case_panel(case)
        else:
            st.caption("Choose a study location on the map or from the list to see its outcomes, evidence and sources.")
