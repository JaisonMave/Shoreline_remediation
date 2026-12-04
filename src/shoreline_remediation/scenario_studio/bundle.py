"""V6 Session 7: the multi-endpoint scenario bundle (three outcomes side by side). Pure; no Streamlit.

A bundle is a derived, read-only view of an ordinary shoreline-scenario-workspace/1 workspace: it adds no schema field, no input
and no identity. Its three outcomes are the existing, independent Scenario Studio endpoints:

    Shoreline retreat (m)                    cumulative_shoreline_retreat
    Total vegetation cover (%)               total_vegetation_cover
    Soil contaminant concentration           soil_contaminant_concentration (stated analyte, matrix, depth, mass basis, unit)

Two parts:
1. A builder (BundleSpec, add_to_draft) that configures the shared point(s), horizon, cadence and one named intervention
   schedule with an optional Evidence Assessment technique code once, and writes one ordinary /1 scenario per applicable
   endpoint through the editor API. Inputs stay not entered (never zero) unless the user asks for the quick view's
   illustrative starters, which are labelled as starters.
2. A view (bundle_of, from_draft) that groups the workspace's scenarios into arms (intervention name and technique code, or
   reference only) and gives every (point, arm, endpoint) cell exactly one status. Endpoints are calculated independently by
   retreat.run: a missing input, a non-applicable endpoint, a domain error or an invalid scenario on one endpoint never blocks,
   changes or fills in another. No value is interpolated, extrapolated or coupled across endpoints.

Exports (json_text, csv_text, html_text) are added to the Scenario Studio run folder by replay.artifacts only when a workspace
has scenarios of at least two of the three endpoints, so every existing run folder, workspace identity and calculation ID is
unchanged. No experimental V6 ML/GP model and no process_model_v3 model is used here.
"""
from __future__ import annotations

import copy
import csv
import datetime as dt
import io
import json
import re
from dataclasses import dataclass, field
from html import escape

from src.shoreline_remediation import provenance as PV
from src.shoreline_remediation.scenario_studio import (badges as BG, editor as ED, equations as EQ, quick as Q,
                                                       report as RP, retreat as RT, screening as SC, workspace as WS)

BUNDLE_VERSION = "shoreline-scenario-bundle/1"
RECORD_VERSION = "shoreline-scenario-outcomes/1"
ENDPOINTS = (EQ.RETREAT_ENDPOINT, EQ.COVER_ENDPOINT, EQ.CONC_ENDPOINT)
SHORT = {EQ.RETREAT_ENDPOINT: "retreat", EQ.COVER_ENDPOINT: "cover", EQ.CONC_ENDPOINT: "concentration"}
TITLES = {EQ.RETREAT_ENDPOINT: "Shoreline retreat (m)", EQ.COVER_ENDPOINT: "Total vegetation cover (%)",
          EQ.CONC_ENDPOINT: "Soil contaminant concentration"}
DIFF_UNITS = {EQ.RETREAT_ENDPOINT: "m", EQ.COVER_ENDPOINT: "percentage points"}
REFERENCE_ONLY = "reference-only"
REFERENCE_ONLY_LABEL = "Reference only (no intervention)"
CELL_STATUSES = {
    "calculated": "calculated by the endpoint's own equation from its own inputs",
    "missing_inputs": "a required input of this endpoint is not entered; nothing was calculated and nothing was set to zero",
    "domain_error": "this endpoint's trajectory leaves its equation's domain; no value is shown and the other endpoints are "
                    "unaffected",
    "calculation_error": "a computed value of this endpoint was not finite; no value is shown",
    "endpoint_not_implemented": "the endpoint has no Scenario Studio equation",
    "not_applicable": "the endpoint has no meaning at this point's habitat (total vegetation cover on a shoreline that is not "
                      "vegetated); nothing is calculated or shown",
    "not_configured": "no scenario in the workspace gives this endpoint for this point and arm",
    "invalid_input": "this endpoint's scenario fails validation; it is reported here and the other endpoints are still "
                     "calculated",
    "ambiguous": "more than one scenario gives this endpoint for the same point and arm; none is shown, so no value is "
                 "picked silently",
}
INDEPENDENCE_NOTE = ("The three outcomes are calculated independently: each endpoint has its own equation and inputs, and no "
                     "endpoint reads another endpoint's values. A missing input, a non-applicable endpoint, a domain error or "
                     "an invalid scenario on one endpoint never blocks, changes or fills in another.")
COUPLING_NOTE = ("Uncoupled. No cross-endpoint coupling equation is used: the V6 Phase C coupling check "
                 "(results/ml_benchmarks/coupling_check.json) did not pass its gate, so retreat, cover and concentration are "
                 "never derived from each other here.")
CHECKPOINT_RULE = ("Synchronized checkpoints: each scenario's start date, every 1 January strictly inside its horizon (an "
                   "annual date, present at every cadence) and its end date. A checkpoint outside an endpoint's horizon or "
                   "without a calculated row is left empty: values are never interpolated or extrapolated. On a concentration "
                   "event date the intervention value is the value just after the event.")
CSV_COLUMNS = ("workspace_id", "point_id", "arm_id", "intervention", "technique_code", "date",
               "retreat_status", "retreat_reference_m", "retreat_intervention_m", "retreat_difference_m",
               "cover_status", "cover_reference_pct", "cover_intervention_pct", "cover_difference_points",
               "concentration_status", "concentration_reference", "concentration_intervention", "concentration_difference",
               "concentration_unit", "concentration_quantity")
NOT_ENTERED = ED.NOT_ENTERED
_SCENARIO_PATH = re.compile(r"^scenarios\[(\d+)\]")


class BundleError(ValueError):
    """An invalid bundle request (the message is shown to the user)."""


