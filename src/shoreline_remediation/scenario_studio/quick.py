"""Scenario Studio Stage S8: one-click hypothetical scenario at any clicked coordinate (no Streamlit).

The quick view of the Scenario Studio page lets a user click anywhere on a map and see, at once, hypothetical reference and
assumed-intervention trajectories of three processes at that one point: cumulative shoreline retreat, total vegetation cover
and soil contaminant concentration. This module builds that workspace. It calculates nothing itself: the result is an ordinary
`shoreline-scenario-workspace/1` draft built only through scenario_studio.editor, so scenario_studio.retreat.run, the replay
CLI, the report and the workspace editor all work on it unchanged.

Starter assumptions (owner decision, 28 Nov 2026):
- So that a click gives a result, every applicable input starts from a round, generic value in STARTERS. These values are
  illustrative assumptions. They are not measurements, they are not derived from any site, and they are deliberately not the
  Bay Jimmy or Grand Bay values. Each input carries origin `user_assumption` and a note naming the starter set and saying so.
- An edited value replaces the starter and its note says it was entered by the user.
- Where a process is not meaningful for the shoreline type, it is not calculated and the reason is reported (vegetation
  cover on unvegetated shores). Rocky shores get no retreat-rate starter: the user must enter one (CLAUDE.md section 7: no
  invented numerical forecasts for rocky shores). Nothing is ever zero-filled.

What this module never does: read evidence, call the Evidence Assessment, assign a recommendation, or treat a clicked point
as an observed station. The habitat-level screening shown next to these trajectories on the page comes from the separate
Evidence Assessment pathway, and no value here feeds it.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import math
from dataclasses import dataclass, replace

from src.shoreline_remediation.scenario_studio import (badges as BG, editor as ED, equations as EQ, retreat as RT,
                                                       screening as SC, workspace as WS)

STARTER_SET_ID = "quick-starter/2"          # /2 (S8.2): adds the recovery-shape starters
STARTER_NOTE = (f"Starter assumption ({STARTER_SET_ID}): a round illustrative value, not measured and not derived from any "
                "site. Replace it with your own value.")
USER_NOTE = "Entered by the user in the quick scenario view."
NO_STARTER_REASON = "no starter value for this shoreline type; enter your own value"
INTERVENTION_BASIS = ("User assumption in the quick scenario view: an assumed effect, not a measured or screened treatment "
                      "effect.")
MIN_HORIZON, MAX_HORIZON, DEFAULT_HORIZON = 3, 30, 10
MAX_ARMS = 3
CADENCE = "monthly"                     # monthly rows draw a continuous-looking curve; the values do not depend on it

ENDPOINTS = (EQ.RETREAT_ENDPOINT, EQ.COVER_ENDPOINT, EQ.CONC_ENDPOINT)
SCENARIO_NAMES = {EQ.RETREAT_ENDPOINT: "Shoreline retreat", EQ.COVER_ENDPOINT: "Vegetation cover",
                  EQ.CONC_ENDPOINT: "Soil contaminant concentration"}

# Assessment shoreline-type key (site_view.HABITAT_BY_KEY) -> Scenario Studio habitat name (data/knowledge/tables/habitat.csv
# alias). Plain strings, so this module needs no Streamlit import. Tidal flat has no Assessment entry and is not offered here.
HABITAT_FOR_ASSESSMENT = {"marsh": "salt_marsh", "mangrove": "mangrove", "beach_fine": "sand_beach",
                          "beach_coarse": "coarse_sand_beach", "beach_mixed": "mixed_sediment", "beach_gravel": "gravel_beach",
                          "esi_1A": "rocky_shore", "esi_8A": "sheltered_rocky_shore"}
VEGETATED = frozenset({"salt_marsh", "mangrove"})
ROCKY = frozenset({"rocky_shore", "sheltered_rocky_shore"})
COVER_NOT_APPLICABLE = ("Not calculated: this shoreline type is not vegetated, so a total-vegetation-cover trajectory has no "
                        "meaning here.")


@dataclass(frozen=True)
class Starter:
    value: float
    why: str


# (endpoint, role, parameter) -> starter. Intervention timing is in INTERVENTION_YEARS (years after the scenario start).
STARTERS = {
    (EQ.RETREAT_ENDPOINT, "initial", "initial_cumulative_retreat"):
        Starter(0.0, "the trajectory is measured from the shoreline position on the start date"),
    (EQ.RETREAT_ENDPOINT, "reference", "retreat_rate"):
        Starter(1.0, "a round 1 m/yr of landward retreat without intervention"),
    (EQ.RETREAT_ENDPOINT, "intervention", "rate_change"):
        Starter(-0.3, "an assumed 0.3 m/yr slower retreat while the intervention acts"),
    (EQ.COVER_ENDPOINT, "initial", "initial_cover"):
        Starter(60.0, "a round 60 % total vegetation cover on the start date"),
    (EQ.COVER_ENDPOINT, "intervention", "peak_change"):
        Starter(-20.0, "an assumed temporary loss of 20 percentage points, for example from trampling during cleanup"),
    (EQ.CONC_ENDPOINT, "initial", "initial_concentration"):
        Starter(100.0, "a round 100 mg/kg dry soil concentration on the start date"),
    (EQ.CONC_ENDPOINT, "reference", "background"):
        Starter(10.0, "a round 10 mg/kg level that the reference approaches"),
    (EQ.CONC_ENDPOINT, "reference", "half_life"):
        Starter(2.0, "a round 2-year half-life of the excess above background"),
    (EQ.CONC_ENDPOINT, "intervention", "reduction_fraction"):
        Starter(0.5, "an assumed removal of half the excess above background on the event date"),
}
# S8.2: starters of the recovery-shaped equations, keyed by equation (their parameters differ from the first versions).
EQUATION_STARTERS = {
    (EQ.RETREAT_DECAY_EQUATION, "initial", "initial_cumulative_retreat"):
        Starter(0.0, "the trajectory is measured from the shoreline position on the start date"),
    (EQ.RETREAT_DECAY_EQUATION, "reference", "background_rate"):
        Starter(0.5, "a round 0.5 m/yr long-run retreat without intervention"),
    (EQ.RETREAT_DECAY_EQUATION, "reference", "excess_rate"):
        Starter(2.0, "a round 2 m/yr of extra retreat at the start that fades away"),
    (EQ.RETREAT_DECAY_EQUATION, "reference", "excess_half_life"):
        Starter(2.0, "a round 2-year half-life of that extra retreat"),
    (EQ.RETREAT_DECAY_EQUATION, "intervention", "rate_change"):
        Starter(-0.3, "an assumed 0.3 m/yr slower retreat while the intervention acts"),
    (EQ.COVER_LOGISTIC_EQUATION, "initial", "initial_cover"):
        Starter(30.0, "a round 30 % cover after a disturbance"),
    (EQ.COVER_LOGISTIC_EQUATION, "reference", "target_cover"):
        Starter(80.0, "a round 80 % cover that the reference recovers towards"),
    (EQ.COVER_LOGISTIC_EQUATION, "reference", "recovery_rate"):
        Starter(0.6, "a round logistic rate of 0.6 per year"),
    (EQ.COVER_LOGISTIC_EQUATION, "intervention", "recovery_rate_change"):
        Starter(0.3, "an assumed faster recovery (+0.3 per year) while the intervention acts, for example planting"),
}
# Default curve shape per process (S8.2: recovery-shaped where a second version exists). The user can switch per process.
DEFAULT_SHAPES = {EQ.RETREAT_ENDPOINT: EQ.RETREAT_DECAY_EQUATION, EQ.COVER_ENDPOINT: EQ.COVER_LOGISTIC_EQUATION,
                  EQ.CONC_ENDPOINT: EQ.CONC_EQUATION}
EQUATION_YEARS = {EQ.RETREAT_DECAY_EQUATION: {"start_date": 1, "end_date": 6},
                  EQ.COVER_LOGISTIC_EQUATION: {"start_date": 1, "end_date": 4}}
INTERVENTION_YEARS = {EQ.RETREAT_ENDPOINT: {"start_date": 1, "end_date": 6},
                      EQ.COVER_ENDPOINT: {"start_date": 1, "peak_date": 2, "end_date": 4},
                      EQ.CONC_ENDPOINT: {"start_date": 1}}
CONC_METADATA = {"analyte": "total PAH (illustrative analyte)", "matrix": "shoreline soil", "depth_top": 0.0,
                 "depth_bottom": 10.0, "depth_unit": "cm", "mass_basis": "dry", "concentration_unit": "mg/kg",
                 "decay": "first_order_half_life"}
POINT_ID = "pt-1"


class QuickError(ValueError):
    """Invalid quick-scenario request (coordinates, shoreline type or horizon). The message is shown to the user."""


@dataclass(frozen=True)
class QuickRequest:
    lat: float
    lon: float
    habitat_key: str                       # Assessment shoreline-type key (site_view.HABITAT_BY_KEY)
    horizon_years: int = DEFAULT_HORIZON
    intervention_name: str = "Assumed intervention"
    overrides: tuple = ()                  # ((endpoint, role, param, value or None), ...) entered by the user
    # S8.1: treatment arms. ((name, technique_code, ((endpoint, param, value or None), ...)), ...). Empty: one generic arm
    # named intervention_name whose effects come from the intervention-role overrides. Each arm shares the point's initial
    # and reference inputs, so every arm is compared with the same reference. An arm's effects are assumptions; a missing
    # effect starts from the starter value.
    arms: tuple = ()
    # S8.1: intervention timing in whole years after the scenario start. ((endpoint, field, years), ...).
    timing: tuple = ()
    # S8.2: curve shape per process. ((endpoint, equation), ...); unlisted processes use DEFAULT_SHAPES.
    shapes: tuple = ()
    # V6.1: reference values taken from a model forecast at the point (owner decision, 8 December 2026).
    # ((endpoint, param, value, ref_id, citation, note), ...). Saved with origin "derived" and a citation evidence
    # reference. A user override of the same input wins. Empty: starter values as before.
    model_reference: tuple = ()


def equation_for(req: "QuickRequest", endpoint: str) -> str:
    return dict(req.shapes).get(endpoint, DEFAULT_SHAPES[endpoint])


def _years_template(req: "QuickRequest", endpoint: str) -> dict:
    return dict(EQUATION_YEARS.get(equation_for(req, endpoint)) or INTERVENTION_YEARS[endpoint])


def effect_param(req: "QuickRequest", endpoint: str) -> str:
    """The intervention parameter of the process's current equation (one per contract)."""
    return next(iter(EQ.CONTRACTS[equation_for(req, endpoint)].params("intervention")))


