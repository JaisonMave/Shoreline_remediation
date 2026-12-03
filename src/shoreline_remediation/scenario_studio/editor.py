"""Scenario Studio Stage S3: editing operations on a draft workspace (no Streamlit).

The dashboard page (ui_scenario_studio.py) keeps one draft workspace as a plain JSON-compatible dict. Every edit goes through a
function here, and the draft is validated by workspace.from_dict before anything is calculated. A draft may be incomplete or
invalid while the user works: check() reports the problems in plain language, and the page calculates nothing until they are
fixed. Calculation itself is scenario_studio.retreat.run; nothing here calculates.

Rules kept from the S1 contract:
- New points are hypothetical, with coordinates placed by the user (method 'user_placed'). Nothing here creates an observed
  station, and a UI control cannot change a point's designation.
- A point added to a scenario gets every required input as null with a missing_reason. No value is filled in, and no Louisiana
  or Grand Bay value is borrowed.
- Removing a point removes it from every scenario that selected it, together with its inputs there. The affected scenario IDs
  are returned so the page can say so.
- IDs are stable: renaming or moving a point keeps its point_id. IDs of deleted items are not reused within a draft.
- Imports are transactional: import_text() validates first and returns a new draft, or raises WorkspaceError and changes nothing.
"""
from __future__ import annotations

import copy
import datetime as dt
import secrets
from pathlib import Path

from src.shoreline_remediation.scenario_studio import equations as EQ, workspace as WS

ROOT = Path(__file__).resolve().parents[3]
GRAND_BAY_DEMO = ROOT / "examples" / "scenario_studio" / "grand_bay_three_hypothetical_points.json"
NOT_ENTERED = "not entered yet"
DEFAULT_BASIS = "User assumption entered in Scenario Studio; not a measured treatment effect."
UI_ORIGINS = ("user_assumption", "evidence_adopted", "demonstration_fixture")
ROLE_PARAMS = {role: tuple(EQ.RETREAT_PIECEWISE_RATE.params(role)) for role in EQ.ROLES}     # retreat (kept for callers)
ROLE_UNITS = {role: {k: p.unit for k, p in EQ.RETREAT_PIECEWISE_RATE.params(role).items()} for role in EQ.ROLES}
# S5: a new chemistry scenario needs a unit for its concentration inputs, so the unit selector starts at mg/kg. It is a visible
# choice the user can change; changing it clears every concentration value (no conversion is done).
NEW_METADATA = {EQ.CONC_EQUATION: {"analyte": "", "matrix": "", "depth_top": None, "depth_bottom": None, "depth_unit": "",
                                   "mass_basis": "", "concentration_unit": "mg/kg", "decay": ""}}
UNIT_CHANGED = "concentration unit changed; re-enter the value in the new unit"


def contract_of(s: dict):
    return EQ.CONTRACTS.get(s.get("equation"))


def _null_params(s: dict, role: str) -> dict:
    c = contract_of(s)
    if c is None:
        return {}
    return {k: _missing(par.unit) for k, par in c.params(role, s.get("endpoint_metadata") or {}).items()}
_NEXT = "_studio_next_id"           # draft-local counter key; stripped before validation or export


def _missing(unit: str) -> dict:
    return {"value": None, "unit": unit, "origin": "user_assumption", "missing_reason": NOT_ENTERED}


def _token() -> str:
    return secrets.token_hex(4)


# ---------------------------------------------------------------------------------------------------------------------
# Creating drafts

def grand_bay_demo() -> dict:
    """The labelled Grand Bay demonstration fixture (three hypothetical points, synthetic values)."""
    return import_text(GRAND_BAY_DEMO.read_bytes())


def blank(name: str, lat: float, lon: float, *, token: str | None = None, today: dt.date | None = None) -> dict:
    """A custom location with no points, no evidence and one empty retreat scenario. It is deliberately incomplete: check()
    asks for the first point and then for its inputs."""
    tok = token or _token()
    start = (today or dt.date.today()).replace(month=1, day=1)
    return {
        "schema_version": WS.SCHEMA_VERSION, "workspace_id": f"ws-{tok}",
        "title": f"{name.strip() or 'Custom location'} workspace", "description": "", "demonstration": False,
        "location": {"location_id": f"loc-{tok}", "name": name.strip() or "Custom location", "origin": "custom",
                     "crs": "EPSG:4326", "context": {"lat": lat, "lon": lon, "kind": "user_defined"}},
        "points": [],
        "scenarios": [_new_scenario("sc-1", "Scenario A", [], start, start.replace(year=start.year + 10))],
        "evidence_refs": [],
        _NEXT: 1,
    }


