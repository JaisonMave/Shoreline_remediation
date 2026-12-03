"""Study & benchmark locations: the world mode of the Map & Studio page (docs/INTERNATIONAL_VALIDATION_PLAN.md, Stage 3; V6
Session 1 three-mode switch). Presentation only.

The world view shows Bay Jimmy, the external spill cases and two research benchmark locations (GB-1.0 Grand Bay, GV-1.0
Guadalete). A marker click and the named list beside the map select the same location and open its panel. Case data and
checks come from intl_cases; case scores come from the exported evaluation records of validation/intl_benchmark.py and
validation/external_retreat_benchmark.py; benchmark evidence comes from benchmark_evidence, which reads only the committed
GB-1.0/GV-1.0 result summaries. Nothing is computed or predicted here.

Rules carried into the UI:
- External points are approximate study-area points, drawn with their precision radius and never as stations. No case has
  sourced station coordinates, so the regional zoom shows no stations and says so.
- A marker grants no forecast eligibility. Endpoint status, reason and the missing record come from endpoints.csv and the
  evaluation record.
- Historical oil type is fixed for the observed case. Hypothetical oils stay in the existing scenario panel.
- Supported decisions run through the existing pathway: a record-less salt-marsh screening request built by
  site_view.marsh_run_request, stored with site_view.store_run and run by ui_pipeline/run_decision on the Assessment page.
- A research benchmark location is evidence only: it has no case record, no screening button and no forecast, and its panel
  is drawn by render_benchmark_panel, never by the case panel or the decision pathway.
- Selecting a case never changes the Louisiana cell selection. Returning to the Louisiana view restores the selected cell's
  site picker and drops a stored run that belongs to an external case.
- V6 Session 1: every catalogued location (cases and benchmarks) offers "Open in Scenario Studio workspace" (studio_action),
  a hypothetical workspace at the study-area marker with no points or values. Only Grand Bay and (V6 Session 3) Bay Jimmy
  plot-group records are adoptable there.
"""
from __future__ import annotations

import csv
import io
import json
from html import escape

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from src.shoreline_remediation import benchmark_evidence as BE, intl_cases as I, map_sites as M, site_view as SV, ui_nav, \
    ui_site_panel, ui_theme as T

VIEW = ui_nav.MAP_VIEW_KEY                   # "home_view": the spatial mode of the unified Map & Studio page (V6 Session 1)
LOUISIANA, WORLD, STUDIO = "louisiana", "world", ui_nav.STUDIO_VIEW
VIEW_LABELS = {LOUISIANA: "Mapped Louisiana marsh", WORLD: "Study & benchmark locations",
               STUDIO: "Any shoreline point (Scenario Studio)"}
VIEW_HELP = ("Mapped Louisiana marsh: the Deepwater Horizon 2010 salt-marsh cells, the Bay Jimmy worked example and the Evidence "
             "Assessment. Study & benchmark locations: Bay Jimmy, the external spill cases and two research benchmark "
             "locations (evidence only). Any shoreline point: Scenario Studio, hypothetical scenarios at any clicked point or "
             "at several named points (multi-point workspace).")