def normalise_lon(lon: float) -> float:
    """Longitude wrapped into [-180, 180] (a map can be panned across the antimeridian)."""
    x = ((float(lon) + 180.0) % 360.0) - 180.0
    return 180.0 if x == -180.0 and float(lon) > 0 else x


def check_request(req: QuickRequest) -> None:
    problems = []
    if not (isinstance(req.lat, (int, float)) and math.isfinite(req.lat) and -90 <= req.lat <= 90):
        problems.append("latitude must be a number between -90 and 90")
    if not (isinstance(req.lon, (int, float)) and math.isfinite(req.lon) and -180 <= req.lon <= 180):
        problems.append("longitude must be a number between -180 and 180")
    if req.habitat_key not in HABITAT_FOR_ASSESSMENT:
        problems.append(f"shoreline type {req.habitat_key!r} is not offered in the quick view")
    if not (isinstance(req.horizon_years, int) and MIN_HORIZON <= req.horizon_years <= MAX_HORIZON):
        problems.append(f"the horizon must be a whole number of years from {MIN_HORIZON} to {MAX_HORIZON}")
    for o in req.overrides:
        if len(o) != 4 or (o[0], o[1], o[2]) not in _all_params():
            problems.append(f"unknown input {o[:3]!r}")
        elif o[3] is not None and not (isinstance(o[3], (int, float)) and math.isfinite(o[3])):
            problems.append(f"{o[2]} must be a finite number or empty")
    if len(req.arms) > MAX_ARMS:
        problems.append(f"at most {MAX_ARMS} treatment arms can be compared at once")
    names = [a[0] for a in req.arms if len(a) == 3]
    if len(set(names)) != len(names):
        problems.append("treatment arm names must be different")
    for a in req.arms:
        if len(a) != 3 or not str(a[0]).strip():
            problems.append(f"invalid treatment arm {a!r}")
            continue
        for e in a[2]:
            if len(e) != 3 or (e[0], "intervention", e[1]) not in _all_params():
                problems.append(f"unknown effect {e!r} in arm {a[0]!r}")
            elif e[2] is not None and not (isinstance(e[2], (int, float)) and math.isfinite(e[2])):
                problems.append(f"{e[1]} of arm {a[0]!r} must be a finite number or empty")
    for sh in req.shapes:
        if len(sh) != 2 or sh[0] not in EQ.ENDPOINT_EQUATIONS or sh[1] not in EQ.ENDPOINT_EQUATIONS[sh[0]]:
            problems.append(f"unknown curve shape {sh!r}")
    if problems:
        raise QuickError("; ".join(problems))
    for t in req.timing:
        if len(t) != 3 or t[0] not in INTERVENTION_YEARS or t[1] not in _years_template(req, t[0]):
            problems.append(f"unknown timing {t!r}")
        elif not (isinstance(t[2], int) and 0 <= t[2] <= MAX_HORIZON):
            problems.append(f"timing {t[1]} must be a whole number of years from 0 to {MAX_HORIZON}")
    if not problems:
        for endpoint, years in timing_for(req).items():
            y = [years[f] for f in ("start_date", "peak_date", "end_date") if f in years]
            if years["start_date"] >= req.horizon_years:
                problems.append(f"{SCENARIO_NAMES[endpoint]}: the intervention must start before the horizon")
            elif any(b <= a for a, b in zip(y, y[1:])):
                problems.append(f"{SCENARIO_NAMES[endpoint]}: intervention dates must be in order (start, peak, end)")
    if problems:
        raise QuickError("; ".join(problems))


