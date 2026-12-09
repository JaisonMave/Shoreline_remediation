"""Comprehensive map (V6.1): one map of every location, replacing the separate "Mapped Louisiana marsh" and "Study &
benchmark locations" modes. Presentation only: points come from atlas_points, forecasts from point_forecasts, study
markers from ui_intl_cases.map_frame, panels from ui_site_panel (Louisiana Evidence Assessment) and ui_intl_cases
(case and benchmark evidence).

Drawn: Louisiana NAIP edge cells (sampled per basin), Texas TXY cells, derived shoreline points around each external
study location (one colour per location; faint = no forecast at that point), and the study-area markers. Clicking a
point shows edge_loss_v1 and HT-1.0 rev. 2 side by side with the no-change reference; clicking a study marker opens its
evidence. Nothing here sets a recommendation; a Louisiana cell's assessment still runs through the panel's Run button.
"""
from __future__ import annotations

from html import escape

import pandas as pd
import pydeck as pdk
import streamlit as st

from src.shoreline_remediation import (atlas_habitat as AH, atlas_naip as AN, atlas_points as AP, point_forecasts as PF,
                                       regional_baselines as RB, ui_nav, ui_status as S, ui_theme as T)

SEL, SEEN, LOC, FOCUS = "atlas_point", "atlas_seen", "atlas_location", "atlas_focus"
CASE_SEL = "intl_case"          # the study-location selection is ui_intl_cases.CASE (one selection, one key)
FOCUS_PARAM, FOCUS_SEEN, FOCUS_NOTICE = "focus", "atlas_focus_param_seen", "atlas_focus_notice"
STATE_KEYS = (SEL, SEEN, LOC, FOCUS, CASE_SEL, FOCUS_SEEN, FOCUS_NOTICE)
ALL = "all"
MAP_HEIGHT = 540
LABEL_SIZE_M = 3000             # study-location label height in metres (see _layers)
# The forecast card sits in a narrow side panel: three default-size metrics there truncate to "ed..." / "0.***".
# Scoped to the card's keyed container only, so other metrics keep the theme's size.
FORECAST_CSS = ("<style>.st-key-atlas_fc_metrics [data-testid='stMetric']{padding:.5rem .6rem;}"
                ".st-key-atlas_fc_metrics [data-testid='stMetricValue']{font-size:1.15rem;}"
                ".st-key-atlas_fc_metrics [data-testid='stMetricValue'] *,"
                ".st-key-atlas_fc_metrics [data-testid='stMetricLabel'] *{white-space:normal;overflow:visible;"
                "text-overflow:clip;overflow-wrap:normal;word-break:keep-all;}</style>")
FAINT_ALPHA, SOLID_ALPHA = 70, 225
POINT_KIND = {"louisiana_basin": "Louisiana NAIP edge cell (training data of both models)",
              "texas": "Texas upper-coast cell (TXY-3.0 footprint)",
              "external": "Derived shoreline point (tidal-marsh map 2020, WorldCover 2021 and Landsat 8); no observation here"}


def _loc_label(loc_id: str) -> str:
    if loc_id == ALL:
        return "All locations (world)"
    loc = AP.location(loc_id)
    return loc.label if loc else loc_id


def _rgb(hex_colour: str, alpha: int) -> list:
    return list(T.hex_to_rgb(hex_colour)) + [alpha]


@st.cache_data(show_spinner=False)
def _layer_frame() -> pd.DataFrame:
    """Mapped points. Fill colour = habitat check (ui_status.HABITAT: qualified / uncertain / not applicable / missing), an
    INPUT check and not forecast confidence. Location is in the tooltip and the 'Go to location' list."""
    d = AP.layer_points().copy()
    kinds = d.location_id.map(lambda k: AP.location(k).kind if AP.location(k) else "")
    d["hkey"] = AH.habitat_keys(d.point_id, d.location_id, kinds)
    d["check"] = d.hkey.map(lambda k: S.habitat_label(k))
    d["forecast"] = ["validated forecast available" if k == "louisiana_basin" else "no validated forecast"
                     for k in kinds]
    d["label"] = d.location_id.map(lambda k: AP.location(k).label if AP.location(k) else k)
    d["color"] = [_rgb(S.HABITAT[k][2], SOLID_ALPHA) for k in d.hkey]
    d["habitat"] = d.habitat.astype(str)
    return d[["point_id", "location_id", "lat", "lon", "habitat", "forecast", "check", "label", "color"]]


