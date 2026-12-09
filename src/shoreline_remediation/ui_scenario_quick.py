"""Scenario Studio quick view (S8, S8.1): click any point on the map and see a hypothetical scenario there. Presentation only.

Two outputs, kept apart on the page and in the code:
1. Overall recommendation: the Evidence Assessment's habitat-level screening for the chosen shoreline type and oiling. The
   run request is built by the same site_view functions as the Home map panel, the report comes from the cached
   decision_pipeline.run_decision call (site_view._run_spec through ui_pipeline) and it is drawn by ui_results, exactly as on
   the Assessment page. A clicked coordinate has no site record, so the screening is not location-specific. Nothing from the
   trajectories below is passed to it.
2. Hypothetical trajectories (shoreline retreat, vegetation cover, soil contaminant concentration) at the clicked point, from
   scenario_studio.quick (starter assumptions the user can edit) and scenario_studio.retreat.run. They are conditional
   arithmetic, not forecasts, and they never change a recommendation.

S8.1 additions:
- Treatment comparison: up to three techniques chosen explicitly from the screening's own option list. Each technique is
  one arm with its own assumed effects (a table the user edits); every arm shares the point's reference. The screening
  status of each chosen technique is shown next to it as an annotation only. An excluded technique can still be drawn as an
  explicit counterfactual, with its exclusion shown; that never overrides the screening.
- Assumption ranges: one-at-a-time bands (scenario_studio.quick.ranges) and a "what drives this" table. Labelled as
  assumption ranges, never prediction intervals.
- Editable intervention timing, a one-page HTML summary and a shareable link (?page=studio&qlat=&qlon=&qshore=). Since V6
  Session 1, "studio" is a ui_nav alias for the Map & Studio page in its "Any shoreline point" mode; the link form is unchanged.

State: the placed point, the user's overrides, effects, timing and the map view live in session keys prefixed "qs_". The
quick workspace is rebuilt from them on every run (deterministic), so there is no stale copy. The downloaded workspace JSON
replays with the scenario_studio command line; the multi-point workspace editor UI was removed.
"""
from __future__ import annotations

from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from src.shoreline_remediation import site_view as SV, ui_click_map as CM, ui_components as UC, ui_results, ui_site_panel
from src.shoreline_remediation.scenario_studio import (badges as BG, editor as ED, equations as EQ, quick as Q, retreat as RT,
                                                       workspace as WS)

POINT, OVER, VIEW_REV, MAP = "qs_point", "qs_overrides", "qs_view_rev", "qs_map"
HABITAT, HORIZON, IV_NAME, REGION, LAT, LON, OVER_REV = ("qs_habitat", "qs_horizon", "qs_iv_name", "qs_region", "qs_lat",
                                                         "qs_lon", "qs_over_rev")
TECHS, EFFECTS, TIMING, RANGE_ON, SPREAD, LINK_DONE = ("qs_techs", "qs_effects", "qs_timing", "qs_range_on", "qs_spread",
                                                       "qs_link_done")
SHAPES = "qs_shapes"                                  # S8.2: {endpoint: equation}
MODEL_SRC, MODEL_REF = "qs_model_src", "qs_model_ref"   # V6.1: reference retreat rate from a model forecast
MODEL_IN = {k: f"qs_model_in_{k}" for k in ("water_1km", "water_250m", "fetch_mean_m", "pre_rate")}
STATE_KEYS = (POINT, OVER, VIEW_REV, HABITAT, HORIZON, IV_NAME, REGION, OVER_REV, TECHS, EFFECTS, TIMING, RANGE_ON, SPREAD,
              LINK_DONE, SHAPES, MODEL_SRC, *MODEL_IN.values())
SRC_HT, SRC_EL, SRC_STARTER = "ht", "edge_loss_v1", "starter"
SRC_LABELS = {SRC_HT: "HT-1.0 rev. 2 (shared-physics model; development, not ready)",
              SRC_EL: "edge_loss_v1 (validated in Louisiana only; extrapolation elsewhere)",
              SRC_STARTER: "Starter value or your own value"}
MODEL_INPUT_LABELS = {"water_1km": ("Open water within 1 km (share 0-1)", 0.0, 1.0, 0.01),
                      "water_250m": ("Open water within 250 m (share 0-1)", 0.0, 1.0, 0.01),
                      "fetch_mean_m": ("Mean fetch, 16 directions (m, up to 10,000)", 0.0, 10000.0, 10.0),
                      "pre_rate": ("Recent edge-loss trend (m/yr; positive = loss)", -20.0, 20.0, 0.1)}
REGIONS = {"gulf": ("Gulf of Mexico", (28.5, -90.0), 5), "atlantic_us": ("US Atlantic coast", (35.0, -76.0), 5),
           "europe": ("Western Europe and Iberia", (42.0, -5.0), 4), "med": ("Mediterranean", (39.0, 14.0), 4),
           "caribbean": ("Caribbean and Central America", (14.0, -78.0), 4), "asia": ("South-east Asia", (8.0, 110.0), 4),
           "australia": ("Australia", (-27.0, 140.0), 3), "world": ("Whole world", (20.0, -30.0), 2)}
TABS = ((EQ.RETREAT_ENDPOINT, "Shoreline retreat"), (EQ.COVER_ENDPOINT, "Vegetation cover"),
        (EQ.CONC_ENDPOINT, "Soil contaminant concentration"))
HEADLINE = ("Every trajectory here is a hypothetical calculation from illustrative starter assumptions (or your own values) "
            "at a point with no observations. It is not a forecast or a validated prediction, and it never sets the "
            "recommendation.")
SCREEN_NOTE = ("Evidence Assessment, habitat-level screening for this shoreline type and oiling. The clicked coordinate has "
               "no site record, so this is not location-specific. Nothing in the hypothetical trajectories below is used "
               "here; changing them cannot change this result.")
NOT_SCREENED = ("The assumed intervention in the trajectories is not screened. It is not mapped to any technique in the "
                "recommendation above, and its effect is your assumption.")
ARM_NOTE = ("Each chosen technique is drawn with an effect you assume. The screening status next to it is the Evidence "
            "Assessment's annotation only: the effect is not evidence that the technique works here, and drawing a line "
            "does not change any status.")