def _new_scenario(sid: str, name: str, point_ids: list, start: dt.date, end: dt.date,
                  endpoint: str = EQ.RETREAT_ENDPOINT, equation: str | None = None) -> dict:
    """An empty scenario for one endpoint: every input not entered. Retreat scenarios are built exactly as before S5.
    `equation` (S8.2) picks another supported version of the endpoint; the default is the endpoint's first version."""
    equation = equation or EQ.ENDPOINT_EQUATIONS[endpoint][0]
    if equation not in EQ.ENDPOINT_EQUATIONS[endpoint]:
        raise KeyError(f"{equation!r} is not a version of {endpoint!r}")
    s = {"scenario_id": sid, "name": name, "point_ids": list(point_ids), "endpoint": endpoint, "equation": equation,
         "start_date": start.isoformat(), "end_date": end.isoformat(), "cadence": "annual",
         "initial_conditions": {}, "reference": {"parameters": {}}, "intervention": None, "evidence_refs": []}
    if equation in NEW_METADATA:
        s["endpoint_metadata"] = dict(NEW_METADATA[equation])
    s["initial_conditions"] = {p: _null_params(s, "initial") for p in point_ids}
    s["reference"]["parameters"] = {p: _null_params(s, "reference") for p in point_ids}
    return s


def import_text(data: str | bytes) -> dict:
    """Validate a workspace file (or export record) and return it as a new draft. Raises WorkspaceError; never partial."""
    ws = WS.parse_text(data).workspace
    draft = WS.to_dict(ws)
    draft[_NEXT] = 1
    return draft


# ---------------------------------------------------------------------------------------------------------------------
# Validation and export

def clean(draft: dict) -> dict:
    """The draft without editor bookkeeping, ready for validation or download."""
    return {k: v for k, v in draft.items() if k != _NEXT}


def check(draft: dict) -> tuple:
    """(Workspace or None, problems). Problems are (field path, message) pairs from the S1 validator."""
    try:
        return WS.from_dict(copy.deepcopy(clean(draft))), []
    except WS.WorkspaceError as exc:
        return None, exc.problems


def dumps(draft: dict) -> str:
    """Deterministic workspace JSON for download. Raises WorkspaceError when the draft is not valid."""
    ws, problems = check(draft)
    if ws is None:
        raise WS.WorkspaceError(problems)
    return WS.dumps(ws)


# ---------------------------------------------------------------------------------------------------------------------
# IDs

def _next_id(draft: dict, prefix: str, used: set) -> str:
    n = int(draft.get(_NEXT, 1) or 1)
    while f"{prefix}-{n}" in used:
        n += 1
    draft[_NEXT] = n + 1
    return f"{prefix}-{n}"


def point_ids(draft: dict) -> list:
    return [p.get("point_id") for p in draft.get("points", [])]


def scenario_ids(draft: dict) -> list:
    return [s.get("scenario_id") for s in draft.get("scenarios", [])]


def point(draft: dict, pid: str) -> dict | None:
    return next((p for p in draft.get("points", []) if p.get("point_id") == pid), None)


def scenario(draft: dict, sid: str) -> dict | None:
    return next((s for s in draft.get("scenarios", []) if s.get("scenario_id") == sid), None)


# ---------------------------------------------------------------------------------------------------------------------
# Points

def add_point(draft: dict, name: str, lat: float, lon: float, habitat: str) -> str:
    """Add a hypothetical, user-placed point and select it in every scenario with null inputs. Returns its new ID."""
    pid = _next_id(draft, "pt", set(point_ids(draft)))
    draft.setdefault("points", []).append({
        "point_id": pid, "name": name.strip() or pid, "lat": lat, "lon": lon, "habitat": habitat, "designation": "hypothetical",
        "coordinate_provenance": {"method": "user_placed", "source_ref": "", "note": "Placed in Scenario Studio by the user."},
        "station_id": "", "transect_id": "", "note": ""})
    for s in draft.get("scenarios", []):
        select_point(draft, s["scenario_id"], pid, True)
    return pid


def rename_point(draft: dict, pid: str, name: str) -> None:
    point(draft, pid)["name"] = name