def timing_for(req: QuickRequest) -> dict:
    """{endpoint: {field: years after the start}}: the defaults with the user's timing, capped at the horizon."""
    out = {ep: _years_template(req, ep) for ep in INTERVENTION_YEARS}
    for endpoint, field, years in req.timing:
        if field in out[endpoint]:
            out[endpoint][field] = years
    return {ep: {f: min(y, req.horizon_years) for f, y in v.items()} for ep, v in out.items()}


def arms_of(req: QuickRequest) -> list:
    """[(name, technique_code, {(endpoint, param): value})]: the request's arms, or the one generic arm."""
    if req.arms:
        return [(str(n).strip(), str(t), {(e, p): v for e, p, v in eff}) for n, t, eff in req.arms]
    over = {(o[0], o[2]): o[3] for o in req.overrides if o[1] == "intervention"}
    return [(req.intervention_name.strip() or "Assumed intervention", "", over)]


def scenario_map(req: QuickRequest) -> dict:
    """{(arm index, endpoint): scenario_id}, in the order build() creates the scenarios."""
    out, n = {}, 0
    for i, _ in enumerate(arms_of(req)):
        for endpoint, reason in applicable_endpoints(req.habitat_key).items():
            if reason is None:
                n += 1
                out[(i, endpoint)] = f"sc-{n}"
    return out