# ---------------------------------------------------------------------------------------------------------------------
# Habitat applicability

def _esi(habitat: str) -> str:
    try:
        return SC.habitat_esi(habitat)
    except Exception:                                  # an unrecognised habitat is reported by the workspace validator
        return "unknown"


VEGETATED_ESI = frozenset(_esi(h) for h in Q.VEGETATED)
ROCKY_ESI = frozenset(_esi(h) for h in Q.ROCKY)


def vegetated(habitat: str) -> bool:
    """True for the habitats on which a total-vegetation-cover trajectory has a meaning (salt marsh, mangrove), as in the
    quick view."""
    return _esi(habitat) in VEGETATED_ESI


def applies(ws: WS.Workspace) -> bool:
    """A workspace is shown and exported as a bundle when it has scenarios of at least two of the three endpoints."""
    return len({s.endpoint for s in ws.scenarios} & set(ENDPOINTS)) >= 2


# ---------------------------------------------------------------------------------------------------------------------
# Builder: configure once, write one ordinary /1 scenario per applicable endpoint

@dataclass(frozen=True)
class BundleSpec:
    point_ids: tuple                                  # points of the draft shared by every endpoint
    start_date: str                                   # ISO date shared by every endpoint
    horizon_years: int = 10
    intervention_name: str = ""                       # "" = reference only (no intervention)
    effect_start_years: int = 1                       # whole years after the start: effect start / concentration event
    effect_end_years: int = 6                         # effect end (retreat and cover)
    peak_years: int | None = None                     # cover_temporary_change/1 only; default: midway between start and end
    technique_code: str = ""                          # explicit Evidence Assessment code; screening annotation only
    endpoints: tuple = ENDPOINTS
    equations: tuple = ()                             # ((endpoint, equation), ...); default: the endpoint's first version
    cadence: str = "annual"
    starters: bool = False                            # fill the quick view's labelled illustrative starters
    concentration_metadata: tuple = ()                # ((field, value), ...); with starters, default Q.CONC_METADATA
    label: str = ""                                   # scenario name prefix


def _years_after(d: dt.date, years: int) -> dt.date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:                                 # 29 February
        return d.replace(year=d.year + years, day=28)


def check_spec(draft: dict, spec: BundleSpec) -> None:
    problems = []
    pids = set(ED.point_ids(draft))
    if not spec.point_ids:
        problems.append("choose at least one point")
    problems += [f"point {p!r} is not in the workspace" for p in spec.point_ids if p not in pids]
    try:
        dt.date.fromisoformat(spec.start_date)
    except (TypeError, ValueError):
        problems.append("the start date must be an ISO date (YYYY-MM-DD)")
    if not (isinstance(spec.horizon_years, int) and 1 <= spec.horizon_years <= WS.MAX_HORIZON_YEARS):
        problems.append(f"the horizon must be a whole number of years from 1 to {WS.MAX_HORIZON_YEARS}")
    unknown = [e for e in spec.endpoints if e not in ENDPOINTS]
    if unknown or not spec.endpoints:
        problems.append("choose endpoints among: " + ", ".join(ENDPOINTS))
    for e, eq in spec.equations:
        if e not in EQ.ENDPOINT_EQUATIONS or eq not in EQ.ENDPOINT_EQUATIONS[e]:
            problems.append(f"{eq!r} is not a version of {e!r}")
    if spec.cadence not in EQ.CADENCES:
        problems.append(f"cadence must be one of {', '.join(EQ.CADENCES)}")
    if spec.technique_code and spec.technique_code not in SC.technique_codes():
        problems.append(f"unknown technique code {spec.technique_code!r}")
    if spec.technique_code and not spec.intervention_name.strip():
        problems.append("a technique code needs a named intervention")
    if spec.intervention_name.strip():
        a, b = spec.effect_start_years, spec.effect_end_years
        if not (isinstance(a, int) and isinstance(b, int) and 0 <= a < b <= spec.horizon_years):
            problems.append("the intervention must start before it ends, and end within the horizon")
        if spec.peak_years is not None and not (isinstance(spec.peak_years, int) and a < spec.peak_years < b):
            problems.append("the peak must lie strictly between the intervention start and end")
    if len(draft.get("scenarios", [])) + len(spec.endpoints) > WS.MAX_SCENARIOS:
        problems.append(f"a workspace holds at most {WS.MAX_SCENARIOS} scenarios")
    if problems:
        raise BundleError("; ".join(problems))