def move_point(draft: dict, pid: str, lat: float | None, lon: float | None) -> None:
    """Move a point. Moving a point away from adopted coordinates makes it a user-placed hypothetical point again; the
    adoption record is kept as context and the transect link is removed."""
    p = point(draft, pid)
    p["lat"], p["lon"] = lat, lon
    prov = p.get("coordinate_provenance") or {}
    a = prov.get("adoption")
    if a and a.get("status") == "as_adopted" and (lat, lon) != (a["adopted"].get("lat"), a["adopted"].get("lon")):
        a["status"] = "user_modified"
        prov["method"] = "user_placed"
        p["designation"] = "hypothetical"
        p["transect_id"] = ""
        prov["note"] = ("Moved by the user after adopting transect anchor coordinates; the anchor record is kept as "
                        "context only.")


def set_habitat(draft: dict, pid: str, habitat: str) -> None:
    point(draft, pid)["habitat"] = habitat


def remove_point(draft: dict, pid: str) -> list:
    """Remove a point and its inputs from every scenario. Returns the IDs of the scenarios it was removed from."""
    draft["points"] = [p for p in draft.get("points", []) if p.get("point_id") != pid]
    affected = []
    for s in draft.get("scenarios", []):
        if pid in s.get("point_ids", []):
            affected.append(s["scenario_id"])
        select_point(draft, s["scenario_id"], pid, False)
    return affected


# ---------------------------------------------------------------------------------------------------------------------
# Scenarios

def _blocks(s: dict) -> list:
    out = [("initial", s.setdefault("initial_conditions", {})),
           ("reference", s.setdefault("reference", {}).setdefault("parameters", {}))]
    if s.get("intervention"):
        out.append(("intervention", s["intervention"].setdefault("parameters", {})))
    return out


def select_point(draft: dict, sid: str, pid: str, selected: bool) -> None:
    """Include or exclude a point in a scenario. Including adds null inputs; excluding drops that point's inputs there."""
    s = scenario(draft, sid)
    ids = s.setdefault("point_ids", [])
    if selected:
        if pid not in ids:
            ids.append(pid)
        for role, block in _blocks(s):
            block.setdefault(pid, _null_params(s, role))
    else:
        s["point_ids"] = [x for x in ids if x != pid]
        for _role, block in _blocks(s):
            block.pop(pid, None)


def add_scenario(draft: dict, name: str, copy_from: str | None = None, endpoint: str = EQ.RETREAT_ENDPOINT) -> str:
    """A new scenario: a copy of an existing one (a variant with the same assumptions, to be edited) or an empty scenario of
    `endpoint` for every point with null inputs. Returns its new ID."""
    sid = _next_id(draft, "sc", set(scenario_ids(draft)))
    src = scenario(draft, copy_from) if copy_from else None
    if src is not None:
        new = copy.deepcopy(src)
        new.update(scenario_id=sid, name=name.strip() or sid)
        if new.get("intervention"):
            new["intervention"]["intervention_id"] = f"iv-{sid}"
    else:
        start = dt.date.today().replace(month=1, day=1)
        new = _new_scenario(sid, name.strip() or sid, point_ids(draft), start, start.replace(year=start.year + 10), endpoint)
    draft.setdefault("scenarios", []).append(new)
    return sid


def set_endpoint(draft: dict, sid: str, endpoint: str) -> None:
    """Switch one scenario to another endpoint. Its inputs, metadata and intervention are replaced by empty ones for the new
    equation: no value is carried across endpoints (a retreat rate is not a cover or a concentration). Other scenarios and
    the scenario's name, dates, cadence and points are unchanged."""
    s = scenario(draft, sid)
    if s.get("endpoint") == endpoint:
        return
    start, end = dt.date.fromisoformat(s["start_date"]), dt.date.fromisoformat(s["end_date"])
    new = _new_scenario(sid, s.get("name", sid), s.get("point_ids", []), start, end, endpoint)
    new.update(cadence=s.get("cadence", "annual"), description=s.get("description", ""))
    s.clear()
    s.update(new)


def compatible_inputs(s: dict, equation: str) -> list:
    """V6 S2: [(role, parameter)] that mean the same in the scenario's current equation and `equation`: same role, same
    parameter name and same unit. Only these can be kept on a curve-shape switch; nothing else is ever carried or coerced."""
    old, new = contract_of(s), EQ.CONTRACTS.get(equation)
    if old is None or new is None or new.endpoint != s.get("endpoint"):
        return []
    md = s.get("endpoint_metadata") or {}
    out = []
    for role in EQ.ROLES:
        a, b = old.params(role, md), new.params(role, md)
        out += [(role, k) for k in a if k in b and a[k].unit == b[k].unit]
    return out