def legend_html() -> str:
    """Two kinds of marker (mapped point vs study location) and the four habitat-check colours."""
    hab = "".join(f'<span class="sr-leg-item"><i style="background:{c}"></i>{escape(lbl)}</span>'
                  for lbl, _m, c in (S.HABITAT[k] for k in S.HABITAT_ORDER))
    return ('<div class="sr-map-legend"><div class="sr-map-legend-title">Habitat check of a mapped point '
            '(an input check, not forecast confidence)</div>'
            f'<div class="sr-leg-row">{hab}</div><div class="sr-leg-row">'
            '<span class="sr-leg-item"><i style="background:#A6B2C2"></i>Small dot: mapped point (Louisiana or Texas cell, '
            'or a derived shoreline point)</span>'
            '<span class="sr-leg-item"><i style="width:15px;height:15px;background:#FFFFFF;border:3px solid #4E9BE8"></i>'
            'Large white marker with a blue ring and a name: study location (evidence, not a station)</span>'
            '<span class="sr-leg-item"><i class="sr-leg-ring"></i>Selected</span></div>'
            '<div class="sr-leg-note" style="color:#A6B2C2;font-size:.8rem;margin-top:.3rem">Habitat check: Session 2 gate for derived points; Louisiana and Texas cells use their own '
            'shoreline record. The gate\'s 80 percent precision target was not demonstrated, so it is a screening aid.</div></div>')


def _view(selected: dict | None) -> dict:
    if selected:
        return {"latitude": float(selected["lat"]), "longitude": float(selected["lon"]), "zoom": 12.5}
    loc = AP.location(st.session_state.get(LOC))
    if loc:
        return {"latitude": loc.lat, "longitude": loc.lon, "zoom": loc.zoom}
    return dict(AP.ALL_VIEW)


def _layers(selected: dict | None) -> list:
    from src.shoreline_remediation import ui_intl_cases as U
    d = _layer_frame()
    layers = [pdk.Layer("ScatterplotLayer", d, id="points", get_position="[lon, lat]", get_fill_color="color", get_radius=60,
                        radius_min_pixels=3, radius_max_pixels=8, pickable=True, auto_highlight=True)]
    try:
        m = U.map_frame()
        cols = ["case_id", "name", "lat", "lon"]
        layers += [
            pdk.Layer("ScatterplotLayer", m[cols].assign(label=m.name, habitat="study location", forecast="evidence panel", check="not a mapped point"),
                      id="cases", get_position="[lon, lat]", get_fill_color=[255, 255, 255, 240], get_radius=500,
                      radius_min_pixels=10, radius_max_pixels=14, stroked=True, get_line_color=[78, 155, 232, 255],
                      line_width_min_pixels=3, pickable=True),
            pdk.Layer("TextLayer", m[["lat", "lon", "name"]], id="case_labels", get_position="[lon, lat]", get_text="name",
                      # Sized in metres so labels fade out at world zoom, where neighbouring study locations
                      # (Ram Island / Wild Harbor, Grand Bay / Bay Jimmy) would overlap, and read at 12-13 px when zoomed in.
                      get_size=LABEL_SIZE_M, size_units="'meters'", size_min_pixels=0, size_max_pixels=13,
                      get_color=[244, 247, 250, 255], get_pixel_offset=[0, -18], get_text_anchor="'middle'",
                      get_alignment_baseline="'bottom'", background=True, get_background_color=[8, 13, 23, 215],
                      background_padding=[5, 2], font_family="'sans-serif'", font_weight=600, character_set=U.LABEL_CHARS,
                      pickable=False)]
    except Exception:                                   # a broken case file must not take the map down
        pass
    if selected:
        layers.append(pdk.Layer("ScatterplotLayer", pd.DataFrame([{"lat": float(selected["lat"]), "lon": float(selected["lon"])}]),
                                id="selected", get_position="[lon, lat]", filled=False, stroked=True,
                                get_line_color=[255, 255, 255, 255], line_width_min_pixels=3, get_radius=150,
                                radius_min_pixels=13, radius_max_pixels=13, pickable=False))
    return layers