def add_to_draft(draft: dict, spec: BundleSpec) -> dict:
    """Write one scenario per applicable endpoint into `draft` (in place). Returns {endpoint: scenario_id or the reason it
    was not created}. Vegetation cover is created only for the vegetated points among the chosen ones; with none it is not
    applicable. Nothing is created when the spec is invalid (BundleError)."""
    check_spec(draft, spec)
    start = dt.date.fromisoformat(spec.start_date)
    end = _years_after(start, spec.horizon_years)
    points = {p["point_id"]: p for p in draft.get("points", [])}
    shapes = dict(spec.equations)
    name = spec.intervention_name.strip()
    out = {}
    for endpoint in ENDPOINTS:
        if endpoint not in spec.endpoints:
            continue
        pids = [p for p in spec.point_ids if endpoint != EQ.COVER_ENDPOINT or vegetated(points[p].get("habitat", ""))]
        if not pids:
            out[endpoint] = Q.COVER_NOT_APPLICABLE
            continue
        title = (spec.label.strip() + " · " if spec.label.strip() else "") + Q.SCENARIO_NAMES[endpoint] \
            + (f" · {name}" if name else " · reference only")
        sid = ED.add_scenario(draft, title, endpoint=endpoint)
        equation = shapes.get(endpoint, EQ.ENDPOINT_EQUATIONS[endpoint][0])
        ED.set_equation(draft, sid, equation)
        for p in ED.point_ids(draft):
            ED.select_point(draft, sid, p, p in pids)
        ED.set_scenario_field(draft, sid, "start_date", start.isoformat())
        ED.set_scenario_field(draft, sid, "end_date", end.isoformat())
        ED.set_scenario_field(draft, sid, "cadence", spec.cadence)
        md = dict(spec.concentration_metadata) or (dict(Q.CONC_METADATA) if spec.starters else {})
        if endpoint == EQ.CONC_ENDPOINT:
            for f, v in md.items():
                ED.set_metadata(draft, sid, f, v)
        if name:
            ED.set_intervention(draft, sid, True)
            ED.set_intervention_field(draft, sid, "name", name)
            dates = EQ.CONTRACTS[equation].intervention_dates
            a, b = _years_after(start, spec.effect_start_years), _years_after(start, spec.effect_end_years)
            ED.set_intervention_field(draft, sid, "start_date", a.isoformat())
            if "end_date" in dates:
                ED.set_intervention_field(draft, sid, "end_date", b.isoformat())
            if "peak_date" in dates:
                peak = (_years_after(start, spec.peak_years) if spec.peak_years is not None
                        else a + (b - a) // 2)
                ED.set_intervention_field(draft, sid, "peak_date", peak.isoformat())
            if spec.technique_code:
                ED.set_technique(draft, sid, spec.technique_code)
        if spec.starters:
            _fill_starters(draft, sid, points)
        out[endpoint] = sid
    return out


def _fill_starters(draft: dict, sid: str, points: dict) -> None:
    """The quick view's labelled illustrative starters (none for retreat rates on rocky shores: those stay not entered)."""
    s = ED.scenario(draft, sid)
    for role, block in ED._blocks(s):
        for pid, params in block.items():
            rocky = _esi(points[pid].get("habitat", "")) in ROCKY_ESI
            for param, inp in params.items():
                if rocky and s["endpoint"] == EQ.RETREAT_ENDPOINT and role != "initial":
                    starter = None
                elif s["equation"] in Q.EQUATION_YEARS:
                    starter = Q.EQUATION_STARTERS.get((s["equation"], role, param))
                else:
                    starter = Q.STARTERS.get((s["endpoint"], role, param))
                if starter is None:
                    ED.set_input(draft, sid, role, pid, param, missing_reason=Q.NO_STARTER_REASON)
                    continue
                ED.set_input(draft, sid, role, pid, param, value=float(starter.value), origin="user_assumption")
                inp["note"] = f"{Q.STARTER_NOTE} Why this number: {starter.why}."


# ---------------------------------------------------------------------------------------------------------------------
# View

@dataclass(frozen=True)
class Stub:
    """What the bundle needs to know about one scenario, valid or not."""
    scenario_id: str
    name: str
    endpoint: str
    equation: str
    arm_key: tuple                                    # (intervention name, technique code); ("", "") = reference only
    point_ids: tuple
    start_date: str
    end_date: str
    valid: bool = True
    problems: tuple = ()


@dataclass(frozen=True)
class Cell:
    point_id: str
    arm_id: str
    endpoint: str
    status: str
    scenario_id: str = ""
    equation: str = ""
    unit: str = ""
    quantity: str = ""                                # concentration: stated analyte, matrix, depth, basis and unit
    calculation_id: str = ""
    scenario_input_sha256: str = ""
    start_date: str = ""
    end_date: str = ""
    reasons: tuple = ()
    rows: tuple = ()                                  # this point's rows of the scenario (retreat.COLUMNS dicts)

    @property
    def calculated(self) -> bool:
        return self.status == "calculated"

    def end(self) -> dict:
        """Reference, intervention and difference on the scenario's end date (None when not calculated)."""
        if not self.calculated:
            return {"date": None, "reference": None, "intervention": None, "difference": None}
        last = [r for r in self.rows if r["date"] == self.end_date]
        ref = next((r for r in last if r["arm"] == RT.REFERENCE_ARM), None)
        itv = [r for r in last if r["arm"] == RT.INTERVENTION_ARM]
        return {"date": self.end_date, "reference": ref["value"] if ref else None,
                "intervention": itv[-1]["value"] if itv else None,
                "difference": itv[-1]["difference_from_reference"] if itv else None}

    def at(self, date: str) -> dict | None:
        if not self.calculated:
            return None
        here = [r for r in self.rows if r["date"] == date]
        if not here:
            return None
        ref = next((r for r in here if r["arm"] == RT.REFERENCE_ARM), None)
        itv = [r for r in here if r["arm"] == RT.INTERVENTION_ARM]
        return {"reference": ref["value"] if ref else None, "intervention": itv[-1]["value"] if itv else None,
                "difference": itv[-1]["difference_from_reference"] if itv else None}


@dataclass(frozen=True)
class Arm:
    arm_id: str
    intervention: str
    technique_code: str
    scenario_ids: tuple
    screening: dict | None = None

    @property
    def label(self) -> str:
        if self.arm_id == REFERENCE_ONLY:
            return REFERENCE_ONLY_LABEL
        return self.intervention + (f" ({SC.technique_label(self.technique_code)})" if self.technique_code else "")


@dataclass(frozen=True)
class Bundle:
    workspace_id: str
    title: str
    identity: dict | None                             # workspace input identity of the validated part (None: nothing valid)
    points: tuple                                     # workspace.Point or dicts (draft mode)
    arms: tuple
    cells: tuple
    stubs: tuple
    horizon: dict
    ledger: tuple
    others: tuple = ()                                # scenarios of other endpoints, not part of the bundle
    global_problems: tuple = ()
    demonstration: bool = False
    notes: tuple = field(default_factory=tuple)

    def cell(self, point_id: str, arm_id: str, endpoint: str) -> Cell | None:
        return next((c for c in self.cells if (c.point_id, c.arm_id, c.endpoint) == (point_id, arm_id, endpoint)), None)

    def arm(self, arm_id: str) -> Arm | None:
        return next((a for a in self.arms if a.arm_id == arm_id), None)

    @property
    def point_ids(self) -> tuple:
        return tuple(_pid(p) for p in self.points)

    def checkpoints(self, point_id: str, arm_id: str) -> list:
        """Synchronized checkpoint dates of one (point, arm) block (CHECKPOINT_RULE)."""
        dates = set()
        for e in ENDPOINTS:
            c = self.cell(point_id, arm_id, e)
            if c is None or not c.calculated:
                continue
            s, t = dt.date.fromisoformat(c.start_date), dt.date.fromisoformat(c.end_date)
            dates |= {s, t} | {dt.date(y, 1, 1) for y in range(s.year + 1, t.year + 1) if s < dt.date(y, 1, 1) < t}
        return [d.isoformat() for d in sorted(dates)]

    def status_counts(self) -> dict:
        out: dict = {}
        for c in self.cells:
            out[c.status] = out.get(c.status, 0) + 1
        return out


def _pid(p) -> str:
    return p["point_id"] if isinstance(p, dict) else p.point_id


def _habitat(p) -> str:
    return p.get("habitat", "") if isinstance(p, dict) else p.habitat


def _name(p) -> str:
    return (p.get("name") or p.get("point_id")) if isinstance(p, dict) else p.name


def quantity(md: dict | None, unit: str) -> str:
    md = md or {}
    try:
        depth = f"{float(md.get('depth_top')):g}-{float(md.get('depth_bottom')):g} {md.get('depth_unit') or ''}".strip()
    except (TypeError, ValueError):
        depth = "depth not stated"
    return (f"{md.get('analyte') or 'analyte not stated'} in {md.get('matrix') or 'matrix not stated'}, {depth}, "
            f"{md.get('mass_basis') or 'mass basis not stated'} mass basis, {unit or md.get('concentration_unit') or 'unit not stated'}")


def _stub_valid(s: WS.Scenario) -> Stub:
    iv = s.intervention
    key = (iv.name.strip(), iv.technique_code) if iv is not None else ("", "")
    return Stub(s.scenario_id, s.name, s.endpoint, s.equation, key, tuple(s.point_ids), s.start_date, s.end_date)


def _stub_raw(raw: dict, problems: tuple) -> Stub:
    iv = raw.get("intervention") if isinstance(raw.get("intervention"), dict) else None
    key = (str(iv.get("name") or "").strip(), str(iv.get("technique_code") or "")) if iv else ("", "")
    pids = tuple(str(p) for p in (raw.get("point_ids") or []) if isinstance(p, str))
    return Stub(str(raw.get("scenario_id") or "?"), str(raw.get("name") or ""), str(raw.get("endpoint") or ""),
                str(raw.get("equation") or ""), key, pids, str(raw.get("start_date") or ""), str(raw.get("end_date") or ""),
                False, problems)


def _arms(stubs: list, ws: WS.Workspace | None, habitats: dict) -> list:
    order: dict = {}
    for st_ in stubs:
        order.setdefault(st_.arm_key, []).append(st_.scenario_id)
    arms, n = [], 0
    for key, sids in order.items():
        if key == ("", ""):
            arms.append(Arm(REFERENCE_ONLY, "", "", tuple(sids)))
            continue
        n += 1
        pts = sorted({p for st_ in stubs if st_.arm_key == key for p in st_.point_ids if p in habitats})
        try:
            scr = SC.annotate_intervention(key[1], [habitats[p] for p in pts])
        except SC.ScreeningError:
            scr = None
        arms.append(Arm(f"arm-{n}", key[0], key[1], tuple(sids), scr))
    return arms


def _ledger(ws: WS.Workspace | None, raw_by_sid: dict, stubs: list, arm_of: dict) -> list:
    rows = []
    for st_ in stubs:
        if st_.endpoint not in ENDPOINTS:
            continue
        base = {"arm_id": arm_of[st_.arm_key], "endpoint": st_.endpoint, "scenario_id": st_.scenario_id}
        s = ws.scenario(st_.scenario_id) if (ws is not None and st_.valid) else None
        if s is not None:
            blocks = [("initial", s.initial_conditions), ("reference", s.reference)]
            if s.intervention is not None:
                blocks.append(("intervention", s.intervention.parameters))
            for pid in sorted(s.point_ids):
                for role, b in blocks:
                    for k, i in sorted(b.get(pid, {}).items()):
                        key = BG.badge_of(i)
                        rows.append({**base, "point_id": pid, "role": role, "parameter": k, "value": i.value, "unit": i.unit,
                                     "badge": key, "badge_label": BG.label(key), "origin": i.origin,
                                     "source_ref": i.source_ref, "as_of": i.as_of, "missing_reason": i.missing_reason,
                                     "adoption": (f"{i.adoption.candidate_id} ({i.adoption.status})" if i.adoption else ""),
                                     "note": i.note})
            for f, v in sorted((s.metadata or {}).items()):
                rows.append({**base, "point_id": "", "role": "metadata", "parameter": f, "value": v, "unit": "",
                             "badge": "", "badge_label": "Stated by the user", "origin": "", "source_ref": "", "as_of": "",
                             "missing_reason": "", "adoption": "", "note": ""})
            continue
        raw = raw_by_sid.get(st_.scenario_id) or {}
        for role, block in ED._blocks(copy.deepcopy(raw)) if raw else []:
            for pid, params in sorted((block or {}).items()):
                if not isinstance(params, dict):
                    continue
                for k, inp in sorted(params.items()):
                    if not isinstance(inp, dict):
                        continue
                    key = BG.badge_of(inp)
                    rows.append({**base, "point_id": pid, "role": role, "parameter": k, "value": inp.get("value"),
                                 "unit": inp.get("unit", ""), "badge": key, "badge_label": BG.label(key),
                                 "origin": inp.get("origin", ""), "source_ref": inp.get("source_ref", ""),
                                 "as_of": inp.get("as_of", ""), "missing_reason": inp.get("missing_reason", ""),
                                 "adoption": "", "note": "scenario fails validation: " + "; ".join(st_.problems)[:300]})
    return rows


def _build(ws: WS.Workspace | None, wrun: RT.WorkspaceRun | None, points: list, stubs_all: list, raw_by_sid: dict,
           global_problems: tuple = (), title: str = "", workspace_id: str = "", demo: bool = False) -> Bundle:
    stubs = [s for s in stubs_all if s.endpoint in ENDPOINTS]
    others = tuple(s for s in stubs_all if s.endpoint not in ENDPOINTS)
    habitats = {_pid(p): _habitat(p) for p in points}
    arms = _arms(stubs, ws, habitats)
    arm_of = {(a.intervention, a.technique_code) if a.arm_id != REFERENCE_ONLY else ("", ""): a.arm_id for a in arms}
    in_bundle = {p for s in stubs for p in s.point_ids}
    pts = [p for p in points if _pid(p) in in_bundle]
    cells = []
    for p in pts:
        pid = _pid(p)
        for a in arms:
            for e in ENDPOINTS:
                match = [s for s in stubs if arm_of[s.arm_key] == a.arm_id and s.endpoint == e and pid in s.point_ids]
                cells.append(_cell(ws, wrun, pid, habitats[pid], a.arm_id, e, match))
    spans = sorted({(s.start_date, s.end_date) for s in stubs if s.valid})
    horizon = {"shared": len(spans) == 1, "start_date": spans[0][0] if len(spans) == 1 else None,
               "end_date": spans[0][1] if len(spans) == 1 else None,
               "by_scenario": {s.scenario_id: [s.start_date, s.end_date] for s in stubs if s.valid},
               "note": ("All endpoints share one horizon." if len(spans) == 1 else
                        "The endpoints do not share one horizon: each is drawn over its own dates and a checkpoint outside an "
                        "endpoint's horizon is left empty, never extrapolated." if spans else "No valid scenario.")}
    ledger = _ledger(ws, raw_by_sid, stubs, arm_of)
    notes = []
    if others:
        notes.append("Scenarios of other endpoints are not part of the three-outcome view: "
                     + ", ".join(f"{s.scenario_id} ({s.endpoint})" for s in others) + ".")
    identity = WS.input_identity(ws) if ws is not None else None
    return Bundle(workspace_id or (ws.workspace_id if ws else ""), title or (ws.title if ws else ""), identity, tuple(pts),
                  tuple(arms), tuple(cells), tuple(stubs), horizon, tuple(ledger), others, tuple(global_problems),
                  demo if ws is None else ws.demonstration, tuple(notes))


def _cell(ws, wrun, pid: str, habitat: str, arm_id: str, endpoint: str, match: list) -> Cell:
    if not match:
        if endpoint == EQ.COVER_ENDPOINT and not vegetated(habitat):
            return Cell(pid, arm_id, endpoint, "not_applicable", reasons=(Q.COVER_NOT_APPLICABLE,))
        return Cell(pid, arm_id, endpoint, "not_configured", reasons=(CELL_STATUSES["not_configured"],))
    if len(match) > 1:
        return Cell(pid, arm_id, endpoint, "ambiguous",
                    reasons=(CELL_STATUSES["ambiguous"] + ": " + ", ".join(s.scenario_id for s in match),))
    st_ = match[0]
    if not st_.valid:
        return Cell(pid, arm_id, endpoint, "invalid_input", st_.scenario_id, st_.equation, start_date=st_.start_date,
                    end_date=st_.end_date, reasons=st_.problems)
    s, r = ws.scenario(st_.scenario_id), wrun.result(st_.scenario_id)
    unit = EQ.CONTRACTS[s.equation].output_unit(s.metadata) if s.equation in EQ.CONTRACTS else ""
    qty = quantity(s.metadata, unit) if endpoint == EQ.CONC_ENDPOINT else ""
    common = dict(scenario_id=s.scenario_id, equation=s.equation, unit=unit, quantity=qty,
                  calculation_id=r.calculation_id, scenario_input_sha256=r.scenario_input_sha256,
                  start_date=s.start_date, end_date=s.end_date)
    if endpoint == EQ.COVER_ENDPOINT and not vegetated(habitat):
        return Cell(pid, arm_id, endpoint, "not_applicable",
                    reasons=(Q.COVER_NOT_APPLICABLE + f" Scenario {s.scenario_id} includes this point; its cover values for "
                             "it are not shown.",), **common)
    rows = tuple(x for x in r.rows if x["point_id"] == pid)
    return Cell(pid, arm_id, endpoint, r.status, reasons=tuple(r.reasons), rows=rows, **common)


def bundle_of(ws: WS.Workspace, wrun: RT.WorkspaceRun | None = None) -> Bundle:
    """The bundle of a validated workspace (wrun: its retreat.run result, calculated here when omitted)."""
    wrun = wrun if wrun is not None else RT.run(ws)
    return _build(ws, wrun, list(ws.points), [_stub_valid(s) for s in ws.scenarios], {})


def split_invalid(draft: dict) -> tuple:
    """(validated workspace or None, {scenario index: problems}, problems not tied to one scenario). Scenarios that fail
    validation are set aside one by one so that the remaining endpoints can still be calculated; a problem with a shared
    part of the workspace (location, points, IDs) blocks everything, because every endpoint depends on it."""
    base = ED.clean(copy.deepcopy(draft))
    raw_sc = list(base.get("scenarios") or []) if isinstance(base.get("scenarios"), list) else []
    dropped: dict = {}
    for _ in range(len(raw_sc) + 1):
        keep = [s for i, s in enumerate(raw_sc) if i not in dropped]
        if not keep and dropped:
            return None, dropped, ()
        try:
            return WS.from_dict({**base, "scenarios": keep}), dropped, ()
        except WS.WorkspaceError as exc:
            index = [i for i in range(len(raw_sc)) if i not in dropped]
            per: dict = {}
            shared = []
            for path, msg in exc.problems:
                m = _SCENARIO_PATH.match(str(path))
                if m and int(m.group(1)) < len(index):
                    per.setdefault(index[int(m.group(1))], []).append(f"{path}: {msg}")
                else:
                    shared.append((path, msg))
            if not per:
                return None, dropped, tuple(shared)
            dropped.update({i: tuple(v) for i, v in per.items()})
    return None, dropped, ()


def from_draft(draft: dict) -> Bundle:
    """The bundle of an editor draft, valid or not, with per-endpoint independence: a scenario that fails validation is
    reported as invalid_input and every other scenario is still calculated."""
    ws, dropped, shared = split_invalid(draft)
    raw_sc = [s for s in (draft.get("scenarios") or []) if isinstance(s, dict)]
    raw_by_sid = {str(s.get("scenario_id")): s for s in raw_sc}
    if ws is None and shared:
        stubs = [_stub_raw(s, ("the workspace's shared part is not valid",)) for s in raw_sc]
        return _build(None, None, [p for p in draft.get("points", []) if isinstance(p, dict)], stubs, raw_by_sid,
                      tuple(shared), str(draft.get("title") or ""), str(draft.get("workspace_id") or ""))
    wrun = RT.run(ws) if ws is not None else None
    stubs = []
    for i, s in enumerate(raw_sc):
        if i in dropped:
            stubs.append(_stub_raw(s, dropped[i]))
        else:
            v = ws.scenario(str(s.get("scenario_id")))
            stubs.append(_stub_valid(v) if v is not None else _stub_raw(s, ("not validated",)))
    points = list(ws.points) if ws is not None else [p for p in draft.get("points", []) if isinstance(p, dict)]
    return _build(ws, wrun, points, stubs, raw_by_sid, (), str(draft.get("title") or ""),
                  str(draft.get("workspace_id") or ""), bool(draft.get("demonstration")))


# ---------------------------------------------------------------------------------------------------------------------
# Exports

def _cell_dict(b: Bundle, c: Cell) -> dict:
    return {"point_id": c.point_id, "arm_id": c.arm_id, "endpoint": c.endpoint, "status": c.status,
            "status_meaning": CELL_STATUSES.get(c.status, RT.STATUSES.get(c.status, "")), "scenario_id": c.scenario_id,
            "equation": c.equation, "equation_label": EQ.EQUATION_LABELS.get(c.equation, ""), "unit": c.unit,
            "quantity": c.quantity, "calculation_id": c.calculation_id, "scenario_input_sha256": c.scenario_input_sha256,
            "start_date": c.start_date, "end_date": c.end_date, "reasons": list(c.reasons), "end": c.end()}


def checkpoint_rows(b: Bundle) -> list:
    """[{point_id, arm_id, date, values: {endpoint: {reference, intervention, difference} or None}}] in point, arm, date
    order. A (point, arm) block without any calculated endpoint gives one row with an empty date."""
    out = []
    for pid in b.point_ids:
        for a in b.arms:
            dates = b.checkpoints(pid, a.arm_id) or [""]
            for d in dates:
                vals = {}
                for e in ENDPOINTS:
                    c = b.cell(pid, a.arm_id, e)
                    vals[e] = c.at(d) if (c is not None and d) else None
                out.append({"point_id": pid, "arm_id": a.arm_id, "date": d, "values": vals})
    return out


def record(b: Bundle, runtime: dict) -> dict:
    return {
        "record_version": RECORD_VERSION, "bundle_version": BUNDLE_VERSION, "label": WS.HYPOTHETICAL_LABEL,
        "independence": INDEPENDENCE_NOTE, "coupling": COUPLING_NOTE, "checkpoint_rule": CHECKPOINT_RULE,
        "workspace_id": b.workspace_id, "title": b.title, "demonstration": b.demonstration,
        "workspace_identity": b.identity,
        "endpoints": [{"endpoint": e, "short": SHORT[e], "title": TITLES[e], "label": EQ.ENDPOINT_LABELS[e]} for e in ENDPOINTS],
        "horizon": b.horizon,
        "points": [{"point_id": _pid(p), "name": _name(p), "habitat": _habitat(p), "esi": _esi(_habitat(p)),
                    "vegetated": vegetated(_habitat(p))} for p in b.points],
        "arms": [{"arm_id": a.arm_id, "label": a.label, "intervention": a.intervention, "technique_code": a.technique_code,
                  "scenario_ids": list(a.scenario_ids), "screening": a.screening} for a in b.arms],
        "cells": [_cell_dict(b, c) for c in b.cells],
        "status_counts": dict(sorted(b.status_counts().items())),
        "checkpoints": checkpoint_rows(b),
        "ledger": [dict(x) for x in b.ledger],
        "other_scenarios": [{"scenario_id": s.scenario_id, "endpoint": s.endpoint} for s in b.others],
        "notes": list(b.notes),
        "runtime_provenance": runtime,
    }


def json_text(b: Bundle, runtime: dict) -> str:
    return json.dumps(record(b, runtime), indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def _f(v) -> str:
    return "" if v is None else RT.CSV_FLOAT_FORMAT % v


def csv_text(b: Bundle) -> str:
    """Synchronized checkpoint rows, one row per (point, arm, date), the three endpoints side by side (CSV_COLUMNS)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    arms = {a.arm_id: a for a in b.arms}
    for row in checkpoint_rows(b):
        a = arms[row["arm_id"]]
        out = [b.workspace_id, row["point_id"], a.arm_id, a.intervention, a.technique_code, row["date"]]
        for e in ENDPOINTS:
            c = b.cell(row["point_id"], a.arm_id, e)
            v = row["values"][e] or {}
            out += [c.status if c else "", _f(v.get("reference")), _f(v.get("intervention")), _f(v.get("difference"))]
        cc = b.cell(row["point_id"], a.arm_id, EQ.CONC_ENDPOINT)
        out += [cc.unit if cc else "", cc.quantity if cc else ""]
        w.writerow(out)
    return buf.getvalue()


# ---- HTML -----------------------------------------------------------------------------------------------------------

_W, _H, _PAD = 300, 150, 30


def _num(v, unit: str = "") -> str:
    if v is None:
        return "-"
    return escape(f"{v:.3f}" + (f" {unit}" if unit else ""))


def _svg(cell: Cell, x0: float, x1: float) -> str:
    """Inline chart of one cell on the shared time axis [x0, x1] (decimal years). No script."""
    if not cell.calculated or not cell.rows or x1 <= x0:
        return ""
    vals = [r["value"] for r in cell.rows if r["value"] is not None]
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-12:
        lo, hi = lo - 1.0, hi + 1.0
    sx = lambda t: _PAD + (t - x0) / (x1 - x0) * (_W - 2 * _PAD)               # noqa: E731
    sy = lambda v: _H - _PAD + 10 - (v - lo) / (hi - lo) * (_H - 2 * _PAD)     # noqa: E731
    lines = []
    for arm, style in ((RT.REFERENCE_ARM, 'stroke="#4E9BE8" stroke-dasharray="6 3"'),
                       (RT.INTERVENTION_ARM, 'stroke="#1F8F80"')):
        pts = " ".join(f"{sx(r['decimal_year']):.1f},{sy(r['value']):.1f}" for r in cell.rows if r["arm"] == arm)
        if pts:
            lines.append(f'<polyline fill="none" stroke-width="2" {style} points="{pts}"/>')
    label = f"{escape(EQ.ENDPOINT_LABELS[cell.endpoint])}: dashed reference, solid intervention"
    return (f'<svg role="img" aria-label="{label}" viewBox="0 0 {_W} {_H}" width="100%" style="max-width:{_W}px">'
            f'<line x1="{_PAD}" y1="{_H - _PAD + 10}" x2="{_W - _PAD}" y2="{_H - _PAD + 10}" stroke="#c8d3d8"/>'
            f'<text x="{_PAD}" y="12" font-size="10" fill="#56666e">{_num(hi)}</text>'
            f'<text x="{_PAD}" y="{_H - 4}" font-size="10" fill="#56666e">{_num(lo)}</text>'
            + "".join(lines) + "</svg>")


def _x_domain(b: Bundle, pid: str, arm_id: str) -> tuple:
    ts = [r["decimal_year"] for e in ENDPOINTS for c in [b.cell(pid, arm_id, e)] if c is not None and c.calculated
          for r in c.rows]
    return (min(ts), max(ts)) if ts else (0.0, 0.0)


def _panel_html(b: Bundle, c: Cell, x0: float, x1: float) -> str:
    title = TITLES[c.endpoint]
    css = "note" if c.calculated else "flag"
    head = (f"<h4>{escape(title)}</h4><p class=\"muted\">"
            + (f"{escape(c.quantity)}<br>" if c.quantity else "")
            + (f"Equation {escape(EQ.EQUATION_LABELS.get(c.equation, c.equation))} (<code>{escape(c.equation)}</code>); "
               f"scenario <code>{escape(c.scenario_id)}</code>" if c.equation else "No scenario") + "</p>")
    status = (f"<div class=\"{css}\"><b>{escape(c.status.replace('_', ' '))}</b>: "
              f"{escape(CELL_STATUSES.get(c.status, RT.STATUSES.get(c.status, '')))}"
              + (f"<br><small>{escape(' '.join(c.reasons))[:600]}</small>" if c.reasons and not c.calculated else "")
              + "</div>")
    end = c.end()
    unit = c.unit
    diff_unit = DIFF_UNITS.get(c.endpoint, unit)
    vals = (f"<p>At end ({escape(str(end['date']))}): reference {_num(end['reference'], unit)}"
            + (f"; intervention {_num(end['intervention'], unit)}; difference {_num(end['difference'], diff_unit)}"
               if end["intervention"] is not None else "") + "</p>") if c.calculated else ""
    return f"<div class=\"panel\">{head}{status}{vals}{_svg(c, x0, x1)}</div>"


def _ckpt_table(b: Bundle, pid: str, a: Arm) -> str:
    head = ["Date"]
    for e in ENDPOINTS:
        c = b.cell(pid, a.arm_id, e)
        u = c.unit if c and c.unit else ""
        head += [f"{SHORT[e].capitalize()} reference{f' ({u})' if u else ''}",
                 f"{SHORT[e].capitalize()} intervention{f' ({u})' if u else ''}",
                 f"{SHORT[e].capitalize()} difference"]
    rows = [r for r in checkpoint_rows(b) if r["point_id"] == pid and r["arm_id"] == a.arm_id and r["date"]]
    if not rows:
        return "<p class=\"muted\">No endpoint was calculated for this point and arm.</p>"
    body = []
    for r in rows:
        tds = [escape(r["date"])]
        for e in ENDPOINTS:
            v = r["values"][e] or {}
            tds += [_num(v.get("reference")), _num(v.get("intervention")), _num(v.get("difference"))]
        body.append("<tr>" + "".join(f"<td>{t}</td>" for t in tds) + "</tr>")
    return ("<table><caption class=\"muted\">Synchronized checkpoints (empty: not in that endpoint's horizon or not "
            "calculated)</caption><thead><tr>" + "".join(f"<th scope=\"col\">{escape(h)}</th>" for h in head)
            + "</tr></thead><tbody>" + "".join(body) + "</tbody></table>")


def html_text(b: Bundle, runtime: dict) -> str:
    """Standalone page: synchronized three-outcome panels, checkpoints, the provenance and screening ledger. User text is
    escaped; no script, no external resource and no link built from imported text."""
    css = RP._CSS + (".row{display:flex;flex-wrap:wrap;gap:1rem}.panel{flex:1 1 280px;min-width:0;border:1px solid #c8d3d8;"
                     "padding:.5rem .8rem;border-radius:6px}.panel h4{margin:.2rem 0}")
    ident = b.identity or {}
    blocks = []
    names = {_pid(p): _name(p) for p in b.points}
    for pid in b.point_ids:
        for a in b.arms:
            x0, x1 = _x_domain(b, pid, a.arm_id)
            panels = "".join(_panel_html(b, b.cell(pid, a.arm_id, e), x0, x1) for e in ENDPOINTS)
            scr = ""
            if a.screening is not None:
                cls = "note" if a.screening["state"] in ("not_excluded",) else "flag"
                scr = (f"<div class=\"{cls}\"><b>Evidence Assessment screening: {escape(a.screening['state_label'])}.</b> "
                       f"{escape(a.screening['message'])}</div>")
            blocks.append(f"<h3>{escape(names.get(pid, pid))} <code>{escape(pid)}</code> · {escape(a.label)}</h3>{scr}"
                          f"<div class=\"row\">{panels}</div>{_ckpt_table(b, pid, a)}")
    ledger = b.ledger
    lrows = "".join(
        "<tr>" + "".join(f"<td>{RP._e(x.get(k))}</td>" for k in ("endpoint", "arm_id", "scenario_id", "point_id", "role",
                                                                  "parameter", "value", "unit", "badge_label", "origin",
                                                                  "source_ref", "missing_reason", "adoption")) + "</tr>"
        for x in ledger)
    lhead = "".join(f"<th scope=\"col\">{h}</th>" for h in ("Endpoint", "Arm", "Scenario", "Point", "Role", "Parameter",
                                                            "Value", "Unit", "Provenance", "Origin", "Source ref",
                                                            "Missing reason", "Adoption record"))
    rt = "".join(f"<tr><td>{escape(str(k))}</td><td>{RP._e(v)}</td></tr>" for k, v in sorted(runtime.items())
                 if k != "source_tree_changes")
    title = f"Three outcomes side by side: {b.title}"
    hz = b.horizon
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>{css}</style></head>
<body><h1>{escape(title)}</h1>
<p class="muted">Outcome bundle format {BUNDLE_VERSION} (record {RECORD_VERSION}). Workspace <code>{escape(b.workspace_id)}</code>,
input ID <code>{escape(str(ident.get('input_id', '-')))}</code>.
{'Demonstration workspace: values are synthetic. ' if b.demonstration else ''}</p>
<div class="note"><b>Hypothetical.</b> {escape(WS.HYPOTHETICAL_LABEL)}</div>
<div class="note"><b>Independent endpoints.</b> {escape(INDEPENDENCE_NOTE)} {escape(COUPLING_NOTE)}</div>
<p class="muted">Horizon: {escape(hz['note'])}{(' ' + escape(str(hz['start_date'])) + ' to ' + escape(str(hz['end_date']))) if hz['shared'] else ''}.
{escape(CHECKPOINT_RULE)}</p>
<h2>Outcomes</h2>{''.join(blocks) or '<p class="muted">No point has a scenario of these endpoints.</p>'}
<h2>Assumption provenance and screening ledger</h2>
<p class="muted">Every input behind the three outcomes, with its provenance label. Screening annotations are read-only
Evidence Assessment results at habitat level; they never change a value. {escape(SC.CAVEAT)}</p>
<table><thead><tr>{lhead}</tr></thead><tbody>{lrows}</tbody></table>
{''.join(f'<p class="muted">{escape(n)}</p>' for n in b.notes)}
{RP.SOURCE_BEGIN}<p class="muted">Adopted-evidence source recheck: see report.html.</p>{RP.SOURCE_END}
<h2>Runtime provenance</h2>
{RP.RUNTIME_BEGIN}<p class="muted">{escape(PV.revision_text(runtime))}</p>
<table><caption class="muted">Runtime provenance is never part of any identity</caption><tbody>{rt}</tbody></table>{RP.RUNTIME_END}
</body></html>
"""


def artifacts(ws: WS.Workspace, wrun: RT.WorkspaceRun, runtime: dict) -> dict:
    """{outcomes.json, outcomes.csv, outcomes.html} of a validated workspace, or {} when it is not a bundle (applies())."""
    if not applies(ws):
        return {}
    b = bundle_of(ws, wrun)
    return {"outcomes.json": json_text(b, runtime), "outcomes.csv": csv_text(b), "outcomes.html": html_text(b, runtime)}