CASE = "intl_case"
SEEN = "intl_map_seen"
ZOOM = "intl_zoom"
ZOOM_LABELS = {"world": "World", "region": "Region"}
HS_GROUP = "intl_hs_group"
STATE_KEYS = (VIEW, CASE, SEEN, ZOOM, HS_GROUP)
WORLD_VIEW = {"latitude": 32.0, "longitude": -5.0, "zoom": 0.9}   # centred so left-placed labels are not clipped (Stage 5)
# deck.gl's TextLayer draws only the characters in its atlas (ASCII by default); add those used in case names ("Île"). Passed
# as a quoted literal like the other string props here (the JSON converter evaluates strings), so it holds no quote characters.
LABEL_CHARS = "'" + "".join(sorted(set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ,.-()/ÎîÉéÈèÀàÇçÔô"))) + "'"
MAP_HEIGHT = 460
TEAL, BLUE, HIGHLIGHT = T.PALETTE["teal"], T.PALETTE["blue"], "#B6D9CF"
STATUS_BADGE = {"development_site": "gray", "evaluated_exploratory": "orange", "evaluated_poor_performance": "red",
                "passed_endpoint_criteria": "green", "incompatible_endpoint": "violet", "unavailable_records": "gray",
                "training_overlap": "violet", "summary_display_only": "blue"}
STATUS_SHORT = {"development_site": "Development site", "evaluated_exploratory": "Evaluated (exploratory)",
                "evaluated_poor_performance": "Evaluated: failed criteria", "passed_endpoint_criteria": "Passed criteria",
                "incompatible_endpoint": "Incompatible endpoint", "unavailable_records": "Records unavailable",
                "training_overlap": "Used in training", "summary_display_only": "Published summary only"}
NO_STATIONS = ("No accessible source gives station or stake coordinates for this case, so none are plotted at this zoom. The "
               "shaded circle is the approximate study area and its stated precision.")
MAP_FAILED = "The map could not be drawn. Every location is still available from the list."
OIL_FIXED = ("Historical oil type, fixed for this observed case. To explore a different oil, use the scenario panel in the "
             "Mapped Louisiana marsh view.")
NO_ELIGIBILITY = "A location on this map is not a forecast. Eligibility is set per outcome below."
# Label placement for markers that nearly coincide at world zoom (Bay Jimmy and Grand Bay; Ram Island and Wild Harbor), so
# neighbouring labels do not overprint. Found in the Stage 5 browser check. Others sit above their marker.
LABEL_SIDE = {"LOCAL-BAYJIMMY": "left", "INTL-FLORIDA-WILDHARBOR": "left", "BENCH-GRANDBAY-GB1": "right",
              "INTL-HEBEI-TAEAN": "left"}
LABEL_PLACEMENT = {"above": ([0, -20], "bottom", "middle"), "left": ([-14, 0], "center", "end"),
                   "right": ([14, 0], "center", "start")}
NOT_DEFINED = "not defined"


# ------------------------------------------------------------------ callbacks (run before widgets are drawn)

def set_world_view() -> None:
    st.session_state[VIEW] = WORLD


def is_benchmark(location_id: str | None) -> bool:
    return bool(location_id) and BE.spec(location_id) is not None


def location_ids() -> list:
    """Spill cases first (registry order), then research benchmark locations."""
    return I.case_ids() + BE.location_ids()


def open_case(case_id: str) -> None:
    if I.case(case_id) is not None or is_benchmark(case_id):
        st.session_state[CASE] = case_id
        st.session_state[VIEW] = WORLD


def return_to_louisiana(select_bay_jimmy: bool = False) -> None:
    """Back to the Louisiana map. Keeps (or, for the Bay Jimmy button, sets) the cell selection and points the Assessment page's
    site picker at it again. A stored run built for an external case is dropped, so its results are not shown as Louisiana."""
    st.session_state[VIEW] = LOUISIANA
    if select_bay_jimmy:
        ui_site_panel.select_cell(M.EXAMPLE_CELL)
    row = ui_site_panel.selected_row()
    if row is not None:
        for k, v in M.session_updates_for_cell(row).items():
            st.session_state[k] = v
    rec = st.session_state.get(SV.BOARD_RUN_KEY)
    if rec and (rec.get("crumb") or {}).get("intl_case"):
        st.session_state.pop(SV.BOARD_RUN_KEY, None)


def screening_request(case_id: str) -> tuple | None:
    """(run record, session updates) for a record-less salt-marsh screening of an external case, or None when the case does not
    support screening. Uses the historical oil category and the documented oiling; no site model and no scope status apply."""
    c = I.case(case_id)
    if c is None or c["screening_habitat"] != "marsh" or case_id == I.LOCAL_CASE:
        return None
    oil = c["oil_category_historical"]
    if oil not in SV.OIL_CATEGORIES:
        return None
    oiling = "Heavy" if c["oiling_documented"].startswith("Heavy") else None
    if oiling is None:
        return None
    place = f"{c['name']} ({c['spill']} {c['spill_year']}): study location, no site record"
    site = {"esi_main": "10A", "max_oiling": oiling, "source": "new site", "cell": "new site", "segment": "-",
            "basin": "no site", "place_label": place}
    sv = SV.ScenarioValues(oil_category=oil, oil=oil, season=None, oiling=oiling, exposure=None)
    req = SV.marsh_run_request(site, sv)
    req["crumb"] = {**req["crumb"], "place": place, "intl_case": case_id}
    updates = {"site_habitat": "marsh", "site_mode": ui_site_panel.NEW_SITE_MODE, "new_oil": oiling,
               "site_oil": oil, "site_season": SV.SEASONS[0], "site_named_q": "",
               "new_lat": float(c["lat"]), "new_lon": float(c["lon"])}
    return req, updates


def run_case_screening(case_id: str) -> None:
    out = screening_request(case_id)
    if out is not None:
        ui_site_panel.run_and_open(*out)


def handle_map_pick(picked: str | None) -> bool:
    """Apply a marker click once. An empty click (None) changes nothing. Returns True when the selection changed."""
    if not picked or picked == st.session_state.get(SEEN):
        return False
    st.session_state[SEEN] = picked
    before = st.session_state.get(CASE)
    if I.case(picked) is not None or is_benchmark(picked):
        st.session_state[CASE] = picked
    return st.session_state.get(CASE) != before


# ------------------------------------------------------------------ view switch and map

def render_view_switch() -> str:
    st.session_state.setdefault(VIEW, LOUISIANA)
    st.segmented_control("Map mode", list(VIEW_LABELS), key=VIEW, format_func=VIEW_LABELS.get, required=True,
                         label_visibility="collapsed", help=VIEW_HELP)
    return st.session_state.get(VIEW) or LOUISIANA


def _label(case_id: str) -> str:
    b = BE.spec(case_id)
    if b is not None:
        return f"{b.name} — research benchmark {b.protocol_version}"
    c = I.case(case_id)
    return f"{c['name']} — {c['spill']} {c['spill_year']}" if c else str(case_id)


def map_frame() -> pd.DataFrame:
    d = I.load_cases()
    d = d[d.mappable].copy()
    d["kind"] = d.point_kind.map(I.POINT_KINDS)
    d["year"] = d.spill_year
    d["habitat_short"] = d.habitat.str.split("(").str[0].str.strip()
    d["radius_m"] = d.spatial_precision_km.fillna(1.0) * 1000.0
    d["color"] = [list(T.hex_to_rgb(TEAL if cid == I.LOCAL_CASE else BLUE)) + [255] for cid in d.case_id]
    bench = pd.DataFrame([{"case_id": b.bench_id, "name": b.name, "spill": f"Research benchmark {b.protocol_version}",
                           "year": "no spill record", "habitat_short": b.habitat.split("(")[0].strip(), "kind": BE.KIND,
                           "lat": b.lat, "lon": b.lon, "radius_m": 0.0,     # no extent or accuracy circle: none is documented
                           "color": list(T.hex_to_rgb(HIGHLIGHT)) + [255]}
                          for b in BE.SPECS.values() if I.coordinate_ok(b.lat, b.lon)])
    d = pd.concat([d, bench], ignore_index=True) if not bench.empty else d
    place = [LABEL_PLACEMENT[LABEL_SIDE.get(cid, "above")] for cid in d.case_id]
    d["label_offset"] = [list(x[0]) for x in place]
    d["label_baseline"] = [x[1] for x in place]
    d["label_anchor"] = [x[2] for x in place]
    return d


def view_for(case_id: str | None, zoom: str) -> dict:
    b = BE.spec(case_id) if case_id else None
    if zoom == "region" and b is not None:
        return {"latitude": b.lat, "longitude": b.lon, "zoom": b.regional_zoom}
    c = I.case(case_id) if case_id else None
    if zoom == "region" and c is not None and I.coordinate_ok(c["lat"], c["lon"]):
        return {"latitude": float(c["lat"]), "longitude": float(c["lon"]), "zoom": float(c["regional_zoom"])}
    return dict(WORLD_VIEW)


def _layers(d: pd.DataFrame, selected: str | None) -> list:
    cols = ["case_id", "name", "spill", "year", "habitat_short", "kind", "lat", "lon", "radius_m", "color"]
    layers = [
        pdk.Layer("ScatterplotLayer", d[cols], id="precision", get_position="[lon, lat]", get_radius="radius_m",
                  get_fill_color=list(T.hex_to_rgb(HIGHLIGHT)) + [40], stroked=True, get_line_color=list(T.hex_to_rgb(HIGHLIGHT)) + [140],
                  line_width_min_pixels=1, pickable=False),
        pdk.Layer("ScatterplotLayer", d[cols], id="cases", get_position="[lon, lat]", get_fill_color="color", get_radius=6000,
                  radius_min_pixels=8, radius_max_pixels=14, stroked=True, get_line_color=[255, 255, 255, 255],
                  line_width_min_pixels=2, pickable=True, auto_highlight=True),
        pdk.Layer("TextLayer", d[["lat", "lon", "name", "label_offset", "label_baseline", "label_anchor"]], id="case_labels",
                  get_position="[lon, lat]", get_text="name", get_size=13,
                  get_color=[244, 247, 250, 255], get_pixel_offset="label_offset", get_text_anchor="label_anchor",
                  get_alignment_baseline="label_baseline", background=True, get_background_color=[8, 13, 23, 215],
                  background_padding=[5, 2], font_family="'sans-serif'", font_weight=600, character_set=LABEL_CHARS,
                  pickable=False),
    ]
    sel = d[d.case_id == selected]
    if not sel.empty:
        layers.append(pdk.Layer("ScatterplotLayer", sel[["lat", "lon"]], id="selected_case", get_position="[lon, lat]", filled=False,
                                stroked=True, get_line_color=[255, 255, 255, 255], line_width_min_pixels=3, get_radius=9000,
                                radius_min_pixels=16, radius_max_pixels=16, pickable=False))
    return layers


def _picked_case(event) -> str | None:
    try:
        objs = event.selection.objects
    except Exception:
        return None
    for o in (objs.get("cases") or []):
        if isinstance(o, dict) and o.get("case_id"):
            return str(o["case_id"])
    return None


def legend_html() -> str:
    return ('<div class="sr-map-legend"><div class="sr-leg-row">'
            f'<span class="sr-leg-item"><i style="background:{TEAL}"></i>Bay Jimmy (development site, mapped cell)</span>'
            f'<span class="sr-leg-item"><i style="background:{BLUE}"></i>External spill case</span>'
            f'<span class="sr-leg-item"><i style="background:{HIGHLIGHT}"></i>Research benchmark (evidence only)</span>'
            f'<span class="sr-leg-item"><i class="sr-leg-ring"></i>Selected</span>'
            f'<span class="sr-leg-item"><i style="background:{HIGHLIGHT};opacity:.45"></i>Approximate study area (precision)</span>'
            '</div></div>')


def render_world_map(selected: str | None) -> str | None:
    zoom = st.session_state.get(ZOOM) or "world"
    try:
        d = map_frame()
        deck = pdk.Deck(layers=_layers(d, selected), initial_view_state=pdk.ViewState(**view_for(selected, zoom)), map_style="dark",
                        tooltip={"text": "{name}\n{spill} {year}\n{habitat_short}\n{kind}"})
        event = st.pydeck_chart(deck, on_select="rerun", selection_mode="single-object", key="map_world", height=MAP_HEIGHT,
                                alt="World map of Bay Jimmy, external oil spill cases and research benchmark locations")
    except Exception:
        st.info(MAP_FAILED)
        return None
    st.markdown(legend_html(), unsafe_allow_html=True)
    st.caption("Drag or pinch to move the map. Every location is also in the Study location list.")
    if zoom == "region" and selected:
        if is_benchmark(selected):
            st.caption("Transects are not plotted. The point is an approximate study-area location (the mean of the "
                       "benchmark's transect anchors), not a sampling station; no accuracy is claimed for it.")
        else:
            st.caption(NO_STATIONS if selected != I.LOCAL_CASE else
                       "Bay Jimmy's measured cell and field plots are shown in the Mapped Louisiana marsh view.")
    return _picked_case(event)


# ------------------------------------------------------------------ list and summary

def summary_rows(evaluation: dict | None = None) -> list:
    """One row per location: what is held and how many endpoints were scored (all scores here are exploratory)."""
    evaluation = I.load_evaluation() if evaluation is None else evaluation
    scored = I.scored_endpoints(evaluation)
    rows = []
    for c in I.load_cases().itertuples():
        eps = I.endpoints_for(c.case_id)
        n_scored = sum(int(scored.get(e, {}).get("n_forecast_pairs", 0) > 0) for e in eps.endpoint_id)
        rows.append({"Location": c.name, "Outcomes": len(eps), "Scored": n_scored})   # spill and year are in the list labels
    return rows


def render_list() -> str | None:
    ids = location_ids()
    if st.session_state.get(CASE) not in ids:
        st.session_state[CASE] = None
    st.selectbox("Study location", ids, index=None, key=CASE, format_func=_label, placeholder="Choose a study location",
                 help="The same choice as clicking a marker on the map.")
    st.session_state.setdefault(ZOOM, "world")      # default through state only: keep_alive re-assigns this key
    st.segmented_control("Map zoom", list(ZOOM_LABELS), key=ZOOM, format_func=ZOOM_LABELS.get, required=True,
                         help="Region centres the map on the selected location.")
    st.button("Back to the Mapped Louisiana marsh view", key="intl_back", icon=":material/arrow_back:", on_click=return_to_louisiana,
              type="tertiary")
    return st.session_state.get(CASE)


# ------------------------------------------------------------------ case panel

def render_case_panel(case_id: str) -> None:
    c = I.case(case_id)
    if c is None:
        st.caption("Choose a study location on the map or from the list.")
        return
    evaluation = I.load_evaluation()
    with st.container(key="sr_intl_case", border=True):
        st.subheader(c["name"])
        st.caption(f"{c['spill']} spill, {c['spill_year']} · {c['country']} · {c['waterbody']}")
        st.markdown(f"**Habitat:** {c['habitat']}")
        st.markdown(f"**Oil (historical):** {c['oil_type_historical']}")
        st.caption(OIL_FIXED)
        st.markdown(f"**Documented oiling:** {c['oiling_documented']}")
        st.markdown(f"**Recorded cleanup:** {c['cleanup_recorded']}")
        point = I.POINT_KINDS[c["point_kind"]]
        src = c["location_source"]
        link = f" ([source]({c['location_source_url']}))" if c["location_source_url"] else ""
        st.caption(f"Map point: {point}, about ±{c['spatial_precision_km']:g} km. {src}{link}")
        st.caption(c["summary"])
        _actions(case_id, c)

        eps = I.endpoints_for(case_id)
        st.markdown("##### Outcomes and evidence")
        st.caption(NO_ELIGIBILITY)
        key = f"intl_ep_{case_id}"
        if st.session_state.get(key) not in set(eps.endpoint_id):
            st.session_state[key] = eps.endpoint_id.iloc[0]
        labels = dict(zip(eps.endpoint_id, eps.short_label))
        ep = st.segmented_control("Outcome", list(labels), key=key, format_func=labels.get, required=True)
        render_endpoint(eps[eps.endpoint_id == (ep or eps.endpoint_id.iloc[0])].iloc[0], evaluation)
        _evidence_and_export(case_id, evaluation)


def _actions(case_id: str, c: dict) -> None:
    if case_id == I.LOCAL_CASE:
        st.button("Open the Bay Jimmy detail view", key="intl_open_bj", icon=":material/map:", type="primary",
                  on_click=return_to_louisiana, kwargs={"select_bay_jimmy": True}, width="stretch")
        studio_action(case_id)
        return
    if screening_request(case_id) is not None:
        st.button("Run habitat screening (no site record)", key=f"intl_screen_{case_id}", icon=":material/play_arrow:",
                  type="primary", on_click=run_case_screening, args=(case_id,), width="stretch",
                  help="Runs the salt-marsh option screening through the decision pipeline with the historical oil category "
                       "and documented oiling. No site model or forecast applies here.")
        st.caption(c["screening_note"])
    else:
        st.caption(c["screening_note"])
    studio_action(case_id)


def studio_action(study_id: str) -> None:
    """One-click hand-off to a Scenario Studio workspace at this study location (V6 Session 1). Grand Bay and (V6 S3) Bay
    Jimmy records can be adopted there; every other location's evidence is context only. Nothing is calculated or adopted
    by the click."""
    from src.shoreline_remediation import ui_scenario_studio as SS
    from src.shoreline_remediation.scenario_studio import editor as ED, evidence as EV
    if study_id not in ED.study_locations():
        return
    st.button("Open in Scenario Studio workspace", key=f"intl_studio_{study_id}", icon=":material/science:",
              on_click=SS.open_study_location, args=(study_id,), width="stretch",
              help="Opens a hypothetical multi-point workspace at this study-area marker, with no points or values.")
    adopt = ("Grand Bay records can be inspected there and adopted deliberately." if study_id == EV.GB_ID else
             "Bay Jimmy plot-group records can be inspected there and adopted deliberately, never as the NAIP edge cell."
             if study_id == EV.BJ_ID else
             "Evidence for this location is context only there; no value can be adopted from it.")
    replace = " It replaces the open workspace, so save that first." if st.session_state.get(SS.DRAFT) else ""
    st.caption(f"Scenario Studio: the workspace starts at the study-area marker, which is not a sampling station. {adopt}"
               f"{replace}")


def render_endpoint(e: pd.Series, evaluation: dict | None) -> None:
    st.markdown(f"**{e['endpoint']}**")
    st.badge(STATUS_SHORT[e["evidence_status"]], color=STATUS_BADGE[e["evidence_status"]])
    st.markdown(f"**{I.STATUSES[e['evidence_status']]}.** {e['reason']}")
    st.caption(f"Unit: {e['unit']} · Candidate model: {e['candidate_model'] or 'none'} · Scope: {e['test_scope'].replace('_', ' ')}")
    detail = ENDPOINT_VIEWS.get(e["endpoint_id"])
    scored = I.scored_endpoints(evaluation).get(e["endpoint_id"], {})
    if detail is not None:
        detail(e, scored)
    if scored.get("n_forecast_pairs", 0) == 0:
        missing = scored.get("missing") or e["reason"]
        st.info(f"Not scored. Missing: {missing}.", icon=":material/block:")
    if e["request"]:
        with st.expander("Data request to the custodian"):
            st.markdown(f"**Custodian:** {e['data_custodian']}  \n**Access:** {e['access_status']}")
            st.markdown(e["request"])


# ---- outcome detail views

def _stake_frame() -> pd.DataFrame:
    o = I.stake_observations()
    d = o[(o.variable == "scarp_edge_distance_to_stake") & (o.location_code == "RI")].copy()
    d["category_label"] = d.category_code + ": " + d.category
    return d


def stake_chart(scored: dict) -> alt.Chart:
    d = _stake_frame()
    pts = d.dropna(subset=["value_m"])[["station_id", "survey_mid", "value_m", "value_original", "category_label", "quality_flag"]]
    means = (d[d.category_code == "C"].dropna(subset=["value_m"]).groupby("survey_mid").value_m.agg(["mean", "count"]).reset_index())
    base_x = alt.X("survey_mid:T", title="Survey (month midpoint)", axis=alt.Axis(format="%b %Y", tickCount=3))
    stakes = alt.Chart(pts).mark_circle(size=40, opacity=0.5).encode(
        x=base_x, y=alt.Y("value_m:Q", title="Retreat (m)"),
        color=alt.Color("category_label:N", title="Measured stake (Ram Island)",
                        scale=alt.Scale(range=[TEAL, HIGHLIGHT, "#E0A83A"]), legend=alt.Legend(orient="bottom", columns=1)),
        tooltip=["station_id", alt.Tooltip("value_m:Q", format=".3f", title="m"), alt.Tooltip("value_original:N", title="ft (original)"),
                 "category_label", "quality_flag"])
    mean_line = alt.Chart(means).mark_line(color=TEAL, strokeWidth=2).encode(x=base_x, y="mean:Q")
    layers = [stakes, mean_line]
    pairs = scored.get("pairs") or []
    if pairs:
        p = pairs[0]
        start = means[means.survey_mid.dt.date.astype(str) == p["cutoff"]]
        end_t = means[means.survey_mid.dt.date.astype(str) == p["target"]]
        if not start.empty and not end_t.empty:
            y0, t0, t1 = float(start["mean"].iloc[0]), start.survey_mid.iloc[0], end_t.survey_mid.iloc[0]
            names = {"B0": "Persistence (B0)", "B1_refit": "B1 refitted", "BJ_rate": "Bay Jimmy rate"}
            shown = scored.get("rule_text") or p["predictions"]          # only this outcome's rule and its baseline
            fc = pd.DataFrame([{"rule": names.get(k, k), "t0": t0, "t1": t1, "y0": y0, "y1": y0 + v,
                                "dy": 12 if k == "B0" else -12}
                               for k, v in p["predictions"].items() if k in shown])
            layers.append(alt.Chart(fc).mark_rule(strokeDash=[5, 3], color=BLUE).encode(x="t0:T", x2="t1:T", y="y0:Q", y2="y1:Q"))
            layers.append(alt.Chart(fc).mark_point(shape="diamond", filled=True, size=90, color=BLUE).encode(
                x="t1:T", y="y1:Q", tooltip=["rule", alt.Tooltip("y1:Q", format=".3f", title="forecast (m)")]))
            for dy, part in fc.groupby("dy"):
                layers.append(alt.Chart(part).mark_text(align="right", dx=-10, dy=dy, color="#A6B2C2").encode(
                    x="t1:T", y="y1:Q", text="rule"))
    return alt.layer(*layers).properties(height=300)


def _scores_table(scored: dict) -> None:
    rows = []
    names = {"B0": "Persistence (B0)", "B1_refit": "B1 refitted on Ram Island", "BJ_rate": "Bay Jimmy rate transferred"}
    shown = scored.get("rule_text") or {}
    for p in scored.get("pairs", []):
        for rule, pred in p["predictions"].items():
            if shown and rule not in shown:
                continue
            rows.append({"Rule": names.get(rule, rule), "Cutoff": p["cutoff"], "Target": p["target"],
                         "Forecast (m)": round(pred, 4), "Observed (m)": round(p["observed_increment_m"], 4),
                         "Error (m)": round(p["errors"][rule], 4), "MAE (m)": round(abs(p["errors"][rule]), 4),
                         "Stakes": p["n_stakes"], "Forecasts": p["n_forecasts"]})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     alt="Forecast, observation and error for each rule on the scored pair")
        st.caption(scored.get("verdict", ""))


def _view_b120_retreat(e, scored) -> None:
    st.altair_chart(stake_chart(scored), width="stretch",
                    alt="Ram Island stake retreat by survey with group mean and frozen forecasts")
    st.caption("Retreat is measured from each stake's October 2005 position. Points are measured stakes (Table H-3, converted from feet). The line is the derived mean of the 9 untrampled (C) "
               "stakes. Diamonds are forecasts for October 2006 from the April 2006 cutoff. Long Island stakes (another marsh) "
               "are not shown. Survey days are not reported, so each survey sits at its month midpoint.")
    _scores_table(scored)


def _view_b120_contrast(e, scored) -> None:
    d = _stake_frame()
    w = d.pivot_table(index=["station_id", "category_code"], columns="survey", values="value_ft").reset_index()
    w["change_ft"] = w["Oct06"] - w["Oct05"]
    t = w.dropna(subset=["change_ft"]).groupby("category_code").change_ft.agg(["count", "mean"]).reset_index()
    t.columns = ["Category", "Stakes", "Mean one-year change (ft, Ram Island only)"]
    st.dataframe(t.round(3), hide_index=True, width="stretch", alt="One-year scarp retreat by trampling category")
    st.caption("Published Table H-1 means include the four Long Island control stakes: C 0.25, TR 0.22, TU 0.69 ft. Published "
               "contrast TU minus C: 0.44 ft/yr, 90% family-wise interval 0.03 to 0.84 (Table H-2). Descriptive only.")


def amoco_chart() -> alt.Chart:
    w = I.amoco_windows().copy()
    w["label"] = w.treatment_as_written + " (" + w.marsh + ")"
    w["high_label"] = w.apply(lambda r: f"{r.recovery_high_years:g}+ yr" if r.high_is_open else f"{r.recovery_high_years:g} yr", axis=1)
    base = alt.Chart(w).encode(y=alt.Y("label:N", title=None, axis=alt.Axis(labelLimit=260)))
    bars = base.mark_rule(strokeWidth=10, color=BLUE, opacity=0.8).encode(
        x=alt.X("recovery_low_years:Q", title="Years to vegetation recovery (published window)", scale=alt.Scale(domain=[0, 14])),
        x2="recovery_high_years:Q", tooltip=["reported_text", "source", "repository_overlap"])
    text = base.mark_text(align="left", dx=8, color="#A6B2C2").encode(x="recovery_high_years:Q", text="high_label:N")
    return (bars + text).properties(height=150)


def _view_amoco_time(e, scored) -> None:
    st.altair_chart(amoco_chart(), width="stretch", alt="Published Amoco Cadiz marsh recovery windows by treatment")
    st.caption("Published windows at their original resolution (secondary sources). An open end (+) means 'more than'. These "
               "rows are training data or literature evidence in this platform, so they illustrate the models rather than test them.")


def hebei_chart(group: str) -> alt.Chart:
    d = I.hebei_regional()
    d = d[d.analyte_group == group].copy()
    d["min_plot"] = d["min"].fillna(0.1)
    x = alt.X("date:T", title="Sampling campaign", axis=alt.Axis(format="%Y"))
    y = alt.Y("mean:Q", title="Sediment PAH (ng/g dry wt, log)", scale=alt.Scale(type="log"),
              axis=alt.Axis(values=[0.1, 1, 10, 100, 1000, 10000, 100000], format="~s"))
    rng = alt.Chart(d).mark_rule(color=HIGHLIGHT, opacity=0.6).encode(x=x, y=alt.Y("min_plot:Q", scale=alt.Scale(type="log")),
                                                                       y2="max:Q")
    pts = alt.Chart(d).mark_point(filled=True, color=BLUE, size=50).encode(
        x=x, y=y, tooltip=["campaign", "months_after_spill", alt.Tooltip("mean:Q", title="mean"), alt.Tooltip("min_original:N", title="min"),
                           "min_flag", alt.Tooltip("max:Q", title="max"), "n_stations"])
    return (rng + pts).properties(height=280)


def _view_hebei_regional(e, scored) -> None:
    groups = {"total": "Total PAHs", "pah16": "16 EPA PAHs", "unsubstituted": "Unsubstituted", "alkylated": "Alkylated"}
    st.session_state.setdefault(HS_GROUP, "total")
    g = st.segmented_control("PAH group", list(groups), key=HS_GROUP, format_func=groups.get, required=True)
    st.altair_chart(hebei_chart(g or "total"), width="stretch",
                    alt="Taean regional sediment PAH by campaign, falling from 2007 to background")
    st.caption("Reported group summaries (Kim et al. 2017, Table S1): points are campaign means, bars the reported minimum to "
               "maximum. A minimum reported as not detected is drawn at 0.1. Campaigns are not joined by a line, because the "
               "number and identity of stations per campaign are not reported. Sand and mud stations are pooled.")


IV2_SITE_NAMES = {"WILD_HARBOR": "Wild Harbor (barge Florida, 1969)", "RAM_ISLAND": "Ram Island (B-120, known site)",
                  "LONG_ISLAND": "Long Island (B-120, new site)", "LEISURE_SHORES": "Leisure Shores (B-120, new site)"}
IV2_RELATION = {"post_spill": "after the spill", "spans_spill": "spans the spill", "pre_spill": "before the spill"}


IV2_VS_A = "vs persistence (m)"
IV2_UNC = "± survey (m)"
IV2_COLUMN_HELP = {IV2_VS_A: "Absolute error minus persistence's absolute error, in metres. Negative means closer to the mapped "
                             "change than assuming no further retreat. Not a significance test.",
                   IV2_UNC: "Larger published positional uncertainty of the two surveys (USGS metadata), in metres."}


def iv2_table(scored: dict) -> pd.DataFrame:
    """One row per rule and scored interval of an IV-2 endpoint: site, interval, transects, observed and forecast retreat (m)."""
    names = {"A": "A. Persistence (no further retreat)", "B": "B. Bay Jimmy rate, unchanged", "C": "C. Local rate (earlier surveys)"}
    rows = []
    for g in scored.get("groups", []):
        for p in g["pairs"]:
            for rule in ("A", "B", "C"):
                if rule not in p["predictions"]:
                    continue
                vs = p.get("versus_persistence", {}).get(rule)
                rows.append({"Site": IV2_SITE_NAMES.get(p["site"], p["site"]), "Interval": f"{p['cutoff'][:7]} to {p['target'][:7]}",
                             "Relation": IV2_RELATION[p["spill_relation"]], "Years": round(p["lead_years"], 1),
                             "Transects": p["n_units"], "Rule": names[rule], "Rate (m/yr)": round(p["rates_m_per_yr"][rule], 3),
                             "Forecast (m)": round(p["predictions"][rule], 2), "Observed (m)": round(p["observed_m"], 2),
                             "Error (m)": round(p["errors"][rule], 2),
                             IV2_VS_A: float("nan") if vs is None else round(vs["abs_error_change_m"], 2),
                             IV2_UNC: round(p["precision_m"], 1)})
    return pd.DataFrame(rows)


def iv2_comparison_text(pair: dict) -> str:
    """Plain-language rule comparison for one interval: change in absolute error against persistence and how far the true
    change would have to differ from the mapped one for that ranking to reverse (Addendum B.5). No threshold is applied."""
    vs = pair.get("versus_persistence") or {}
    if not vs:
        return ""
    unc = next(iter(vs.values()))["change_uncertainty_indep_m"]
    parts = []
    for rule, label in (("B", "Bay Jimmy rate"), ("C", "local rate")):
        if rule in vs:
            v = vs[rule]
            word = "larger" if v["abs_error_change_m"] > 0 else "smaller"
            parts.append(f"{label}: absolute error {abs(v['abs_error_change_m']):.2f} m {word} than persistence; the ranking "
                         f"reverses only if the true change differs from the mapped change by {v['reversal_shift_m']:.1f} m or more")
    return ("; ".join(parts) + f". Combined published uncertainty of the mapped change: about ±{unc:.1f} m if the two surveys' "
            "errors are independent (less if they share georeferencing errors); its confidence level is not stated, so this "
            "is context, not a significance test.")


def _view_iv2_retreat(e, scored) -> None:
    t = iv2_table(scored)
    if t.empty:
        return
    st.dataframe(t, hide_index=True, width="stretch",
                 column_config={k: st.column_config.NumberColumn(k, help=v) for k, v in IV2_COLUMN_HELP.items()},
                 alt="Forecast and observed shoreline retreat for persistence, the Bay Jimmy rate and a local rate")
    for g in scored.get("groups", []):
        for p in g["pairs"]:
            hist = (f" Rule C used {p['c_surveys_used']} surveys from {p['c_first_survey'][:4]} ({p['c_history_years']:.0f} years)."
                    if "c_surveys_used" in p else "")
            st.caption(f"{IV2_SITE_NAMES.get(g['site'], g['site'])}, {p['cutoff'][:7]} to {p['target'][:7]} "
                       f"({IV2_RELATION[g['spill_relation']]}): {iv2_comparison_text(p)}{hist}")
    st.caption("Positive retreat means the shoreline moved landward; error is forecast minus observation. The shoreline is a mapped "
               "high-water line (on marsh shores, the outer edge of emergent vegetation): proxy positions with a published "
               "uncertainty of ±5.1 m (1982, 1994) and ±2.3-4.3 m (2009), not field stakes. Each interval exceeds the 4-year range "
               "tested at Bay Jimmy. No later shoreline gives a comparable 1-4-year interval at these marshes (protocol IV-2.1): "
               "the 2013-2014 lidar shoreline is an elevation contour surveyed at least 4.7 years after 2009, and the 2018 "
               "shoreline does not reach them. No acceptance criterion has been agreed; nothing here changes a model's status.")


def _view_bay_jimmy(e, scored) -> None:
    st.caption("Bay Jimmy results are shown in the Mapped Louisiana marsh view and in docs/REMEDIATION_MODEL_VALIDATION.md and "
               "docs/PROJECTION_RETREAT_PROTOCOL.md. They are within-site, not external validation.")


ENDPOINT_VIEWS = {
    "B120-RETREAT-B1-REFIT": _view_b120_retreat, "B120-RETREAT-BJRATE": _view_b120_retreat,
    "B120-TRAMPLING-CONTRAST": _view_b120_contrast, "AC-RECOVERY-TIME": _view_amoco_time,
    "HS-PAH-REGIONAL": _view_hebei_regional, "BJ-RETREAT": _view_bay_jimmy, "BJ-CONTRAST": _view_bay_jimmy,
    "WH-RETREAT-PROXY": _view_iv2_retreat, "B120-RETREAT-PROXY": _view_iv2_retreat,
}


# ------------------------------------------------------------------ evidence and export

def export_payload(case_id: str, evaluation: dict | None) -> dict:
    c = I.case(case_id) or {}
    eps = set(I.endpoints_for(case_id).endpoint_id)
    m = I.source_manifest()
    keep = ("case_id", "name", "spill", "spill_year", "site", "country", "habitat", "oil_type_historical", "oiling_documented",
            "cleanup_recorded", "lat", "lon", "point_kind", "location_source", "spatial_precision_km")
    return {
        "case": {k: (None if pd.isna(c.get(k)) else c.get(k)) for k in keep},
        "endpoints": I.export_rows(case_id, evaluation),
        "benchmark": {"version": (evaluation or {}).get("benchmark_version", "not run"),
                      "protocol": (evaluation or {}).get("protocol"),
                      "data_sha256": (evaluation or {}).get("data_sha256", {}),
                      "endpoints": {k: v for k, v in I.scored_endpoints(evaluation).items() if k in eps},
                      "external_retreat_protocol": I.IV2_VERSION if eps & set(I.IV2_ENDPOINT_GROUPS) else None},
        "sources": m[m.case_id == case_id].to_dict("records"),
    }


def export_csv(case_id: str, evaluation: dict | None) -> str:
    rows = I.export_rows(case_id, evaluation)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({**r, "scores": json.dumps(r["scores"], sort_keys=True)})
    return buf.getvalue()


def _evidence_and_export(case_id: str, evaluation: dict | None) -> None:
    with st.expander("Sources, methods and limitations", icon=":material/menu_book:"):
        m = I.source_manifest()
        for r in m[m.case_id == case_id].itertuples():
            stored = "held in the repository" if r.stored_in_repository.startswith("data/") or r.stored_in_repository.startswith("docs/") \
                else r.stored_in_repository
            st.markdown(f"- [{escape(r.title)}]({r.url}) — HTTP {r.http_status or 'n/a'}, {stored}. Used for: {r.used_for}.")
        if case_id == I.LOCAL_CASE:
            st.markdown("- Bay Jimmy sources are listed in the Assessment page under Methods and sources.")
        st.caption("Method and caveats per case: data/external/intl_cases/SOURCE.md. Benchmark protocol: "
                   "docs/INTERNATIONAL_VALIDATION_PROTOCOL.md (written before scoring).")
    payload = export_payload(case_id, evaluation)
    c1, c2 = st.columns(2)
    c1.download_button("Download case JSON", json.dumps(payload, indent=2, default=str), file_name=f"{case_id}.json",
                       mime="application/json", key=f"intl_dl_json_{case_id}", icon=":material/download:", width="stretch")
    c2.download_button("Download case CSV", export_csv(case_id, evaluation), file_name=f"{case_id}.csv", mime="text/csv",
                       key=f"intl_dl_csv_{case_id}", icon=":material/download:", width="stretch")


# ------------------------------------------------------------------ research benchmark panel

def _ref_line(label: str, target: str) -> str:
    return f"- {label}: [{target}]({target})" if target.startswith("http") else f"- {label}: `{target}`"


def detail_frame(rows: list) -> pd.DataFrame:
    """Display copy of a benchmark detail table: a rule that is not defined for a set reads "not defined", never None or 0."""
    df = pd.DataFrame(rows)
    for c in df.columns[df.isna().any()]:        # whole column as text, so Arrow sees one type (no mixed float/str)
        df[c] = [NOT_DEFINED if pd.isna(v) else str(v) for v in df[c]]
    return df


def _bullets(items) -> str:
    return "\n".join(f"- {x}" for x in items)


def render_benchmark_panel(bench_id: str) -> None:
    """Evidence panel for a research benchmark location: main finding first, then methods, counts, uncertainty and provenance
    in expanders. Reads benchmark_evidence only; offers no screening or forecast."""
    b = BE.spec(bench_id)
    if b is None:
        st.caption("Choose a study location on the map or from the list.")
        return
    view, reason = BE.view_or_unavailable(bench_id)
    key = bench_id.lower().replace("-", "_")
    with st.container(key=f"sr_{key}", border=True):
        st.subheader(b.name)
        st.caption(f"Research benchmark {b.protocol_version} · {b.country} · {b.waterbody}")
        st.badge("Research evidence only · descriptive", color="blue", icon=":material/science:")
        st.caption(BE.NO_FORECAST)
        st.markdown(f"**Endpoint:** {b.endpoint}")
        st.markdown(f"**Oiling:** {b.oiling}")
        if view is None:
            st.warning(f"The stored benchmark result could not be used: {reason}. No values are shown.",
                       title="Benchmark evidence unavailable", icon=":material/error:")
        else:
            st.info(view["headline"], title="Main finding", icon=":material/insights:")
            with st.container(horizontal=True):
                for r in view["rules"]:
                    st.metric(r["name"], f"{r['mae_m']:.2f} m", border=True, width="stretch",
                              help=f"MAE, {view['primary_units']}. Mean signed bias {r['bias_m']:+.2f} m "
                                   "(forecast minus observed; positive = landward). Rule: " + r["definition"])
            st.caption(f"{view['primary_label']}: mean absolute error, {view['primary_units']}. {view['ranking']}")
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                st.markdown("**What this supports**")
                st.markdown(_bullets(b.supported))
            with c2:
                st.markdown("**What it does not support**")
                st.markdown(_bullets(b.unsupported))
        with st.expander("Endpoint, observation method and scope", icon=":material/straighten:"):
            st.markdown(f"**Location:** {b.name}; {b.habitat}.  \n**Map point:** {BE.KIND}. "
                        f"{b.location_source}.")
            st.markdown(f"**Observation method:** {b.observation_method}.")
            st.markdown(f"**Dates:** {b.date_scope}.")
            rules = [x["rule"] for x in view["rules"]] if view else []
            if rules:
                st.markdown("**Comparison rules:** " + "; ".join(BE.RULE_NAMES[r] for r in rules) + ".")
            st.markdown(f"**Aggregation:** {b.aggregation}")
            st.caption(f"Claim class: {b.claim}.")
        if view is not None:
            with st.expander("Counts and independence", icon=":material/tag:"):
                # A static table wraps long level labels, so each count stays beside its label on narrow screens.
                st.table(pd.DataFrame(view["counts"]).astype({"Count": str}), hide_index=True, border="horizontal",
                         alt=f"{b.name}: counts at each level of the benchmark")
                st.caption(view["independence"])
            with st.expander("Comparison detail", icon=":material/table_chart:"):
                for title, rows in view["detail_tables"].items():
                    st.markdown(f"**{title}**")
                    st.dataframe(detail_frame(rows), hide_index=True, width="stretch", height="content",
                                 alt=f"{b.name}: {title.lower()}")
                st.caption(f"Error is forecast minus observed, in metres; positive means landward. \"{NOT_DEFINED}\" marks a "
                           "rule that cannot be computed for that set (the local rate needs surveys before the cutoff), "
                           "not a zero.")
            with st.expander("Measurement uncertainty", icon=":material/blur_on:"):
                st.markdown(_bullets(view["uncertainty"]))
                st.caption("No interval here is a calibrated prediction interval.")
        with st.expander("Protocol, results and sources", icon=":material/menu_book:"):
            st.markdown("\n".join(_ref_line(a, t) for a, t in b.references))
            if view is not None:
                st.caption(f"Protocol SHA-256 {view['protocol_sha256']} (matches the freeze record). Bay Jimmy rate read at "
                           f"scoring: {view['bay_jimmy_rate_m_per_yr']:.6f} m/yr. Operational tolerance: "
                           f"{view['operational_tolerance']}.")
            st.caption(f"Source: {b.source}. Reuse: {b.reuse}")
        if view is not None:
            c1, c2 = st.columns(2)
            c1.download_button("Download evidence summary JSON", json.dumps(BE.export_payload(view), indent=2),
                               file_name=f"{bench_id}.json", mime="application/json", key=f"bench_dl_json_{key}",
                               icon=":material/download:", width="stretch")
            c2.download_button("Download comparison CSV", BE.export_csv(view), file_name=f"{bench_id}.csv", mime="text/csv",
                               key=f"bench_dl_csv_{key}", icon=":material/download:", width="stretch")
            st.caption("Exports hold derived summaries only (scores, counts, provenance), never source lines, polygons or "
                       "transect positions.")
        studio_action(bench_id)


# ------------------------------------------------------------------ page section

def render_explorer() -> None:
    """World view of the Home page: map and named list side by side, then the case panel."""
    try:
        I.load_cases()
    except Exception as exc:          # a broken case file must not take down the Home page
        st.error(f"The study-location files could not be read ({exc}).")
        return
    map_col, list_col = st.columns([2, 1], gap="medium")
    with map_col:
        picked = render_world_map(st.session_state.get(CASE))
    if handle_map_pick(picked):
        st.rerun()
    with list_col:
        selected = render_list()
        st.dataframe(pd.DataFrame(summary_rows()), hide_index=True, width="stretch",
                     column_config={"Location": st.column_config.TextColumn(width="medium"),
                                    "Outcomes": st.column_config.NumberColumn(width="small"),
                                    "Scored": st.column_config.NumberColumn(width="small")},
                     alt="Spill-case study locations with the number of outcomes listed and scored")
        st.caption("Scored: exploratory external comparisons with no agreed acceptance criterion. None is a validation.")
        st.dataframe(pd.DataFrame(BE.summary_rows()), hide_index=True, width="stretch",
                     alt="Research benchmark locations with their protocol and evidence status")
        st.caption("Research benchmarks: descriptive mapped-edge tests of the frozen Bay Jimmy rate. Evidence only; no forecast.")
    if selected and is_benchmark(selected):
        render_benchmark_panel(selected)
    elif selected:
        render_case_panel(selected)
    else:
        st.caption("Choose a study location on the map or from the list to see its outcomes, evidence and sources.")