def picked(event) -> tuple | None:
    """('point', point_id) or ('case', case_id) from a map click, or None."""
    try:
        objs = event.selection.objects
    except Exception:
        return None
    for o in (objs.get("cases") or []):
        if isinstance(o, dict) and o.get("case_id"):
            return ("case", str(o["case_id"]))
    for o in (objs.get("points") or []):
        if isinstance(o, dict) and o.get("point_id"):
            return ("point", str(o["point_id"]))
    return None


def selected_point() -> dict | None:
    pid = st.session_state.get(SEL)
    return AP.point_by_id(pid) if pid else None


def select_point(point_id: str) -> None:
    """Callback/handler: make a map point the selection. A Louisiana cell also points the Evidence Assessment picker at it."""
    from src.shoreline_remediation import ui_site_panel
    p = AP.point_by_id(point_id)
    if p is None:
        return
    st.session_state[SEL] = point_id
    st.session_state[FOCUS] = "point"
    if p.get("cell"):
        ui_site_panel.select_cell(str(p["cell"]))


def parse_focus(value) -> str | None:
    """Map-point id for a ?focus= value, or None. Accepts a point id ('la:8018_32612', 'tx:<cell>', 'GB-1.0:3649_33598') or
    a bare Louisiana cell id ('8018_32612'); anything unknown is None. Pure lookup: it never creates a point."""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    v = str(value or "").strip()
    if not v or len(v) > 80:
        return None
    for cand in (v, f"la:{v}", f"tx:{v}"):
        if AP.point_by_id(cand) is not None:
            return cand
    return None


def apply_focus_param() -> bool:
    """Optional, lossless deep link ?focus=<point id or cell id> (used for browser tests and shareable links): selects that
    point as if clicked, once per distinct value. An unknown id leaves the map as it is and shows a gentle notice.
    Query parameters are never rewritten, so qlat/qlon/qshore and page links are untouched. Returns True on a new selection."""
    try:
        raw = st.query_params.get(FOCUS_PARAM)
    except Exception:
        raw = None
    if not raw or raw == st.session_state.get(FOCUS_SEEN):
        return False
    st.session_state[FOCUS_SEEN] = raw
    pid = parse_focus(raw)
    if pid is None:
        st.session_state[FOCUS_NOTICE] = raw
        return False
    st.session_state.pop(FOCUS_NOTICE, None)
    st.session_state[SEEN] = ("point", pid)          # the same click is not applied twice
    select_point(pid)
    p = AP.point_by_id(pid)
    if p:
        st.session_state[LOC] = p["location_id"]
    return True


def focus_notice() -> None:
    bad = st.session_state.get(FOCUS_NOTICE)
    if bad:
        st.caption(f"The point or cell \"{bad}\" in the link was not found on the map, so nothing was selected. "
                   "Click a point on the map instead.")


def select_case(case_id: str) -> None:
    st.session_state[CASE_SEL] = case_id
    st.session_state[FOCUS] = "case"


def handle_pick(pick: tuple | None) -> bool:
    """Apply a click once. Returns True when the selection changed."""
    if not pick or pick == st.session_state.get(SEEN):
        return False
    st.session_state[SEEN] = pick
    before = (st.session_state.get(SEL), st.session_state.get(CASE_SEL), st.session_state.get(FOCUS))
    (select_point if pick[0] == "point" else select_case)(pick[1])
    return (st.session_state.get(SEL), st.session_state.get(CASE_SEL), st.session_state.get(FOCUS)) != before


