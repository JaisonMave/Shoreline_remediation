"""Scenario Studio page (Stage S3): hypothetical multi-point shoreline retreat scenarios. Presentation and session state only.

Data flow: one draft workspace dict in st.session_state[DRAFT] -> scenario_studio.editor (edits, validation, guidance) ->
scenario_studio.retreat.run (the only calculation) -> charts, tables and downloads. No calculation happens here, the Evidence
Assessment pathway is never called, and no evidence is needed to calculate.

State rules:
- Widget keys are built from a workspace generation counter and stable IDs (key()). Replacing the workspace (demonstration,
  new location, import) increments the generation, so no widget value can leak into the new workspace. Deleting a point
  purges its keys.
- Results are stored with the input identity (input_sha256) and the exact workspace JSON they were calculated from. When the
  current draft's identity differs, the results are reported as out of date and not drawn until recalculated. Renaming does not
  change the identity; display names are always joined from the current draft.
- Imports are transactional: the file is validated first and the current workspace is replaced only on success.
- S6: the optional analysis (sensitivity ranges, comparisons, weighted summaries) is a separate draft dict in
  st.session_state[ANALYSIS], validated by scenario_studio.analysis. Sensitivity results are stored with their sensitivity
  identity, which covers the varied scenarios' central inputs and every active bound, so editing either marks them out of
  date. A prepared report is a frozen snapshot with its own identities; later edits never change it.
"""
from __future__ import annotations

import datetime as dt
import json

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from src.shoreline_remediation import ui_components as C, ui_nav, ui_theme as T
from src.shoreline_remediation.scenario_studio import (analysis as AN, badges as BG, compare as CP, editor as ED,
                                                       equations as EQ, evidence as EV, replay as RY, report as RP,
                                                       retreat as RT, screening as SC, sensitivity as SE, workspace as WS)

DRAFT, GEN, POINT, SCEN, RESULT, FLASH, MAP_LAST, REV = ("ss_draft", "ss_gen", "ss_point", "ss_scenario", "ss_result",
                                                         "ss_flash", "ss_map_last", "ss_rev")
ANALYSIS, SENS, REPORT, ANEXT = "ss_analysis", "ss_sens", "ss_report", "ss_an_next"          # S6
MODE = "ss_mode"                                                                              # S8
MODE_LABELS = {"quick": "Quick scenario: click the map", "workspace": "Workspace editor (multi-point, advanced)"}
STATE_KEYS = (DRAFT, GEN, POINT, SCEN, RESULT, FLASH, MAP_LAST, REV, ANALYSIS, SENS, REPORT, ANEXT, MODE)
TEAL, BLUE, HIGHLIGHT = T.PALETTE["teal"], T.PALETTE["blue"], T.PALETTE["highlight"]
HABITATS = {"salt_marsh": "Salt marsh (ESI 10A)", "mangrove": "Mangrove (ESI 10D)", "tidal_flat": "Tidal flat (ESI 9A)",
            "sand_beach": "Fine-medium sand beach (ESI 3A)", "coarse_sand_beach": "Coarse sand beach (ESI 4)",
            "mixed_sediment": "Mixed sand and gravel (ESI 5)", "gravel_beach": "Gravel beach (ESI 6A)",
            "rocky_shore": "Exposed rocky shore (ESI 1A)", "sheltered_rocky_shore": "Sheltered rocky shore (ESI 8A)"}
ORIGIN_LABELS = {"user_assumption": "User assumption", "evidence_adopted": "Adopted from cited evidence",
                 "demonstration_fixture": "Demonstration value (synthetic)", "observed": "Observed at this station",
                 "derived": "Derived from cited observations"}
DESIGNATION_LABELS = {"hypothetical": "Hypothetical point (not a sampling station)",
                      "study_context": "Study-context point (not a sampling station)",
                      "observed_station": "Observed station (from its source record)"}
CADENCE_LABELS = {"monthly": "Monthly", "quarterly": "Quarterly", "annual": "Annual"}
ARM_LABELS = {RT.REFERENCE_ARM: WS.REFERENCE_LABEL, RT.INTERVENTION_ARM: "Assumed intervention"}
STATUS_LABELS = {"calculated": "Calculated", "missing_inputs": "Missing inputs", "endpoint_not_implemented": "Endpoint not implemented",
                 "unknown_scenario": "Unknown scenario", "calculation_error": "Calculation error",
                 "domain_error": "Outside the equation's domain"}
PARAM_TEXT = {
    "initial_cumulative_retreat": ("Initial shoreline offset (m)",
                                   "Cumulative landward retreat of this point's own reference line on the start date. "
                                   "Usually 0: the trajectory is measured from where the shoreline is on that date."),
    "retreat_rate": ("Reference retreat rate (m/yr)",
                     "Constant rate of the user-defined no-intervention reference. Positive = landward retreat; "
                     "negative = assumed seaward advance."),
    "rate_change": ("Assumed rate change during the intervention (m/yr)",
                    "Signed change to the reference rate while the intervention is in effect. Negative = slower retreat. "
                    "This is your assumption, not a measured treatment effect. 0 draws identical arms."),
    "background_rate": ("Long-run retreat rate (m/yr)",
                        "Retreat rate the reference settles to once the extra early retreat has faded. Positive = landward."),
    "excess_rate": ("Extra retreat rate at the start (m/yr)",
                    "Additional retreat rate on the start date (for example faster erosion just after oiling). It halves "
                    "every half-life; 0 gives a constant rate."),
    "excess_half_life": ("Half-life of the extra retreat (years)", "Time for the extra retreat rate to halve. Above 0."),
    "target_cover": ("Target vegetation cover (%)", "Cover the reference recovers towards; above the initial cover."),
    "recovery_rate": ("Recovery rate (per year)",
                      "Logistic rate of the reference: larger is faster. 0 means no recovery."),
    "recovery_rate_change": ("Assumed recovery-rate change during the intervention (per year)",
                             "Signed change to the recovery rate while the intervention acts. Positive = faster recovery. "
                             "This is your assumption, not a measured effect."),
    "initial_cover": ("Initial vegetation cover (%)", "Total vegetation cover on the start date, 0-100 % of ground area."),
    "peak_change": ("Assumed peak change (percentage points)",
                    "Signed change at the peak date in percentage points: 40 % + 10 points = 50 % (not 44 %). It rises from "
                    "the effect start, falls back to 0 at the effect end, and is your assumption, not a measured effect."),
    "initial_concentration": ("Initial concentration ({unit})",
                              "Concentration of the stated analyte, matrix, depth and mass basis on the start date."),
    "background": ("Background concentration ({unit})",
                   "The level the reference approaches. 0 <= background <= initial concentration."),
    "half_life": ("Half-life of the excess above background (years)",
                  "Time for the excess to halve under the reference. Must be greater than 0: choose 'No decay' in the "
                  "scenario settings instead of entering 0."),
    "reduction_fraction": ("Assumed reduction of the excess (fraction 0-1)",
                           "Fraction of the excess above background removed instantly on the event date: 0 = none, 1 = down "
                           "to background. Your assumption, not a demonstrated treatment effect."),
}
ENDPOINT_TEXT = {
    EQ.RETREAT_DECAY_EQUATION: ("The reference retreats at a long-run rate plus an extra early rate that halves every "
                                "half-life, so it is fast at first and then slows. The intervention adds your assumed rate "
                                "change while it acts. An assumed curve shape, not fitted to this point."),
    EQ.COVER_LOGISTIC_EQUATION: ("The reference recovers along a logistic curve from the initial cover towards the target. "
                                 "The intervention changes the recovery rate while it acts. An assumed curve shape, not a "
                                 "fitted or validated recovery model."),
    EQ.COVER_ENDPOINT: ("The reference holds the initial cover. The intervention adds your assumed change, rising linearly to "
                        "the peak and falling back to 0 at the effect end, so the curves rejoin: an assumed temporary effect, "
                        "not persistent recovery. Cover must stay within 0-100 % at every date; nothing is clipped."),
    EQ.CONC_ENDPOINT: ("The reference approaches the background with the stated half-life (or holds, with no decay). On the "
                       "event date your assumed fraction of the excess above background is removed at once and the same "
                       "law continues. Concentration only: not degradation, destruction, mass removal or recovery."),
}
NEW_ENDPOINTS = (EQ.RETREAT_ENDPOINT, EQ.COVER_ENDPOINT, EQ.CONC_ENDPOINT)
META_LABELS = {"analyte": "Analyte or defined analyte sum", "matrix": "Soil matrix", "depth_top": "Depth interval top",
               "depth_bottom": "Depth interval bottom", "depth_unit": "Depth unit", "mass_basis": "Mass basis",
               "concentration_unit": "Concentration unit", "decay": "Reference decay assumption"}
SIGN_TEXT = ("Positive values mean landward retreat. A negative rate means an assumed seaward advance. The intervention "
             "adds your assumed rate change only between its start and end dates; the accumulated difference stays after it "
             "ends and the reference rate resumes. The output interval only changes which dates are listed, not the values.")
DATE_MIN, DATE_MAX = WS.MIN_DATE, WS.MAX_DATE


# ---------------------------------------------------------------------------------------------------------------------
# State helpers

def key(*parts) -> str:
    return "ss" + str(st.session_state.get(GEN, 0)) + "|" + "|".join(str(p) for p in parts)


def _draft() -> dict | None:
    return st.session_state.get(DRAFT)


def _replace(draft: dict, message: str, analysis: dict | None = None) -> None:
    """Make `draft` the active workspace (with its analysis, or an empty one). Clears results, sensitivity results, any
    prepared report and every widget of the previous workspace."""
    old = str(st.session_state.get(GEN, 0))
    for k in [k for k in st.session_state if isinstance(k, str) and k.startswith("ss" + old + "|")]:
        del st.session_state[k]
    st.session_state[GEN] = st.session_state.get(GEN, 0) + 1
    st.session_state[DRAFT] = draft
    st.session_state[RESULT] = None
    st.session_state[MAP_LAST] = None
    st.session_state[REV] = {}
    st.session_state[ANALYSIS] = analysis if analysis is not None else AN.empty(draft.get("workspace_id", ""))
    st.session_state[SENS] = None
    st.session_state[REPORT] = None
    st.session_state[ANEXT] = 1
    pids, sids = ED.point_ids(draft), ED.scenario_ids(draft)
    st.session_state[POINT] = pids[0] if pids else None
    st.session_state[SCEN] = sids[0] if sids else None
    st.session_state[FLASH] = ("success", message)


def _purge(fragment: str) -> None:
    for k in [k for k in st.session_state if isinstance(k, str) and k.startswith("ss") and f"|{fragment}|" in k + "|"]:
        del st.session_state[k]


def _flash() -> None:
    msg = st.session_state.pop(FLASH, None)
    if not msg:
        return
    kind, text = msg
    if kind == "success":
        st.success(text, icon=":material/check_circle:")
    else:
        st.error(text, icon=":material/error:")


# ---------------------------------------------------------------------------------------------------------------------
# Callbacks (run before the rerun; they edit the draft through scenario_studio.editor)

def _open_demo() -> None:
    _replace(ED.grand_bay_demo(), "Opened the Grand Bay demonstration. Its three points and all values are synthetic and "
                                  "labelled as demonstration values.")


def _create_custom() -> None:
    name = st.session_state.get("ss_new_name", "") or ""
    lat, lon = st.session_state.get("ss_new_lat"), st.session_state.get("ss_new_lon")
    if lat is None or lon is None:
        st.session_state[FLASH] = ("error", "Enter the latitude and longitude of the location before creating it.")
        return
    _replace(ED.blank(name, float(lat), float(lon)), "Created a custom location with no points, observations or evidence. "
                                                     "Add a first point to begin.")


def _open_study() -> None:
    sid = st.session_state.get("ss_study_pick")
    if not sid:
        st.session_state[FLASH] = ("error", "Choose a study location first.")
        return
    _open_study_draft(sid)


def _open_study_draft(sid: str) -> bool:
    try:
        draft = ED.study_workspace(sid)
    except KeyError as exc:
        st.session_state[FLASH] = ("error", f"That study location is not in the catalogue ({exc}).")
        return False
    _replace(draft, f"Opened a workspace at {draft['location']['name']}. It has no points or values yet; add points and "
                    "enter assumptions. Evidence for this location is optional.")
    return True


def open_study_location(study_id: str) -> None:
    """Callback from the Study & benchmark locations mode (V6 Session 1): open a workspace at a catalogued study location and
    switch the map page to Scenario Studio's workspace editor. The location point is the study-area marker, never a station."""
    if _open_study_draft(study_id):
        st.session_state[MODE] = "workspace"
    ui_nav.go("studio")                                    # the page alias: Map & Studio page in Scenario Studio mode


def _import_workspace() -> None:
    f = st.session_state.get("ss_import_file")
    if f is None:
        st.session_state[FLASH] = ("error", "Choose a workspace JSON file first.")
        return
    try:
        imp = AN.parse_text(f.getvalue())                  # a workspace, a workspace export or an analysis export (S6)
    except (WS.WorkspaceError, AN.AnalysisError) as exc:
        st.session_state[FLASH] = ("error", "The file was not imported, and the current workspace is unchanged. "
                                            + _problem_text(exc.problems))
        return
    draft = ED.import_text(WS.dumps(imp.workspace))
    a = imp.analysis
    extra = (f" Its analysis has {len(a.ranges)} range(s), {len(a.comparisons)} comparison(s) and {len(a.aggregations)} "
             "weighted summary(ies); run them again to see results." if a.ranges or a.comparisons or a.aggregations else "")
    if imp.identity_matches is False:
        extra += " The recorded identities differ from the content: it was edited after export."
    _replace(draft, f"Imported '{draft.get('title')}'. Recalculate to see its results." + extra, AN.to_dict(a))


def _set(fn, *args, widget: str | None = None, cast=None):
    def cb():
        value = st.session_state.get(widget) if widget else None
        fn(_draft(), *args, cast(value) if cast and value is not None else value)
    return cb


def _add_point() -> None:
    d = _draft()
    lat, lon = st.session_state.get(key("add_lat")), st.session_state.get(key("add_lon"))
    if lat is None or lon is None:
        st.session_state[FLASH] = ("error", "Enter the new point's latitude and longitude.")
        return
    pid = ED.add_point(d, st.session_state.get(key("add_name"), "") or "", float(lat), float(lon),
                       st.session_state.get(key("add_habitat"), "salt_marsh"))
    st.session_state[POINT] = pid
    for k in ("add_name", "add_lat", "add_lon"):
        st.session_state.pop(key(k), None)
    st.session_state[FLASH] = ("success", f"Added point {pid}. Its inputs are not entered yet in every scenario.")


def _remove_point(pid: str) -> None:
    d = _draft()
    name = (ED.point(d, pid) or {}).get("name", pid)
    affected = ED.remove_point(d, pid)
    _purge(pid)
    pids = ED.point_ids(d)
    st.session_state[POINT] = pids[0] if pids else None
    st.session_state[FLASH] = ("success", f"Removed '{name}' ({pid})" + (
        f" and its inputs from scenario(s) {', '.join(affected)}." if affected else "."))


def ikey(sid, role, pid, param, part) -> str:
    """Widget key of one input field. It carries the input's and its scenario's revisions, so a programmatic change
    (adoption, clearing, an origin change, an endpoint or unit change) creates a fresh widget in the browser instead of
    letting the browser re-send its old value."""
    revs = st.session_state.get(REV, {})
    rs, ri = revs.get(f"sc|{sid}", 0), revs.get(f"in|{sid}|{role}|{pid}|{param}", 0)
    return key("in", sid, role, pid, param, part) + (f"~{rs}.{ri}" if rs or ri else "")


def skey(sid, *parts) -> str:
    """Widget key of a scenario-level field, with the scenario's revision (see ikey)."""
    rs = st.session_state.get(REV, {}).get(f"sc|{sid}", 0)
    return key("sc", sid, *parts) + (f"~{rs}" if rs else "")


def pkey(pid, part) -> str:
    r = st.session_state.get(REV, {}).get(f"pt|{pid}", 0)
    return key("pt", pid, part) + (f"~{r}" if r else "")


def _bump(name: str) -> None:
    revs = st.session_state.setdefault(REV, {})
    revs[name] = revs.get(name, 0) + 1