REF_LABEL = "No-intervention reference"
ARM_COLOURS = ("#28B8A5", "#E8B04B", "#C78BE8")          # teal (palette), amber, violet: distinct on #080D17
REF_COLOUR = "#4E9BE8"
# V6.2 S5 chart encoding: line style carries the scientific status (ui_status vocabulary); colour only tells lines apart.
STYLE_EXPERIMENTAL = "Experimental model estimate (used as the default starting assumption)"
STYLE_HYPOTHETICAL = "Hypothetical (your assumption)"
STYLE_STARTER = "Illustrative starter (not evidence)"
STYLE_DASH = {STYLE_EXPERIMENTAL: [1, 0], STYLE_HYPOTHETICAL: [7, 4], STYLE_STARTER: [2, 4]}
EFFECT_LABELS = {"rate_change": "Retreat rate change (m/yr)", "peak_change": "Cover peak change (points)",
                 "recovery_rate_change": "Cover recovery-rate change (per year)",
                 "reduction_fraction": "Reduction of excess (0-1)"}
TIMING_LABELS = {"start_date": "Starts (year)", "peak_date": "Peaks (year)", "end_date": "Ends (year)"}


def _label(key: str) -> str:
    h = SV.HABITAT_BY_KEY[key]
    return "Salt marsh (ESI 10A)" if key == "marsh" else f"{h.label}" + (f" (ESI {h.esi})" if h.esi else "")


def _habitats() -> list:
    return [k for k in SV.HABITAT_BY_KEY if k in Q.HABITAT_FOR_ASSESSMENT]


# ---------------------------------------------------------------------------------------------------------------------
# Callbacks

def _place(lat: float, lon: float) -> None:
    """A new point replaces the previous one; the user's edited values are kept (they are not tied to a coordinate)."""
    st.session_state[POINT] = (round(float(lat), 6), round(Q.normalise_lon(lon), 6))


def _on_click() -> None:
    xy = CM.clicked(MAP)
    if xy is not None:
        _place(*xy)


def _use_typed() -> None:
    lat, lon = st.session_state.get(LAT), st.session_state.get(LON)
    if lat is None or lon is None:
        return
    _place(lat, lon)
    _recentre(st.session_state[POINT], max(_view()[1], 8))


def _view() -> tuple:
    reg = REGIONS[st.session_state.get(REGION) or "gulf"]
    return st.session_state.get("qs_center", reg[1]), st.session_state.get("qs_zoom", reg[2])


def _recentre(center: tuple, zoom: int) -> None:
    st.session_state["qs_center"], st.session_state["qs_zoom"] = tuple(center), int(zoom)
    st.session_state[VIEW_REV] = st.session_state.get(VIEW_REV, 0) + 1


def _jump() -> None:
    _, center, zoom = REGIONS[st.session_state.get(REGION) or "gulf"]
    _recentre(center, zoom)


def _set_override(endpoint: str, role: str, param: str, wkey: str) -> None:
    over = dict(st.session_state.get(OVER) or {})
    over[(endpoint, role, param)] = st.session_state.get(wkey)
    st.session_state[OVER] = over


def _set_timing(endpoint: str, field: str, wkey: str) -> None:
    t = dict(st.session_state.get(TIMING) or {})
    v = st.session_state.get(wkey)
    if v is None:
        t.pop((endpoint, field), None)
    else:
        t[(endpoint, field)] = int(v)
    st.session_state[TIMING] = t


def _set_shape(endpoint: str, wkey: str) -> None:
    shapes = dict(st.session_state.get(SHAPES) or {})
    shapes[endpoint] = st.session_state.get(wkey)
    st.session_state[SHAPES] = shapes


def _reset_overrides() -> None:
    st.session_state[OVER] = {}
    st.session_state[TIMING] = {}
    st.session_state[EFFECTS] = {}
    st.session_state[OVER_REV] = st.session_state.get(OVER_REV, 0) + 1     # new widget keys: no stale browser values


def _apply_link() -> None:
    """Once per session: a shared link (?qlat=&qlon=&qshore=) places its point and shoreline type."""
    if st.session_state.get(LINK_DONE):
        return
    st.session_state[LINK_DONE] = True
    try:
        qp = st.query_params
        lat, lon = float(qp.get("qlat")), float(qp.get("qlon"))
    except (TypeError, ValueError):
        return
    if -90 <= lat <= 90 and -180 <= lon <= 180 and st.session_state.get(POINT) is None:
        _place(lat, lon)
        _recentre(st.session_state[POINT], 8)
        shore = st.query_params.get("qshore")
        if shore in Q.HABITAT_FOR_ASSESSMENT and st.session_state.get(HABITAT) is None:
            st.session_state[HABITAT] = shore


def _write_link(req: Q.QuickRequest) -> None:
    """Keep the address bar a shareable link to this point and shoreline type (values and treatments are not encoded)."""
    want = {"page": "studio", "qlat": f"{req.lat:.6f}", "qlon": f"{req.lon:.6f}", "qshore": req.habitat_key}
    try:
        if any(st.query_params.get(k) != v for k, v in want.items()):
            st.query_params.update(want)
    except Exception:
        pass


# ---------------------------------------------------------------------------------------------------------------------
# Page

def _arms(choices: list, rows_by_option: dict) -> tuple:
    """QuickRequest.arms from the chosen techniques and the effects table (empty: the generic arm)."""
    effects = st.session_state.get(EFFECTS) or {}
    out = []
    for opt in choices:
        eff = effects.get(opt, {})
        out.append((rows_by_option[opt]["method"], opt, tuple((e, p, v) for (e, p), v in sorted(eff.items()))))
    return tuple(out)


def request(arms: tuple = ()) -> Q.QuickRequest | None:
    pt, habitat = st.session_state.get(POINT), st.session_state.get(HABITAT)
    if pt is None or habitat is None:
        return None
    over = tuple((e, r, p, v) for (e, r, p), v in sorted((st.session_state.get(OVER) or {}).items()))
    timing = tuple((e, f, y) for (e, f), y in sorted((st.session_state.get(TIMING) or {}).items()))
    shapes = tuple(sorted((st.session_state.get(SHAPES) or {}).items()))
    return Q.QuickRequest(pt[0], pt[1], habitat, int(st.session_state.get(HORIZON, Q.DEFAULT_HORIZON)),
                          st.session_state.get(IV_NAME) or "Assumed intervention", over, arms, timing, shapes,
                          tuple(st.session_state.get(MODEL_REF) or ()))