def _all_params() -> set:
    out = set()
    for ep in ENDPOINTS:
        for equation in EQ.ENDPOINT_EQUATIONS[ep]:
            c = EQ.CONTRACTS[equation]
            md = CONC_METADATA if ep == EQ.CONC_ENDPOINT else {}
            for role in EQ.ROLES:
                out |= {(ep, role, k) for k in c.params(role, md)}
    return out


def applicable_endpoints(habitat_key: str) -> dict:
    """{endpoint: None (calculated) or the reason it is not calculated} for one shoreline type."""
    habitat = HABITAT_FOR_ASSESSMENT[habitat_key]
    return {EQ.RETREAT_ENDPOINT: None, EQ.COVER_ENDPOINT: None if habitat in VEGETATED else COVER_NOT_APPLICABLE,
            EQ.CONC_ENDPOINT: None}


def starter_for(habitat_key: str, endpoint: str, role: str, param: str, equation: str | None = None) -> Starter | None:
    """The starter of one input for this shoreline type and equation, or None (no starter: the user must enter a value)."""
    if HABITAT_FOR_ASSESSMENT[habitat_key] in ROCKY and endpoint == EQ.RETREAT_ENDPOINT and role != "initial":
        return None
    if equation in EQUATION_YEARS:
        return EQUATION_STARTERS.get((equation, role, param))
    return STARTERS.get((endpoint, role, param))


def _token(req: QuickRequest) -> str:
    """Deterministic workspace token from the coordinate and shoreline type, so the same click gives the same IDs."""
    text = f"{req.lat:.6f},{req.lon:.6f},{req.habitat_key}"
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def _years_after(d: dt.date, years: int) -> dt.date:
    return d.replace(year=d.year + years)


def scenario_id(draft: dict, endpoint: str) -> str | None:
    return next((s["scenario_id"] for s in draft.get("scenarios", []) if s.get("endpoint") == endpoint), None)


