"""V8.1 W81-8: "Research layers" tab of Evidence & Confidence (presentation only; data from research_layers).

Shows qualified, already-validated or descriptive layers: applicability by 2 km block, the trajectory-category
vocabulary, descriptive Landsat monitoring with the tide-stage check, data availability, monitoring priorities and
same-quantity observation updating. Treatment rankings and coupled predictions are not connected (research_layers.DISCONNECTED).
"""
from __future__ import annotations

import pydeck as pdk
import streamlit as st

from . import applicability as A
from . import assimilation as AS
from . import research_layers as RL

KEY = "rl_"
OBS_QUANTITY, OBS_UNIT = "marsh-edge retreat rate", "m/yr"


def _applicability_map() -> None:
    st.markdown("#### Where each validated model applies")
    model = st.radio("Model", RL.MODELS, format_func=RL.MODEL_LABELS.get, horizontal=True, key=KEY + "model")
    full = RL.dominant_status(model)
    f1, f2 = st.columns(2)
    statuses = f1.multiselect("Show status", list(A.STATUSES), default=list(A.STATUSES), format_func=RL.STATUS_LABELS.get,
                              key=KEY + "f_status_sel")
    basins = sorted(full["basin"].unique())
    basin_sel = f2.multiselect("Basin", basins, default=basins, format_func=str.title, key=KEY + "f_basin")
    d = RL.filter_blocks(full, statuses, basin_sel)
    st.caption(f"{len(d)} of {len(full)} blocks shown.")
    layers = []
    layer = pdk.Layer("ScatterplotLayer", d, id="blocks", get_position="[lon, lat]", get_fill_color="color",
                      get_radius=900, radius_min_pixels=3, radius_max_pixels=10, pickable=True)
    layers.append(layer)
    view = pdk.ViewState(latitude=29.45, longitude=-90.0, zoom=7.2)
    found = _coordinate_lookup(model)
    if found is not None:
        lat, lon = found
        layers.append(pdk.Layer("ScatterplotLayer", [{"lat": lat, "lon": lon}], id="query", get_position="[lon, lat]",
                                get_fill_color=[244, 247, 250, 0], get_line_color=[244, 247, 250, 255], stroked=True,
                                filled=False, line_width_min_pixels=2, get_radius=1500, radius_min_pixels=8))
        view = pdk.ViewState(latitude=lat, longitude=lon, zoom=9)
    deck = pdk.Deck(layers=layers, map_style="dark",
                    initial_view_state=view,
                    tooltip={"text": "Block {cell_2km} ({basin})\n{status_label}\n{share} of {n_cells} cells"})
    st.pydeck_chart(deck, height=430, key=KEY + "map")
    legend = " ".join(f"<span style='display:inline-block;margin:0 .9rem .3rem 0'><span style='display:inline-block;width:.8rem;"
                      f"height:.8rem;border-radius:50%;background:rgb{RL.STATUS_RGB[s]};margin-right:.35rem;vertical-align:-1px'></span>"
                      f"{RL.STATUS_LABELS[s]}</span>" for s in A.STATUSES)
    st.markdown(legend, unsafe_allow_html=True)
    st.caption("Each dot is a 2 km block coloured by the status covering most of its cells (ties go to the more cautious "
               "status). Rules: V8.1 audit, including the class-specific PAH station box and the mapped-cell requirement "
               "for edge-loss validated scope. No prediction is drawn; this map is about scope only. Louisiana only: "
               "absence from the map is not evidence of anything.")
    st.dataframe(RL.status_totals(model), hide_index=True, width="stretch")


def _coordinate_lookup(model: str):
    """Coordinate entry for the applicability map; returns (lat, lon) after a valid lookup, else None."""
    with st.form(KEY + "locate_form"):
        c1, c2, c3 = st.columns([2, 2, 1])
        lat = c1.number_input("Latitude", value=29.45, min_value=-90.0, max_value=90.0, step=0.01, format="%.5f",
                              key=KEY + "q_lat")
        lon = c2.number_input("Longitude", value=-90.0, min_value=-180.0, max_value=180.0, step=0.01, format="%.5f",
                              key=KEY + "q_lon")
        go = c3.form_submit_button("Find", width="stretch")
    if go:
        st.session_state[KEY + "q_found"] = (float(lat), float(lon))
    found = st.session_state.get(KEY + "q_found")
    if found is None:
        return None
    res = RL.locate(found[0], found[1], model)
    (st.info if res["mapped"] else st.warning)(res["message"], icon=":material/location_on:")
    return found