@st.cache_data(show_spinner="Calculating assumption ranges...", max_entries=64)
def _ranges(req: Q.QuickRequest, spread: float) -> Q.RangeResult:
    return Q.ranges(req, spread)


def render_quick(on_navigate=None) -> None:
    st.session_state.setdefault(VIEW_REV, 0)
    _apply_link()
    st.caption(HEADLINE)
    left, right = st.columns([7, 5], gap="large")
    with left:
        _map_block()
    with right:
        sv = _panel()
    base = request()
    if base is None:
        st.info("Click a shoreline on the map (or type a coordinate) and choose its shoreline type to see the scenario.",
                icon=":material/touch_app:")
        return
    _write_link(base)
    report = _recommendation(base, sv)
    rows_by_option = _option_rows(report)
    choices = _treatment_picker(base, rows_by_option)
    with right:
        _model_block(base)
    req = request(_arms(choices, rows_by_option))
    try:
        draft = Q.build(req)
        run = Q.run(draft)
    except (Q.QuickError, WS.WorkspaceError) as exc:
        st.error(f"The scenario could not be built: {exc}", icon=":material/error:")
        st.button("Reset to the starter values and default timing", key="qs_reset_err", icon=":material/restart_alt:",
                  on_click=_reset_overrides)
        return
    rr = _range_controls(req)
    if BG.coinciding_starter_groups(draft):              # V6 S2: named lines that are still the same starter arithmetic
        st.warning(BG.IDENTICAL_STARTER, icon=":material/content_copy:")
    _trajectories(req, draft, run, rr, rows_by_option)
    _assumptions(req, draft)
    _outcomes(draft, run)
    _actions(req, draft, run, rr, report, rows_by_option)


def _outcomes(draft: dict, run) -> None:
    """V6 S7: the same scenarios as the tabs above, the three outcomes side by side, with the ledger and the outcomes files
    (identical to the command-line replay of the downloaded workspace)."""
    from src.shoreline_remediation import ui_scenario_bundle as UB
    from src.shoreline_remediation.scenario_studio import bundle as BD
    ws = WS.from_dict(ED.clean(draft))
    UB.render(BD.bundle_of(ws, run), prefix="qs_bundle", files=BD.artifacts(ws, run, WS.runtime_provenance()),
              stem="quick_scenario")


def _map_block() -> None:
    st.session_state.setdefault(REGION, "gulf")
    st.selectbox("Jump to region", list(REGIONS), key=REGION, format_func=lambda r: REGIONS[r][0], on_change=_jump,
                 help="Moves the map only. Any coordinate on Earth can be clicked.")
    center, zoom = _view()
    CM.click_map(center=center, zoom=zoom, selected=st.session_state.get(POINT), view_rev=st.session_state[VIEW_REV],
                 key=MAP, on_click=_on_click)
    with st.expander("Type a coordinate instead (keyboard alternative)", icon=":material/keyboard:", key="qs_exp_coord",
                     on_change="rerun"):
        c1, c2 = st.columns(2)
        c1.number_input("Latitude (WGS84)", -90.0, 90.0, value=None, step=0.0001, format="%.5f", key=LAT)
        c2.number_input("Longitude (WGS84)", -180.0, 180.0, value=None, step=0.0001, format="%.5f", key=LON)
        st.button("Use these coordinates", key="qs_use_typed", icon=":material/pin_drop:", on_click=_use_typed,
                  disabled=st.session_state.get(LAT) is None or st.session_state.get(LON) is None)


def _panel():
    pt = st.session_state.get(POINT)
    with st.container(key="sr_panel", border=True):
        st.markdown('<div class="sr-panel-title">Point and scenario</div>', unsafe_allow_html=True)
        if pt is None:
            st.caption("No point yet. Click anywhere on the map to place a hypothetical point.")
        else:
            st.markdown(f"**Hypothetical point** at {pt[0]:.4f}, {pt[1]:.4f}")
            st.caption("Placed by you. Not a sampling station: no observations, records or evidence are attached to it. "
                       "The address bar now links to this point and shoreline type.")
        habitat = st.selectbox("Shoreline type at this point", _habitats(), index=None, key=HABITAT, format_func=_label,
                               placeholder="Choose the shoreline type",
                               help="Your description of the point. It selects the screening rules and which processes apply.")
        sv = None
        if habitat == "mangrove":
            st.caption("Mangrove screening has no oil or oiling inputs; its evidence is one field study (Panama, 1986), so "
                       "the assessment may abstain.")
        elif habitat == "marsh":
            sv = SV.scenario_form("marsh", default_oiling="Moderate", stacked=True)
        elif habitat is not None:
            sv = SV.scenario_form(habitat, ask_exposure=True, default_oil="medium", stacked=True)
        st.session_state.setdefault(HORIZON, Q.DEFAULT_HORIZON)
        st.session_state.setdefault(IV_NAME, "Assumed intervention")
        st.slider("Scenario horizon (years)", Q.MIN_HORIZON, Q.MAX_HORIZON, key=HORIZON)
        st.text_input("Name of the assumed intervention (when no technique is chosen)", key=IV_NAME, max_chars=80,
                      help=NOT_SCREENED)
    return sv


def model_inputs(lat: float, lon: float) -> tuple:
    """(values, calibration, provenance text, badge key) for the model reference at this point. Inputs come from the nearest
    comprehensive-map point within 200 m with valid salt-marsh inputs ("derived"), else from the user's entries
    ("user_assumption"), else (None, None, reason, "unavailable")."""
    from src.shoreline_remediation import atlas_points as AP, point_forecasts as PF
    near = AP.nearest_point(lat, lon)
    if near is not None and near.get("marsh_edge") and near.get("inputs_valid") and not PF.input_problems(near):
        loc = AP.location(near["location_id"])
        text = (f"Inputs of map point {near['point_id']} ({loc.label if loc else near['location_id']}), "
                f"{loc.input_source if loc else ''}, as of {loc.inputs_as_of if loc else 'unknown'}.")
        return {k: float(near[k]) for k in PF.INPUTS}, (loc.calibration if loc else None), text, "derived"
    typed = {k: st.session_state.get(w) for k, w in MODEL_IN.items()}
    if all(v is not None for v in typed.values()) and not PF.input_problems(typed):
        return ({k: float(v) for k, v in typed.items()}, None,
                "Inputs entered by you below (user assumptions); no local calibration.", "user_assumption")
    reason = ("No comprehensive-map point with salt-marsh inputs within 200 m. Enter the four inputs below to use a model "
              "forecast as the reference.")
    return None, None, reason, "unavailable"