def build(req: QuickRequest, *, today: dt.date | None = None) -> dict:
    """The quick workspace draft for one clicked point. Raises QuickError for an invalid request."""
    check_request(req)
    habitat = HABITAT_FOR_ASSESSMENT[req.habitat_key]
    start = (today or dt.date.today()).replace(month=1, day=1)
    end = _years_after(start, req.horizon_years)
    label = f"Clicked point {req.lat:.4f}, {req.lon:.4f}"
    draft = ED.blank(label, float(req.lat), float(req.lon), token=_token(req), today=today)
    draft["title"] = f"Quick scenario at {req.lat:.4f}, {req.lon:.4f}"
    draft["description"] = ("Built in the quick scenario view from a clicked map coordinate. Values start from the "
                            f"illustrative starter set {STARTER_SET_ID} unless the user entered them.")
    draft["scenarios"] = []                                  # the blank's empty retreat scenario is replaced below
    pid = ED.add_point(draft, "Clicked point", float(req.lat), float(req.lon), habitat)
    draft[ED._NEXT] = 1                                      # IDs per prefix: the three scenarios are sc-1, sc-2 and sc-3
    draft["points"][0]["coordinate_provenance"]["note"] = "Placed by clicking the map (or typing coordinates) in the quick view."
    overrides = {(o[0], o[1], o[2]): o[3] for o in req.overrides if o[1] != "intervention"}
    models = {}
    for endpoint, param, value, ref_id, citation, note in req.model_reference:
        ED._ensure_ref(draft, ref_id, "", citation, "model card", kind="citation")
        models[(endpoint, "reference", param)] = (float(value), ref_id, note)
    timing = timing_for(req)
    arms = arms_of(req)
    for name, technique, effects in arms:
        for endpoint, reason in applicable_endpoints(req.habitat_key).items():
            if reason is not None:
                continue
            title = SCENARIO_NAMES[endpoint] + (f" · {name}" if req.arms else "")
            sid = ED.add_scenario(draft, title, endpoint=endpoint)
            ED.set_equation(draft, sid, equation_for(req, endpoint))
            ED.select_point(draft, sid, pid, True)
            ED.set_scenario_field(draft, sid, "start_date", start.isoformat())
            ED.set_scenario_field(draft, sid, "end_date", end.isoformat())
            ED.set_scenario_field(draft, sid, "cadence", CADENCE)
            if endpoint == EQ.CONC_ENDPOINT:
                for field, value in CONC_METADATA.items():
                    ED.set_metadata(draft, sid, field, value)
            ED.set_intervention(draft, sid, True)
            ED.set_intervention_field(draft, sid, "name", name)
            basis = INTERVENTION_BASIS
            if technique:
                basis += (f" Technique chosen explicitly by the user: {technique}. Its effect here is still an assumption; "
                          "its screening status is shown on the page and is not changed by this scenario.")
            ED.set_intervention_field(draft, sid, "basis", basis)
            if technique in SC.technique_codes():          # V6 S2: the arm's explicit technique, for screening only
                ED.set_technique(draft, sid, technique)
            for field, years in timing[endpoint].items():
                ED.set_intervention_field(draft, sid, field, _years_after(start, years).isoformat())
            s = ED.scenario(draft, sid)
            c = ED.contract_of(s)
            for role in EQ.ROLES:
                for param in c.params(role, s.get("endpoint_metadata") or {}):
                    over = dict(overrides)
                    if role == "intervention" and (endpoint, param) in effects:
                        over[(endpoint, role, param)] = effects[(endpoint, param)]
                    _fill(draft, sid, role, pid, param, endpoint, req.habitat_key, over, s["equation"], models)
    return draft


def _fill(draft, sid, role, pid, param, endpoint, habitat_key, overrides, equation=None, models=None) -> None:
    inp = ED.get_input(draft, sid, role, pid, param)
    k = (endpoint, role, param)
    if k not in overrides and models and k in models:          # V6.1 model reference; a user override still wins
        value, ref_id, note = models[k]
        ED.set_input(draft, sid, role, pid, param, value=value, origin="derived", source_ref=ref_id)
        inp["note"] = note
        return
    if k in overrides:
        value = overrides[k]
        ED.set_input(draft, sid, role, pid, param, value=None if value is None else float(value), origin="user_assumption")
        if value is None:
            ED.set_input(draft, sid, role, pid, param, missing_reason="cleared by the user; enter a value")
        inp["note"] = USER_NOTE
        return
    starter = starter_for(habitat_key, endpoint, role, param, equation)
    if starter is None:
        ED.set_input(draft, sid, role, pid, param, missing_reason=NO_STARTER_REASON)
        return
    ED.set_input(draft, sid, role, pid, param, value=float(starter.value), origin="user_assumption")
    inp["note"] = f"{STARTER_NOTE} Why this number: {starter.why}."