def render_map() -> tuple | None:
    """Location jump, the map and its legend. Returns the click."""
    st.session_state.setdefault(LOC, ALL)
    st.selectbox("Go to location", [ALL, *[loc.location_id for loc in AP.LOCATIONS]], key=LOC, format_func=_loc_label,
                 help="Moves the map only. Every location's points are always drawn.")
    sel = selected_point() if st.session_state.get(FOCUS) == "point" else None
    try:
        deck = pdk.Deck(layers=_layers(sel), initial_view_state=pdk.ViewState(**_view(sel)), map_style="dark",
                        tooltip={"text": "{label}\n{habitat}\nHabitat check: {check}\n{forecast}"})
        event = st.pydeck_chart(deck, on_select="rerun", selection_mode="single-object", key="map_atlas", height=MAP_HEIGHT,
                                alt="Map of every shoreline location: Louisiana basins, the Texas coast and points around "
                                    "each external study location, coloured by habitat check; study locations are large white markers")
    except Exception:
        st.info("The map could not be drawn. Every location is still listed in the table below.")
        return None
    st.markdown(legend_html(), unsafe_allow_html=True)
    st.caption(f"Data: {AP.ATTRIBUTION}")
    return picked(event)


def coordinate_check() -> None:
    """Keyboard alternative to clicking (same keys as the former Louisiana map). Matches the nearest map point within
    atlas_points.NEAREST_M; an unmatched coordinate creates nothing."""
    from src.shoreline_remediation import ui_map
    with st.expander("Check a coordinate (keyboard alternative to clicking the map)"):
        c1, c2 = st.columns(2)
        lat = c1.number_input("Latitude", -90.0, 90.0, value=None, step=0.0001, format="%.5f", key="map_lat")
        lon = c2.number_input("Longitude", -180.0, 180.0, value=None, step=0.0001, format="%.5f", key="map_lon")
        if lat is None or lon is None:
            st.caption(f"Enter both values. Only coordinates within {AP.NEAREST_M:.0f} m of a map point are matched; "
                       "anywhere else, use Scenario Studio.")
            return
        p = AP.nearest_point(lat, lon)
        if p is None:
            st.info(ui_map.SCREENING_ONLY + " For a hypothetical scenario at this coordinate, open Scenario Studio "
                    "(Any shoreline point).")
            return
        st.caption(f"Nearest map point: {p['point_id']} ({_loc_label(p['location_id'])}).")
        st.button("Select this point", key="map_open_coord", icon=":material/pin_drop:", on_click=select_point,
                  args=(p["point_id"],))


def _fmt(f: dict | None) -> str:
    return "no number" if not f or f.get("rate") is None else f"{f['rate']:.2f} m/yr"


def _interval(f: dict | None) -> str:
    return "" if not f or f.get("rate") is None else f"90% interval {f['lo']:.2f} to {f['hi']:.2f} m/yr"


def has_forecast(p: dict) -> bool:
    """True when both models give a number at this point (salt-marsh edge with valid inputs)."""
    return PF.why_no_number(p) is None


def open_in_studio(point_id: str) -> None:
    """Callback: open Scenario Studio at this point.

    A point with a forecast opens as salt marsh with the HT-1.0 reference rate. A point without one (habitat not salt
    marsh, or inputs that failed their gate) opens as a plain hypothetical: no model reference, the starter value or the
    user's own value. A non-marsh point leaves the shoreline type for the user to choose, because a land-cover class is
    not a shoreline type."""
    from src.shoreline_remediation import ui_scenario_quick as QV
    p = AP.point_by_id(point_id)
    if p is None:
        return
    st.session_state[QV.POINT] = (round(float(p["lat"]), 6), round(float(p["lon"]), 6))
    if has_forecast(p):
        st.session_state[QV.HABITAT] = "marsh"
        st.session_state[QV.MODEL_SRC] = QV.SRC_HT
    else:
        st.session_state[QV.HABITAT] = "marsh" if p.get("marsh_edge") else None
        st.session_state[QV.MODEL_SRC] = QV.SRC_STARTER
        st.session_state[QV.MODEL_REF] = ()
    ui_nav.go("studio")


def _pill_line(*keys: str) -> None:
    st.markdown(" ".join(S.pill_html(k) for k in keys), unsafe_allow_html=True)


def habitat_check_block(p: dict, hq: dict) -> None:
    """'Habitat check' (Session 2 gate or the cell's own record): an input check, never forecast confidence."""
    st.markdown(f"**Habitat check** {S.habitat_pill_html(hq['habitat_key'])}", unsafe_allow_html=True)
    st.caption(f"{hq['label']}. {hq['source']}")
    if hq["reasons"]:
        with st.expander("Why this habitat check", icon=":material/fact_check:"):
            for r in hq["reasons"]:
                st.markdown(f"- {r}")
            if hq.get("input_reasons"):
                st.markdown(f"**Input check ({hq['input_grade']}):** " + "; ".join(hq["input_reasons"]) + ".")
            st.caption(AH.GATE_NOTE)
    elif hq["habitat_key"] != "qualified":
        st.caption(AH.GATE_NOTE)