def model_reference(req: Q.QuickRequest, source: str, values: dict, calibration: str | None, provenance: str) -> tuple:
    """The QuickRequest.model_reference tuple for the chosen model, or () for the starter/own value."""
    from src.shoreline_remediation import point_forecasts as PF
    from src.shoreline_remediation.scenario_studio import equations as EQ_
    if source not in (SRC_HT, SRC_EL) or values is None:
        return ()
    if source == SRC_HT:
        f = PF.ht_forecast(values, calibration)
        cite = ("HT-1.0 revision 2 model card (hier_transfer_v1): development model, readiness gate not met, not "
                "validated; " + f["calibration_text"])
        ref_id = "model-ht-1-0-rev2"
    else:
        f = PF.edge_loss_forecast(values, "external_point", True)
        if f["rate"] is None:
            return ()
        cite = "edge_loss_v1 model card (p5_edge_loss_v1): validated within Louisiana Deepwater Horizon scope only"
        ref_id = "model-edge-loss-v1"
    eq = Q.equation_for(req, EQ_.RETREAT_ENDPOINT)
    param = "background_rate" if eq == EQ_.RETREAT_DECAY_EQUATION else "retreat_rate"
    note = (f"Model estimate {f['rate']:.3f} m/yr (90% interval {f['lo']:.2f} to {f['hi']:.2f}) from {SRC_LABELS[source]}. "
            f"{provenance} A forecast of natural edge loss, not an observation; it sets no recommendation.")
    return ((EQ_.RETREAT_ENDPOINT, param, round(float(f["rate"]), 6), ref_id, cite, note),)


def _model_block(base: Q.QuickRequest) -> None:
    """V6.1: choose where the no-intervention retreat rate comes from. Stores QuickRequest.model_reference in session."""
    from src.shoreline_remediation import point_forecasts as PF
    st.session_state[MODEL_REF] = ()
    with st.container(border=True, key="qs_model_box"):
        st.markdown("**Reference retreat rate (no intervention)**")
        if base.habitat_key != "marsh":
            st.caption("Both retreat models represent salt-marsh edges only, so this shoreline type uses the starter value "
                       "or your own value.")
            return
        values, calibration, provenance, badge = model_inputs(base.lat, base.lon)
        options = [SRC_HT, SRC_EL, SRC_STARTER] if values is not None else [SRC_STARTER]
        if st.session_state.get(MODEL_SRC) not in options:
            st.session_state[MODEL_SRC] = options[0]
        src = st.radio("Source", options, key=MODEL_SRC, format_func=SRC_LABELS.get, label_visibility="collapsed")
        st.caption(f"{BG.label(badge)} inputs: {provenance}")
        if src == SRC_HT:
            from src.shoreline_remediation import ui_status
            st.markdown(ui_status.pill_html("experimental") + " <b>Experimental model estimate, used as the default starting "
                        "assumption.</b> HT-1.0 rev. 2 failed its readiness gate: it is not validated and not operational.",
                        unsafe_allow_html=True)
        with st.expander("Model inputs at this point", icon=":material/tune:", expanded=values is None):
            for k, (lab, lo, hi, step) in MODEL_INPUT_LABELS.items():
                st.number_input(lab, lo, hi, value=None, step=step, key=MODEL_IN[k],
                                help="Your assumption. Used only when no map point with inputs lies within 200 m.")
            if values is not None:
                st.dataframe(pd.DataFrame([{"Input": MODEL_INPUT_LABELS[k][0], "Value": values[k]} for k in PF.INPUTS]),
                             hide_index=True, width="stretch")
        if values is None:
            return
        ht = PF.ht_forecast(values, calibration)
        el = PF.edge_loss_forecast(values, "external_point", True)
        c1, c2, c3 = st.columns(3)
        c1.metric("HT-1.0 rev. 2", f"{ht['rate']:.2f} m/yr", help=f"90% interval {ht['lo']:.2f} to {ht['hi']:.2f}; "
                  f"{ht['calibration_text']}. Development model, not ready.", border=True)
        c2.metric("edge_loss_v1", "no number" if el["rate"] is None else f"{el['rate']:.2f} m/yr",
                  help=None if el["rate"] is None else f"90% interval {el['lo']:.2f} to {el['hi']:.2f}; {el['grade']}.",
                  border=True)
        c3.metric("No change", "0.00 m/yr", help=PF.NO_CHANGE_NOTE, border=True)
        st.session_state[MODEL_REF] = model_reference(base, src, values, calibration, provenance)
        if st.session_state[MODEL_REF]:
            st.caption("The chosen forecast sets the reference line's background retreat rate, saved as **Derived** with "
                       "a citation to its model card. Your own value for that input, if you enter one, wins. In Texas "
                       "neither model beat assuming no change.")


def _screening_request(req: Q.QuickRequest, sv) -> tuple:
    """(run request, Site-page session updates) for the habitat-level screening of this point."""
    place = f"Hypothetical point {req.lat:.4f}, {req.lon:.4f} (no site record)"
    if req.habitat_key == "marsh":
        site = {"esi_main": "10A", "max_oiling": sv.oiling, "source": "new site", "cell": "new site", "segment": "-",
                "basin": "no site", "place_label": place}
        return SV.marsh_run_request(site, sv), {"site_mode": ui_site_panel.NEW_SITE_MODE, "new_oil": sv.oiling}
    if req.habitat_key == "mangrove":
        rec = SV.mangrove_run_request()
        rec["crumb"] = {**rec["crumb"], "place": place + "; screened with the Bahía Las Minas, Panama evidence"}
        return rec, {}
    rec = SV.screening_run_request(SV.HABITAT_BY_KEY[req.habitat_key], sv)
    rec["crumb"] = {**rec["crumb"], "place": place}
    return rec, {}