def run(draft: dict) -> RT.WorkspaceRun:
    """Validate the quick draft and calculate every scenario with the existing runner. Raises WorkspaceError."""
    return RT.run(ED.dumps(draft))


def assumption_rows(draft: dict) -> list:
    """One row per input of the quick draft: endpoint, role, parameter, value, unit, origin and whether it is a starter."""
    rows = []
    for s in draft.get("scenarios", []):
        for role, block in ED._blocks(s):
            for pid, params in block.items():
                for param, inp in params.items():
                    note = inp.get("note") or ""
                    rows.append({"endpoint": s["endpoint"], "scenario_id": s["scenario_id"], "role": role, "point_id": pid,
                                 "param": param, "value": inp.get("value"), "unit": inp.get("unit", ""),
                                 "origin": inp.get("origin"), "starter": note.startswith("Starter assumption"),
                                 "missing_reason": inp.get("missing_reason", ""), "note": note})
    return rows


# ---------------------------------------------------------------------------------------------------------------------
# S8.1 one-at-a-time assumption ranges (not prediction intervals)

RANGE_NOTE = ("Assumption range: each input is moved one at a time to {pct} % below and above its value while the others "
              "stay fixed; the band spans the evaluated results. It is not a prediction interval, a probability or a joint "
              "range, and inputs with value 0 are not varied.")
BOUNDS = {"initial_cover": (0.0, 100.0), "target_cover": (0.0, 100.0), "reduction_fraction": (0.0, 1.0)}


@dataclass(frozen=True)
class Perturbation:
    endpoint: str
    role: str
    param: str
    arm: int | None                 # None: a shared initial/reference input (moves the reference and every arm)
    central: float
    low: float
    high: float


@dataclass
class RangeResult:
    spread: float
    perturbations: list             # [(Perturbation, {"low": {line: end value}, "high": {...}})]
    bands: dict                     # {(arm index or None for the reference, endpoint): {(date, sample): (lo, hi)}}
    drivers: list                   # rows: endpoint, param, arm, line, low, high, end_low, end_high, change
    not_evaluated: list             # (Perturbation, side, reason)


def _value_of(draft: dict, sid: str, role: str, param: str):
    inp = ED.get_input(draft, sid, role, POINT_ID, param)
    return None if inp is None else inp.get("value")


def perturbations(req: QuickRequest, spread: float, *, today: dt.date | None = None) -> list:
    """The one-at-a-time perturbations of every non-zero input: shared inputs once, intervention effects per arm."""
    draft = build(req, today=today)
    out = []
    for (arm, endpoint), sid in scenario_map(req).items():
        s = ED.scenario(draft, sid)
        c = ED.contract_of(s)
        for role in EQ.ROLES:
            if role != "intervention" and arm != 0:
                continue                                  # shared inputs are varied once
            for param in c.params(role, s.get("endpoint_metadata") or {}):
                v = _value_of(draft, sid, role, param)
                if v is None or v == 0:
                    continue
                lo, hi = sorted((v * (1 - spread), v * (1 + spread)))
                b = BOUNDS.get(param)
                if b:
                    lo, hi = max(lo, b[0]), min(hi, b[1])
                out.append(Perturbation(endpoint, role, param, None if role != "intervention" else arm, float(v), lo, hi))
    return out


def with_value(req: QuickRequest, p: Perturbation, value: float) -> QuickRequest:
    """The request with one input replaced (shared input through overrides, an arm's effect through its arm)."""
    if p.role != "intervention":
        over = tuple(o for o in req.overrides if (o[0], o[1], o[2]) != (p.endpoint, p.role, p.param))
        return replace(req, overrides=over + ((p.endpoint, p.role, p.param, value),))
    new = []
    for i, (name, tech, eff) in enumerate(arms_of(req)):
        eff = dict(eff)
        if i == p.arm:
            eff[(p.endpoint, p.param)] = value
        new.append((name, tech, tuple((e, k, v) for (e, k), v in sorted(eff.items()))))
    return replace(req, arms=tuple(new), overrides=tuple(o for o in req.overrides if o[1] != "intervention"))