def set_equation(draft: dict, sid: str, equation: str, *, keep_compatible: bool = False) -> list:
    """S8.2: switch a scenario to another equation version of the same endpoint. Inputs and the intervention are replaced
    by empty ones for the new contract (a constant rate is not a background rate); name, dates, cadence and points are
    kept. V6 S2: with keep_compatible=True the user has explicitly asked to keep the inputs of compatible_inputs() and the
    intervention's name, dates, basis and technique; every other input starts as not entered. Returns the kept
    (role, parameter) pairs."""
    s = scenario(draft, sid)
    if s.get("equation") == equation:
        return []
    keep = compatible_inputs(s, equation) if keep_compatible else []
    old = copy.deepcopy(s)
    start, end = dt.date.fromisoformat(s["start_date"]), dt.date.fromisoformat(s["end_date"])
    new = _new_scenario(sid, s.get("name", sid), s.get("point_ids", []), start, end, s["endpoint"], equation)
    new.update(cadence=s.get("cadence", "annual"), description=s.get("description", ""))
    s.clear()
    s.update(new)
    if not keep_compatible:
        return []
    old_iv = old.get("intervention")
    if old_iv:
        set_intervention(draft, sid, True)
        iv = s["intervention"]
        dates = EQ.CONTRACTS[equation].intervention_dates
        for f in ("intervention_id", "name", "basis", "technique_code", "start_date"):
            if old_iv.get(f):
                iv[f] = old_iv[f]
        iv["end_date"] = (old_iv.get("end_date") or "") if "end_date" in dates else ""
        if "peak_date" in dates:
            iv["peak_date"] = old_iv.get("peak_date") or ""        # left empty when the old shape had none: required
        else:
            iv.pop("peak_date", None)
    old_blocks, new_blocks = dict(_blocks(old)), dict(_blocks(s))
    for role, param in keep:
        if role not in old_blocks or role not in new_blocks:
            continue
        for pid, params in new_blocks[role].items():
            if param in old_blocks[role].get(pid, {}):
                params[param] = copy.deepcopy(old_blocks[role][pid][param])
    return [k for k in keep if k[0] in new_blocks]


def set_technique(draft: dict, sid: str, code: str | None) -> None:
    """V6 S2: map the scenario's intervention to an explicit Evidence Assessment technique code, or remove the mapping
    (None or ""). Only catalogued codes are accepted; nothing is inferred from the intervention's name. The code selects
    read-only screening annotations and is not part of any input identity."""
    iv = scenario(draft, sid).get("intervention")
    if not iv:
        raise KeyError(f"scenario {sid} has no intervention")
    if not code:
        iv.pop("technique_code", None)
        return
    from src.shoreline_remediation.scenario_studio import screening as SC
    if code not in SC.technique_codes():
        raise KeyError(code)
    iv["technique_code"] = code


def set_metadata(draft: dict, sid: str, field: str, value) -> None:
    """Edit one endpoint-metadata field. Changing the concentration unit clears every concentration value (it is never
    converted); changing the decay option adds or removes the half-life inputs."""
    s = scenario(draft, sid)
    c = contract_of(s)
    if c is None or field not in {f.name for f in c.metadata}:
        raise KeyError(field)
    md = s.setdefault("endpoint_metadata", {})
    old = md.get(field)
    md[field] = value
    if old == value:
        return
    if field == "concentration_unit":
        for role, block in _blocks(s):
            for params in block.values():
                for k, inp in params.items():
                    par = c.params(role, md).get(k)
                    if par is not None and inp.get("unit") != par.unit:
                        inp.update(unit=par.unit, value=None, missing_reason=UNIT_CHANGED)
                        inp.pop("adoption", None)
    if field == "decay":
        for role, block in _blocks(s):
            for pid, params in block.items():
                wanted = c.params(role, md)
                for k in [k for k in params if k not in wanted]:
                    params.pop(k)
                for k, par in wanted.items():
                    params.setdefault(k, _missing(par.unit))


def remove_scenario(draft: dict, sid: str) -> None:
    draft["scenarios"] = [s for s in draft.get("scenarios", []) if s.get("scenario_id") != sid]


def set_scenario_field(draft: dict, sid: str, field: str, value) -> None:
    if field not in ("name", "start_date", "end_date", "cadence", "description"):
        raise KeyError(field)
    scenario(draft, sid)[field] = value