def _recommendation(req: Q.QuickRequest, sv):
    st.markdown('<div class="sr-sec">Overall recommendation (Evidence Assessment)</div>', unsafe_allow_html=True)
    st.caption(SCREEN_NOTE)
    rec, updates = _screening_request(req, sv)
    report, err = SV._run_spec(rec["spec"])
    if err:
        st.error(f"The decision pipeline could not run ({err}).", icon=":material/error:")
        return None
    ui_results.render_results(report, rec, {"key": rec["habitat"], "habitat": rec.get("habitat_label") or rec["habitat"],
                                            "esi": rec.get("esi")}, None)
    st.button("Open the full assessment", key="qs_open_assessment", icon=":material/fact_check:",
              on_click=ui_site_panel.run_and_open, args=(rec, updates),
              help="Opens the Assessment page with this habitat-level run, its methods, sources and trace.")
    return report


def _option_rows(report) -> dict:
    """{option code: screening row} from the report (ui_results.option_rows; nothing reclassified). The natural-recovery
    reference is not offered as a treatment: it is the reference line."""
    if report is None:
        return {}
    try:
        rows = ui_results.option_rows(report)
    except Exception:
        return {}
    return {r["option"]: r for r in rows if r["category"] != "natural_recovery_monitoring"}


def _treatment_picker(req: Q.QuickRequest, rows_by_option: dict) -> list:
    st.markdown('<div class="sr-sec">Hypothetical trajectories at this point</div>', unsafe_allow_html=True)
    if not rows_by_option:
        st.caption("No screened technique list is available for this shoreline type, so one generic assumed intervention is "
                   "drawn. " + NOT_SCREENED)
        return []
    chosen = [c for c in (st.session_state.get(TECHS) or []) if c in rows_by_option]
    if chosen != (st.session_state.get(TECHS) or []):
        st.session_state[TECHS] = chosen                 # options change with the oil inputs: drop ones no longer listed
    picked = st.multiselect(f"Compare treatment options (up to {Q.MAX_ARMS})", list(rows_by_option), key=TECHS,
                            max_selections=Q.MAX_ARMS, placeholder="Optional: choose techniques from the screening above",
                            format_func=lambda o: f"{rows_by_option[o]['method']} · {rows_by_option[o]['status']}",
                            help="Each technique becomes a line with your assumed effect, compared with the same "
                                 "no-intervention reference. Leave empty for one generic assumed intervention.")
    if not picked:
        st.caption(NOT_SCREENED + " Choose techniques above to compare named options with their screening status.")
        return []
    st.caption(ARM_NOTE)
    for o in picked:
        r = rows_by_option[o]
        reason = r["reason"].rstrip()
        reason += "" if reason.endswith((".", "!", "?")) else "."
        if r["category"] == "excluded":
            st.warning(f"**{r['method']}** is excluded by the screening: {reason} It is drawn only as an explicit "
                       "counterfactual; this does not override the screening or permit its use.", icon=":material/block:")
        else:
            st.caption(f"**{r['method']}**: {r['status']}. {reason}")
    _effects_table(req, picked, rows_by_option)
    return picked


def _effects_table(req: Q.QuickRequest, picked: list, rows_by_option: dict) -> None:
    applicable = Q.applicable_endpoints(req.habitat_key)
    cols = [(e, Q.effect_param(req, e), EFFECT_LABELS[Q.effect_param(req, e)]) for e, _ in TABS if applicable[e] is None]
    effects = dict(st.session_state.get(EFFECTS) or {})
    data = []
    for o in picked:
        row = {"Technique": rows_by_option[o]["method"]}
        for e, p, lbl in cols:
            st_ = Q.starter_for(req.habitat_key, e, "intervention", p, Q.equation_for(req, e))
            row[lbl] = effects.get(o, {}).get((e, p), None if st_ is None else st_.value)
        data.append(row)
    cfg = {"Technique": st.column_config.TextColumn(disabled=True, pinned=True)}
    for e, p, lbl in cols:
        lo, hi = (0.0, 1.0) if p == "reduction_fraction" else (None, None)
        cfg[lbl] = st.column_config.NumberColumn(lbl, min_value=lo, max_value=hi, format="%.3g",
                                                 help="Your assumed effect for this technique (starter value until edited).")
    rev = st.session_state.get(OVER_REV, 0)
    edited = st.data_editor(pd.DataFrame(data), column_config=cfg, hide_index=True, num_rows="fixed",
                            key=f"qs_effects_editor|{rev}|{'|'.join(picked)}", width="stretch")
    st.caption("Assumed effects per technique. All start from the same starter values, so the lines coincide until you "
               "enter different effects: the platform has no technique-specific effect for this point.")
    for o, (_, row) in zip(picked, edited.iterrows()):
        eff = dict(effects.get(o, {}))
        for e, p, lbl in cols:
            v = row[lbl]
            st_ = Q.starter_for(req.habitat_key, e, "intervention", p, Q.equation_for(req, e))
            v = None if pd.isna(v) else float(v)
            if v is not None and st_ is not None and v == st_.value and (e, p) not in eff:
                continue                                  # unchanged starter: stays labelled as a starter
            eff[(e, p)] = v
        effects[o] = eff
    st.session_state[EFFECTS] = effects


def _range_controls(req: Q.QuickRequest):
    c1, c2 = st.columns([2, 3], vertical_alignment="bottom")
    st.session_state.setdefault(RANGE_ON, True)
    st.session_state.setdefault(SPREAD, 50)
    on = c1.toggle("Show assumption ranges", key=RANGE_ON,
                   help="Moves each input one at a time below and above its value and shades the span of the results.")
    if not on:
        return None
    c2.slider("Range: each input ± (%)", 10, 90, step=5, key=SPREAD)
    try:
        return _ranges(req, st.session_state[SPREAD] / 100)
    except Q.QuickError as exc:
        st.warning(f"Assumption ranges are unavailable: {exc}")
        return None