def lines(req: QuickRequest, wrun) -> dict:
    """{(arm or None for the reference, endpoint): {(date, sample): value}} of every calculated line."""
    out = {}
    for (arm, endpoint), sid in scenario_map(req).items():
        r = wrun.result(sid)
        if not r.calculated:
            continue
        for row in r.rows:
            line = None if row["arm"] == RT.REFERENCE_ARM else arm
            if line is None and arm != 0:
                continue                                  # the reference is the same in every arm's scenario
            out.setdefault((line, endpoint), {})[(row["date"], row["sample"])] = row["value"]
    return out


def ranges(req: QuickRequest, spread: float = 0.5, *, today: dt.date | None = None) -> RangeResult:
    """Run every perturbation and collect bands and an end-of-horizon driver table. A perturbation that cannot be
    calculated is listed in not_evaluated; it is never dropped silently or clipped."""
    if not (0 < spread < 1):
        raise QuickError("the assumption range must be between 0 and 100 %")
    central = lines(req, run(build(req, today=today)))
    bands = {k: {t: [v, v] for t, v in rows.items()} for k, rows in central.items()}
    pert, drivers, failed = [], [], []
    for p in perturbations(req, spread, today=today):
        ends: dict = {}
        for side, value in (("low", p.low), ("high", p.high)):
            pr = with_value(req, p, value)
            try:
                rr = run(build(pr, today=today))
            except (QuickError, WS.WorkspaceError) as exc:
                failed.append((p, side, str(exc)[:200]))
                continue
            res = rr.result(scenario_map(pr)[(p.arm or 0, p.endpoint)])
            if not res.calculated:
                failed.append((p, side, " ".join(res.reasons)[:200] or res.status))
                continue
            ends[side] = {}
            for (line, ep), rows in lines(pr, rr).items():
                if ep != p.endpoint or (p.arm is not None and line != p.arm):
                    continue
                for t, v in rows.items():
                    b = bands.get((line, ep), {}).get(t)
                    if b is not None:
                        b[0], b[1] = min(b[0], v), max(b[1], v)
                ends[side][line] = rows[max(rows)]
        pert.append((p, ends))
        if "low" in ends and "high" in ends:
            for line in ends["low"]:
                if line in ends["high"]:
                    drivers.append({"endpoint": p.endpoint, "role": p.role, "param": p.param, "arm": p.arm, "line": line,
                                    "low": p.low, "high": p.high, "end_low": ends["low"][line],
                                    "end_high": ends["high"][line],
                                    "change": abs(ends["high"][line] - ends["low"][line])})
    drivers.sort(key=lambda r: (ENDPOINTS.index(r["endpoint"]), -round(r["change"], 12)))
    return RangeResult(spread, pert, {k: {t: tuple(v) for t, v in b.items()} for k, b in bands.items()}, drivers, failed)


# ---------------------------------------------------------------------------------------------------------------------
# S8.1 one-page summary (HTML, escaped, no script)