def set_intervention(draft: dict, sid: str, enabled: bool) -> None:
    """Add one intervention (null rate changes, dates one to three years after the start, which the user then edits) or
    remove it. The contract allows at most one intervention per scenario."""
    s = scenario(draft, sid)
    if not enabled:
        s["intervention"] = None
        return
    if s.get("intervention"):
        return
    try:
        start = dt.date.fromisoformat(s["start_date"])
        a, m, b = (start.replace(year=start.year + n) for n in (1, 2, 3))
    except (KeyError, ValueError):
        a = m = b = None
    dates = (contract_of(s) or EQ.RETREAT_PIECEWISE_RATE).intervention_dates
    s["intervention"] = {"intervention_id": f"iv-{sid}", "name": "Assumed intervention",
                         "start_date": a.isoformat() if a else "",
                         "end_date": (b.isoformat() if b else "") if "end_date" in dates else "",
                         "basis": DEFAULT_BASIS, "parameters": {}}
    if "peak_date" in dates:
        s["intervention"]["peak_date"] = m.isoformat() if m else ""
    s["intervention"]["parameters"] = {p: _null_params(s, "intervention") for p in s.get("point_ids", [])}


def set_intervention_field(draft: dict, sid: str, field: str, value) -> None:
    if field not in ("name", "start_date", "end_date", "peak_date", "basis"):
        raise KeyError(field)
    scenario(draft, sid)["intervention"][field] = value


def get_input(draft: dict, sid: str, role: str, pid: str, param: str) -> dict | None:
    s = scenario(draft, sid)
    if s is None:
        return None
    block = dict(_blocks(s)).get(role)
    return None if block is None else block.get(pid, {}).get(param)


def set_input(draft: dict, sid: str, role: str, pid: str, param: str, *, value: float | None = ...,
              origin: str | None = None, source_ref: str | None = None, missing_reason: str | None = None) -> None:
    """Edit one input. A cleared value becomes null with a missing_reason (never zero); entering a value clears the reason."""
    inp = get_input(draft, sid, role, pid, param)
    if inp is None:
        raise KeyError(f"{sid}/{role}/{pid}/{param}")
    adoption = inp.get("adoption")
    if value is not ...:
        inp["value"] = value
        if value is None:
            inp["missing_reason"] = inp.get("missing_reason") or NOT_ENTERED
        else:
            inp.pop("missing_reason", None)
        if adoption and value != adoption["adopted"].get("value"):
            _user_modified(inp)                       # an edited source value is no longer the source value
    if origin is not None:
        if adoption and origin == "evidence_adopted":
            if inp.get("value") == adoption["adopted"].get("value"):
                inp["origin"], adoption["status"] = "evidence_adopted", "as_adopted"
            # otherwise refused: an edited value cannot be relabelled as the unchanged source value
        elif adoption:
            _user_modified(inp)
            inp["origin"] = origin
        else:
            inp["origin"] = origin
            if origin == "user_assumption" and not source_ref:
                inp.pop("source_ref", None)
    if source_ref is not None and not adoption:
        if source_ref:
            inp["source_ref"] = source_ref
        else:
            inp.pop("source_ref", None)
    if missing_reason is not None and inp.get("value") is None:
        inp["missing_reason"] = missing_reason


def _user_modified(inp: dict) -> None:
    """Keep the adoption record and its source reference as context, but label the value as the user's assumption."""
    inp["adoption"]["status"] = "user_modified"
    inp["origin"] = "user_assumption"
    note = "Edited after adoption: the value is a user assumption; the evidence record is kept as context."
    if note not in (inp.get("note") or ""):
        inp["note"] = ((inp.get("note") or "") + " " + note).strip()


def set_location_field(draft: dict, field: str, value) -> None:
    if field == "name":
        draft["location"]["name"] = value
    elif field == "title":
        draft["title"] = value
    elif field in ("lat", "lon"):
        if draft["location"].get("origin") != "custom":
            raise ValueError("the context point of an existing study is the catalogued study-area point")
        draft["location"]["context"][field] = value
    else:
        raise KeyError(field)


# ---------------------------------------------------------------------------------------------------------------------
# Guidance