def _trajectories(req: Q.QuickRequest, draft: dict, run, rr, rows_by_option: dict) -> None:
    from src.shoreline_remediation import ui_scenario_studio as S
    st.caption("Each process has its own equation and inputs; no process reads another's values."
               + (" " + Q.RANGE_NOTE.format(pct=round(rr.spread * 100)) if rr else ""))
    ws = WS.from_dict(ED.clean(draft))
    applicable = Q.applicable_endpoints(req.habitat_key)
    smap = Q.scenario_map(req)
    arms = Q.arms_of(req)
    tabs = st.tabs([t for _, t in TABS])
    for tab, (endpoint, title) in zip(tabs, TABS):
        with tab:
            reason = applicable[endpoint]
            if reason is not None:
                st.info(reason, icon=":material/block:")
                continue
            _shape_picker(req, endpoint)
            results = [(i, run.result(smap[(i, endpoint)])) for i in range(len(arms))]
            for i, r in results:
                if not r.calculated:
                    who = f" ({arms[i][0]})" if req.arms else ""
                    st.warning(f"{title}{who}: {S.STATUS_LABELS.get(r.status, r.status)}. " + " ".join(r.reasons)
                               + " Enter the value under 'Assumptions behind these trajectories' or in the effects table.",
                               icon=":material/edit_note:")
            ok = [(i, r) for i, r in results if r.calculated]
            if not ok:
                continue
            _trajectory_tab(S, req, ws, ok, arms, endpoint, rr)


def _shape_picker(req: Q.QuickRequest, endpoint: str) -> None:
    """Curve shape of one process (S8.2). Switching uses that equation's own inputs and starters; values never carry over."""
    options = list(EQ.ENDPOINT_EQUATIONS[endpoint])
    if len(options) < 2:
        st.caption(f"Curve shape: {EQ.EQUATION_LABELS.get(options[0], options[0])}.")
        return
    wkey = f"qs_shape|{endpoint}"
    st.session_state.setdefault(wkey, Q.equation_for(req, endpoint))
    st.selectbox("Curve shape", options, key=wkey, format_func=lambda e: EQ.EQUATION_LABELS.get(e, e),
                 on_change=_set_shape, args=(endpoint, wkey),
                 help="An assumed shape for this process. Each shape has its own inputs (starter values until you edit "
                      "them); none is fitted to this point.")


def _frames(req, ok, arms, endpoint, rr) -> tuple:
    lines, bands = [], []
    names = [REF_LABEL] + [a[0] for a in arms]
    for i, r in ok:
        for seq, row in enumerate(r.rows):
            if row["arm"] == RT.REFERENCE_ARM and i != ok[0][0]:
                continue
            line = None if row["arm"] == RT.REFERENCE_ARM else i
            label = REF_LABEL if line is None else arms[i][0]
            lines.append({"date": row["date"], "sample": row["sample"], "seq": seq, "Line": label, "value": row["value"],
                          "difference": row["difference_from_reference"]})
            if rr is not None:
                b = rr.bands.get((line, endpoint), {}).get((row["date"], row["sample"]))
                if b is not None:
                    bands.append({"date": row["date"], "seq": seq, "Line": label, "lo": b[0], "hi": b[1]})
    lf, bf = pd.DataFrame(lines), pd.DataFrame(bands)
    for f in (lf, bf):
        if not f.empty:
            f["date"] = pd.to_datetime(f["date"])
    return lf, bf, names


def _chart(lf: pd.DataFrame, bf: pd.DataFrame, names: list, y_title: str, unit: str, period) -> alt.LayerChart:
    domain = [n for n in names if n in set(lf["Line"])]
    rng = [REF_COLOUR if n == REF_LABEL else ARM_COLOURS[(names.index(n) - 1) % len(ARM_COLOURS)] for n in domain]
    colour = alt.Color("Line:N", scale=alt.Scale(domain=domain, range=rng),
                       legend=alt.Legend(title=None, orient="bottom", direction="vertical", labelLimit=0, symbolStrokeWidth=3))
    layers = []
    if period is not None:
        layers.append(period)
    # One explicitly coloured band per line: a band sharing the colour encoding with an order channel is not drawn
    # (the same Vega-Lite behaviour found in the S6 browser check).
    for n, c in zip(domain, rng):
        part = bf[bf["Line"] == n] if not bf.empty else bf
        if part.empty:
            continue
        layers.append(alt.Chart(part).mark_area(opacity=0.16, color=c).encode(
            x="date:T", y="lo:Q", y2="hi:Q",
            tooltip=[alt.Tooltip("Line:N"), alt.Tooltip("date:T", title="Date"),
                     alt.Tooltip("lo:Q", title="Range low", format=".3f"), alt.Tooltip("hi:Q", title="Range high",
                                                                                     format=".3f")]))
    styles = [x for x in STYLE_DASH if "Status" in lf and x in set(lf["Status"])]
    dash = (alt.StrokeDash("Status:N", scale=alt.Scale(domain=styles, range=[STYLE_DASH[x] for x in styles]),
                           legend=alt.Legend(title="Line style = status", orient="bottom", direction="vertical", labelLimit=0,
                                             symbolStrokeWidth=3, symbolType="stroke"))
            if styles else alt.StrokeDash("Line:N", legend=None, scale=alt.Scale(
                domain=domain, range=[[6, 3] if n == REF_LABEL else [1, 0] for n in domain])))
    layers.append(alt.Chart(lf).mark_line(strokeWidth=2.5).encode(
        x=alt.X("date:T", title="Date"), y=alt.Y("value:Q", title=y_title), order=alt.Order("seq:Q"), color=colour,
        strokeDash=dash,
        tooltip=[alt.Tooltip("date:T", title="Date"), alt.Tooltip("Line:N"),
                 alt.Tooltip("value:Q", title=f"Value ({unit})", format=".3f"),
                 alt.Tooltip("difference:Q", title="Difference from reference", format="+.3f")]))
    return alt.layer(*layers).properties(height=320)


def line_status(ws, ok, arms, req, endpoint) -> dict:
    """{line label: style label} for one chart. The reference line is an experimental model estimate only for the retreat endpoint
    when a model forecast set its rate (D9: HT-1.0 rev. 2 is the default, not ready); every other line is a hypothetical curve, and
    an intervention whose parameters are all untouched starters is labelled as such and never drawn as if measured."""
    out = {REF_LABEL: STYLE_HYPOTHETICAL}
    if endpoint == EQ.RETREAT_ENDPOINT and any(m[0] == EQ.RETREAT_ENDPOINT for m in req.model_reference):
        out[REF_LABEL] = STYLE_EXPERIMENTAL
    for i, r in ok:
        iv = ws.scenario(r.scenario_id).intervention
        keys = [BG.badge_of(x) for p in iv.parameters.values() for x in p.values()] if iv is not None else []
        out[arms[i][0]] = STYLE_STARTER if keys and all(k == "starter" for k in keys) else STYLE_HYPOTHETICAL
    return out