def summary_html(req: QuickRequest, draft: dict, wrun, *, screening: str = "", ranges_result: RangeResult | None = None,
                 arm_status: dict | None = None) -> str:
    """A self-contained HTML summary of one quick scenario: point, screening line, end values per process and arm,
    assumptions with origins, the assumption-range drivers and the limitations. Every string is escaped."""
    from html import escape as e
    arms = arms_of(req)
    css = ("body{font-family:sans-serif;background:#080D17;color:#F4F7FA;max-width:960px;margin:24px auto;padding:0 16px}"
           "h1,h2{color:#B6D9CF}table{border-collapse:collapse;width:100%;margin:8px 0 16px}td,th{border:1px solid #2a3a55;"
           "padding:4px 6px;text-align:left;font-size:13px}th{background:#182438}.note{color:#A6B2C2;font-size:13px}"
           ".wrap{overflow-x:auto}.flag{border:1px solid #E0A63A;border-radius:6px;padding:8px 10px;color:#F5D08A}")
    out = ["<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
           f"<title>Quick scenario {req.lat:.4f}, {req.lon:.4f}</title><style>{css}</style></head><body>",
           f"<h1>Hypothetical scenario at {req.lat:.4f}, {req.lon:.4f}</h1>",
           f"<p class='note'>Shoreline type: {e(HABITAT_FOR_ASSESSMENT[req.habitat_key])} (chosen by the user). Horizon "
           f"{req.horizon_years} years. Workspace {e(draft['workspace_id'])}. Every value below is a hypothetical "
           "calculation from stated assumptions; it is not an observation, a forecast or a validated prediction.</p>"]
    if screening:
        out.append(f"<h2>Overall recommendation (Evidence Assessment, habitat-level)</h2><p>{e(screening)}</p>"
                   "<p class='note'>Not location-specific. The trajectories below are not used by it.</p>")
    out.append("<h2>End-of-horizon values</h2>")
    if BG.coinciding_starter_groups(draft):
        out.append(f"<p class='flag'><strong>{e(BG.IDENTICAL_STARTER)}</strong></p>")
    out.append("<div class='wrap'><table><tr><th>Process</th><th>Line</th><th>Screening "
               "status</th><th>Value at end</th><th>Difference from reference</th><th>Status</th></tr>")
    for (arm, endpoint), sid in scenario_map(req).items():
        r = wrun.result(sid)
        name, tech, _ = arms[arm]
        status = (arm_status or {}).get(tech) or ("not screened (free-text intervention)" if not tech else "")
        if not r.calculated:
            out.append(f"<tr><td>{e(SCENARIO_NAMES[endpoint])}</td><td>{e(name)}</td><td>{e(status)}</td><td>-</td><td>-</td>"
                       f"<td>{e(r.status)}: {e(' '.join(r.reasons))}</td></tr>")
            continue
        end = max(x["date"] for x in r.rows)
        last = {row["arm"]: row for row in r.rows if row["date"] == end}
        if arm == 0:
            ref = last[RT.REFERENCE_ARM]
            out.append(f"<tr><td>{e(SCENARIO_NAMES[endpoint])}</td><td>No-intervention reference (user-defined)</td><td>"
                       f"-</td><td>{ref['value']:.3f} {e(r.unit)}</td><td>-</td><td>calculated</td></tr>")
        itv = last[RT.INTERVENTION_ARM]
        out.append(f"<tr><td>{e(SCENARIO_NAMES[endpoint])}</td><td>{e(name)}</td><td>{e(status)}</td><td>{itv['value']:.3f} "
                   f"{e(r.unit)}</td><td>{itv['difference_from_reference']:+.3f}</td><td>calculated</td></tr>")
    rows = assumption_rows(draft)
    keys = [BG.badge(x["value"], x["origin"], x["note"]) for x in rows]
    out.append(f"</table></div><p class='note'>Input provenance: {e(BG.summary_text(keys))}.</p><h2>Assumptions</h2>"
               "<div class='wrap'><table><tr><th>Scenario</th><th>Role</th><th>Input</th><th>Value</th><th>Unit</th>"
               "<th>Provenance</th><th>Origin</th><th>Note</th></tr>")
    for x, key in zip(rows, keys):
        v = "missing" if x["value"] is None else f"{x['value']:g}"
        out.append(f"<tr><td>{e(x['scenario_id'])}</td><td>{e(x['role'])}</td><td>{e(x['param'])}</td><td>{v}</td>"
                   f"<td>{e(x['unit'])}</td><td>{e(BG.label(key))}</td><td>{e(x['origin'])}</td>"
                   f"<td>{e(x['note'] or x['missing_reason'])}</td></tr>")
    out.append("</table></div>")
    if ranges_result is not None:
        out.append(f"<h2>What drives the results</h2><p class='note'>"
                   f"{e(RANGE_NOTE.format(pct=round(ranges_result.spread * 100)))}</p><div class='wrap'><table><tr>"
                   "<th>Process</th><th>Input</th><th>Arm</th><th>Low - high</th><th>Line</th><th>End value low - high</th></tr>")
        for d in ranges_result.drivers:
            arm_name = "shared" if d["arm"] is None else arms[d["arm"]][0]
            line = "reference" if d["line"] is None else arms[d["line"]][0]
            out.append(f"<tr><td>{e(SCENARIO_NAMES[d['endpoint']])}</td><td>{e(d['param'])}</td><td>{e(arm_name)}</td>"
                       f"<td>{d['low']:g} - {d['high']:g}</td><td>{e(line)}</td><td>{d['end_low']:.3f} - "
                       f"{d['end_high']:.3f}</td></tr>")
        out.append("</table></div>")
        for p, side, reason in ranges_result.not_evaluated:
            out.append(f"<p class='note'>Not evaluated: {e(p.param)} {side} ({e(reason)})</p>")
    out.append("<h2>Limitations</h2><ul class='note'><li>Starter values are illustrative and not measured.</li>"
               "<li>Intervention effects are assumptions, even for a named technique; they are not screened by this "
               "scenario and do not change any recommendation.</li><li>The screening is habitat-level and not "
               "location-specific.</li><li>No model is validated for this point.</li></ul></body></html>")
    return "".join(out)