def guidance(draft: dict) -> list:
    """Plain-language next steps for an incomplete draft (before validation details)."""
    out = []
    if not draft.get("points"):
        out.append("Add a first shoreline point with its coordinates and habitat.")
    if not draft.get("scenarios"):
        out.append("Add a scenario.")
    for s in draft.get("scenarios", []):
        if not s.get("point_ids"):
            out.append(f"Select at least one point in scenario '{s.get('name') or s.get('scenario_id')}'.")
        missing = sum(1 for _r, block in _blocks(s) for params in block.values() for i in params.values()
                      if i.get("value") is None)
        if missing:
            out.append(f"Scenario '{s.get('name') or s.get('scenario_id')}': {missing} required value(s) not entered yet. "
                       "Enter each as a user assumption; nothing is filled in for you.")
        c = contract_of(s)
        absent = [f.name.replace("_", " ") for f in (c.metadata if c else ())
                  if (s.get("endpoint_metadata") or {}).get(f.name) in (None, "")]
        if absent:
            out.append(f"Scenario '{s.get('name') or s.get('scenario_id')}': state the {', '.join(absent)}. Nothing is "
                       "assumed or converted.")
    return out


# ---------------------------------------------------------------------------------------------------------------------
# S4: study-location workspaces and deliberate evidence adoption

class AdoptionError(ValueError):
    """Adoption refused; nothing was changed. `reasons` lists why."""

    def __init__(self, reasons):
        self.reasons = list(reasons)
        super().__init__("Adoption refused: " + "; ".join(self.reasons))


def study_locations() -> dict:
    """Study locations a workspace can be opened at: {study_id: (name, lat, lon, kind)}. Every point is the catalogued
    study-area marker, never a sampling station."""
    from src.shoreline_remediation import benchmark_evidence as B, intl_cases as I
    out = {}
    for bid in B.location_ids():
        s = B.spec(bid)
        out[bid] = (s.name, float(s.lat), float(s.lon), "research benchmark")
    for r in I.load_cases().itertuples():
        out[r.case_id] = (str(r.name), float(r.lat), float(r.lon), "spill case")
    return out


def study_workspace(study_id: str, *, token: str | None = None, today: dt.date | None = None) -> dict:
    """A workspace at a catalogued study location: no points, no values, one empty retreat scenario."""
    locs = study_locations()
    if study_id not in locs:
        raise KeyError(f"unknown study location {study_id!r}")
    name, lat, lon, kind = locs[study_id]
    d = blank(name, lat, lon, token=token, today=today)
    d["location"].update(origin="existing_study", study_ref=study_id,
                         context={"lat": lat, "lon": lon, "kind": "study_area_centroid"},
                         description=f"Catalogued {kind} location. The location point is the study-area marker, not a "
                                     "sampling station.")
    return d


def _ensure_ref(draft: dict, ref_id: str, target: str, citation: str, locator: str, kind: str = "study_location") -> None:
    refs = draft.setdefault("evidence_refs", [])
    if not any(r.get("ref_id") == ref_id for r in refs):
        refs.append({"ref_id": ref_id, "kind": kind, "target": target, "citation": citation,
                     "locator": locator, "url": ""})


def _adoption_record(cand, adopted: dict, transfer: tuple) -> dict:
    return {"candidate_id": cand.candidate_id, "adapter": cand.adapter, "source_artifact": cand.source_artifact,
            "source_sha256": cand.source_sha256, "hash_policy": cand.hash_policy, "adopted": adopted,
            "status": "as_adopted", "transfer": list(transfer)}


def preview_rate(draft: dict, sid: str, pid: str, cand, comp) -> dict:
    """What adopting `cand` as this point's reference rate in this scenario would change. Changes nothing."""
    from src.shoreline_remediation.scenario_studio import workspace as W
    cur = get_input(draft, sid, "reference", pid, "retreat_rate")
    before = "not entered" if cur is None or cur.get("value") is None else f"{cur.get('value')} m/yr"
    return {"target": f"scenario {sid}, point {pid}, reference retreat rate",
            "current": None if cur is None else {"value": cur.get("value"), "origin": cur.get("origin"),
                                                 "missing_reason": cur.get("missing_reason", "")},
            "candidate": {"id": cand.candidate_id, "value": cand.value, "unit": cand.unit, "site": cand.site,
                          "fitting_window": f"{cand.history_start} to {cand.cutoff}", "target_survey": cand.target,
                          "available_from": cand.available_from},
            "compatibility": comp.status, "issues": [m for _c, m in comp.issues],
            "transfer_text": [W.TRANSFER_CODES.get(c, c) for c in comp.transfer_codes],
            "change": (None if cur is None else
                       f"Set the reference retreat rate of point {pid} in scenario {sid} from {before} to "
                       f"{cand.value} m/yr with origin evidence_adopted (record {cand.candidate_id}). Nothing else changes.")}