def references_block(location_id: str, el_number: float | None = None) -> None:
    """Owner decision D4: 'No change (0 m/yr)' and 'Regional mean of observed rates' with their held-out record."""
    refs = RB.references(location_id)
    st.markdown("**Simple local references**")
    if not refs["available"]:
        st.caption("No change (0 m/yr): the reference; no held-out record here. Regional mean of observed rates: "
                   "not available (no regional dataset of observed rates is stored for this location).")
        return
    rows = [{"Reference": r["name"].replace(" (model)", ""), "Rate": "per point" if r["value"] is None else f"{r['value']:+.2f}",
             "MAE": f"{r['mae']:.2f}"} for r in refs["rows"]]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("Rate in m/yr (retreat positive). MAE = held-out mean absolute error in m/yr on the same units.")
    st.caption(f"{RB.reference_sentence(refs)} Period: {refs['period']}. {refs['statement']} "
               f"Source: {refs['source_file']} ({refs['dataset']}).")


def _inputs_table(p: dict, loc) -> None:
    kind = loc.kind if loc else ""
    sat = "satellite"
    with st.expander("Inputs at this point (what is known)", icon=":material/table:"):
        st.dataframe(pd.DataFrame([{"Input": PF.SE.FEATURE_LABELS[k2], "Value": p.get(k1),
                                    "Status": S.status_label(sat) if p.get(k1) is not None and pd.notna(p.get(k1))
                                    else "Unavailable",
                                    "Source": loc.input_source if loc else ""}
                                   for k1, k2 in zip(PF.INPUTS, PF.SE.FEATURES)]), hide_index=True, width="stretch")
        st.caption("Satellite-derived: computed from imagery, not field measured." +
                   (" No observation exists at this point." if kind == "external" else ""))


def _research_section(p: dict, loc, f: dict, hq: dict, decision: dict) -> None:
    """Collapsed research comparison: the existing edge_loss_v1 extrapolation and HT-1.0 rev. 2 estimates."""
    why = RB.research_reasons(p["location_id"], loc.kind if loc else None, hq["habitat_key"])
    with st.expander("Research comparison (not an operational forecast)", icon=":material/science:"):
        st.caption("Experimental or extrapolated estimates for comparison only. They set no recommendation.")
        if not why["represented"]:
            st.markdown(f"{S.pill_html('insufficient')} {why['edge_loss']}", unsafe_allow_html=True)
            return
        if f["blocked"]:
            st.markdown(f"{S.pill_html('insufficient')} {f['blocked']}", unsafe_allow_html=True)
            return
        el, ht = f["edge_loss"], f["ht"]
        validated_primary = decision["mode"] == RB.VALIDATED
        st.markdown(FORECAST_CSS, unsafe_allow_html=True)
        with st.container(key="atlas_fc_metrics"):
            c1, c2 = st.columns(2, gap="small")          # two per row: three per row truncates in the side panel
            if not validated_primary:
                c1.metric(PF.EL_NAME, _fmt(el), border=True, help=_interval(el))
                c2.metric(PF.HT_NAME, _fmt(ht), border=True, help=_interval(ht))
            else:
                c1.metric(PF.HT_NAME, _fmt(ht), border=True, help=_interval(ht))
            st.metric("No change", "0.00 m/yr", border=True, help=PF.NO_CHANGE_NOTE)
        if not validated_primary:
            st.markdown(f"{S.pill_html('experimental')} **{PF.EL_NAME}**: {why['edge_loss']}", unsafe_allow_html=True)
            st.caption(f"{_interval(el)}; Louisiana-calibrated interval, not checked here.")
        st.markdown(f"{S.pill_html('experimental')} **{PF.HT_NAME}**: {why['ht']}", unsafe_allow_html=True)
        st.caption(f"{_interval(ht)}; {ht['calibration_text']}. Inputs as of {loc.inputs_as_of if loc else 'unknown'}, so "
                   "the rate applies from then on.")
        with st.expander("Why these grades", icon=":material/info:"):
            for r in (el.get("reasons") or []) + (ht.get("reasons") or []):
                st.markdown(f"- {r}")
            st.markdown(f"- {PF.NO_CHANGE_NOTE}")