def _period(s, req, endpoint):
    t = Q.timing_for(req)[endpoint]
    start = pd.Timestamp(s.start_date)
    at = {f: start + pd.DateOffset(years=y) for f, y in t.items()}
    if endpoint == EQ.CONC_ENDPOINT:
        return alt.Chart(pd.DataFrame([{"at": at["start_date"], "label": "Event (instantaneous reduction)"}])).mark_rule(
            strokeDash=[2, 2], color="#B6D9CF", opacity=0.7).encode(x="at:T", tooltip=[alt.Tooltip("label:N", title="Event")])
    return alt.Chart(pd.DataFrame([{"start": at["start_date"], "end": at["end_date"], "label": "Intervention in effect"}])
                     ).mark_rect(opacity=0.10, color="#B6D9CF").encode(x="start:T", x2="end:T",
                                                                       tooltip=[alt.Tooltip("label:N", title="Period")])


def _trajectory_tab(S, req, ws, ok, arms, endpoint, rr) -> None:
    s = ws.scenario(ok[0][1].scenario_id)
    unit = ok[0][1].unit
    diff_unit = "points" if endpoint == EQ.COVER_ENDPOINT else unit      # percentage points; short so the metric fits
    what = ""
    if endpoint == EQ.CONC_ENDPOINT:
        md = s.metadata or {}
        what = f" · {md.get('analyte')} in {md.get('matrix')}, {md.get('depth_top'):g}-{md.get('depth_bottom'):g} " \
               f"{md.get('depth_unit')}, {md.get('mass_basis')} basis"
    st.markdown(f"**Hypothetical {EQ.ENDPOINT_LABELS[endpoint].lower()}**{what} · conditional on the assumptions; "
                "not a forecast")
    lf, bf, names = _frames(req, ok, arms, endpoint, rr)
    lf["Status"] = lf["Line"].map(line_status(ws, ok, arms, req, endpoint))
    st.altair_chart(_chart(lf, bf, names, S._axis_title(s, unit), unit, _period(s, req, endpoint)), theme="streamlit",
                    width="stretch")
    st.caption("Line style shows status: solid = experimental model estimate; dashed = hypothetical (your assumption); dotted = "
               "illustrative starter (not evidence). Colour only tells lines apart. No observed points are drawn because this point has "
               "no observations. The pale shading marks when an intervention acts."
               + (" Shaded bands are scenario ranges from varying assumed inputs (status: hypothetical), not prediction intervals."
                  if rr else "") + " Starter values are illustrative, not measured.")
    end = {}
    for line, g in lf.groupby("Line", sort=False):
        end[line] = g.sort_values("seq").iloc[-1]
    m1, m2, m3 = st.columns(3)
    m1.metric("Reference at end", f"{end[REF_LABEL]['value']:.2f} {unit}", border=True)
    first = next((n for n in names[1:] if n in end), None)
    if first is not None and len(arms) == 1:
        m2.metric("Assumed intervention at end", f"{end[first]['value']:.2f} {unit}", border=True)
        m3.metric("Difference at end", f"{end[first]['difference']:+.2f} {diff_unit}", border=True)
    elif first is not None:
        st.dataframe(pd.DataFrame([{"Line": n, f"At end ({unit})": end[n]["value"],
                                    f"Difference from reference ({diff_unit})": end[n]["difference"]}
                                   for n in names[1:] if n in end]),
                     hide_index=True, width="stretch", alt="End-of-horizon value of each treatment line",
                     column_config={f"At end ({unit})": st.column_config.NumberColumn(format="%.3f"),
                                    f"Difference from reference ({diff_unit})": st.column_config.NumberColumn(format="%+.3f")})
    if rr is not None:
        _drivers(rr, endpoint, arms, unit)
    _provenance_caption(ws, ok, arms, req)


def _provenance_caption(ws, ok, arms, req) -> None:
    """V6 S2: where the inputs behind each line came from (badge counts), so a starter-only line is never mistaken for data."""
    s0 = ws.scenario(ok[0][1].scenario_id)
    shared = [BG.badge_of(i) for b in (s0.initial_conditions, s0.reference) for p in b.values() for i in p.values()]
    parts = [f"reference and starting state: {BG.summary_text(shared)[len('Inputs: '):]}"]
    for i, r in ok:
        iv = ws.scenario(r.scenario_id).intervention
        if iv is not None:
            keys = [BG.badge_of(x) for p in iv.parameters.values() for x in p.values()]
            who = arms[i][0] if req.arms else "assumed intervention"
            parts.append(f"{who}: {BG.summary_text(keys)[len('Inputs: '):]}")
    st.caption("Input provenance · " + "; ".join(parts) + ".")


def _drivers(rr, endpoint: str, arms: list, unit: str) -> None:
    from src.shoreline_remediation import ui_scenario_studio as S
    rows = [d for d in rr.drivers if d["endpoint"] == endpoint]
    if not rows:
        return
    st.markdown("**What drives this** (largest change in the end value first; a display order, not a ranking of importance "
                "in reality)")
    st.dataframe(pd.DataFrame([{
        "Input": S.PARAM_TEXT.get(d["param"], (d["param"],))[0].replace("{unit}", unit),
        "Line": REF_LABEL if d["line"] is None else arms[d["line"]][0],
        f"End value change ({unit})": d["change"],
        "Tested": f"{d['low']:g} to {d['high']:g}",
        "End low - high": f"{d['end_low']:.3f} - {d['end_high']:.3f}",
        "Applies to": "all lines" if d["arm"] is None else arms[d["arm"]][0]} for d in rows]),
        hide_index=True, width="stretch", alt="Inputs ranked by how much they move the end value",
        column_config={f"End value change ({unit})": st.column_config.NumberColumn(format="%.3f")})
    bad = [(p, side, why) for p, side, why in rr.not_evaluated if p.endpoint == endpoint]
    for p, side, why in bad:
        st.caption(f":material/warning: Not evaluated: {p.param} at its {side} bound ({why}). Not included in the band.")