def adopt_rate(draft: dict, sid: str, pid: str, cand, comp, *, accept_transfer: bool = False) -> str:
    """Adopt one rate candidate into exactly one input: the reference retreat_rate of `pid` in `sid`. Raises
    AdoptionError (nothing changed) when the record is incompatible, or when it needs a transfer that was not accepted."""
    from src.shoreline_remediation.scenario_studio import evidence as EV
    if comp.status == "incompatible":
        raise AdoptionError([m for _c, m in comp.issues])
    if comp.status == "transfer_required" and not accept_transfer:
        raise AdoptionError(["this record needs an explicit transfer assumption: " + "; ".join(m for _c, m in comp.issues)])
    inp = get_input(draft, sid, "reference", pid, "retreat_rate")
    if inp is None:
        raise AdoptionError([f"point {pid} is not selected in scenario {sid}"])
    transfer = comp.transfer_codes if comp.status == "transfer_required" else ()
    _ensure_ref(draft, EV.GB_REF_RATES, cand.study_ref,
                "GB-1.0 Grand Bay mapped-edge benchmark: rule-C local rates (USGS doi:10.5066/P9W8TNQM; GBNERR field data)",
                f"{cand.source_artifact}, identical set, column C_rate_m_per_yr (frozen output)")
    note = f"Adopted from {cand.candidate_id}." + (
        " Explicit transfer assumption: " + "; ".join(m for _c, m in comp.issues) + "." if transfer else "")
    inp.clear()
    inp.update({"value": cand.value, "unit": cand.unit, "origin": "evidence_adopted", "source_ref": EV.GB_REF_RATES,
                "as_of": cand.cutoff, "support": cand.support_text(), "note": note,
                "adoption": _adoption_record(cand, {"value": cand.value, "unit": cand.unit}, transfer)})
    return note


def _param_label(role: str, param: str) -> str:
    return f"{role} {param.replace('_', ' ')}"


def preview_value(draft: dict, sid: str, role: str, pid: str, param: str, cand, comp) -> dict:
    """V6 S3: what adopting the Bay Jimmy record `cand` into this one input would change. Changes nothing."""
    from src.shoreline_remediation.scenario_studio import workspace as W
    cur = get_input(draft, sid, role, pid, param)
    unit = (cur or {}).get("unit") or cand.unit
    before = "not entered" if cur is None or cur.get("value") is None else f"{cur.get('value')} {unit}"
    return {"target": f"scenario {sid}, point {pid}, {_param_label(role, param)}",
            "current": None if cur is None else {"value": cur.get("value"), "origin": cur.get("origin"),
                                                 "missing_reason": cur.get("missing_reason", "")},
            "candidate": {"id": cand.candidate_id, "value": cand.value, "unit": cand.unit, "group": cand.group_label,
                          "plots": cand.plots, "n": cand.n_units, "available_from": cand.available_from},
            "compatibility": comp.status, "issues": [m for _c, m in comp.issues],
            "transfer_text": [W.TRANSFER_CODES.get(c, c) for c in comp.transfer_codes],
            "change": (None if cur is None else
                       f"Set the {_param_label(role, param)} of point {pid} in scenario {sid} from {before} to "
                       f"{cand.value:g} {cand.unit} with origin evidence_adopted (record {cand.candidate_id}). Nothing else "
                       "changes.")}


def adopt_value(draft: dict, sid: str, role: str, pid: str, param: str, cand, comp, *,
                accept_transfer: bool = False) -> str:
    """V6 S3: adopt one Bay Jimmy record into exactly one input (`role` `param` of `pid` in `sid`). Raises AdoptionError
    (nothing changed) when the record is incompatible, or when it needs a transfer that was not accepted."""
    from src.shoreline_remediation.scenario_studio import evidence as EV
    if comp.status == "incompatible":
        raise AdoptionError([m for _c, m in comp.issues])
    if comp.status == "transfer_required" and not accept_transfer:
        raise AdoptionError(["this record needs an explicit transfer assumption: " + "; ".join(m for _c, m in comp.issues)])
    inp = get_input(draft, sid, role, pid, param)
    if inp is None:
        raise AdoptionError([f"point {pid} has no {_param_label(role, param)} in scenario {sid}"])
    if inp.get("unit") != cand.unit:
        raise AdoptionError([f"the input is in {inp.get('unit')}; the record is in {cand.unit} (no conversion)"])
    transfer = comp.transfer_codes if comp.status == "transfer_required" else ()
    ref_id, kind, target, citation, locator = EV.reference(cand)
    _ensure_ref(draft, ref_id, target, citation, locator, kind)
    note = f"Adopted from {cand.candidate_id}." + (
        " Explicit transfer assumption: " + "; ".join(m for _c, m in comp.issues) + "." if transfer else "")
    inp.clear()
    inp.update({"value": cand.value, "unit": cand.unit, "origin": "evidence_adopted", "source_ref": ref_id,
                "as_of": cand.cutoff or cand.available_from, "support": cand.support_text(), "note": note,
                "adoption": _adoption_record(cand, {"value": cand.value, "unit": cand.unit}, transfer)})
    return note