def forecast_card(p: dict) -> None:
    """Model outputs at one map point. Primary view: a validated within-scope number only (edge_loss_v1 at a Louisiana
    marsh-edge cell inside its scope); every other point abstains with a plain reason, shows what is known and the D4
    references. The existing edge_loss_v1 extrapolation and HT-1.0 rev. 2 estimates sit in a collapsed research section."""
    loc = AP.location(p["location_id"])
    kind = loc.kind if loc else None
    f = PF.forecast_point(p, loc.calibration if loc else None)
    hq = AH.point_habitat(p, kind)
    decision = RB.primary_decision(p, kind, hq["habitat_key"], f)
    st.markdown("**Marsh-edge retreat** (natural, no intervention; m/yr, positive = loss)")
    habitat_check_block(p, hq)
    with st.expander("Habitat evidence for this location", icon=":material/travel_explore:"):
        habitat_box(p)
    if decision["mode"] == RB.VALIDATED:
        el = decision["number"]
        _pill_line("validated")
        st.metric(PF.EL_NAME, _fmt(el), border=True)
        st.caption(f"{_interval(el)}. Method: 5th/95th percentiles of leave-one-basin-out residuals, calibrated in sample "
                   "(true by construction); scope: Louisiana ESI 10A marsh edge, Deepwater Horizon area. "
                   f"{decision['reason']} Inputs as of {loc.inputs_as_of if loc else 'unknown'}.")
    else:
        st.info(decision["reason"], icon=":material/block:")
        _pill_line("insufficient")
        st.caption("Observed and satellite-derived inputs are listed below; model estimates are in the research section.")
    obs = p.get("observed_rate")
    if obs is not None and pd.notna(obs):
        st.markdown(f"{S.pill_html('observed')} {p.get('observed_label')}: {float(obs):.2f} m/yr", unsafe_allow_html=True)
    if decision["mode"] != RB.VALIDATED:
        references_block(p["location_id"])
    _inputs_table(p, loc)
    _research_section(p, loc, f, hq, decision)
    if decision["mode"] == RB.VALIDATED:
        with st.expander("How this compares with simple references (Louisiana held-out basins)", icon=":material/compare_arrows:"):
            references_block(p["location_id"])


def habitat_box(p: dict) -> None:
    """Habitat warning for the point's location, point-level habitat notes and the NAIP trend spread (display only)."""
    w = AH.location_warning(p["location_id"])
    if w:
        body = f"**{w['title']}.** {w['text']}"
        if w["level"] == "strong":
            st.warning(body, icon=":material/warning:")
        elif w["level"] == "caution":
            st.info(body, icon=":material/info:")
        else:
            st.caption(body)
    for note in AH.point_notes(p["point_id"]):
        st.caption(note)
    n = AN.naip_trend(p["point_id"])
    if n and n.get("pre_rate_naip") is not None and n.get("pre_rate_landsat") is not None:
        st.caption(f"Trend input: Landsat {n['pre_rate_landsat']:+.2f} m/yr against 1 m NAIP {n['pre_rate_naip']:+.2f} "
                   f"m/yr ({n.get('naip_year_A')} to {n.get('naip_year_B')}). {AN.NOTE}")
    if w:
        st.caption(AH.WARNING_NOTE)