def _refresh_input(sid, role, pid, param) -> None:
    """The draft value or origin of this input changed outside its own widgets: redraw all of its widgets."""
    _bump(f"in|{sid}|{role}|{pid}|{param}")


def _clear_input(sid, role, pid, param) -> None:
    ED.set_input(_draft(), sid, role, pid, param, value=None)
    _refresh_input(sid, role, pid, param)


def _set_value(sid, role, pid, param) -> None:
    v = st.session_state.get(ikey(sid, role, pid, param, "value"))
    before = dict(ED.get_input(_draft(), sid, role, pid, param) or {})
    ED.set_input(_draft(), sid, role, pid, param, value=None if v is None else float(v))
    if (ED.get_input(_draft(), sid, role, pid, param) or {}).get("origin") != before.get("origin"):
        _refresh_input(sid, role, pid, param)                  # an edited adopted value changes its origin label


def _set_origin(sid, role, pid, param) -> None:
    ED.set_input(_draft(), sid, role, pid, param, origin=st.session_state.get(ikey(sid, role, pid, param, "origin")))
    _refresh_input(sid, role, pid, param)


def _set_source(sid, role, pid, param) -> None:
    ED.set_input(_draft(), sid, role, pid, param, source_ref=st.session_state.get(ikey(sid, role, pid, param, "src")) or "")


def _set_reason(sid, role, pid, param) -> None:
    reason = (st.session_state.get(ikey(sid, role, pid, param, "reason")) or "").strip() or ED.NOT_ENTERED
    ED.set_input(_draft(), sid, role, pid, param, missing_reason=reason)


def _select_scenario_points(sid: str) -> None:
    d = _draft()
    wanted = set(st.session_state.get(skey(sid, "points")) or [])
    for pid in ED.point_ids(d):
        ED.select_point(d, sid, pid, pid in wanted)


def _toggle_intervention(sid: str) -> None:
    ED.set_intervention(_draft(), sid, bool(st.session_state.get(skey(sid, "iv_on"))))
    _bump(f"sc|{sid}")


def _change_endpoint(sid: str) -> None:
    endpoint = st.session_state.get(key("sc_ep_new", sid))
    if not endpoint:
        st.session_state[FLASH] = ("error", "Choose the endpoint to switch to.")
        return
    ED.set_endpoint(_draft(), sid, endpoint)
    _bump(f"sc|{sid}")
    st.session_state[FLASH] = ("success", f"Scenario {sid} now uses {EQ.ENDPOINT_LABELS[endpoint].lower()}. Its inputs start "
                                          "as not entered: no value was carried over from the previous endpoint.")


def _change_shape(sid: str) -> None:
    """V6 S2: switch the curve shape (equation version) of the same endpoint, keeping compatible inputs only if asked."""
    equation = st.session_state.get(key("sc_eq_new", sid))
    if not equation:
        st.session_state[FLASH] = ("error", "Choose the curve shape to switch to.")
        return
    keep = bool(st.session_state.get(key("sc_eq_keep", sid)))
    kept = ED.set_equation(_draft(), sid, equation, keep_compatible=keep)
    _bump(f"sc|{sid}")
    what = (f"kept {len(kept)} compatible input{'s' if len(kept) != 1 else ''} (same name and unit): "
            + ", ".join(PARAM_TEXT.get(p, (p,))[0].split(" (")[0] for _, p in kept) if kept
            else "no input was kept")
    st.session_state[FLASH] = ("success", f"Scenario {sid} now uses the curve shape "
                                          f"'{EQ.EQUATION_LABELS.get(equation, equation)}' ({equation}); {what}. "
                                          "Every other input starts as not entered.")


def _set_technique(sid: str) -> None:
    ED.set_technique(_draft(), sid, st.session_state.get(skey(sid, "iv_tech")) or None)


def _screening_notice(a: dict) -> None:
    """Read-only Evidence Assessment annotation. Excluded is an error, harm or partial exclusion a warning: never permissive."""
    head = f"**Evidence Assessment screening: {a['state_label']}.** "
    if a["state"] in ("excluded", "excluded_some"):
        st.error(head + a["message"], icon=":material/block:")
    elif a["state"] == "harm_flagged":
        st.warning(head + a["message"], icon=":material/warning:")
    elif a["state"] in ("not_mapped", "not_screened"):
        st.warning(head + a["message"], icon=":material/help:")
    else:
        st.info(head + a["message"], icon=":material/info:")
    for h in a.get("habitats", []):
        for r in h.get("reasons", [])[:4]:
            st.caption(f"ESI {h['esi']} · {r['kind'].replace('_', ' ')} ({r['rule_id']}): {r['detail']} "
                       f"[{r['combinations']} of {h['combinations']} combinations]")
    st.caption(SC.CAVEAT)


def _set_meta(sid: str, field: str) -> None:
    v = st.session_state.get(skey(sid, "md", field))
    if isinstance(v, str):
        v = v.strip()
    ED.set_metadata(_draft(), sid, field, v)
    if field in ("concentration_unit", "decay"):
        _bump(f"sc|{sid}")                                  # inputs were cleared, added or removed


def _add_scenario(copy: bool) -> None:
    d = _draft()
    current = st.session_state.get(SCEN)
    base = ED.scenario(d, current) if copy and current else None
    name = f"{base['name']} (variant)" if base else f"Scenario {len(ED.scenario_ids(d)) + 1}"
    sid = ED.add_scenario(d, name, copy_from=current if base else None,
                          endpoint=st.session_state.get(key("sc_new_ep")) or EQ.RETREAT_ENDPOINT)
    st.session_state[SCEN] = sid
    st.session_state[FLASH] = ("success", f"Added scenario {sid}" + (" as an editable copy of the current assumptions."
                                                                      if base else " with inputs not entered yet."))


def _remove_scenario(sid: str) -> None:
    d = _draft()
    ED.remove_scenario(d, sid)
    _purge(sid)
    sids = ED.scenario_ids(d)
    st.session_state[SCEN] = sids[0] if sids else None


def _calculate() -> None:
    ws, problems = ED.check(_draft())
    if ws is None:
        st.session_state[FLASH] = ("error", "Nothing was calculated. " + _problem_text(problems))
        return
    run = RT.run(ws)
    st.session_state[RESULT] = {"input_sha256": WS.input_identity(ws)["input_sha256"], "workspace_text": WS.dumps(ws),
                                "run": run, "record": RT.result_record(run), "csv": RT.run_csv_text(run)}


def _set_mode(mode: str) -> None:
    """Switch between the quick view and the workspace editor (callback: runs before the selector is drawn again)."""
    st.session_state[MODE] = mode


def _problem_text(problems: list, limit: int = 8) -> str:
    shown = "; ".join(f"{p}: {m}" for p, m in problems[:limit])
    more = f" (and {len(problems) - limit} more)" if len(problems) > limit else ""
    return f"Fix these first: {shown}{more}."


# ---------------------------------------------------------------------------------------------------------------------
# Page

def render_studio(on_navigate) -> None:
    d = _draft()
    C.section_header("Scenario Studio", kicker="Hypothetical scenarios", anchor="studio",
                     description=("Create hypothetical shoreline futures at several points: your own initial conditions, "
                                  "retreat-rate assumptions and one assumed intervention per scenario. Evidence is optional."))
    st.info("Every number on this page is a hypothetical calculation that holds only if your stated assumptions hold. "
            "It is not an observation, a forecast, a validated prediction or a treatment recommendation.",
            icon=":material/science:", title="Hypothetical scenario workspace")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button("Open Evidence Assessment", key="ss_nav_assessment", on_click=on_navigate, args=("site",),
                  icon=":material/fact_check:", help="Evidence-led screening and scoped recommendations (a separate workflow)")
        st.caption("Evidence Assessment is a separate workflow with its own screening and scope. Nothing here changes it.")
    st.session_state.setdefault(MODE, "quick")
    st.segmented_control("View", list(MODE_LABELS), key=MODE, format_func=MODE_LABELS.get, required=True,
                         label_visibility="collapsed")
    _flash()
    if st.session_state.get(MODE) == "quick":
        from src.shoreline_remediation import ui_scenario_quick
        ui_scenario_quick.render_quick(_set_mode, on_navigate)
        return
    if d is None:
        _start_panel(expanded=True)
        return
    # Keyed, state-tracking expanders where a widget inside causes a rerun (file upload, selections): otherwise the section can
    # collapse under the user (found in the S6/S7 browser checks).
    with st.expander("Start another workspace", icon=":material/add_circle:", key="ss_exp_start", on_change="rerun"):
        _start_panel(expanded=False)
    _location_panel(d)
    left, right = st.columns([5, 6], gap="large")
    with left:
        pid = _points_panel(d)
    with right:
        _point_detail(d, pid)
    _scenario_panel(d)
    _evidence_panel(d)
    _results_panel(d)
    from src.shoreline_remediation import ui_scenario_bundle
    ui_scenario_bundle.editor_panel(d)                     # V6 S7: three outcomes side by side
    _analysis_panel(d)
    _save_panel(d)