def adopt_coordinates(draft: dict, pid: str, cand, comp) -> str:
    """Place one point at a transect anchor. It becomes a study-context point (never an observed station); no input value
    changes, and the initial offset is not inferred from the position."""
    from src.shoreline_remediation.scenario_studio import evidence as EV
    if comp.status != "direct":
        raise AdoptionError([m for _c, m in comp.issues] or ["these coordinates cannot be adopted here"])
    p = point(draft, pid)
    if p is None:
        raise AdoptionError([f"unknown point {pid}"])
    if p.get("designation") == "observed_station":
        raise AdoptionError(["an observed station keeps its own station-record coordinates"])
    ref_id, kind, target, citation, locator = EV.reference(cand)
    _ensure_ref(draft, ref_id, target, citation, locator, kind)
    p.update(lat=cand.lat, lon=cand.lon, designation="study_context", transect_id=cand.transect_id, station_id="")
    where = (f"GB-1.0 transect anchor {cand.transect_id} (site {cand.site})" if cand.adapter == EV.GB_ADAPTER else
             f"Bay Jimmy plot transect {cand.transect_id} ({cand.group_label}, first edge position on or after "
             f"{EV.BJ_ORIGIN})")
    p["coordinate_provenance"] = {
        "method": "evidence_adopted", "source_ref": ref_id,
        "note": f"Placed at {where}; a study-context coordinate, not a sampling station.",
        "adoption": _adoption_record(cand, {"lat": cand.lat, "lon": cand.lon}, ())}
    return f"Point {pid} placed at transect anchor {cand.transect_id}."


def adopted_items(draft: dict) -> list:
    """Every adoption record in the draft: (where, adoption dict)."""
    out = []
    for p in draft.get("points", []):
        a = (p.get("coordinate_provenance") or {}).get("adoption")
        if a:
            out.append((f"point {p['point_id']} coordinates", a))
    for s in draft.get("scenarios", []):
        for role, block in _blocks(s):
            for pid, params in block.items():
                for k, inp in params.items():
                    if inp.get("adoption"):
                        out.append((f"scenario {s['scenario_id']}, point {pid}, {role} {k}", inp["adoption"]))
    return out


def reverify(draft: dict, root: Path | None = None) -> list:
    """Check each adopted record against the current source. Never changes a value: a changed or missing source is reported
    and the saved assumption keeps working."""
    from src.shoreline_remediation.scenario_studio import evidence as EV
    items = adopted_items(draft)
    if not items:
        return []
    loaders = {EV.GB_ADAPTER: EV.grand_bay, EV.BJ_ADAPTER: EV.bay_jimmy}
    sets: dict = {}
    out = []
    for where, a in items:
        cid = a.get("candidate_id")
        if a.get("adapter") not in loaders:
            out.append({"where": where, "candidate_id": cid, "status": "unavailable",
                        "detail": f"no adapter {a.get('adapter')!r} in this version; the saved value is still used"})
            continue
        if a["adapter"] not in sets:
            sets[a["adapter"]] = loaders[a["adapter"]](root)
        evset = sets[a["adapter"]]
        if evset.status != "available":
            out.append({"where": where, "candidate_id": cid, "status": "unavailable",
                        "detail": evset.reason + " The saved value is still used."})
            continue
        cand = evset.candidate(cid)
        if cand is None:
            status, detail = "record_missing", "the record is no longer in the source; the saved value is still used"
        elif cand.source_sha256 != a.get("source_sha256"):
            same = (cand.value == a["adopted"].get("value")) if cand.kind != "coordinates" else \
                   ((cand.lat, cand.lon) == (a["adopted"].get("lat"), a["adopted"].get("lon")))
            status = "source_changed"
            detail = ("the source file changed since adoption; this record's value is " + ("unchanged" if same else
                      "different now") + ". Nothing was updated automatically.")
        else:
            status, detail = "matches", "re-verified against the current source"
        out.append({"where": where, "candidate_id": cid, "status": status, "detail": detail})
    return out