def _assumptions(req: Q.QuickRequest, draft: dict) -> None:
    from src.shoreline_remediation import ui_scenario_studio as S
    arm0 = {sid for (arm, _), sid in Q.scenario_map(req).items() if arm == 0}
    rows = [x for x in Q.assumption_rows(draft) if x["scenario_id"] in arm0
            and not (req.arms and x["role"] == "intervention")]
    starters = sum(1 for x in rows if x["starter"])
    # A constant label: a label that changes with the count makes a new element, which collapses under the user.
    with st.expander("Assumptions behind these trajectories", icon=":material/tune:", key="qs_exp_assumptions",
                     on_change="rerun"):
        st.markdown(f"**{starters} of {len(rows)} values are starter values**; the others are yours."
                    + (" Treatment effects are in the effects table above." if req.arms else ""))
        st.caption(f"Starter set {Q.STARTER_SET_ID}: round illustrative values, not measured and not taken from any site "
                   "(not from Bay Jimmy or Grand Bay). Change any value to make it your own; the scenario recalculates.")
        rev = st.session_state.get(OVER_REV, 0)
        by_ep: dict = {}
        for x in rows:
            by_ep.setdefault(x["endpoint"], []).append(x)
        timing = Q.timing_for(req)
        for endpoint, title in TABS:
            if endpoint not in by_ep:
                continue
            st.markdown(f"**{title}**")
            cols = st.columns(2)
            for i, x in enumerate(by_ep[endpoint]):
                label = S.PARAM_TEXT.get(x["param"], (x["param"], ""))[0].replace("{unit}", x["unit"])
                wkey = f"qs_in|{rev}|{endpoint}|{x['role']}|{x['param']}"
                cols[i % 2].number_input(label, value=x["value"], key=wkey, format="%.4g", step=None,
                                         help=S.PARAM_TEXT.get(x["param"], ("", ""))[1] + " " + (x["note"] or ""),
                                         on_change=_set_override, args=(endpoint, x["role"], x["param"], wkey))
                note = "" if x["value"] is not None else f" Missing: {escape(x['missing_reason'] or 'not entered')}"
                cols[i % 2].markdown(UC.origin_badge_html(BG.badge_of(x)) + (f" <small>{note}</small>" if note else ""),
                                     unsafe_allow_html=True)
            tcols = st.columns(len(timing[endpoint]))
            for c, (field, years) in zip(tcols, timing[endpoint].items()):
                tkey = f"qs_t|{rev}|{endpoint}|{field}"
                c.number_input(f"Intervention {TIMING_LABELS[field].lower()}", 0, Q.MAX_HORIZON, value=int(years),
                               step=1, key=tkey, on_change=_set_timing, args=(endpoint, field, tkey),
                               help="Whole years after the scenario start (capped at the horizon).")
        if EQ.CONC_ENDPOINT in by_ep:
            st.caption("Concentration metadata: " + ", ".join(f"{k} {v}" for k, v in Q.CONC_METADATA.items()) + ".")
        st.button("Reset to the starter values", key="qs_reset", icon=":material/restart_alt:", on_click=_reset_overrides,
                  disabled=not (st.session_state.get(OVER) or st.session_state.get(TIMING) or st.session_state.get(EFFECTS)))


def status_section_html(req: Q.QuickRequest, rr) -> str:
    """V6.2 S5: scientific status, source, model version, assumptions and uncertainty (method, level, scope) for the HTML summary.
    Added by this presentation layer after Q.summary_html, so no calculation, input_sha256 or calculation_id is touched."""
    from src.shoreline_remediation import ui_status
    eq = "; ".join(f"{EQ.ENDPOINT_LABELS[ep]}: {Q.equation_for(req, ep)}" for ep, why in Q.applicable_endpoints(req.habitat_key).items()
                   if why is None)
    models = "; ".join(f"{m[3]} ({m[4]})" for m in req.model_reference) or "none: the reference rate is a starter or user value"
    uncertainty = (Q.RANGE_NOTE.format(pct=round(rr.spread * 100)) + " Method: one-at-a-time input range; level: not a probability level; "
                   "validation status: hypothetical; scope: this point, this shoreline type and these assumptions only."
                   if rr is not None else "No assumption range was requested, so no uncertainty band or interval is shown. Nothing here "
                   "is a prediction interval.")
    return ("<h2>Scientific status, source, model version and uncertainty</h2><ul>"
            f"<li><b>Scientific status:</b> {e_(ui_status.status_label('hypothetical'))}. {e_(ui_status.status_meaning('hypothetical'))} "
            "No line is a validated or operational forecast, and starter treatment effects are illustrative, not evidence.</li>"
            f"<li><b>Source:</b> scenario_studio quick view; starter set {e_(Q.STARTER_SET_ID)} (illustrative round values) or the user's "
            "own values, as listed under Assumptions. No observations exist at a clicked point.</li>"
            f"<li><b>Equations and model versions:</b> {e_(eq)}. Models behind a default reference rate: {e_(models)}. HT-1.0 rev. 2, when "
            "used, is an experimental model estimate (failed its readiness gate), used as the default starting assumption.</li>"
            f"<li><b>Uncertainty:</b> {e_(uncertainty)}</li></ul>")


def e_(x) -> str:
    return escape(str(x))


def summary_with_status(req, draft, run, rr, screening: str, status: dict) -> str:
    html = Q.summary_html(req, draft, run, screening=screening, ranges_result=rr, arm_status=status)
    marker = "<h2>Limitations</h2>"
    return html.replace(marker, status_section_html(req, rr) + marker, 1) if marker in html else html


def _actions(req, draft: dict, run, rr, report, rows_by_option: dict) -> None:
    status = {o: f"{r['status']}: {r['reason']}" for o, r in rows_by_option.items()}
    screening = str(getattr(report, "decision_outcome_label", "") or "") if report is not None else ""
    with st.container(horizontal=True):
        st.download_button("Download summary (HTML)",
                           summary_with_status(req, draft, run, rr, screening, status),
                           file_name="quick_scenario_summary.html", mime="text/html", key="qs_dl_html",
                           icon=":material/description:", on_click="ignore")
        st.download_button("Download workspace (JSON)", ED.dumps(draft), file_name="quick_scenario_workspace.json",
                           mime="application/json", key="qs_dl_ws", icon=":material/download:", on_click="ignore")
        st.download_button("Download trajectories (CSV)", RT.run_csv_text(run), file_name="quick_scenario_results.csv",
                           mime="text/csv", key="qs_dl_csv", icon=":material/download:", on_click="ignore")
    st.caption("The workspace file replays with `python -m src.shoreline_remediation.scenario_studio run` and gives the same "
               "rows.")