def _categories() -> None:
    st.markdown("#### What a displayed number is")
    st.dataframe(RL.trajectory_categories(), hide_index=True, width="stretch")
    st.caption("Every line or number on the platform carries one of these categories; categories are never merged on one "
               "axis without their labels.")


def _monitoring() -> None:
    st.markdown("#### Landsat monitoring (descriptive)")
    ms = RL.monitoring_summary()
    rho = ms["spearman_water_trend_vs_observed_rate_2010s"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Cells monitored", f"{ms['n_cells_in_blocks']}")
    c2.metric("Cell-years", f"{ms['n_cell_years']:,}")
    c3.metric("Rank correlation with 2010s edge loss", f"{rho['rho']:.2f}", help=f"Spearman, n = {rho['n']}")
    st.dataframe(RL.monitoring_by_block().rename(columns={
        "block": "Block", "basin": "Basin", "cells": "Cells", "years": "Years (median)",
        "water_trend": "Water fraction trend /yr (median)", "ndvi_trend": "NDVI trend /yr (median)",
        "station_name": "Tide gauge", "station_km": "Gauge distance km", "n_with_tide": "Scenes with tide",
        "median_level_m": "Median scene tide m (MLLW)", "trend_m_per_yr": "Scene tide trend m/yr",
        "spearman_rho_year": "Tide vs year rho", "spearman_p": "p"}), hide_index=True, width="stretch")
    st.warning("Tide check (V8.1 investigation): in five of the six blocks the tide level at image time rose over "
               "2014–2024 (about 1.3–2.0 cm per year at the gauges, which includes relative sea-level rise). A rising "
               "water-fraction trend in these blocks can therefore partly reflect tide stage, not marsh loss. The table above "
               "is the original indicator; the tide-controlled version (V8.2) is shown below it. "
               "The indicators are not used to update any forecast.", icon=":material/waves:")
    _tide_control()
    with st.expander("Scene-level tide stage"):
        st.dataframe(RL.scene_tide(), hide_index=True, width="stretch", height=300)
        st.caption("NOAA CO-OPS verified 6-minute water level (MLLW), linearly interpolated to the scene time at the "
                   "nearest gauge with data. Public domain (US government).")


def _tide_control() -> None:
    """V8.2 WP11: the pre-registered tide-controlled indicator (C1) next to the original (C0); descriptive only."""
    ts = RL.tide_control_summary()
    st.markdown("##### Tide-controlled comparison (V8.2, pre-registered)")
    st.caption(f"Decision by the rule fixed before the comparison ({ts['protocol']}): **{ts['decision'].replace('_', ' ').lower()}**. "
               "C1 keeps only scenes taken within ±0.15 m of each block's median scene tide level; C0 is the original "
               "indicator (reproduced exactly: "
               f"{ts['c0_reproduces_v7_5']['n_compared']:,} cell-years, largest difference "
               f"{ts['c0_reproduces_v7_5']['max_abs_diff']}).")
    st.dataframe(RL.tide_control_by_block().rename(columns={
        "block": "Block", "cells_c0": "Cells C0", "trend_c0": "Median trend C0 /yr", "cells_c1": "Cells C1",
        "trend_c1": "Median trend C1 /yr", "c1_ci90_lo": "C1 90% bootstrap low", "c1_ci90_hi": "C1 90% bootstrap high",
        "scenes_c0": "Scenes C0", "scenes_c1": "Scenes C1", "share_sign_change": "Cells whose trend sign changed",
        "median_tide_coef": "Per-scene tide coefficient (median, per m)", "share_pos_sig": "Cells with positive significant tide coefficient"}),
        hide_index=True, width="stretch")
    st.caption("Most cells are entirely water or entirely land in every annual median, so median cell trends are often 0; the "
               "change shows in the share of cells whose trend sign changed. Bootstrap intervals treat cells as independent "
               "and under-cover. A tide gauge 19–49 km away stands for the block. Neither indicator measures marsh loss, "
               "and acquisition-time water levels say nothing about sea-level rise. No forecast uses either indicator.")


def _availability() -> None:
    st.markdown("#### Data availability and uncertainty")
    st.dataframe(RL.data_availability(), hide_index=True, width="stretch")
    st.caption("Uncertainty is reported only where a method exists: model intervals come with the model's own card; "
               "this tab does not add intervals. Heuristic counts are not probabilities.")


def _priorities() -> None:
    st.markdown("#### Monitoring and data priorities")
    action = st.selectbox("Action", list(RL.ACTIONS), format_func=RL.ACTIONS.get, key=KEY + "action")
    st.dataframe(RL.priority_blocks(action).rename(columns={
        "basin": "Basin", "cell_2km": "Block", "lat": "Lat", "lon": "Lon", "cells_needing_action": "Cells needing action",
        "n_cells": "Cells in block"}), hide_index=True, width="stretch")
    st.caption(RL.summary()["order_note"] + " Value of information was not computed: no validated loss function exists.")


def _updating() -> None:
    st.markdown("#### Observation updating (same quantity only)")
    st.caption("Combines a forecast with new field measurements of the same quantity and unit. A different quantity, for "
               "example a satellite water-fraction trend, is refused: no validated observation operator links it to an "
               "edge-loss rate. All values below are entered by you and labelled as such.")
    with st.form(KEY + "update_form"):
        c1, c2, c3, c4 = st.columns(4)
        f_val = c1.number_input("Forecast (m/yr)", value=1.0, step=0.1, key=KEY + "f_val")
        f_lo = c2.number_input("Interval low", value=0.2, step=0.1, key=KEY + "f_lo")
        f_hi = c3.number_input("Interval high", value=1.8, step=0.1, key=KEY + "f_hi")
        f_lvl = c4.selectbox("Interval level", [0.8, 0.9, 0.95], index=1, key=KEY + "f_lvl")
        status = st.selectbox("Applicability of the forecast", A.STATUSES[:3], format_func=RL.STATUS_LABELS.get,
                              key=KEY + "f_status")
        d1, d2, d3 = st.columns(3)
        o_val = d1.number_input("Measured rate (m/yr)", value=1.4, step=0.1, key=KEY + "o_val")
        o_sd = d2.number_input("Measurement error, SD (m/yr)", value=0.3, min_value=0.0, step=0.05, key=KEY + "o_sd")
        o_src = d3.text_input("Source (survey, date)", value="", key=KEY + "o_src")
        submitted = st.form_submit_button("Update with this observation")
    if submitted:
        fc = AS.Forecast(OBS_QUANTITY, OBS_UNIT, f_val, f_lo, f_hi, float(f_lvl), status)
        try:
            u = AS.update(fc, [AS.Observation(OBS_QUANTITY, OBS_UNIT, o_val, o_sd, o_src.strip())])
        except AS.UpdateRefused as exc:
            st.error(f"Not updated: {exc}", icon=":material/block:")
        else:
            st.success(f"User-entered forecast {f_val:.2f} [{f_lo:.2f}, {f_hi:.2f}] -> updated {u.value:.2f} "
                       f"[{u.lo:.2f}, {u.hi:.2f}] m/yr at the {u.level:.0%} level. Applicability unchanged: "
                       f"{RL.STATUS_LABELS[u.status]}.")
            st.caption(f"Method: {u.method}. Assumption: {u.assumptions[0]}")


SECTIONS = {"map": "Applicability map", "categories": "Number categories", "monitoring": "Landsat monitoring",
            "availability": "Data availability", "priorities": "Data priorities", "updating": "Observation updating"}


def render_research_layers() -> None:
    st.info(RL.DISCONNECTED_TEXT, icon=":material/link_off:")
    # V8.2 WP03: one sub-section at a time (the stacked V8.1 tab was the longest page in the dashboard).
    choice = st.segmented_control("Research layer", list(SECTIONS), format_func=SECTIONS.get, default="map",
                                  key=KEY + "section") or "map"
    {"map": _applicability_map, "categories": _categories, "monitoring": _monitoring, "availability": _availability,
     "priorities": _priorities, "updating": _updating}[choice]()