def render_point_panel(p: dict) -> None:
    """Panel for a non-Louisiana map point: what it is, both forecasts, the location's evidence and the Studio hand-off."""
    loc = AP.location(p["location_id"])
    with st.container(key="sr_panel", border=True):
        colour = loc.colour if loc else "#A6B2C2"
        st.markdown(f'<div class="sr-panel-title"><span style="color:{colour}">&#9679;</span> '
                    f'{escape(loc.label if loc else p["location_id"])}</div>', unsafe_allow_html=True)
        st.caption(f"Mapped point: {POINT_KIND.get(loc.kind if loc else '', 'map point')}. Point {p['point_id']} at "
                   f"{float(p['lat']):.4f}, {float(p['lon']):.4f}; land-cover label: {p['habitat']}.")
        forecast_card(p)
        st.caption(f"Data: {AP.attribution(p['location_id'])}")
        if has_forecast(p):
            st.button("Open in Scenario Studio", key="atlas_to_studio", icon=":material/science:", on_click=open_in_studio,
                      args=(p["point_id"],), help="A hypothetical scenario at this point, with HT-1.0 as the reference rate.")
        else:
            st.button("Open in Scenario Studio (hypothetical only)", key="atlas_to_studio", icon=":material/science:",
                      on_click=open_in_studio, args=(p["point_id"],),
                      help="No model gives a number here, so the scenario uses the starter value or your own values "
                           "(User assumption). Neither retreat model is used as the reference.")
        if loc and loc.case_id:
            st.button("Study location evidence", key="atlas_to_case", icon=":material/menu_book:", on_click=select_case,
                      args=(loc.case_id,))


@st.cache_data(show_spinner="Computing forecasts for this location...", max_entries=16)
def location_table(location_id: str) -> pd.DataFrame:
    loc = AP.location(location_id)
    d = AP.load_points()
    d = d[d.location_id == location_id]
    return PF.forecast_table(d, lambda _k: loc.calibration if loc else None)


def download_csv(table: pd.DataFrame, location_id: str) -> bytes:
    """The per-location forecast table as CSV, with the data credit (source_attribution) and, for external locations,
    the habitat warning (habitat_warning) on every row."""
    w = AH.location_warning(location_id)
    out = table.assign(source_attribution=AP.attribution(location_id))
    if w:
        out = out.assign(habitat_warning=f"{w['title']}: {w['text']}")
    return out.to_csv(index=False).encode()


def summary_with_warnings() -> pd.DataFrame:
    """The location summary with the habitat check columns (blank for Louisiana and Texas)."""
    s = AP.location_summary()
    w = AH.warnings_table()
    if w.empty or "Location" not in s.columns:
        return s
    w = w.assign(Location=[AP.location(i).label if AP.location(i) else i for i in w.location_id])
    w = w.rename(columns={"habitat_warning": "Habitat check", "visual_confirmed": "Visual check (marsh edge)",
                          "ccap_confirmed": "NOAA C-CAP (salt marsh)", "tidal_marsh_confirmed": "Tidal-marsh map 2020"})
    cols = ["Habitat check", "Visual check (marsh edge)", "NOAA C-CAP (salt marsh)", "Tidal-marsh map 2020"]
    cols = [c for c in cols if (w[c].astype(str) != "").any()]          # drop a source that checks nothing here
    return s.merge(w[["Location"] + cols], on="Location", how="left").fillna({c: "" for c in cols})


def render_tables() -> None:
    """Location summary and the per-location forecast table (downloadable)."""
    with st.expander("All locations: points, inputs and forecasts", icon=":material/public:"):
        st.dataframe(summary_with_warnings(), hide_index=True, width="stretch",
                     alt="Every map location with its number of points, marsh-edge points, input source and habitat check")
        pick = st.selectbox("Forecast table for", [loc.location_id for loc in AP.LOCATIONS], key="atlas_table_loc",
                            format_func=_loc_label)
        t = location_table(pick)
        st.dataframe(t, hide_index=True, width="stretch", height=260)
        st.download_button("Download this table (CSV)", download_csv(t, pick),
                           file_name=f"forecasts_{pick.replace(':', '_')}.csv", mime="text/csv", key="atlas_dl",
                           icon=":material/download:")
        st.caption(f"Data: {AP.attribution(pick)}")
        w = AH.location_warning(pick)
        if w and w["level"] == "strong":
            st.warning(f"**{w['title']}.** {w['text']}", icon=":material/warning:")
        elif w:
            st.caption(f"**{w['title']}.** {w['text']}")
        st.caption("edge_loss_v1 is validated only for Louisiana in-scope cells; everywhere else it is an extrapolation. "
                   "HT-1.0 rev. 2 is a development model that did not pass its readiness gate. Neither sets a "
                   "recommendation. Derived points carry no observation.")