def _start_panel(expanded: bool) -> None:
    if expanded:
        st.subheader("Start a workspace")
    a, s = st.columns(2, gap="medium")
    b, c = st.columns(2, gap="medium")
    with a.container(border=True):
        st.markdown("**Grand Bay demonstration**")
        st.caption("Three hypothetical points near the Grand Bay study area with synthetic, labelled values. They are not "
                   "measured stations and the rates are not Grand Bay measurements.")
        st.button("Open the demonstration", key="ss_open_demo", on_click=_open_demo, icon=":material/play_circle:",
                  type="primary", width="stretch")
    with s.container(border=True):
        st.markdown("**Study location**")
        locs = ED.study_locations()
        st.selectbox("Catalogued study location", list(locs), index=None, placeholder="Choose a study location",
                     format_func=lambda x: f"{locs[x][0]} ({locs[x][3]})", key="ss_study_pick")
        st.button("Open at this study location", key="ss_open_study", on_click=_open_study, icon=":material/location_on:",
                  width="stretch")
        st.caption("Starts with no points or values. The location point is the catalogued study-area marker, not a "
                   "station. Evidence for the location is shown for inspection; Grand Bay and Bay Jimmy records can be "
                   "adopted deliberately.")
    with b.container(border=True):
        st.markdown("**New custom location**")
        with st.form("ss_new_form", border=False):
            st.text_input("Location name", key="ss_new_name", placeholder="For example: North shore marsh")
            st.number_input("Latitude (WGS84, degrees)", min_value=-90.0, max_value=90.0, value=None, format="%.5f",
                            key="ss_new_lat")
            st.number_input("Longitude (WGS84, degrees)", min_value=-180.0, max_value=180.0, value=None, format="%.5f",
                            key="ss_new_lon")
            st.form_submit_button("Create custom location", on_click=_create_custom, icon=":material/add_location_alt:",
                                  width="stretch")
        st.caption("Starts empty: no points, observations, evidence or default values.")
    with c.container(border=True):
        st.markdown("**Import a workspace**")
        st.file_uploader("Workspace JSON", type=["json"], key="ss_import_file",
                         max_upload_size=max(1, WS.MAX_IMPORT_BYTES // 1_000_000))
        st.button("Validate and import", key="ss_import_btn", on_click=_import_workspace, icon=":material/upload_file:",
                  width="stretch")
        st.caption(f"Validated before anything is replaced (limit {WS.MAX_IMPORT_BYTES:,} bytes, {WS.MAX_POINTS} points). "
                   "An invalid file leaves the current workspace unchanged.")


def _location_panel(d: dict) -> None:
    loc = d["location"]
    with st.container(border=True):
        top = st.columns([3, 2], vertical_alignment="bottom")
        top[0].text_input("Workspace title", value=d.get("title", ""), key=key("title"),
                          on_change=_set(ED.set_location_field, "title", widget=key("title")))
        top[1].text_input("Location name", value=loc.get("name", ""), key=key("loc_name"),
                          on_change=_set(ED.set_location_field, "name", widget=key("loc_name")))
        origin = ("Existing study location: " + loc.get("study_ref", "") if loc.get("origin") == "existing_study"
                  else "Custom location (outside the study catalogue)")
        kind = ("study-area point from the catalogue, not a sampling station" if loc["context"]["kind"] == "study_area_centroid"
                else "reference point you entered")
        chips = [origin, f"Location point {loc['context']['lat']:.4f}, {loc['context']['lon']:.4f} ({kind})",
                 f"Workspace ID {d.get('workspace_id')}"]
        if d.get("demonstration"):
            chips.insert(0, "Demonstration: synthetic values")
        st.caption(" · ".join(chips))
        with st.expander("Evidence for this location", icon=":material/menu_book:"):
            refs = d.get("evidence_refs") or []
            if loc.get("origin") == "existing_study":
                st.markdown(f"Research context is held for **{loc.get('study_ref')}**. Inspect it in the 'Evidence "
                            "(optional)' section below. Nothing is adopted automatically: a value enters this workspace "
                            "only when you choose a record and press Adopt.")
            else:
                st.markdown("No evidence is linked to this custom location, and none is needed for a hypothetical "
                            "calculation. Missing evidence never blocks the arithmetic.")
            if refs:
                st.dataframe(pd.DataFrame([{"Reference ID": r["ref_id"], "Kind": r["kind"], "Target": r.get("target", ""),
                                            "Citation": r.get("citation", "")} for r in refs]),
                             hide_index=True, alt="Evidence references recorded in this workspace")
                st.caption("Source references are stored as text and are never fetched or opened.")


# ---- points ------------------------------------------------------------------------------------------------------

def _points_panel(d: dict) -> str | None:
    st.subheader("Shoreline points")
    pts = d.get("points", [])
    picked = _map(d)
    if picked and picked != st.session_state.get(MAP_LAST):
        st.session_state[MAP_LAST] = picked
        if picked in ED.point_ids(d) and picked != st.session_state.get(POINT):
            st.session_state[POINT] = picked
            st.rerun()                              # redraw so the map highlight and the list agree with the new selection
    pids = ED.point_ids(d)
    if st.session_state.get(POINT) not in pids:
        st.session_state[POINT] = pids[0] if pids else None
    if pids:
        sel = key("point_select")
        st.session_state[sel] = st.session_state[POINT]
        names = {p["point_id"]: p.get("name") or p["point_id"] for p in pts}
        st.selectbox("Selected point", pids, key=sel, format_func=lambda p: f"{names.get(p, p)} ({p})",
                     on_change=lambda: st.session_state.__setitem__(POINT, st.session_state[sel]),
                     help="Choose a point here or click it on the map.")
        st.dataframe(pd.DataFrame([{"Point": p.get("name"), "ID": p["point_id"], "Habitat": HABITATS.get(p["habitat"], p["habitat"]),
                                    "Lat": p["lat"], "Lon": p["lon"], "Type": p["designation"]} for p in pts]),
                     hide_index=True, alt="List of shoreline points in this workspace",
                     column_config={"Lat": st.column_config.NumberColumn(format="%.4f"),
                                    "Lon": st.column_config.NumberColumn(format="%.4f")})
    else:
        st.info("No points yet. Add a first shoreline point below.", icon=":material/add_location:")
    with st.expander("Add a point", expanded=not pids, icon=":material/add_location_alt:", key=key("exp_add_point"),
                     on_change="rerun"):                 # keyed: typing into it must not collapse it (S7 browser check)
        st.text_input("New point name", key=key("add_name"), placeholder="For example: East edge")
        c1, c2 = st.columns(2)
        ctx = d["location"]["context"]
        c1.number_input("New point latitude (WGS84)", min_value=-90.0, max_value=90.0, value=None, format="%.5f",
                        key=key("add_lat"), placeholder=f"near {ctx['lat']:.4f}")
        c2.number_input("New point longitude (WGS84)", min_value=-180.0, max_value=180.0, value=None, format="%.5f",
                        key=key("add_lon"), placeholder=f"near {ctx['lon']:.4f}")
        st.selectbox("New point habitat", list(HABITATS), format_func=HABITATS.get, key=key("add_habitat"))
        st.button("Add point", key=key("add_btn"), on_click=_add_point, icon=":material/add:")
        st.caption("New points are hypothetical and placed by you. Their inputs start as 'not entered yet' in every scenario.")
    return st.session_state.get(POINT)


def _map(d: dict) -> str | None:
    pts = [p for p in d.get("points", []) if isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lon"), (int, float))]
    ctx = d["location"]["context"]
    sel = st.session_state.get(POINT)
    frame = pd.DataFrame([{"point_id": p["point_id"], "name": p.get("name") or p["point_id"], "lat": p["lat"], "lon": p["lon"],
                           "kind": DESIGNATION_LABELS.get(p["designation"], p["designation"]),
                           "color": [40, 184, 165] if p["point_id"] == sel else [78, 155, 232]} for p in pts],
                         columns=["point_id", "name", "lat", "lon", "kind", "color"])
    lats = list(frame.lat) or [ctx["lat"]]
    lons = list(frame.lon) or [ctx["lon"]]
    span = max(max(lats) - min(lats), max(lons) - min(lons), 0.005)
    zoom = 13 if span < 0.02 else 11 if span < 0.1 else 9 if span < 0.6 else 6 if span < 5 else 3
    context = pd.DataFrame([{"lat": ctx["lat"], "lon": ctx["lon"], "name": d["location"]["name"],
                             "kind": "Location point (not a sampling station)", "point_id": ""}])
    layers = [pdk.Layer("ScatterplotLayer", context, id="context", get_position="[lon, lat]", get_fill_color=[182, 217, 207, 90],
                        get_radius=60, radius_min_pixels=5, pickable=False)]
    if not frame.empty:
        layers.append(pdk.Layer("ScatterplotLayer", frame, id="points", get_position="[lon, lat]", get_fill_color="color",
                                get_radius=40, radius_min_pixels=8, pickable=True, stroked=True, get_line_color=[244, 247, 250],
                                line_width_min_pixels=1))
        layers.append(pdk.Layer("TextLayer", frame, id="labels", get_position="[lon, lat]", get_text="name", get_size=13,
                                get_color=[244, 247, 250], get_pixel_offset=[0, -18]))
    deck = pdk.Deck(layers=layers, map_style="dark", tooltip={"text": "{name}\n{point_id}\n{kind}"},
                    initial_view_state=pdk.ViewState(latitude=(max(lats) + min(lats)) / 2, longitude=(max(lons) + min(lons)) / 2,
                                                     zoom=zoom))
    try:
        event = st.pydeck_chart(deck, on_select="rerun", selection_mode="single-object", key=key("map", sel or "none"), height=340,
                                alt="Map of the hypothetical shoreline points in this workspace")
    except Exception:
        st.caption("The map could not be drawn; use the point list.")
        return None
    st.caption("Blue: points · teal: selected · pale: the location's reference point. Click a point to select it.")
    try:
        for o in (event.selection.objects.get("points") or []):
            if isinstance(o, dict) and o.get("point_id"):
                return str(o["point_id"])
    except Exception:
        return None
    return None


def _point_detail(d: dict, pid: str | None) -> None:
    st.subheader("Point details")
    p = ED.point(d, pid) if pid else None
    if p is None:
        st.caption("Select or add a point to see and edit its details.")
        return
    with st.container(border=True):
        st.text_input("Point name", value=p.get("name", ""), key=key("pt", pid, "name"),
                      on_change=_set(ED.rename_point, pid, widget=key("pt", pid, "name")),
                      help="Renaming never changes the point ID, results or exports.")
        c1, c2 = st.columns(2)
        c1.number_input("Latitude (WGS84)", min_value=-90.0, max_value=90.0, value=float(p["lat"]), format="%.5f",
                        key=pkey(pid, "lat"),
                        on_change=lambda: ED.move_point(_draft(), pid, st.session_state[pkey(pid, "lat")], p["lon"]))
        c2.number_input("Longitude (WGS84)", min_value=-180.0, max_value=180.0, value=float(p["lon"]), format="%.5f",
                        key=pkey(pid, "lon"),
                        on_change=lambda: ED.move_point(_draft(), pid, p["lat"], st.session_state[pkey(pid, "lon")]))
        options = list(HABITATS) + ([p["habitat"]] if p["habitat"] not in HABITATS else [])
        st.selectbox("Habitat", options, index=options.index(p["habitat"]), format_func=lambda h: HABITATS.get(h, h),
                     key=key("pt", pid, "habitat"), on_change=_set(ED.set_habitat, pid, widget=key("pt", pid, "habitat")))
        prov = p.get("coordinate_provenance", {})
        st.caption(f"ID **{pid}** · {DESIGNATION_LABELS.get(p['designation'], p['designation'])} · coordinates: "
                   f"{prov.get('method', '').replace('_', ' ')}" + (f" (source {prov['source_ref']})" if prov.get("source_ref") else "")
                   + (f" · station {p['station_id']}" if p.get("station_id") else ""))
        if p["designation"] != "observed_station":
            st.caption("This point has no local observations. Observed-station status comes only from a station record, "
                       "never from a setting here.")
        with st.popover("Remove this point", icon=":material/delete:"):
            used = [s["scenario_id"] for s in d.get("scenarios", []) if pid in s.get("point_ids", [])]
            st.markdown(f"Remove **{p.get('name')}** ({pid})?" + (
                f" It will also be removed, with its inputs, from scenario(s) {', '.join(used)}." if used else ""))
            st.button("Remove point", key=key("pt", pid, "remove"), on_click=_remove_point, args=(pid,), type="primary",
                      icon=":material/delete_forever:")
    sid = st.session_state.get(SCEN)
    s = ED.scenario(d, sid) if sid else None
    st.markdown(f"**Assumptions at this point** · scenario: {s['name'] if s else 'none selected'}")
    if s is None:
        st.caption("Select a scenario below to edit this point's assumptions.")
        return
    contract = ED.contract_of(s)
    if contract is None:
        st.info("This scenario's endpoint has no Scenario Studio equation yet, so its inputs are shown as imported and cannot "
                "be edited here.")
        return
    if pid not in s.get("point_ids", []):
        st.caption("This point is not selected in this scenario. Select it in the scenario settings below.")
        return
    st.caption(f"{EQ.ENDPOINT_LABELS[contract.endpoint]}. "
               + ENDPOINT_TEXT.get(contract.equation_id, ENDPOINT_TEXT.get(contract.endpoint, SIGN_TEXT)))
    md = s.get("endpoint_metadata") or {}
    for role in EQ.ROLES:
        if role == "intervention" and not s.get("intervention"):
            st.caption("No intervention in this scenario. Add one in the scenario settings to enter an assumed change.")
            continue
        for param in contract.params(role, md):
            _input_editor(d, sid, role, pid, param, md.get("concentration_unit", ""))


def _input_editor(d: dict, sid: str, role: str, pid: str, param: str, unit: str = "") -> None:
    inp = ED.get_input(d, sid, role, pid, param)
    if inp is None:
        return
    label, helptext = PARAM_TEXT[param]
    label = label.replace("{unit}", unit or "unit not chosen")
    refs = [r["ref_id"] for r in d.get("evidence_refs") or []]
    with st.container(border=True):
        st.markdown(C.origin_badge_html(BG.badge_of(inp)), unsafe_allow_html=True)
        c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
        c1.number_input(label, value=inp.get("value"), step=0.1, format="%.4f", placeholder="Not entered",
                        key=ikey(sid, role, pid, param, "value"), help=helptext,
                        on_change=_set_value, args=(sid, role, pid, param))
        adoption = inp.get("adoption")
        if adoption:
            # An adopted value is either the unchanged source value or, once edited, the user's assumption.
            origins = ["user_assumption"] + (["evidence_adopted"] if inp.get("value") == adoption["adopted"].get("value")
                                             else [])
        else:
            origins = [o for o in ED.UI_ORIGINS if o != "demonstration_fixture" or d.get("demonstration")]
        if inp.get("origin") not in origins:
            origins.append(inp.get("origin"))
        c2.selectbox("Origin", origins, index=origins.index(inp.get("origin")), format_func=lambda o: ORIGIN_LABELS.get(o, o),
                     key=ikey(sid, role, pid, param, "origin"), on_change=_set_origin, args=(sid, role, pid, param),
                     help="Adopting a value from evidence keeps it an assumption here, never a local observation.")
        if adoption:
            state = ("unchanged source value" if adoption.get("status") == "as_adopted"
                     else "edited after adoption, so it is your assumption; the record is kept as context")
            transfer = (" Explicit transfer assumption: " + ", ".join(t.replace("_", " ") for t in adoption.get("transfer", []))
                        + "." if adoption.get("transfer") else "")
            st.caption(f":material/link: Adopted from **{adoption['candidate_id']}** ({state}). {inp.get('support', '')}."
                       + transfer)
        elif inp.get("origin") in WS.SOURCED_ORIGINS:
            if refs:
                current = inp.get("source_ref") or ""
                opts = [""] + refs
                st.selectbox("Source reference", opts, index=opts.index(current) if current in opts else 0,
                             format_func=lambda r: r or "Choose a reference", key=ikey(sid, role, pid, param, "src"),
                             on_change=_set_source, args=(sid, role, pid, param))
            else:
                st.warning("This workspace has no evidence references, so an adopted value cannot be cited. Use 'User "
                           "assumption' instead.", icon=":material/link_off:")
        if inp.get("value") is None:
            st.text_input("Why is it not entered?", value=inp.get("missing_reason", ED.NOT_ENTERED),
                          key=ikey(sid, role, pid, param, "reason"), on_change=_set_reason, args=(sid, role, pid, param))
        else:
            st.button("Mark as not entered", key=ikey(sid, role, pid, param, "clear"), on_click=_clear_input,
                      args=(sid, role, pid, param), icon=":material/backspace:", type="tertiary",
                      help="Clears the value. A cleared value is missing, never zero.")


# ---- scenarios ---------------------------------------------------------------------------------------------------

def _scenario_panel(d: dict) -> None:
    st.subheader("Scenarios")
    sids = ED.scenario_ids(d)
    if st.session_state.get(SCEN) not in sids:
        st.session_state[SCEN] = sids[0] if sids else None
    with st.container(horizontal=True, vertical_alignment="bottom"):
        if sids:
            sel = key("scenario_select")
            st.session_state[sel] = st.session_state[SCEN]
            snames = {s["scenario_id"]: s.get("name") or s["scenario_id"] for s in d["scenarios"]}
            st.selectbox("Selected scenario", sids, key=sel, format_func=lambda x, m=snames: f"{m.get(x, x)} ({x})",
                         on_change=lambda: st.session_state.__setitem__(SCEN, st.session_state[sel]))
            st.button("Duplicate as variant", key=key("sc_copy"), on_click=_add_scenario, args=(True,),
                      icon=":material/content_copy:", help="Copy the selected scenario's assumptions to edit them separately")
        st.selectbox("Endpoint for a new scenario", NEW_ENDPOINTS, format_func=EQ.ENDPOINT_LABELS.get, key=key("sc_new_ep"))
        st.button("New empty scenario", key=key("sc_new"), on_click=_add_scenario, args=(False,), icon=":material/add:",
                  disabled=len(sids) >= WS.MAX_SCENARIOS)
    sid = st.session_state.get(SCEN)
    s = ED.scenario(d, sid) if sid else None
    if s is None:
        st.info("No scenario yet. Add one to configure dates, points and assumptions.")
        return
    with st.container(border=True):
        c1, c2, c3 = st.columns([3, 2, 2])
        c1.text_input("Scenario name", value=s.get("name", ""), key=skey(sid, "name"),
                      on_change=_set(ED.set_scenario_field, sid, "name", widget=skey(sid, "name")))
        c2.date_input("Start date (initial conditions)", value=_d(s.get("start_date")), min_value=DATE_MIN, max_value=DATE_MAX,
                      key=skey(sid, "start"),
                      on_change=_set(ED.set_scenario_field, sid, "start_date", widget=skey(sid, "start"), cast=_iso))
        c3.date_input("End date (horizon)", value=_d(s.get("end_date")), min_value=DATE_MIN, max_value=DATE_MAX,
                      key=skey(sid, "end"),
                      on_change=_set(ED.set_scenario_field, sid, "end_date", widget=skey(sid, "end"), cast=_iso))
        st.caption("Date limits are the file format's limits, not a validity range for the assumptions.")
        c4, c5 = st.columns([2, 3])
        if s.get("cadence") in CADENCE_LABELS:
            c4.segmented_control("Output interval", list(CADENCE_LABELS), default=s["cadence"], format_func=CADENCE_LABELS.get,
                                 required=True, key=skey(sid, "cadence"),
                                 on_change=_set(ED.set_scenario_field, sid, "cadence", widget=skey(sid, "cadence")),
                                 help="Changes which dates are listed; it never changes a value at a listed date.")
        pnames = {p["point_id"]: p.get("name") or p["point_id"] for p in d.get("points", [])}
        # The selection also changes when points are added or removed elsewhere, so the widget is synced from the draft on
        # every run (before it is created) instead of keeping a stale earlier selection.
        st.session_state[skey(sid, "points")] = [x for x in s.get("point_ids", []) if x in pnames]
        c5.multiselect("Points in this scenario", ED.point_ids(d),
                       format_func=lambda x, m=pnames: f"{m.get(x, x)} ({x})", key=skey(sid, "points"),
                       on_change=_select_scenario_points, args=(sid,),
                       help="Adding a point gives it inputs marked 'not entered yet'; removing one drops its inputs here.")
        contract = ED.contract_of(s)
        if contract is not None:
            e1, e2 = st.columns([3, 2], vertical_alignment="bottom")
            e1.markdown(f"**Endpoint:** {EQ.ENDPOINT_LABELS[contract.endpoint]} "
                        f"({contract.output_unit(s.get('endpoint_metadata')) or 'unit not chosen'}), curve shape "
                        f"**{EQ.EQUATION_LABELS.get(contract.equation_id, contract.equation_id)}** "
                        f"(equation `{contract.equation_id}`)")
            with e2.container(horizontal=True):
                shapes = [e for e in EQ.ENDPOINT_EQUATIONS.get(contract.endpoint, ()) if e != contract.equation_id]
                with st.popover("Curve shape", icon=":material/show_chart:", disabled=not shapes,
                                help="Switch to another equation version of the same endpoint" if shapes
                                else "This endpoint has one curve shape"):
                    st.caption("A different shape is a different equation: its inputs mean different things, so by default "
                               "every input starts as not entered. Values are never converted.")
                    st.selectbox("New curve shape", shapes, index=None, placeholder="Choose a curve shape",
                                 format_func=lambda e: f"{EQ.EQUATION_LABELS.get(e, e)} ({e})", key=key("sc_eq_new", sid))
                    new_eq = st.session_state.get(key("sc_eq_new", sid))
                    compatible = ED.compatible_inputs(s, new_eq) if new_eq else []
                    st.checkbox("Keep compatible inputs", key=key("sc_eq_keep", sid), disabled=not compatible,
                                help="Keeps only inputs with the same name and unit in both shapes, plus the intervention's "
                                     "name, dates, basis and technique. Anything else starts as not entered.")
                    if new_eq:
                        st.caption("Compatible: " + (", ".join(PARAM_TEXT.get(p, (p,))[0].replace("{unit}", "unit")
                                                               for _, p in compatible)
                                                     if compatible else "none, so every input starts as not entered") + ".")
                    st.button("Switch curve shape", key=key("sc_eq_go", sid), on_click=_change_shape, args=(sid,),
                              type="primary", disabled=not new_eq)
                with st.popover("Change endpoint", icon=":material/swap_horiz:"):
                    st.caption("Switching replaces this scenario's inputs with empty ones for the new endpoint. Nothing is "
                               "carried across: a retreat rate is not a cover or a concentration.")
                    st.selectbox("New endpoint", [e for e in NEW_ENDPOINTS if e != contract.endpoint], index=None,
                                 placeholder="Choose an endpoint", format_func=EQ.ENDPOINT_LABELS.get,
                                 key=key("sc_ep_new", sid))
                    st.button("Switch endpoint", key=key("sc_ep_go", sid), on_click=_change_endpoint, args=(sid,),
                              type="primary")
            st.caption(f"Formula: {contract.formula}. Optional sensitivity ranges for these inputs are under "
                       "'Sensitivity, comparisons and summaries'.")
            if contract.metadata:
                _metadata_editor(sid, s, contract)
        else:
            st.warning(f"Endpoint '{s.get('endpoint')}' has no Scenario Studio equation yet; it will be reported as not "
                       "implemented.", icon=":material/block:")
        iv = s.get("intervention")
        st.toggle("Include one assumed intervention", value=bool(iv), key=skey(sid, "iv_on"),
                  on_change=_toggle_intervention, args=(sid,),
                  help="At most one intervention per scenario. Its effect is your assumption, not a measured efficacy.")
        if iv:
            dates = (contract or EQ.RETREAT_PIECEWISE_RATE).intervention_dates
            labels = {"start_date": "Event date (instantaneous)" if dates == ("start_date",) else "Effect starts",
                      "peak_date": "Peak of the effect", "end_date": "Effect ends"}
            cols = st.columns([3] + [2] * len(dates))
            cols[0].text_input("Intervention name", value=iv.get("name", ""), key=skey(sid, "iv_name"),
                               on_change=_set(ED.set_intervention_field, sid, "name", widget=skey(sid, "iv_name")))
            for col, field in zip(cols[1:], dates):
                part = {"start_date": "iv_start", "peak_date": "iv_peak", "end_date": "iv_end"}[field]
                col.date_input(labels[field], value=_d(iv.get(field)), min_value=DATE_MIN, max_value=DATE_MAX,
                               key=skey(sid, part),
                               on_change=_set(ED.set_intervention_field, sid, field, widget=skey(sid, part), cast=_iso))
            st.text_area("Basis of the assumed effect", value=iv.get("basis", ""), key=skey(sid, "iv_basis"), height=68,
                         on_change=_set(ED.set_intervention_field, sid, "basis", widget=skey(sid, "iv_basis")),
                         help="Why you assume this change. It is recorded with the workspace and every result.")
            st.caption("Enter each point's assumed change in Point details. The name is a label only: no effect is "
                       "inferred from it.")
            codes = list(SC.technique_codes())
            current = iv.get("technique_code") or ""
            opts = [""] + codes + ([current] if current and current not in codes else [])
            st.selectbox("Evidence Assessment technique (optional, for screening only)", opts, index=opts.index(current),
                         format_func=lambda c: SC.technique_label(c) if c else "Not mapped (not screened)",
                         key=skey(sid, "iv_tech"), on_change=_set_technique, args=(sid,),
                         help="Choose the technique this intervention stands for to see the Evidence Assessment's "
                              "habitat-level exclusions and harm warnings. It is never inferred from the name, never "
                              "changes a value, an input ID or a calculation ID, and does not supply an effect.")
            habitats = [p.get("habitat") for p in d.get("points", []) if p["point_id"] in set(s.get("point_ids") or [])]
            _screening_notice(SC.annotate_intervention(current if current in codes else "", habitats))
        with st.popover("Delete this scenario", icon=":material/delete:", disabled=len(ED.scenario_ids(d)) <= 1,
                        help="A workspace keeps at least one scenario."):
            st.markdown(f"Delete **{s.get('name')}** ({sid}) and its assumptions?")
            st.button("Delete scenario", key=skey(sid, "remove"), on_click=_remove_scenario, args=(sid,), type="primary")


def _metadata_editor(sid: str, s: dict, contract) -> None:
    """Chemistry metadata: every field explicit. Nothing is converted; changing the concentration unit clears the values."""
    md = s.get("endpoint_metadata") or {}
    st.markdown("**What is being modelled** (required; nothing is assumed or converted)")
    fields = {f.name: f for f in contract.metadata}
    a, b = st.columns(2)
    a.text_input(META_LABELS["analyte"], value=md.get("analyte") or "", key=skey(sid, "md", "analyte"),
                 on_change=_set_meta, args=(sid, "analyte"), placeholder="For example: total PAH (43 compounds)")
    b.text_input(META_LABELS["matrix"], value=md.get("matrix") or "", key=skey(sid, "md", "matrix"),
                 on_change=_set_meta, args=(sid, "matrix"), placeholder="For example: marsh soil")
    c, d2, e = st.columns(3)
    c.number_input(META_LABELS["depth_top"], value=md.get("depth_top"), min_value=0.0, placeholder="Not entered",
                   key=skey(sid, "md", "depth_top"), on_change=_set_meta, args=(sid, "depth_top"))
    d2.number_input(META_LABELS["depth_bottom"], value=md.get("depth_bottom"), min_value=0.0, placeholder="Not entered",
                    key=skey(sid, "md", "depth_bottom"), on_change=_set_meta, args=(sid, "depth_bottom"))
    for col, name in ((e, "depth_unit"),):
        opts = list(fields[name].choices)
        col.selectbox(META_LABELS[name], opts, index=opts.index(md[name]) if md.get(name) in opts else None,
                      placeholder="Choose", key=skey(sid, "md", name), on_change=_set_meta, args=(sid, name))
    f1, f2, f3 = st.columns(3)
    for col, name in ((f1, "mass_basis"), (f2, "concentration_unit")):
        opts = list(fields[name].choices)
        col.selectbox(META_LABELS[name], opts, index=opts.index(md[name]) if md.get(name) in opts else None,
                      placeholder="Choose", key=skey(sid, "md", name), on_change=_set_meta, args=(sid, name),
                      help="Changing the unit clears every concentration value; values are never converted."
                      if name == "concentration_unit" else "A label only: no dry/wet conversion is done.")
    opts = list(EQ.DECAY_OPTIONS)
    f3.selectbox(META_LABELS["decay"], opts, index=opts.index(md["decay"]) if md.get("decay") in opts else None,
                 placeholder="Choose", format_func=lambda o: "No decay" if o == "none" else "Half-life (first order)",
                 key=skey(sid, "md", "decay"), on_change=_set_meta, args=(sid, "decay"),
                 help="'No decay' holds the initial concentration. A half-life must be greater than 0.")


def _d(s):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _iso(v) -> str:
    return v.isoformat() if isinstance(v, dt.date) else str(v)


# ---- evidence (S4) -------------------------------------------------------------------------------------------------

def _adopt_rate(sid: str, pid: str, cid: str) -> None:
    """Adopt exactly the record shown in the preview into exactly the target shown there."""
    d = _draft()
    evset = EV.for_location(d["location"])
    cand = evset.candidate(cid)
    if cand is None:
        st.session_state[FLASH] = ("error", "That record is no longer available; nothing was changed.")
        return
    comp = EV.assess_rate(cand, evset, d["location"], ED.scenario(d, sid), ED.point(d, pid))
    accept = bool(st.session_state.get(key("ev_accept", sid, pid, cid)))
    try:
        ED.adopt_rate(d, sid, pid, cand, comp, accept_transfer=accept)
    except ED.AdoptionError as exc:
        st.session_state[FLASH] = ("error", "Nothing was adopted: " + "; ".join(exc.reasons))
        return
    _refresh_input(sid, "reference", pid, "retreat_rate")
    st.session_state[FLASH] = ("success", f"Adopted {cand.value:g} m/yr from {cid} as the reference rate of point {pid} in "
                                          f"scenario {sid}" + (" as an explicit transfer assumption" if comp.issues else "")
                                          + ". No other input changed. Recalculate to see its effect.")


def _adopt_coords(pid: str, cid: str) -> None:
    d = _draft()
    evset = EV.for_location(d["location"])
    cand = evset.candidate(cid)
    if cand is None:
        st.session_state[FLASH] = ("error", "That anchor is no longer available; nothing was changed.")
        return
    try:
        msg = ED.adopt_coordinates(d, pid, cand, EV.assess_coordinates(cand, d["location"]))
    except ED.AdoptionError as exc:
        st.session_state[FLASH] = ("error", "Nothing was adopted: " + "; ".join(exc.reasons))
        return
    _bump(f"pt|{pid}")                                         # redraw the coordinate fields with the anchor
    st.session_state[FLASH] = ("success", msg + " Only its coordinates changed; no input value was changed or inferred.")


def _evidence_panel(d: dict) -> None:
    st.subheader("Evidence (optional)")
    evset = EV.for_location(d["location"])
    if evset.status == "none":
        st.caption(f":material/info: {evset.reason}")
    elif evset.status == "unavailable":
        st.info(evset.reason, icon=":material/cloud_off:")
    elif evset.status == "context_only":
        st.caption(f":material/info: {evset.reason}")
    if evset.context:
        with st.expander("Context-only evidence (cannot be adopted)", icon=":material/menu_book:"):
            for c in evset.context:
                st.markdown(f"**{c.title}**. {c.text}")
                st.caption(f"Source: {c.source}" + (f" · not adoptable: {c.reason}" if c.reason else ""))
    items = ED.reverify(d)
    if items:
        with st.expander(f"Adopted values in this workspace ({len(items)})", icon=":material/link:"):
            st.dataframe(pd.DataFrame([{"Where": i["where"], "Record": i["candidate_id"], "Source check": i["status"],
                                        "Detail": i["detail"]} for i in items]),
                         hide_index=True, alt="Adopted evidence records and their source re-verification")
            st.caption("Adopted values are never updated automatically. If the source is missing or changed, the saved "
                       "values are still used and the check says so.")
    if evset.status != "available":
        return
    pid, sid = st.session_state.get(POINT), st.session_state.get(SCEN)
    p, s = (ED.point(d, pid) if pid else None), (ED.scenario(d, sid) if sid else None)
    if evset.study_ref == EV.BJ_ID:
        _bay_jimmy_panel(d, evset, pid, sid, p, s)
        return
    with st.expander("Inspect and adopt Grand Bay records", icon=":material/fact_check:", key=key("exp_evidence"),
                     on_change="rerun"):
        st.caption(f"Records come from the frozen GB-1.0 outputs. {EV.REUSE_GB} Choosing a record changes nothing until "
                   "you press Adopt. No record is preferred.")
        if p is None or s is None:
            st.info("Select a point and a scenario first; adoption targets exactly one of each.")
            return
        st.markdown(f"Target: **{p.get('name')}** ({pid}) in scenario **{s.get('name')}** ({sid}).")
        modes = (["Retreat rates", "Transect coordinates"] if s.get("endpoint") == EQ.RETREAT_ENDPOINT
                 else ["Transect coordinates"])
        if len(modes) == 1:
            st.caption("Grand Bay rate records are retreat rates (m/yr), so none is offered for this "
                       f"{EQ.ENDPOINT_LABELS.get(s.get('endpoint'), 'scenario').lower()} scenario. Transect anchors can still "
                       "place a point.")
        mode = st.segmented_control("Record type", modes, default=modes[0], required=True, key=key("ev_mode", len(modes)))
        sites = sorted(evset.site_anchors)
        site = st.selectbox("GB-1.0 site", sites, index=None, placeholder="Choose a site", key=key("ev_site"))
        if site is None:
            return
        if mode == "Transect coordinates":
            _coordinate_records(d, evset, site, pid, p)
        else:
            _rate_records(d, evset, site, sid, pid, s, p)


def _rate_records(d, evset, site, sid, pid, s, p) -> None:
    recs = evset.rates(site)
    cutoffs = sorted({c.cutoff for c in recs})
    cutoff = st.selectbox("Cutoff survey (last survey used in the fit)", cutoffs, index=None, placeholder="Choose a cutoff",
                          key=key("ev_cutoff", site))
    if cutoff is None:
        st.caption(f"{len(recs)} rate records for site {site}: one per cutoff and target survey. The same cutoff can give "
                   "different rates for different targets because the transects in each fit differ.")
        return
    rows = [c for c in recs if c.cutoff == cutoff]
    comps = {c.candidate_id: EV.assess_rate(c, evset, d["location"], s, p) for c in rows}
    st.dataframe(pd.DataFrame([{"Target survey": c.target, "Rate (m/yr)": c.value, "Transects": c.n_units,
                                "Fitted from": c.history_start, "Available from": c.available_from,
                                "For this target": comps[c.candidate_id].status.replace("_", " ")} for c in rows]),
                 hide_index=True, alt="Local-rate records for the chosen site and cutoff",
                 column_config={"Rate (m/yr)": st.column_config.NumberColumn(format="%.4f")})
    cid = st.selectbox("Record to inspect", [c.candidate_id for c in rows], index=None, placeholder="Choose a record",
                       format_func=lambda x: f"target {x.rsplit(':', 1)[-1]} · {evset.candidate(x).value:+.4f} m/yr",
                       key=key("ev_rec", site, cutoff))
    if cid is None:
        return
    cand, comp = evset.candidate(cid), comps[cid]
    pv = ED.preview_rate(d, sid, pid, cand, comp)
    with st.container(border=True):
        st.markdown(f"**{cid}**: {cand.value:+.6f} m/yr ({cand.sign}).")
        st.caption(f"Site {cand.site}; fitted on surveys from {cand.history_start} to the cutoff {cand.cutoff} "
                   f"({cand.surveys_used} surveys, {cand.n_units} transects); transects selected for target {cand.target}, "
                   f"so treated as available from {cand.available_from}. Source {cand.source_artifact} (SHA-256 "
                   f"{cand.source_sha256[:12]}…, {cand.hash_policy}).")
        with st.expander("Method and limitations"):
            st.markdown(cand.method)
            for lim in cand.limitations:
                st.markdown(f"- {lim}")
        if pv["current"] is None:
            st.warning("This point is not selected in this scenario, so there is nothing to adopt into.")
            return
        st.markdown(f"**Exact change:** {pv['change']}")
        if comp.status == "incompatible":
            st.error("Cannot be adopted: " + "; ".join(pv["issues"]), icon=":material/block:")
            return
        if comp.status == "transfer_required":
            st.warning("Not locally or historically supported for this target: " + "; ".join(pv["issues"])
                       + ". You can still use it only as an explicit transfer assumption, which is recorded with the value.",
                       icon=":material/swap_horiz:")
            accepted = st.checkbox("I use this record as an explicit transfer assumption", key=key("ev_accept", sid, pid, cid))
            st.button("Adopt as a transfer assumption", key=key("ev_adopt", sid, pid, cid), on_click=_adopt_rate,
                      args=(sid, pid, cid), disabled=not accepted, icon=":material/input:")
        else:
            st.success("Compatible: same endpoint, units and sign; on-site; available before the scenario starts.",
                       icon=":material/check:")
            st.button("Adopt this rate", key=key("ev_adopt", sid, pid, cid), on_click=_adopt_rate, args=(sid, pid, cid),
                      type="primary", icon=":material/input:")
        st.caption("The adopted value stays an assumption (origin 'adopted from cited evidence'), never a local "
                   "observation, and it is not a validated forecast.")


def _coordinate_records(d, evset, site, pid, p) -> None:
    anchors = evset.coordinates(site)
    cid = st.selectbox("Transect anchor", [c.candidate_id for c in anchors], index=None, placeholder="Choose an anchor",
                       format_func=lambda x: evset.candidate(x).transect_id, key=key("ev_anchor", site))
    if cid is None:
        st.caption(f"{len(anchors)} used transect anchors at site {site}.")
        return
    cand = evset.candidate(cid)
    comp = EV.assess_coordinates(cand, d["location"])
    with st.container(border=True):
        dist = EV.distance_m(p["lat"], p["lon"], cand.lat, cand.lon)
        st.markdown(f"**{cand.transect_id}** at {cand.lat:.6f}, {cand.lon:.6f} ({dist:,.0f} m from the point's current "
                    "position).")
        st.caption(cand.method + " " + " ".join(cand.limitations))
        st.markdown(f"**Exact change:** move point {pid} to these coordinates and mark it a study-context point linked to "
                    f"transect {cand.transect_id}. No input value changes, and no initial offset is inferred.")
        if comp.status != "direct":
            st.error("Cannot be adopted: " + "; ".join(m for _c, m in comp.issues), icon=":material/block:")
            return
        st.button("Adopt these coordinates", key=key("ev_adopt_xy", pid, cid), on_click=_adopt_coords, args=(pid, cid),
                  icon=":material/pin_drop:")


# ---- Bay Jimmy evidence (V6 S3) -------------------------------------------------------------------------------------

BJ_KIND_LABELS = {"position": "Cumulative retreat", "rate": "Retreat rates", "cover": "Vegetation cover",
                  "concentration": "Soil tPAH", "coordinates": "Plot transect coordinates"}


def _adopt_value(sid: str, role: str, pid: str, param: str, cid: str) -> None:
    """Adopt exactly the Bay Jimmy record shown in the preview into exactly the input shown there."""
    d = _draft()
    evset = EV.for_location(d["location"])
    cand = evset.candidate(cid)
    if cand is None:
        st.session_state[FLASH] = ("error", "That record is no longer available; nothing was changed.")
        return
    comp = EV.assess_value(cand, evset, d["location"], ED.scenario(d, sid), ED.point(d, pid), role, param)
    accept = bool(st.session_state.get(key("bj_accept", sid, role, pid, param, cid)))
    try:
        ED.adopt_value(d, sid, role, pid, param, cand, comp, accept_transfer=accept)
    except ED.AdoptionError as exc:
        st.session_state[FLASH] = ("error", "Nothing was adopted: " + "; ".join(exc.reasons))
        return
    _refresh_input(sid, role, pid, param)
    st.session_state[FLASH] = ("success", f"Adopted {cand.value:g} {cand.unit} from {cid} as the {role} "
                                          f"{param.replace('_', ' ')} of point {pid} in scenario {sid}"
                                          + (" as an explicit transfer assumption" if comp.issues else "")
                                          + ". No other input changed. Recalculate to see its effect.")


def _bay_jimmy_panel(d, evset, pid, sid, p, s) -> None:
    with st.expander("Inspect and adopt Bay Jimmy records", icon=":material/fact_check:", key=key("exp_evidence_bj"),
                     on_change="rerun"):
        st.caption("Read-only plot-group records from the Bay Jimmy field plots (Zengel et al. 2015 and 2022). "
                   f"{EV.REUSE_BJ} Choosing a record changes nothing until you press Adopt. No record is preferred, and "
                   "none is ever equated with the 100 m NAIP edge cell or with DIVER 0-2 cm chemistry.")
        if p is None or s is None:
            st.info("Select a point and a scenario first; adoption targets exactly one input of each.")
            return
        st.markdown(f"Target: **{p.get('name')}** ({pid}) in scenario **{s.get('name')}** ({sid}).")
        kinds = [k for k in ("position", "rate", "cover", "concentration")
                 if any(c.endpoint == s.get("endpoint") for c in evset.records(k))] + ["coordinates"]
        mode = st.segmented_control("Record type", kinds, default=kinds[0], required=True,
                                    format_func=BJ_KIND_LABELS.get, key=key("bj_mode", s.get("endpoint")))
        if mode == "coordinates":
            groups = sorted(evset.site_anchors)
            labels = {c.site: c.group_label for c in evset.records("coordinates")}
            g = st.selectbox("Plot group", groups, index=None, placeholder="Choose a plot group",
                             format_func=lambda x: labels.get(x, x), key=key("bj_xy_group"))
            if g is not None:
                _coordinate_records(d, evset, g, pid, p)
            return
        _bj_value_records(d, evset, mode, sid, pid, s, p)


def _bj_value_records(d, evset, kind, sid, pid, s, p) -> None:
    recs = evset.records(kind)
    targets = list(dict.fromkeys((r, prm) for c in recs for r, prm, _m in EV.fill_targets(c, s)))
    if not targets:
        st.caption(f"No input of equation {s.get('equation')} takes {BJ_KIND_LABELS[kind].lower()} records.")
        return
    tkey = st.selectbox("Input to fill", [f"{r}|{prm}" for r, prm in targets], index=None, placeholder="Choose an input",
                        format_func=lambda x: x.split("|")[0] + " " + x.split("|")[1].replace("_", " "),
                        key=key("bj_target", sid, kind))
    groups = list(dict.fromkeys(c.site for c in recs))
    labels = {c.site: c.group_label for c in recs}
    g = st.selectbox("Plot group", groups, index=None, placeholder="Choose a plot group",
                     format_func=lambda x: labels.get(x, x), key=key("bj_group", kind))
    if tkey is None or g is None:
        st.caption(f"{len(recs)} {BJ_KIND_LABELS[kind].lower()} records across {len(groups)} plot groups.")
        return
    role, param = tkey.split("|")
    rows = [c for c in recs if c.site == g]
    comps = {c.candidate_id: EV.assess_value(c, evset, d["location"], s, p, role, param) for c in rows}
    st.dataframe(pd.DataFrame([{"Record": c.candidate_id.split(":", 2)[-1], f"Value ({c.unit})": c.value,
                                "SE": c.se, "Plots": c.n_units, "Survey": c.survey_period or c.cutoff,
                                "Available from": c.available_from,
                                "For this input": ("context only" if not c.adoptable else
                                                   comps[c.candidate_id].status.replace("_", " "))} for c in rows]),
                 hide_index=True, alt=f"{BJ_KIND_LABELS[kind]} records for the chosen plot group",
                 column_config={"SE": st.column_config.NumberColumn(format="%.3g")})
    cid = st.selectbox("Record to inspect", [c.candidate_id for c in rows], index=None, placeholder="Choose a record",
                       format_func=lambda x: f"{x.split(':', 2)[-1]} · {evset.candidate(x).value:g} "
                                             f"{evset.candidate(x).unit}", key=key("bj_rec", kind, g))
    if cid is None:
        return
    cand, comp = evset.candidate(cid), comps[cid]
    pv = ED.preview_value(d, sid, role, pid, param, cand, comp)
    with st.container(border=True):
        st.markdown(f"**{cid}**: {cand.value:g} {cand.unit}" + (f" (SE {cand.se:.3g})" if cand.se is not None else "") + ".")
        st.caption(cand.support_text() + f". Source {cand.source_artifact} (SHA-256 {cand.source_sha256[:12]}…, "
                   f"{cand.hash_policy}).")
        with st.expander("Method and limitations"):
            st.markdown(cand.method)
            for lim in cand.limitations:
                st.markdown(f"- {lim}")
        if not cand.adoptable:
            st.info("Context only: " + cand.unavailable_reason, icon=":material/menu_book:")
            return
        if pv["current"] is None:
            st.warning("This point is not selected in this scenario, so there is nothing to adopt into.")
            return
        st.markdown(f"**Exact change:** {pv['change']}")
        if comp.status == "incompatible":
            st.error("Cannot be adopted: " + "; ".join(pv["issues"]), icon=":material/block:")
            return
        if comp.status == "transfer_required":
            st.warning("Not directly supported for this input: " + "; ".join(pv["issues"])
                       + ". You can still use it only as an explicit transfer assumption, which is recorded with the value.",
                       icon=":material/swap_horiz:")
            accepted = st.checkbox("I use this record as an explicit transfer assumption",
                                   key=key("bj_accept", sid, role, pid, param, cid))
            st.button("Adopt as a transfer assumption", key=key("bj_adopt", sid, role, pid, param, cid),
                      on_click=_adopt_value, args=(sid, role, pid, param, cid), disabled=not accepted,
                      icon=":material/input:")
        else:
            st.success("Compatible: same endpoint and unit, inside the input's domain, at the plots of this group and "
                       "available before the scenario starts.", icon=":material/check:")
            st.button("Adopt this value", key=key("bj_adopt", sid, role, pid, param, cid), on_click=_adopt_value,
                      args=(sid, role, pid, param, cid), type="primary", icon=":material/input:")
        st.caption("The adopted value stays an assumption (origin 'adopted from cited evidence'), never a local "
                   "observation, and it is not a validated forecast.")


# ---- results -----------------------------------------------------------------------------------------------------

def _results_panel(d: dict) -> None:
    st.subheader("Results")
    ws, problems = ED.check(d)
    current = WS.input_identity(ws)["input_sha256"] if ws else None
    res = st.session_state.get(RESULT)
    for g in ED.guidance(d):
        st.caption(f":material/arrow_right: {g}")
    st.button("Calculate all scenarios", key="ss_calculate", on_click=_calculate, type="primary", icon=":material/calculate:",
              disabled=ws is None, help="Runs each scenario's own equation; endpoints never read each other's values.")
    if ws is None:
        with st.container(border=True):
            st.markdown("**The workspace is not complete yet, so nothing can be calculated.**")
            for p, m in problems[:12]:
                st.markdown(f"- `{p}`: {m}")
            if len(problems) > 12:
                st.caption(f"And {len(problems) - 12} more.")
    if res is None:
        st.caption("No results yet. Calculate to see trajectories.")
        return
    if res["input_sha256"] != current:
        st.warning("These results were calculated from an earlier version of the inputs and are not shown. Recalculate to "
                   f"see results for the current inputs. The earlier results (input ID {res['input_sha256'][:16]}) can "
                   "still be downloaded below with the workspace snapshot they belong to.",
                   icon=":material/history:", title="Results are out of date")
        _downloads(res, stale=True)
        return
    run = res["run"]
    names = {p.point_id: p.name for p in ws.points}
    snames = {s.scenario_id: s.name for s in ws.scenarios}
    st.dataframe(pd.DataFrame([{"Status": STATUS_LABELS.get(r.status, r.status), "Scenario ID": r.scenario_id,
                                "Scenario": snames.get(r.scenario_id, r.scenario_id), "Calculation ID": r.calculation_id or "-",
                                "Reason": " ".join(r.reasons) or "-"} for r in run.results]),
                 hide_index=True, alt="Calculation status of every scenario")
    for r in run.results:                     # text summary of every failure (the table above renders on a canvas)
        if not r.calculated:
            st.warning(f"{snames.get(r.scenario_id, r.scenario_id)} ({r.scenario_id}): "
                       f"{STATUS_LABELS.get(r.status, r.status)}. " + " ".join(r.reasons), icon=":material/error:")
    groups = BG.coinciding_starter_groups(d)
    if groups:                                             # V6 S2: named interventions that are still the same starter
        st.warning(BG.IDENTICAL_STARTER + " Coinciding scenarios: "
                   + "; ".join(", ".join(f"{snames.get(x, x)} ({x})" for x in g) for g in groups) + ".",
                   icon=":material/content_copy:")
    _comparison(ws, run, names, snames)
    _trajectory(ws, run, names, snames)
    _downloads(res, stale=False)
    _replay_check(run)


def _comparison(ws, run, names, snames) -> None:
    """One table per endpoint and unit: values with different units are never put in one column."""
    groups: dict = {}
    for r in run.results:
        s = ws.scenario(r.scenario_id)
        if s is None or s.equation not in EQ.CONTRACTS:
            continue
        unit = EQ.CONTRACTS[s.equation].output_unit(s.metadata)
        groups.setdefault((s.endpoint, unit), []).append((r, s))
    st.markdown("**Point-level comparison at each scenario's end date**")
    for (endpoint, unit), items in groups.items():
        if endpoint == EQ.RETREAT_ENDPOINT:
            _comparison_retreat(items, names, snames)
            continue
        diff_unit = "percentage points" if endpoint == EQ.COVER_ENDPOINT else unit
        cols = {"ref": f"Reference at end ({unit})", "itv": f"Intervention at end ({unit})",
                "diff": f"Difference at end ({diff_unit})"}
        rows = []
        for r, s in items:
            last = {(x["point_id"], x["arm"]): x for x in r.rows}
            for pid in sorted(s.point_ids):
                ref, itv = last.get((pid, RT.REFERENCE_ARM)), last.get((pid, RT.INTERVENTION_ARM))
                row = {"Point": names.get(pid, pid), cols["diff"]: itv["difference_from_reference"] if itv else None,
                       cols["ref"]: ref["value"] if ref else None, cols["itv"]: itv["value"] if itv else None,
                       "Status": STATUS_LABELS[r.status], "Point ID": pid, "Scenario": snames.get(r.scenario_id)}
                if endpoint == EQ.CONC_ENDPOINT:
                    md = s.metadata or {}
                    row.update({"Analyte": md.get("analyte"), "Basis": md.get("mass_basis"),
                                "Depth": f"{md.get('depth_top')}-{md.get('depth_bottom')} {md.get('depth_unit') or ''}"})
                rows.append(row)
        st.caption(f"{EQ.ENDPOINT_LABELS[endpoint]} ({unit})")
        fmt = st.column_config.NumberColumn(format="%.3f")
        st.dataframe(pd.DataFrame(rows), hide_index=True, alt=f"End-of-horizon {EQ.ENDPOINT_LABELS[endpoint].lower()} values",
                     column_config={"Point": st.column_config.TextColumn(width="medium", pinned=True),
                                    **{c: fmt for c in cols.values()}})
    st.caption("Each row is one hypothetical point. Values are never summed or averaged across points or endpoints: there is "
               "no area-wide total and no claim about a region.")


def _comparison_retreat(items, names, snames) -> None:
    rows = []
    for r, s in items:
        if not r.calculated:
            for pid in s.point_ids:
                rows.append({"Point": names.get(pid, pid), "Point ID": pid, "Scenario": snames.get(r.scenario_id),
                             "Status": STATUS_LABELS[r.status], "Reference rate (m/yr)": None, "Rate change (m/yr)": None,
                             "Reference at end (m)": None, "Intervention at end (m)": None, "Difference at end (m)": None})
            continue
        last = {(x["point_id"], x["arm"]): x for x in r.rows}
        for pid in sorted(s.point_ids):
            ref, itv = last.get((pid, RT.REFERENCE_ARM)), last.get((pid, RT.INTERVENTION_ARM))
            d_in = r.inputs[pid].get("intervention", {}).get("rate_change", {})
            rows.append({"Point": names.get(pid, pid), "Point ID": pid, "Scenario": snames.get(r.scenario_id),
                         "Status": STATUS_LABELS[r.status],
                         "Reference rate (m/yr)": (r.inputs[pid]["reference"].get("retreat_rate")
                                                   or r.inputs[pid]["reference"].get("background_rate") or {}).get("value"),
                         "Rate change (m/yr)": d_in.get("value"),
                         "Reference at end (m)": ref["value"] if ref else None,
                         "Intervention at end (m)": itv["value"] if itv else None,
                         "Difference at end (m)": itv["difference_from_reference"] if itv else None})
    st.caption(f"{EQ.ENDPOINT_LABELS[EQ.RETREAT_ENDPOINT]} (m); positive = landward retreat")
    fmt = st.column_config.NumberColumn(format="%.3f")
    order = ["Point", "Difference at end (m)", "Reference at end (m)", "Intervention at end (m)", "Reference rate (m/yr)",
             "Rate change (m/yr)", "Status", "Point ID", "Scenario"]          # numbers first so narrow screens see them
    st.dataframe(pd.DataFrame(rows, columns=order), hide_index=True, alt="End-of-horizon values for every point and scenario",
                 column_config={"Point": st.column_config.TextColumn(width="medium", pinned=True),
                                **{c: fmt for c in ("Reference rate (m/yr)", "Rate change (m/yr)", "Reference at end (m)",
                                                    "Intervention at end (m)", "Difference at end (m)")}})


def _axis_title(s, unit: str) -> str:
    if s.endpoint == EQ.COVER_ENDPOINT:
        return "Total vegetation cover (%)"
    if s.endpoint == EQ.CONC_ENDPOINT:
        md = s.metadata or {}
        return f"Concentration ({unit}, {md.get('mass_basis') or '?'})"          # analyte and depth are in the heading
    return "Cumulative retreat (m)"


def _trajectory(ws, run, names, snames) -> None:
    calculated = [r for r in run.results if r.calculated]
    if not calculated:
        st.info("No scenario could be calculated; see the status table above.")
        return
    st.markdown("**Trajectories at one point**")
    c1, c2 = st.columns(2)
    sids = [r.scenario_id for r in calculated]
    default_s = st.session_state.get(SCEN) if st.session_state.get(SCEN) in sids else sids[0]
    sid = c1.selectbox("Scenario", sids, index=sids.index(default_s), format_func=lambda x: f"{snames.get(x, x)} ({x})",
                       key=key("res_scenario"))
    r = run.result(sid)
    pids = sorted({row["point_id"] for row in r.rows})
    default_p = st.session_state.get(POINT) if st.session_state.get(POINT) in pids else pids[0]
    pid = c2.selectbox("Point", pids, index=pids.index(default_p), format_func=lambda x: f"{names.get(x, x)} ({x})",
                       key=key("res_point", sid))
    s = ws.scenario(sid)
    unit = r.unit
    diff_unit = "percentage points" if s.endpoint == EQ.COVER_ENDPOINT else unit
    rows = pd.DataFrame([row for row in r.rows if row["point_id"] == pid])
    rows["seq"] = range(len(rows))                       # keeps the event-date pre/post rows in order (a vertical step)
    rows["Arm"] = rows["arm"].map(ARM_LABELS)
    rows["date"] = pd.to_datetime(rows["date"])
    what = ""
    if s.endpoint == EQ.CONC_ENDPOINT:
        md = s.metadata or {}
        what = (f" · {md.get('analyte')} in {md.get('matrix')}, {md.get('depth_top'):g}-{md.get('depth_bottom'):g} "
                f"{md.get('depth_unit')}, {md.get('mass_basis')} basis")
    st.markdown(f"**{names.get(pid, pid)}: hypothetical {EQ.ENDPOINT_LABELS[s.endpoint].lower()}**{what} · conditional on "
                "your assumptions; not a forecast")
    st.altair_chart(_chart(rows, s, _axis_title(s, unit), unit, diff_unit), theme="streamlit", width="stretch")
    st.caption(_chart_caption(s))
    itv = rows[rows.arm == RT.INTERVENTION_ARM]
    ref = rows[rows.arm == RT.REFERENCE_ARM]
    m1, m2, m3 = st.columns(3)
    m1.metric("Reference at end", f"{ref['value'].iloc[-1]:.3f} {unit}")
    m2.metric("Intervention at end", f"{itv['value'].iloc[-1]:.3f} {unit}" if not itv.empty else "No intervention")
    m3.metric("Difference at end", f"{itv['difference_from_reference'].iloc[-1]:+.3f} {diff_unit}" if not itv.empty else "-")
    lines = [f"Start {s.start_date}, end {s.end_date}, {CADENCE_LABELS.get(s.cadence, s.cadence).lower()} output."]
    for role, params in r.inputs[pid].items():
        for k, v in params.items():
            lines.append(f"{PARAM_TEXT.get(k, (k,))[0].replace('{unit}', unit)}: {v['value']:g} "
                         f"({ORIGIN_LABELS.get(v['origin'], v['origin']).lower()}).")
    if s.intervention:
        when = (f"on {s.intervention.start_date}" if s.equation == EQ.CONC_EQUATION else
                f"from {s.intervention.start_date}" + (f", peak {s.intervention.peak_date}" if s.intervention.peak_date else "")
                + f" to {s.intervention.end_date}")
        lines.append(f"Assumed intervention {when}: {s.intervention.basis}")
    st.caption(" ".join(lines))
    st.markdown("**Input provenance at this point:** "
                + " ".join(C.origin_badge_html(k) + f" ×{n}" for k, n in BG.summary(BG.workspace_scenario_badges(s, pid))),
                unsafe_allow_html=True)
    if s.intervention is not None:
        a = SC.annotate(ws, s)
        st.caption(f"Evidence Assessment screening of the intervention: {a['state_label']}"
                   + (f" ({a['technique_label']})" if a["technique_code"] else "") + ". See the scenario's settings above.")
    for n in r.notes:
        st.caption(f":material/info: {n}")
    with st.expander("Rows for this point", icon=":material/table:"):
        st.dataframe(rows[["date", "arm", "value", "difference_from_reference", "rate_in_effect", "sample"]],
                     hide_index=True, alt="Calculated rows for the selected point")


def _chart_caption(s) -> str:
    ref = "Dashed blue: the user-defined no-intervention reference."
    if s.equation == EQ.COVER_LOGISTIC_EQUATION:
        body = (" Cover in percent, recovering along an assumed logistic curve towards the target; the intervention changes "
                "the recovery rate while it acts.")
    elif s.equation == EQ.RETREAT_DECAY_EQUATION:
        body = (" Cumulative retreat of the point's own reference line: fast at first, slowing to the long-run rate as the "
                "extra early retreat fades. Positive = landward.")
    elif s.endpoint == EQ.COVER_ENDPOINT:
        body = " Cover in percent; the assumed change is temporary and the curves rejoin after the effect end."
    elif s.endpoint == EQ.CONC_ENDPOINT:
        body = (" Concentration only, in the stated unit and basis. The intervention drops at once on the event date (a "
                "vertical step, two rows on that date) and then follows the same law.")
    else:
        body = (" Values are cumulative retreat of the point's own reference line; the start value is the initial offset you "
                "entered. Positive = landward.")
    tail = (" Solid teal: the assumed intervention; the shaded band or line marks when it acts." if s.intervention
            else " This scenario has no intervention.")
    return ref + body + tail


def _chart(rows: pd.DataFrame, s, y_title: str, unit: str, diff_unit: str, markers: bool = True) -> alt.Chart:
    """`markers=False` draws plain lines (the S8 quick view: monthly rows would otherwise look like a dotted line)."""
    mark = dict(point=alt.OverlayMarkDef(size=28)) if markers else {}
    lines = alt.Chart(rows).mark_line(strokeWidth=2.5, **mark).encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("value:Q", title=y_title),
        order=alt.Order("seq:Q"),
        color=alt.Color("Arm:N", scale=alt.Scale(domain=[ARM_LABELS[RT.REFERENCE_ARM], ARM_LABELS[RT.INTERVENTION_ARM]],
                                                 range=[BLUE, TEAL]),
                        legend=alt.Legend(title=None, orient="bottom", direction="vertical", labelLimit=0, symbolStrokeWidth=3)),
        strokeDash=alt.StrokeDash("Arm:N", legend=None, scale=alt.Scale(
            domain=[ARM_LABELS[RT.REFERENCE_ARM], ARM_LABELS[RT.INTERVENTION_ARM]], range=[[6, 3], [1, 0]])),
        tooltip=[alt.Tooltip("date:T", title="Date"), alt.Tooltip("Arm:N"), alt.Tooltip("sample:N", title="Row"),
                 alt.Tooltip("value:Q", title=f"Value ({unit})", format=".3f"),
                 alt.Tooltip("difference_from_reference:Q", title=f"Difference ({diff_unit})", format="+.3f")])
    layers = [lines]
    iv = s.intervention
    if iv and s.equation == EQ.CONC_EQUATION:
        mark = pd.DataFrame([{"at": pd.Timestamp(iv.start_date), "label": "Event (instantaneous reduction)"}])
        layers.insert(0, alt.Chart(mark).mark_rule(strokeDash=[2, 2], color=HIGHLIGHT, opacity=0.7).encode(
            x="at:T", tooltip=[alt.Tooltip("label:N", title="Event")]))
    elif iv:
        end = min(iv.end_date, s.end_date)
        band = pd.DataFrame([{"start": pd.Timestamp(iv.start_date), "end": pd.Timestamp(end), "label": "Intervention in effect"}])
        layers.insert(0, alt.Chart(band).mark_rect(opacity=0.14, color=HIGHLIGHT).encode(
            x="start:T", x2="end:T", tooltip=[alt.Tooltip("label:N", title="Period")]))
        if iv.peak_date and iv.peak_date < s.end_date:
            peak = pd.DataFrame([{"at": pd.Timestamp(iv.peak_date), "label": "Peak of the assumed change"}])
            layers.insert(1, alt.Chart(peak).mark_rule(strokeDash=[2, 2], color=HIGHLIGHT, opacity=0.7).encode(
                x="at:T", tooltip=[alt.Tooltip("label:N", title="Event")]))
    return alt.layer(*layers).properties(height=320)


def _downloads(res: dict, stale: bool) -> None:
    run = res["run"]
    ident = run.workspace_identity
    st.markdown("**Download results**" + (" (earlier snapshot)" if stale else ""))
    st.caption(f"These files belong to input ID {ident['input_id']}. The workspace snapshot below is exactly the input "
               "they were calculated from" + (", not your current edits." if stale else "."))
    with st.container(horizontal=True):
        st.download_button("Results CSV", res["csv"], file_name=f"{run.workspace_id}__{ident['input_id']}__results.csv",
                           mime="text/csv", key=key("dl_csv", stale), icon=":material/table_view:")
        st.download_button("Result manifest (JSON)", json.dumps(res["record"], indent=2, allow_nan=False) + "\n",
                           file_name=f"{run.workspace_id}__{ident['input_id']}__manifest.json", mime="application/json",
                           key=key("dl_manifest", stale), icon=":material/receipt_long:",
                           help="Input and calculation IDs, equation version, units, input origins, rows and runtime provenance")
        st.download_button("Workspace snapshot used", res["workspace_text"],
                           file_name=f"{run.workspace_id}__{ident['input_id']}__workspace.json", mime="application/json",
                           key=key("dl_snapshot", stale), icon=":material/data_object:")


def _replay_check(run) -> None:
    with st.expander("Check a downloaded result against this calculation", icon=":material/compare_arrows:",
                     key=key("exp_replay"), on_change="rerun"):
        st.caption("Import the downloaded workspace snapshot, calculate, then upload the manifest saved with it. The rows are "
                   f"recalculated by the same runner and compared at {RT.CSV_FLOAT_FORMAT} precision; nothing in the "
                   "manifest is used as input.")
        f = st.file_uploader("Result manifest JSON", type=["json"], key=key("replay_file"))
        if f is None:
            return
        out = RT.compare_record(f.getvalue(), run)
        if out["status"] == "matches":
            st.success("The manifest matches this calculation: same inputs, calculation IDs and rows.", icon=":material/verified:")
        elif out["status"] == "unreadable":
            st.error(f"The file could not be read as a result manifest: {out['reason']}.")
        else:
            st.warning("The manifest differs from this calculation." + ("" if out["same_inputs"] else
                       " It was calculated from different inputs."))
        if out.get("scenarios"):
            st.dataframe(pd.DataFrame(out["scenarios"]), hide_index=True, alt="Replay comparison by scenario")


# ---- S6: sensitivity, comparisons, weighted summaries and the report -------------------------------------------------

ARM_SHORT = {RT.REFERENCE_ARM: "Reference", RT.INTERVENTION_ARM: "Intervention"}
QUANTITY_LABELS = {"intervention": "Intervention at end", "reference": "Reference at end",
                   "difference": "Intervention minus reference at end"}
SENS_STATUS = {"calculated": "Evaluated", "same_as_central": "Evaluated (equals the central value)",
               "invalid_range": "Not evaluated: range does not match the workspace",
               "invalid_input": "Not evaluated: outside the parameter's domain",
               "domain_error": "Not evaluated: trajectory outside the equation's domain",
               "calculation_error": "Not evaluated: not finite", "central_unavailable": "Not evaluated: central not calculated"}
CMP_STATUS = {"compared": "Compared", "incompatible": "Not comparable", "unavailable": "Unavailable",
              "no_shared_points": "No shared point", "no_shared_dates": "No shared date"}
AGG_STATUS = {"summarised": "Summarised", "summarised_available_case": "Summarised (available points only)",
              "withheld": "Withheld", "incompatible": "Not meaningful here", "unavailable": "Unavailable"}
CMP_QUANTITY_LABELS = {"value": "Values as calculated", "change_from_initial": "Change from each series' own start"}
AGG_QUANTITY_LABELS = {"change_from_initial": "Change from each point's own start", "value": "Values as calculated",
                       "difference_from_reference": "Intervention minus reference"}
BASIS_LABELS = {"equal_points": "Equal points (descriptive)", "user_stated_shoreline_length": "Shoreline length you state",
                "user_stated_area": "Area you state", "user_stated_other": "Other (explain)"}
MISSING_LABELS = {"withhold": "Withhold", "available_case": "Use available points"}
REPORT_DOWNLOADS = {  # replay.artifacts file name -> (button label, icon, MIME type)
    "report.html": ("Report (HTML)", ":material/description:", "text/html"),
    "analysis_export.json": ("Analysis configuration (JSON)", ":material/data_object:", "application/json"),
    "results.csv": ("Central results (CSV)", ":material/table_view:", "text/csv"),
    "results_manifest.json": ("Central result record (JSON)", ":material/receipt_long:", "application/json"),
    "sensitivity.json": ("Sensitivity results (JSON)", ":material/receipt_long:", "application/json"),
    "sensitivity.csv": ("Sensitivity rows (CSV)", ":material/table_view:", "text/csv"),
    "analysis_results.json": ("Comparisons and summaries (JSON)", ":material/compare_arrows:", "application/json"),
    "workspace.json": ("Workspace snapshot (JSON)", ":material/data_object:", "application/json"),
    "analysis.json": ("Analysis settings (JSON)", ":material/tune:", "application/json"),
    "outcomes.html": ("Three outcomes (HTML)", ":material/view_column:", "text/html"),
    "outcomes.csv": ("Three outcomes (CSV)", ":material/table_view:", "text/csv"),
    "outcomes.json": ("Three outcomes and ledger (JSON)", ":material/receipt_long:", "application/json"),
}


def _an() -> dict:
    d = _draft() or {}
    a = st.session_state.get(ANALYSIS)
    if a is None or a.get("workspace_id") != d.get("workspace_id"):
        a = AN.empty(d.get("workspace_id", ""))
        st.session_state[ANALYSIS] = a
    return a


def _floor() -> int:
    """A session counter, so IDs of removed ranges, comparisons and summaries are not reused."""
    n = int(st.session_state.get(ANEXT, 1) or 1)
    st.session_state[ANEXT] = n + 1
    return n


def _variable_params(s: dict) -> dict:
    """Numeric equation inputs of a scenario that a range can vary: name -> Parameter (unit resolved)."""
    c = ED.contract_of(s)
    if c is None:
        return {}
    md = s.get("endpoint_metadata") or {}
    out = {}
    for role in EQ.ROLES:
        if role == "intervention" and not s.get("intervention"):
            continue
        out.update(c.params(role, md))
    return out


def _param_label(param: str, unit: str) -> str:
    return PARAM_TEXT.get(param, (param,))[0].replace("{unit}", unit or "unit not chosen")


def _add_range() -> None:
    d, sid = _draft(), st.session_state.get(SCEN)
    s = ED.scenario(d, sid) if sid else None
    g = lambda part: st.session_state.get(key("rng_new", part))          # noqa: E731
    pid, param, lo, hi = g("point"), g("param"), g("low"), g("high")
    basis, origin = (g("basis") or "").strip(), g("origin") or "user_assumption"
    params = _variable_params(s) if s else {}
    missing = [m for m, bad in (("choose a point", pid is None), ("choose an input", param not in params),
                                ("enter the low bound", lo is None), ("enter the high bound", hi is None),
                                ("explain why you chose these bounds", not basis)) if bad]
    if missing:
        st.session_state[FLASH] = ("error", "No range was added: " + "; ".join(missing) + ". Nothing is defaulted.")
        return
    rid = AN.add_range(_an(), sid, pid, param, params[param].unit, lo, hi, origin, basis, floor=_floor())
    st.session_state[FLASH] = ("success", f"Added range {rid}. Nothing has been evaluated yet: review the plan and press "
                                          "'Run sensitivity'.")


def _set_range(rid: str, field_: str) -> None:
    AN.set_range_field(_an(), rid, field_, st.session_state.get(key("rg", rid, field_)))


def _remove_an(kind: str, item_id: str) -> None:
    AN.remove_item(_an(), kind, item_id)


def _run_sensitivity() -> None:
    ws, problems = ED.check(_draft())
    a, aprob = AN.check(_an())
    if ws is None or a is None:
        st.session_state[FLASH] = ("error", "Nothing was evaluated. " + _problem_text(problems or aprob))
        return
    try:
        sres = SE.run(ws, a)
    except (AN.AnalysisError, WS.WorkspaceError) as exc:
        st.session_state[FLASH] = ("error", "Nothing was evaluated. " + _problem_text(exc.problems))
        return
    st.session_state[SENS] = {"sha": sres.sensitivity_sha256, "result": sres, "workspace": ws,
                              "record": SE.record_text(sres, ws), "csv": SE.csv_text(sres)}


def _central_text(d: dict, r: dict) -> str:
    if ED.scenario(d, r["scenario_id"]) is None:
        return "scenario no longer in the workspace"
    for role in EQ.ROLES:
        inp = ED.get_input(d, r["scenario_id"], role, r["point_id"], r["parameter"])
        if inp is not None:
            if inp.get("value") is None:
                return "central value not entered (never treated as zero)"
            return (f"central value now {inp['value']:g} {inp.get('unit', '')} "
                    f"({ORIGIN_LABELS.get(inp['origin'], inp['origin']).lower()})")
    return "this input is not in the scenario (or the point is not selected)"


def _analysis_panel(d: dict) -> None:
    st.subheader("Sensitivity, comparisons and summaries (optional)")
    st.caption("Advanced and optional. The central results above come first; nothing here changes them, and evidence is "
               "never required. No probability, confidence interval or treatment ranking is produced.")
    ws, _problems = ED.check(d)
    cfg = _an()
    a, aprob = AN.check(cfg)
    res = st.session_state.get(RESULT)
    run_current = bool(ws and res and res["input_sha256"] == WS.input_identity(ws)["input_sha256"])
    if aprob:
        with st.container(border=True):
            st.markdown("**The analysis settings need attention; nothing in them is evaluated until fixed.**")
            for p, m in aprob[:12]:
                st.markdown(f"- `{p}`: {m}")
    # Keyed, state-tracking expanders: a status message added above them on a rerun must not collapse the section the user
    # is working in (found in the S6 browser check). The bodies still render on every run.
    section = lambda title, icon, name: st.expander(title, icon=icon, key=key("an_exp", name), on_change="rerun")  # noqa: E731
    with section("Sensitivity ranges (one input at a time)", ":material/tune:", "sens"):
        _sensitivity_panel(d, ws, cfg, a)
    with section("Compare scenarios or points", ":material/compare_arrows:", "cmp"):
        _comparisons_panel(d, ws, cfg, a, res if run_current else None)
    with section("Weighted summary across points", ":material/functions:", "agg"):
        _aggregation_panel(d, ws, cfg, a, res if run_current else None)
    with section("Report and analysis export", ":material/description:", "rep"):
        _report_panel(d, ws, a, run_current)


def _sensitivity_panel(d: dict, ws, cfg: dict, a) -> None:
    st.markdown(f"**{AN.METHOD_LABEL}** Each input below moves to its low and then its high bound while every other input "
                "stays at its central value, using the same equations and domain checks as the central calculation.")
    st.caption(AN.ENVELOPE_NOTE + " Bounds are your assumptions: nothing is defaulted or taken from benchmark errors. Dates, "
               "metadata and intervention schedules stay fixed.")
    sid = st.session_state.get(SCEN)
    s = ED.scenario(d, sid) if sid else None
    params = _variable_params(s) if s else {}
    pnames = {p["point_id"]: p.get("name") or p["point_id"] for p in d.get("points", [])}
    if s is None or not params:
        st.caption("Select a scenario with an implemented equation (Scenarios section) to add a range for its inputs.")
    else:
        with st.form(key("rng_form"), border=True):
            st.markdown(f"Add a range in scenario **{s.get('name')}** ({sid})")
            c1, c2 = st.columns(2)
            c1.selectbox("Point", s.get("point_ids", []), index=None, placeholder="Choose a point",
                         format_func=lambda x: f"{pnames.get(x, x)} ({x})", key=key("rng_new", "point"))
            c2.selectbox("Input to vary", list(params), index=None, placeholder="Choose an input",
                         format_func=lambda x: _param_label(x, params[x].unit), key=key("rng_new", "param"))
            c3, c4, c5 = st.columns(3)
            c3.number_input("Low bound (input's unit)", value=None, step=0.1, format="%.4f", placeholder="Required",
                            key=key("rng_new", "low"))
            c4.number_input("High bound (input's unit)", value=None, step=0.1, format="%.4f", placeholder="Required",
                            key=key("rng_new", "high"))
            origins = ["user_assumption"] + (["demonstration_fixture"] if d.get("demonstration") else [])
            c5.selectbox("Range origin", origins, format_func=lambda o: ORIGIN_LABELS.get(o, o), key=key("rng_new", "origin"),
                         help="A range is always an assumption, even when the central value was adopted from evidence.")
            st.text_input("Why these bounds?", key=key("rng_new", "basis"), placeholder="Required: the reasoning behind them")
            st.form_submit_button("Add range", on_click=_add_range, icon=":material/add:")
    ranges = cfg.get("sensitivity", {}).get("ranges", [])
    snames = {x["scenario_id"]: x.get("name") or x["scenario_id"] for x in d.get("scenarios", [])}
    for r in ranges:
        rid = r["range_id"]
        with st.container(border=True):
            st.markdown(f"**{rid}** · {_param_label(r['parameter'], r['unit'])} at {pnames.get(r['point_id'], r['point_id'])} "
                        f"({r['point_id']}) · scenario {snames.get(r['scenario_id'], r['scenario_id'])}")
            text = _central_text(d, r)
            st.caption(f"{text[0].upper() + text[1:]}. Range origin: {ORIGIN_LABELS.get(r['origin'], r['origin'])}. "
                       f"Basis: {r.get('basis') or '-'}")
            c1, c2, c3, c4 = st.columns([3, 3, 2, 2], vertical_alignment="bottom")
            c1.number_input(f"Low ({r['unit']})", value=r.get("low"), step=0.1, format="%.4f", placeholder="Required",
                            key=key("rg", rid, "low"), on_change=_set_range, args=(rid, "low"))
            c2.number_input(f"High ({r['unit']})", value=r.get("high"), step=0.1, format="%.4f", placeholder="Required",
                            key=key("rg", rid, "high"), on_change=_set_range, args=(rid, "high"))
            c3.toggle("Active", value=bool(r.get("active", True)), key=key("rg", rid, "active"), on_change=_set_range,
                      args=(rid, "active"))
            c4.button("Remove", key=key("rg", rid, "rm"), on_click=_remove_an, args=("range", rid), icon=":material/delete:",
                      type="tertiary")
    if not ranges:
        st.caption("No range yet. Without a range, nothing is varied.")
        return
    if ws is None or a is None:
        st.caption("The workspace and the analysis settings must both be valid before the plan can be made.")
        return
    pl = SE.plan(ws, a)
    act = len(a.active_ranges)
    st.markdown(f"**Plan:** {act} active range(s), {pl.requested} perturbations: {pl.runs_to_calculate} to calculate, "
                f"{pl.reused} equal to the central value (reused), {pl.not_evaluable} cannot be evaluated. About "
                f"{pl.estimated_rows:,} rows. Limits: {AN.MAX_RUNS} runs and {AN.MAX_ROWS:,} rows.")
    for it in pl.items:
        if it["action"] in ("invalid_range", "central_unavailable"):
            st.caption(f":material/error: {it['run_id']}: " + ("; ".join(it["reasons"]) or SE.STATUSES[it["action"]]))
    for m in pl.limit_reasons:
        st.error(m, icon=":material/block:")
    st.button("Run sensitivity", key=key("sens_run"), on_click=_run_sensitivity, type="primary", icon=":material/tune:",
              disabled=not (pl.within_limits and act))
    stored = st.session_state.get(SENS)
    if stored is None:
        st.caption("No sensitivity results yet.")
        return
    if stored["sha"] != AN.identity(ws, a)["sensitivity_sha256"]:
        st.warning("These sensitivity results belong to earlier bounds or central inputs and are not shown. Run sensitivity "
                   "again for the current settings.", icon=":material/history:", title="Sensitivity results are out of date")
        return
    if stored["result"].workspace_identity["input_sha256"] != WS.input_identity(ws)["input_sha256"]:
        st.caption(f":material/info: These values are current: no varied scenario changed. The downloadable record below names "
                   f"the workspace it was evaluated on (input ID {stored['result'].workspace_identity['input_id']}); the "
                   "report bundle under 'Report and analysis export' records the current snapshot.")
    _sensitivity_results(stored)


def _sensitivity_results(stored: dict) -> None:
    sres, sws = stored["result"], stored["workspace"]
    (st.success if sres.complete else st.warning)(sres.status_text(), icon=":material/rule:",
                                                   title="Complete" if sres.complete else "Incomplete analysis")
    rows = SE.summary(sres, sws)
    qs = [q for q in SE.QUANTITIES if any(x.get("quantity") == q for x in rows)] or (["intervention"] if rows else [])
    names = {p.point_id: p.name for p in sws.points}
    if qs:
        q = st.segmented_control("Summary quantity", qs, default="intervention" if "intervention" in qs else qs[0],
                                 format_func=QUANTITY_LABELS.get, required=True, key=key("sens_q"))
        order = SE.display_order(rows, q)
        # Numbers first, so a 390 px screen sees them next to the pinned range ID (browser check).
        table = [{"Range": x["range_id"], "Central": x.get("central"), "At low": x.get("low_value"),
                  "At high": x.get("high_value"), "Change at low": x.get("low_change"),
                  "Change at high": x.get("high_change"), "Unit": x.get("unit", ""), "Status": x["status"],
                  "Position": str(x["position"]) if x["position"] is not None else "not ranked",
                  "Tie": "tie" if x["tied"] else "", "Point": names.get(x["point_id"], x["point_id"]),
                  "Input": _param_label(x["parameter"], x["parameter_unit"]), "Low bound": x["low"], "High bound": x["high"],
                  "Evaluated min": x.get("min"), "Evaluated max": x.get("max"), "Detail": x["detail"]}
                 for x in order]
        fmt = st.column_config.NumberColumn(format="%.4f")
        st.dataframe(pd.DataFrame(table), hide_index=True, alt="One-input-at-a-time sensitivity summary at each end date",
                     column_config={"Range": st.column_config.TextColumn(pinned=True),
                                    **{c: fmt for c in ("Central", "At low", "At high", "Change at low", "Change at high",
                                                        "Evaluated min", "Evaluated max", "Low bound", "High bound")}})
        st.caption("Order: largest evaluated spread first; equal spreads share a position. This is a display convention, "
                   "not an importance ranking or a recommendation. Incomplete inputs are listed last and not ranked. "
                   "Minimum and maximum come from the evaluated results, not from the bound order.")
    with st.expander("Every perturbation and its status", icon=":material/list:"):
        st.dataframe(pd.DataFrame([{"Run": p.run_id, "Status": SENS_STATUS.get(p.status, p.status),
                                    "Changed field": p.field_path or "-", "Central": p.central, "Perturbed": p.value,
                                    "Unit": p.unit, "Input origin": ORIGIN_LABELS.get(p.input_origin, p.input_origin),
                                    "Reason": " ".join(p.reasons) or "-", "Calculation ID": p.calculation_id or "-"}
                                   for p in sres.perturbations]), hide_index=True,
                     alt="Status of every requested perturbation")
    targets = sorted({(p.scenario_id, p.point_id) for p in sres.perturbations
                      if sres.central.get(p.scenario_id) is not None and sres.central[p.scenario_id].calculated})
    if targets:
        t = st.selectbox("Envelope at", targets, key=key("sens_env"),
                         format_func=lambda t: f"{names.get(t[1], t[1])} ({t[1]}) · scenario {t[0]}")
        _envelope_chart(sres, sws, *t)
    with st.container(horizontal=True):
        st.download_button("Sensitivity results (JSON)", stored["record"],
                           file_name=f"{sres.workspace_id}__{sres.sensitivity_sha256[:16]}__sensitivity.json",
                           mime="application/json", key=key("dl_sens_json"), icon=":material/receipt_long:")
        st.download_button("Sensitivity rows (CSV)", stored["csv"],
                           file_name=f"{sres.workspace_id}__{sres.sensitivity_sha256[:16]}__sensitivity.csv",
                           mime="text/csv", key=key("dl_sens_csv"), icon=":material/table_view:")
    with st.popover("Check a downloaded sensitivity record", icon=":material/compare_arrows:"):
        f = st.file_uploader("Sensitivity results JSON", type=["json"], key=key("sens_replay"))
        if f is not None:
            out = SE.compare_record(f.getvalue(), sres)
            if out["status"] == "matches":
                st.success("The record matches this evaluation: same sensitivity identity and the same status and "
                           "calculation ID for every run.", icon=":material/verified:")
            elif out["status"] == "unreadable":
                st.error(f"Not a sensitivity record: {out['reason']}.")
            else:
                st.warning("The record differs from this evaluation"
                           + ("" if out["same_sensitivity_identity"] else " (different bounds or central inputs)")
                           + (": " + ", ".join(out["differing_runs"]) if out["differing_runs"] else "."))


def _envelope_chart(sres, sws, sid: str, pid: str) -> None:
    s = sws.scenario(sid)
    env = pd.DataFrame(SE.envelope(sres, sid, pid))
    if env.empty:
        return
    unit = sres.central[sid].unit
    dom = ["Central: " + WS.REFERENCE_LABEL.lower(), "Central: assumed intervention"]
    env["seq"] = range(len(env))
    env["Arm"] = env["arm"].map({RT.REFERENCE_ARM: dom[0], RT.INTERVENTION_ARM: dom[1]})
    env["date"] = pd.to_datetime(env["date"])
    scale = alt.Scale(domain=dom, range=[BLUE, TEAL])
    tips = [alt.Tooltip("date:T", title="Date"), alt.Tooltip("Arm:N"),
            alt.Tooltip("low_env:Q", title=f"Evaluated min ({unit})", format=".3f"),
            alt.Tooltip("min_from:N", title="Min from"),
            alt.Tooltip("high_env:Q", title=f"Evaluated max ({unit})", format=".3f"),
            alt.Tooltip("max_from:N", title="Max from")]
    # One explicitly coloured band per arm (a shared color encoding on the area drew nothing in the browser check).
    bands = [alt.Chart(env[env["Arm"] == arm]).mark_area(color=col, opacity=0.28, interpolate="linear").encode(
        x=alt.X("date:T", title="Date"), y=alt.Y("low_env:Q", title=_axis_title(s, unit)), y2="high_env:Q", tooltip=tips)
        for arm, col in zip(dom, (BLUE, TEAL)) if (env["Arm"] == arm).any()]
    line = alt.Chart(env).mark_line(strokeWidth=2.5).encode(
        x="date:T", y="central:Q", order=alt.Order("seq:Q"),
        color=alt.Color("Arm:N", scale=scale, legend=alt.Legend(title=None, orient="bottom", direction="vertical",
                                                                labelLimit=0)),
        strokeDash=alt.StrokeDash("Arm:N", legend=None, scale=alt.Scale(domain=dom, range=[[6, 3], [1, 0]])))
    st.altair_chart(alt.layer(*bands, line).properties(height=300), theme="streamlit", width="stretch")
    complete = bool(env["complete"].all())
    st.caption("Lines: central values. Shaded bands: span of the evaluated one-at-a-time perturbations at this point, not an "
               "interval of any kind." + ("" if complete else " INCOMPLETE: at least one perturbation of an input at this "
                                                                "point was not evaluated, so the band omits it."))


def _add_comparison() -> None:
    g = lambda part: st.session_state.get(key("cmp", part))              # noqa: E731
    s1, s2 = g("s1"), g("s2")
    a1, a2 = g("a1") or RT.INTERVENTION_ARM, g("a2") or RT.INTERVENTION_ARM
    pair, p1, p2 = bool(g("pair")), g("p1"), g("p2")
    if not s1 or not s2 or (pair and (not p1 or not p2)):
        st.session_state[FLASH] = ("error", "No comparison was added: choose both scenarios"
                                   + (" and both points." if pair else "."))
        return
    first = {"scenario_id": s1, "arm": a1, **({"point_id": p1} if pair else {})}
    second = {"scenario_id": s2, "arm": a2, **({"point_id": p2} if pair else {})}
    if first == second:
        st.session_state[FLASH] = ("error", "No comparison was added: both sides are the same series.")
        return
    cid = AN.add_comparison(_an(), first, second, g("q") or "value", floor=_floor())
    st.session_state[FLASH] = ("success", f"Added comparison {cid}.")


def _series_text(ref, snames, pnames) -> str:
    return (f"{snames.get(ref.scenario_id, ref.scenario_id)} · {ARM_SHORT.get(ref.arm, ref.arm).lower()}"
            + (f" · {pnames.get(ref.point_id, ref.point_id)}" if ref.point_id else ""))


def _comparisons_panel(d: dict, ws, cfg: dict, a, res) -> None:
    st.caption(CP.COMPARISON_LABEL + " Only the same endpoint and unit are compared (chemistry also needs the same analyte, "
               "matrix, depth and basis). Common-time rule: " + CP.COMMON_TIME_RULE + ".")
    sids = ED.scenario_ids(d)
    snames = {x["scenario_id"]: x.get("name") or x["scenario_id"] for x in d.get("scenarios", [])}
    pnames = {p["point_id"]: p.get("name") or p["point_id"] for p in d.get("points", [])}
    sfmt = lambda x: f"{snames.get(x, x)} ({x})"                        # noqa: E731
    pfmt = lambda x: f"{pnames.get(x, x)} ({x})"                        # noqa: E731
    with st.form(key("cmp_form"), border=True):
        c1, c2 = st.columns(2)
        c1.selectbox("First scenario", sids, key=key("cmp", "s1"), format_func=sfmt)
        c1.segmented_control("First arm", list(ARM_SHORT), default=RT.INTERVENTION_ARM, format_func=ARM_SHORT.get,
                             required=True, key=key("cmp", "a1"))
        c2.selectbox("Second scenario", sids, key=key("cmp", "s2"), format_func=sfmt)
        c2.segmented_control("Second arm", list(ARM_SHORT), default=RT.INTERVENTION_ARM, format_func=ARM_SHORT.get,
                             required=True, key=key("cmp", "a2"))
        st.selectbox("Quantity", list(AN.COMPARISON_QUANTITIES), key=key("cmp", "q"), format_func=CMP_QUANTITY_LABELS.get)
        st.toggle("Compare two named points (otherwise points are matched by ID)", key=key("cmp", "pair"))
        p1, p2 = st.columns(2)
        p1.selectbox("First point", ED.point_ids(d), index=None, placeholder="Only for named points", format_func=pfmt,
                     key=key("cmp", "p1"))
        p2.selectbox("Second point", ED.point_ids(d), index=None, placeholder="Only for named points", format_func=pfmt,
                     key=key("cmp", "p2"))
        st.form_submit_button("Add comparison", on_click=_add_comparison, icon=":material/add:")
    if not cfg.get("comparisons"):
        st.caption("No comparison yet.")
        return
    if res is None:
        st.info("Calculate all scenarios (Results) to see comparisons for the current inputs.", icon=":material/calculate:")
    for c in (a.comparisons if a is not None else ()):
        with st.container(border=True):
            top = st.columns([5, 1], vertical_alignment="center")
            top[0].markdown(f"**{c.comparison_id}** · second minus first: {_series_text(c.second, snames, pnames)} − "
                            f"{_series_text(c.first, snames, pnames)} · {CMP_QUANTITY_LABELS.get(c.quantity, c.quantity)}")
            top[1].button("Remove", key=key("cmp", c.comparison_id, "rm"), on_click=_remove_an,
                          args=("comparison", c.comparison_id), icon=":material/delete:", type="tertiary")
            if res is None or ws is None:
                continue
            out = CP.compare(ws, res["run"], c)
            label = CMP_STATUS.get(out.status, out.status)
            if out.status == "compared":
                st.success(f"{label}: {len(out.rows)} rows. Temporal support: {out.temporal_support}.",
                           icon=":material/check_circle:")
            else:
                st.error(f"{label}: " + " ".join(out.reasons), icon=":material/block:")
            for n in out.notes:
                st.caption(f":material/info: {n}")
            if out.rows:
                # Difference right after the point and date, so a 390 px screen sees it (browser check).
                st.dataframe(pd.DataFrame([{"Points": r["first_point"] if r["first_point"] == r["second_point"]
                                            else f"{r['first_point']} / {r['second_point']}", "Date": r["date"],
                                            f"Second minus first ({out.difference_unit})": r["difference"],
                                            f"First ({out.unit})": r["first"], f"Second ({out.unit})": r["second"],
                                            "Event side": r["side"] or "-"}
                                           for r in out.rows]), hide_index=True,
                             alt=f"Comparison {c.comparison_id} rows on shared dates",
                             column_config={"Points": st.column_config.TextColumn(pinned=True)})


def _add_aggregation() -> None:
    d = _draft()
    sid = st.session_state.get(key("agg_new_s"))
    s = ED.scenario(d, sid) if sid else None
    if s is None or not s.get("point_ids"):
        st.session_state[FLASH] = ("error", "Choose a scenario with at least one point first.")
        return
    arm = RT.INTERVENTION_ARM if s.get("intervention") else RT.REFERENCE_ARM
    q = "change_from_initial" if s.get("endpoint") == EQ.RETREAT_ENDPOINT else "value"
    gid = AN.add_aggregation(_an(), sid, list(s["point_ids"]), arm, q, floor=_floor())
    st.session_state[FLASH] = ("success", f"Added weighted summary {gid} with equal weights for every point. Change the "
                                          "weights and their basis below; nothing is weighted by area automatically.")


def _akey(gid: str, *parts) -> str:
    r = st.session_state.get(REV, {}).get(f"ag|{gid}", 0)
    return key("agg", gid, *parts) + (f"~{r}" if r else "")


def _set_agg(gid: str, field_: str) -> None:
    AN.set_aggregation_field(_an(), gid, field_, st.session_state.get(_akey(gid, field_)))


def _set_agg_weight(gid: str, pid: str) -> None:
    AN.set_weight(_an(), gid, pid, st.session_state.get(_akey(gid, "w", pid)))


def _set_agg_points(gid: str) -> None:
    wanted = list(st.session_state.get(_akey(gid, "points")) or [])
    for g in _an().get("aggregations", []):
        if g["aggregation_id"] == gid:
            old = {w["point_id"]: w["weight"] for w in g["weights"]}
            g["weights"] = [{"point_id": p, "weight": old.get(p, 1.0)} for p in wanted]
    _bump(f"ag|{gid}")                                          # redraw the weight fields for the new point list


def _aggregation_panel(d: dict, ws, cfg: dict, a, res) -> None:
    st.caption(CP.AGG_LABEL + " Point-level results stay available above. Shoreline offsets are never summed, and an "
               "averaged concentration is not contaminant mass.")
    sids = ED.scenario_ids(d)
    snames = {x["scenario_id"]: x.get("name") or x["scenario_id"] for x in d.get("scenarios", [])}
    pnames = {p["point_id"]: p.get("name") or p["point_id"] for p in d.get("points", [])}
    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.selectbox("Scenario to summarise", sids, key=key("agg_new_s"), format_func=lambda x: f"{snames.get(x, x)} ({x})")
        st.button("Add weighted summary", key=key("agg_add"), on_click=_add_aggregation, icon=":material/add:")
    sens = st.session_state.get(SENS)
    use_sens = (sens["result"] if sens and ws is not None and a is not None
                and sens["sha"] == AN.identity(ws, a)["sensitivity_sha256"] else None)
    by_id = {g.aggregation_id: g for g in (a.aggregations if a is not None else ())}
    for g in cfg.get("aggregations", []):
        gid = g["aggregation_id"]
        s = ED.scenario(d, g["scenario_id"])
        with st.container(border=True):
            top = st.columns([5, 1], vertical_alignment="center")
            top[0].markdown(f"**{gid}** · scenario {snames.get(g['scenario_id'], g['scenario_id'])}")
            top[1].button("Remove", key=key("agg", gid, "rm"), on_click=_remove_an, args=("aggregation", gid),
                          icon=":material/delete:", type="tertiary")
            c1, c2 = st.columns(2)
            c1.segmented_control("Arm", list(ARM_SHORT), default=g["arm"], format_func=ARM_SHORT.get, required=True,
                                 key=_akey(gid, "arm"), on_change=_set_agg, args=(gid, "arm"))
            qopts = list(AN.AGG_QUANTITIES)
            c2.selectbox("Quantity", qopts, index=qopts.index(g["quantity"]) if g["quantity"] in qopts else 0,
                         format_func=AGG_QUANTITY_LABELS.get, key=_akey(gid, "quantity"), on_change=_set_agg,
                         args=(gid, "quantity"))
            options = list(dict.fromkeys(list((s or {}).get("point_ids", [])) + [w["point_id"] for w in g["weights"]]))
            st.session_state[_akey(gid, "points")] = [w["point_id"] for w in g["weights"]]
            st.multiselect("Points in this summary", options, key=_akey(gid, "points"),
                           format_func=lambda x: f"{pnames.get(x, x)} ({x})", on_change=_set_agg_points, args=(gid,))
            if g["weights"]:
                wcols = st.columns(min(3, len(g["weights"])))
                for i, w in enumerate(g["weights"]):
                    wcols[i % len(wcols)].number_input(f"Weight: {pnames.get(w['point_id'], w['point_id'])}",
                                                       min_value=0.0, value=w["weight"], step=0.5, placeholder="Required",
                                                       key=_akey(gid, "w", w["point_id"]), on_change=_set_agg_weight,
                                                       args=(gid, w["point_id"]))
            b1, b2 = st.columns(2)
            bopts = list(AN.WEIGHT_BASES)
            b1.selectbox("Weight basis", bopts, index=bopts.index(g["weight_basis"]) if g["weight_basis"] in bopts else 0,
                         format_func=BASIS_LABELS.get, key=_akey(gid, "weight_basis"), on_change=_set_agg,
                         args=(gid, "weight_basis"))
            b2.segmented_control("If a weighted point is unavailable", list(AN.MISSING_POLICIES), default=g["missing_policy"],
                                 format_func=MISSING_LABELS.get, required=True, key=_akey(gid, "missing_policy"),
                                 on_change=_set_agg, args=(gid, "missing_policy"))
            st.text_input("Where do these weights come from?", value=g.get("explanation", ""),
                          key=_akey(gid, "explanation"), on_change=_set_agg, args=(gid, "explanation"),
                          placeholder="Required unless the basis is equal points")
            if (s or {}).get("endpoint") == EQ.RETREAT_ENDPOINT and g["quantity"] == "value":
                st.text_input("Documented shared absolute datum (required to average absolute offsets)",
                              value=g.get("shared_datum", ""), key=_akey(gid, "shared_datum"), on_change=_set_agg,
                              args=(gid, "shared_datum"))
            ga = by_id.get(gid)
            if ga is None or ws is None:
                continue
            if res is None:
                st.info("Calculate all scenarios (Results) to see this summary for the current inputs.",
                        icon=":material/calculate:")
                continue
            _aggregation_result(CP.aggregate(ws, res["run"], ga, use_sens), pnames)


def _aggregation_result(out, pnames: dict) -> None:
    label = AGG_STATUS.get(out.status, out.status)
    if out.shown:
        end = out.rows[-1]
        (st.success if out.status == "summarised" else st.warning)(
            f"{label}. Weighted mean at {end['date']}: {end['value']:.4f} {out.unit}.", icon=":material/functions:")
    else:
        st.error(f"{label}: " + " ".join(out.reasons), icon=":material/block:")
    if out.weights:
        st.dataframe(pd.DataFrame([{"Point": pnames.get(w["point_id"], w["point_id"]), "Point ID": w["point_id"],
                                    "Stated weight": w["stated_weight"],
                                    "Normalised (as stated)": w["normalized_weight_stated"],
                                    "Normalised (used)": w["normalized_weight_used"], "Included": w["why"]}
                                   for w in out.weights]), hide_index=True, alt="Weights of this summary",
                     column_config={"Normalised (as stated)": st.column_config.NumberColumn(format="%.4f"),
                                    "Normalised (used)": st.column_config.NumberColumn(format="%.4f")})
    for n in out.notes:
        st.caption(f":material/info: {n}")
    if out.shown:
        st.caption(f"Temporal support: {out.temporal_support}.")
        with st.expander("Summary rows", icon=":material/table:"):
            st.dataframe(pd.DataFrame([{"Date": r["date"], "Event side": r["side"] or "-",
                                        f"Weighted mean ({out.unit})": r["value"]} for r in out.rows]),
                         hide_index=True, alt="Weighted summary by date")
    if out.sensitivity:
        st.caption(out.sensitivity_note)
        st.dataframe(pd.DataFrame([{"Run": x["run_id"], "Status": SENS_STATUS.get(x["status"], x["status"]),
                                    "Varied point": x["varied_point"] or "-", f"Summary at end ({out.unit})": x["value"],
                                    "Change from central": x["change"]} for x in out.sensitivity]),
                     hide_index=True, alt="Weighted summary for each evaluated sensitivity run")


def _prepare_report() -> None:
    d = _draft()
    ws, _problems = ED.check(d)
    a, aprob = AN.check(_an())
    res = st.session_state.get(RESULT)
    if ws is None or a is None or res is None or res["input_sha256"] != WS.input_identity(ws)["input_sha256"]:
        st.session_state[FLASH] = ("error", "No report was prepared: calculate all scenarios for the current inputs first"
                                            + (" and fix the analysis settings." if aprob else "."))
        return
    ident, wid = AN.identity(ws, a), WS.input_identity(ws)
    # The bundle is evaluated from this snapshot by the same path as the command line (replay.evaluate), so every file in it,
    # including the sensitivity record and the identities it embeds, describes exactly this snapshot (S7 browser finding: a
    # sensitivity record evaluated before an unrelated scenario was added carried the earlier workspace identity).
    try:
        ev = RY.evaluate(ws, a)
    except (AN.AnalysisError, WS.WorkspaceError) as exc:
        st.session_state[FLASH] = ("error", "No report was prepared. " + _problem_text(exc.problems))
        return
    sres = ev.sensitivity
    runtime = WS.runtime_provenance()
    files = RY.artifacts(ws, a, ev, runtime, ED.reverify(d))
    st.session_state[REPORT] = {
        "input_sha256": wid["input_sha256"], "input_id": wid["input_id"], "analysis_sha256": ident["analysis_sha256"],
        "analysis_id": ident["analysis_id"], "workspace_id": ws.workspace_id, "files": files,
        "html": files["report.html"], "export": files["analysis_export.json"], "with_sensitivity": sres is not None}
    st.session_state[FLASH] = ("success", f"Prepared the report for input ID {wid['input_id']} and analysis ID "
                                          f"{ident['analysis_id']}" + (" with sensitivity results." if sres else "."))


def _report_panel(d: dict, ws, a, run_current: bool) -> None:
    st.caption("The report and the files below describe one calculated snapshot: the inputs, assumptions and results at the "
               "moment you prepare it. Later edits are not included until you prepare it again. User text is escaped, "
               "and the report contains no script and no link built from imported text.")
    if a is not None and a.active_ranges:
        st.caption(":material/info: Preparing the report recalculates the central results, the active sensitivity ranges, "
                   "comparisons and summaries from the current snapshot, exactly as the command-line replay does.")
    st.button("Prepare report from the current results", key=key("rep_go"), on_click=_prepare_report,
              icon=":material/description:", disabled=not (run_current and a is not None),
              help="Needs current central results (Calculate all scenarios) and valid analysis settings.")
    rep = st.session_state.get(REPORT)
    if rep is None:
        return
    current = (ws is not None and a is not None and rep["input_sha256"] == WS.input_identity(ws)["input_sha256"]
               and rep["analysis_sha256"] == AN.identity(ws, a)["analysis_sha256"])
    if current:
        st.caption(f"Prepared for input ID {rep['input_id']} and analysis ID {rep['analysis_id']}"
                   + (", with sensitivity results." if rep["with_sensitivity"] else ", without sensitivity results."))
    else:
        st.warning(f"This report was prepared from an earlier snapshot (input ID {rep['input_id']}, analysis ID "
                   f"{rep['analysis_id']}); it does not include later edits. Prepare it again to describe the current "
                   "inputs.", icon=":material/history:", title="Report is from an earlier snapshot")
    stem = f"{rep['workspace_id']}__{rep['analysis_id']}"
    with st.container(horizontal=True):
        for name, text in rep["files"].items():
            label, icon, mime = REPORT_DOWNLOADS[name]
            st.download_button(label, text, file_name=f"{stem}__{name}", mime=mime, key=key("dl_rep", name), icon=icon,
                               type="primary" if current and name == "report.html" else "secondary")
    st.caption("To replay these files independently: python -m src.shoreline_remediation.scenario_studio run --input "
               f"{stem}__analysis_export.json --output <new folder> --reference <the other downloaded files>. Nothing "
               "downloaded here is used as input except the analysis export.")


def _save_panel(d: dict) -> None:
    st.subheader("Save the workspace")
    try:
        text = ED.dumps(d)
    except WS.WorkspaceError:
        st.caption("The workspace can be downloaded once it is valid (see the list under Results). Your edits stay on this "
                   "page while the browser tab is open.")
        return
    ws = WS.parse_text(text).workspace
    ident = WS.input_identity(ws)
    a, aprob = AN.check(_an())
    with st.container(horizontal=True):
        st.download_button("Download workspace JSON", text, file_name=f"{d['workspace_id']}__{ident['input_id']}.json",
                           mime="application/json", key=key("dl_workspace"), icon=":material/download:", type="primary")
        if a is not None and (a.ranges or a.comparisons or a.aggregations):
            aid = AN.identity(ws, a)["analysis_id"]
            st.download_button("Download workspace and analysis JSON", AN.export_text(ws, a),
                               file_name=f"{d['workspace_id']}__{aid}__analysis.json", mime="application/json",
                               key=key("dl_analysis"), icon=":material/data_object:",
                               help="Includes the sensitivity ranges, comparisons and weighted summaries")
    st.caption(f"Current inputs, input ID {ident['input_id']}. Import either file later with 'Start another workspace'"
               + (": the analysis settings are invalid, so only the workspace can be downloaded" if aprob else "")
               + ". Nothing is stored on a server.")
