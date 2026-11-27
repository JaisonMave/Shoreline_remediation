"""Scenario Studio Stage S6: one-input-at-a-time scenario sensitivity (method one_input_at_a_time/1). Pure; no Streamlit.

For every active range (scenario, point, numeric parameter, low, high):

1. the central scenario is calculated once with the workspace as it is;
2. the low bound replaces that one input in a copy of the validated workspace document, every other input stays central, and
   the existing endpoint runner (scenario_studio.retreat.run) calculates the scenario again;
3. the same for the high bound.

No mathematics is duplicated: each perturbed document passes the same workspace validation (parameter domains, background <=
initial concentration, metadata rules) and the same runner domain checks (cover 0-100 %, finite values) as a central calculation.
Nothing is clipped and no failed perturbation is dropped: every requested perturbation has exactly one status (STATUSES). A
bound equal to the central value reuses the central result, deterministically, instead of calculating it twice.

The perturbed value takes the range's origin (a user assumption, or a demonstration value in a demonstration workspace). If the
central value was adopted from evidence, its adoption record is kept as context with status 'user_modified', exactly as an edit
would; the source reference stays.

Points in a scenario are independent, so a perturbation at one point should leave the other points' rows unchanged. This is
checked on every evaluated run and recorded (`other_points_unchanged`), not assumed.

Outputs: per perturbation the exact changed field and values, status and rows; per range a summary at the scenario end date with
central values, signed changes and the evaluated minimum and maximum (and which run gave them, computed from the results: the low
bound need not give the lowest output); per point an envelope over the evaluated runs. Labels: METHOD_LABEL and ENVELOPE_NOTE.
This is not a confidence interval, a prediction interval, a probability distribution, a guaranteed bound or a joint range.
"""
from __future__ import annotations

import copy
import csv
import io
import json
from dataclasses import dataclass, field

from src.shoreline_remediation.scenario_studio import analysis as AN, equations as EQ, retreat as RT, workspace as WS

RECORD_VERSION = "shoreline-scenario-sensitivity/1"
STATUSES = {
    "calculated": "evaluated with the existing endpoint runner",
    "same_as_central": "the bound equals the central value, so the central result is reused (no second calculation)",
    "invalid_range": "the range does not match the workspace (target, unit, missing central value, or low <= central <= high)",
    "invalid_input": "the perturbed value breaks the parameter's domain or a contract rule; nothing was clipped",
    "domain_error": "the perturbed trajectory leaves the equation's domain; nothing was clipped",
    "calculation_error": "a perturbed value was not finite",
    "central_unavailable": "the central scenario could not be calculated, so its perturbations were not evaluated",
}
EVALUATED = ("calculated", "same_as_central")
BOUNDS = ("low", "high")
QUANTITIES = ("reference", "intervention", "difference")
_BLOCKS = {"initial": ("initial_conditions",), "reference": ("reference", "parameters"),
           "intervention": ("intervention", "parameters")}
CSV_COLUMNS = ("run_id", "range_id", "bound", "scenario_id", "point_id", "parameter", "parameter_unit", "parameter_value",
               "date", "sample", "arm", "value", "central_value", "change_from_central", "unit", "calculation_id")


@dataclass(frozen=True)
class Target:
    role: str
    parameter: object                       # equations.Parameter (unit resolved)
    input: object                           # workspace.Input (central)


@dataclass(frozen=True)
class Perturbation:
    run_id: str
    range_id: str
    bound: str
    scenario_id: str
    point_id: str
    parameter: str
    role: str
    unit: str
    central: float | None
    value: float | None
    status: str
    reasons: tuple = ()
    calculation_id: str = ""
    field_path: str = ""                    # the one document field that was changed
    input_origin: str = ""                  # the central input's own origin and source (kept)
    source_ref: str = ""
    perturbed_origin: str = ""
    other_points_unchanged: bool | None = None
    rows: tuple = ()                        # every row of the perturbed scenario (all points)

    @property
    def evaluated(self) -> bool:
        return self.status in EVALUATED


@dataclass(frozen=True)
class Plan:
    items: tuple                            # dicts: run_id, range_id, bound, value, central, action, reasons
    runs_to_calculate: int
    reused: int
    not_evaluable: int
    estimated_rows: int
    within_limits: bool
    limit_reasons: tuple = ()

    @property
    def requested(self) -> int:
        return len(self.items)


@dataclass(frozen=True)
class SensitivityResult:
    workspace_id: str
    workspace_identity: dict
    sensitivity_sha256: str
    analysis_identity: dict
    plan: Plan
    ranges: tuple                           # the active Range objects, by range_id
    central: dict                           # scenario_id -> retreat.ScenarioResult (central)
    perturbations: tuple                    # ordered by range_id, then low, high
    label: str = AN.METHOD_LABEL
    notes: tuple = field(default_factory=tuple)

    @property
    def requested(self) -> int:
        return len(self.perturbations)

    @property
    def evaluated(self) -> int:
        return sum(p.evaluated for p in self.perturbations)

    @property
    def failed(self) -> int:
        return self.requested - self.evaluated

    @property
    def complete(self) -> bool:
        return self.failed == 0

    def status_text(self) -> str:
        """A plain-text status summary, for screen readers and reports as well as the page."""
        if not self.perturbations:
            return "No active range: nothing was varied."
        head = (f"{AN.METHOD_LABEL} {self.requested} perturbations requested: {self.evaluated} evaluated "
                f"({sum(p.status == 'same_as_central' for p in self.perturbations)} equal to the central value), "
                f"{self.failed} not evaluated.")
        if self.complete:
            return head + " The analysis is complete for the requested bounds."
        fails = "; ".join(f"{p.run_id}: {STATUSES[p.status]}" + (f" ({p.reasons[0]})" if p.reasons else "")
                          for p in self.perturbations if not p.evaluated)
        return head + " The analysis is INCOMPLETE; incompletely evaluated inputs are not ranked. Not evaluated: " + fails


# ---------------------------------------------------------------------------------------------------------------------
# Targets and plan

def target(ws: WS.Workspace, r: AN.Range) -> tuple:
    """(Target or None, reasons). Checks the range against the workspace: scenario, implemented equation, selected point,
    numeric equation parameter, unit, a stated central value and low <= central <= high."""
    s = ws.scenario(r.scenario_id)
    if s is None:
        return None, (f"scenario '{r.scenario_id}' is not in the workspace",)
    if s.equation not in EQ.CONTRACTS:
        return None, (f"scenario '{r.scenario_id}' has no implemented equation",)
    if r.point_id not in s.point_ids:
        return None, (f"point '{r.point_id}' is not selected in scenario '{r.scenario_id}'",)
    c = EQ.CONTRACTS[s.equation]
    blocks = {"initial": s.initial_conditions, "reference": s.reference}
    if s.intervention is not None:
        blocks["intervention"] = s.intervention.parameters
    for role, block in blocks.items():
        params = c.params(role, s.metadata)
        if r.parameter in params:
            par, inp = params[r.parameter], block.get(r.point_id, {}).get(r.parameter)
            reasons = []
            if r.unit != par.unit:
                reasons.append(f"the range is in '{r.unit}' but '{r.parameter}' is in '{par.unit}' (no conversion is done)")
            if inp is None or inp.value is None:
                reasons.append(f"the central value of '{r.parameter}' at '{r.point_id}' is not entered; a missing value is "
                               "never treated as zero")
            elif not (r.low <= inp.value <= r.high):
                reasons.append(f"the central value {inp.value:g} is outside the range [{r.low:g}, {r.high:g}]; choose bounds "
                               "that contain it")
            if r.origin == "demonstration_fixture" and not ws.demonstration:
                reasons.append("demonstration ranges are only allowed in a demonstration workspace")
            return (None if reasons else Target(role, par, inp)), tuple(reasons)
    names = sorted(p for role in blocks for p in c.params(role, s.metadata))
    return None, (f"'{r.parameter}' is not a numeric input of {s.equation} in this scenario; variable inputs: "
                  + ", ".join(names) + ". Dates, metadata and schedules stay fixed.",)


def _run_id(r: AN.Range, bound: str) -> str:
    return f"{r.range_id}:{bound}"


def plan(ws: WS.Workspace, a: AN.Analysis, central: dict | None = None) -> Plan:
    """The perturbations that would be evaluated, before anything is run, with the workload against the documented limits."""
    ranges = sorted(a.active_ranges, key=lambda x: x.range_id)
    if central is None:
        sids = sorted({r.scenario_id for r in ranges if ws.scenario(r.scenario_id) is not None})
        central = {res.scenario_id: res for res in RT.run(ws, sids).results} if sids else {}
    items, est, limits = [], 0, []
    for r in ranges:
        t, reasons = target(ws, r)
        cres = central.get(r.scenario_id)
        for bound in BOUNDS:
            value = r.low if bound == "low" else r.high
            if t is None:
                action, why = "invalid_range", reasons
            elif cres is None or not cres.calculated:
                action, why = "central_unavailable", ((cres.reasons[0],) if cres is not None and cres.reasons else ())
            elif value == t.input.value:
                action, why = "reuse_central", ()
            else:
                action, why = "calculate", ()
                est += len(cres.rows)
            items.append({"run_id": _run_id(r, bound), "range_id": r.range_id, "bound": bound, "value": value,
                          "central": t.input.value if t is not None else None, "action": action, "reasons": tuple(why)})
    n_calc = sum(i["action"] == "calculate" for i in items)
    if len(ranges) > AN.MAX_RANGES:
        limits.append(f"{len(ranges)} active ranges; the limit is {AN.MAX_RANGES}")
    if n_calc > AN.MAX_RUNS:
        limits.append(f"{n_calc} perturbation runs; the limit is {AN.MAX_RUNS}. Deactivate some ranges")
    if est > AN.MAX_ROWS:
        limits.append(f"about {est:,} rows; the limit is {AN.MAX_ROWS:,}. Use a coarser output interval or fewer ranges")
    return Plan(tuple(items), n_calc, sum(i["action"] == "reuse_central" for i in items),
                sum(i["action"] in ("invalid_range", "central_unavailable") for i in items), est, not limits, tuple(limits))


# ---------------------------------------------------------------------------------------------------------------------
# Evaluation

def perturbed_document(ws: WS.Workspace, r: AN.Range, role: str, value: float) -> tuple:
    """(document, field path): a deep copy of the workspace document with exactly one input value replaced. The input keeps its
    unit, source reference and adoption record (as 'user_modified' context); its origin becomes the range's origin."""
    doc = copy.deepcopy(WS.to_dict(ws))
    i = next(k for k, s in enumerate(doc["scenarios"]) if s["scenario_id"] == r.scenario_id)
    node = doc["scenarios"][i]
    for part in _BLOCKS[role]:
        node = node[part]
    inp = node[r.point_id][r.parameter]
    inp["value"] = float(value)
    inp["missing_reason"] = ""
    if inp.get("adoption"):
        inp["adoption"]["status"] = "user_modified"
        inp["origin"] = "user_assumption"
    else:
        inp["origin"] = r.origin
    path = f"scenarios[{i}]." + ".".join(_BLOCKS[role]) + f".{r.point_id}.{r.parameter}.value"
    return doc, path


def _key(row: dict) -> tuple:
    return (row["point_id"], row["date"], row["sample"], row["arm"])


def _others_unchanged(rows: tuple, central_rows: tuple, pid: str) -> bool:
    a = {_key(x): (x["value"], x["difference_from_reference"]) for x in rows if x["point_id"] != pid}
    b = {_key(x): (x["value"], x["difference_from_reference"]) for x in central_rows if x["point_id"] != pid}
    return a == b


def run(workspace, analysis) -> SensitivityResult:
    """Evaluate every active range one input at a time. Raises WorkspaceError / AnalysisError for invalid documents and
    AnalysisError when the plan exceeds the workload limits. Neither argument is modified."""
    ws = RT._as_workspace(workspace)
    a = analysis if isinstance(analysis, AN.Analysis) else AN.from_dict(copy.deepcopy(analysis))
    ranges = sorted(a.active_ranges, key=lambda x: x.range_id)
    sids = sorted({r.scenario_id for r in ranges if ws.scenario(r.scenario_id) is not None})
    central = {res.scenario_id: res for res in RT.run(ws, sids).results} if sids else {}
    pl = plan(ws, a, central)
    if not pl.within_limits:
        raise AN.AnalysisError([("sensitivity", m) for m in pl.limit_reasons])
    items = {i["run_id"]: i for i in pl.items}
    out = []
    for r in ranges:
        t, _reasons = target(ws, r)
        for bound in BOUNDS:
            it = items[_run_id(r, bound)]
            base = dict(run_id=it["run_id"], range_id=r.range_id, bound=bound, scenario_id=r.scenario_id,
                        point_id=r.point_id, parameter=r.parameter, role=t.role if t else "", unit=r.unit,
                        central=it["central"], value=it["value"],
                        input_origin=t.input.origin if t else "", source_ref=t.input.source_ref if t else "")
            if it["action"] in ("invalid_range", "central_unavailable"):
                out.append(Perturbation(status=it["action"], reasons=it["reasons"], **base))
                continue
            cres = central[r.scenario_id]
            doc, fpath = perturbed_document(ws, r, t.role, it["value"])
            if it["action"] == "reuse_central":
                out.append(Perturbation(status="same_as_central", calculation_id=cres.calculation_id, field_path=fpath,
                                        perturbed_origin="(unchanged: central value)", other_points_unchanged=True,
                                        rows=cres.rows, **base))
                continue
            origin ="user_assumption" if t.input.adoption is not None else r.origin
            try:
                res = RT.run(doc, [r.scenario_id]).results[0]
            except WS.WorkspaceError as exc:
                msgs = tuple(f"{p}: {m}" for p, m in exc.problems)
                out.append(Perturbation(status="invalid_input", reasons=msgs, field_path=fpath, perturbed_origin=origin,
                                        **base))
                continue
            if not res.calculated:
                status = res.status if res.status in STATUSES else "calculation_error"
                out.append(Perturbation(status=status, reasons=res.reasons, calculation_id=res.calculation_id,
                                        field_path=fpath, perturbed_origin=origin, **base))
                continue
            out.append(Perturbation(status="calculated", calculation_id=res.calculation_id, field_path=fpath,
                                    perturbed_origin=origin, other_points_unchanged=_others_unchanged(res.rows, cres.rows,
                                                                                                      r.point_id),
                                    rows=res.rows, **base))
    ident = AN.identity(ws, a)
    notes = tuple(f"{p.run_id}: other points changed although only '{p.point_id}' was varied" for p in out
                  if p.other_points_unchanged is False)
    return SensitivityResult(ws.workspace_id, WS.input_identity(ws), ident["sensitivity_sha256"], ident, pl,
                             tuple(ranges), central, tuple(out), notes=notes)


# ---------------------------------------------------------------------------------------------------------------------
# Summaries

def _end_values(rows: tuple, pid: str, end_date: str) -> dict:
    """Quantities at the scenario end date for one point: reference, intervention and their difference (None if absent)."""
    last = {x["arm"]: x for x in rows if x["point_id"] == pid and x["date"] == end_date}
    ref, itv = last.get(RT.REFERENCE_ARM), last.get(RT.INTERVENTION_ARM)
    return {"reference": ref["value"] if ref else None, "intervention": itv["value"] if itv else None,
            "difference": itv["difference_from_reference"] if itv else None}


def quantity_unit(s: WS.Scenario, quantity: str) -> str:
    unit = EQ.CONTRACTS[s.equation].output_unit(s.metadata)
    return "percentage points" if quantity == "difference" and s.endpoint == EQ.COVER_ENDPOINT else unit


def _extremes(values: dict) -> dict:
    """min, max and which runs gave them, from the evaluated values only (ties list every run)."""
    vals = {k: v for k, v in values.items() if v is not None}
    if not vals:
        return {"min": None, "max": None, "min_from": "", "max_from": "", "spread": None}
    lo, hi = min(vals.values()), max(vals.values())
    return {"min": lo, "max": hi, "spread": hi - lo,
            "min_from": ", ".join(k for k, v in vals.items() if v == lo),
            "max_from": ", ".join(k for k, v in vals.items() if v == hi)}


def summary(sres: SensitivityResult, ws: WS.Workspace) -> list:
    """One record per active range and quantity at the scenario end date (temporal support SUMMARY_SUPPORT)."""
    out = []
    pert = {(p.range_id, p.bound): p for p in sres.perturbations}
    for r in sres.ranges:
        s = ws.scenario(r.scenario_id)
        cres = sres.central.get(r.scenario_id)
        lo, hi = pert[(r.range_id, "low")], pert[(r.range_id, "high")]
        complete = lo.evaluated and hi.evaluated
        if s is None or cres is None or not cres.calculated:
            out.append({"range_id": r.range_id, "scenario_id": r.scenario_id, "point_id": r.point_id,
                        "parameter": r.parameter, "parameter_unit": r.unit, "central_input": lo.central, "low": r.low,
                        "high": r.high, "quantity": None, "complete": False, "evaluated_bounds": 0,
                        "status": "not evaluated", "detail": "; ".join(lo.reasons) or STATUSES[lo.status]})
            continue
        c = _end_values(cres.rows, r.point_id, s.end_date)
        runs = {"low": _end_values(lo.rows, r.point_id, s.end_date) if lo.evaluated else None,
                "high": _end_values(hi.rows, r.point_id, s.end_date) if hi.evaluated else None}
        for q in QUANTITIES:
            if c[q] is None:
                continue
            vals = {"central": c[q], **{b: (runs[b][q] if runs[b] else None) for b in BOUNDS}}
            ext = _extremes(vals)
            out.append({"range_id": r.range_id, "scenario_id": r.scenario_id, "point_id": r.point_id,
                        "parameter": r.parameter, "parameter_unit": r.unit, "central_input": lo.central, "low": r.low,
                        "high": r.high, "quantity": q, "unit": quantity_unit(s, q), "date": s.end_date,
                        "central": c[q], "low_value": vals["low"], "high_value": vals["high"],
                        "low_change": None if vals["low"] is None else vals["low"] - c[q],
                        "high_change": None if vals["high"] is None else vals["high"] - c[q], **ext,
                        "complete": complete, "evaluated_bounds": int(lo.evaluated) + int(hi.evaluated),
                        "status": "complete" if complete else "incomplete",
                        "detail": "" if complete else "; ".join(f"{p.bound}: {STATUSES[p.status]}"
                                                                + (f" ({p.reasons[0]})" if p.reasons else "")
                                                                for p in (lo, hi) if not p.evaluated)})
    return out


def display_order(rows: list, quantity: str) -> list:
    """Complete ranges by evaluated spread (largest first), with equal spreads sharing a position; incomplete ranges after
    them, unranked. A display convention only: it is not an importance ranking beyond the evaluated bounds and implies no
    recommendation."""
    unevaluated = [x for x in rows if x.get("quantity") is None]          # central not calculated: never dropped (S7 fix)
    rows = [x for x in rows if x.get("quantity") == quantity] + unevaluated
    full = sorted((x for x in rows if x["complete"]), key=lambda x: (-x["spread"], x["range_id"]))
    out, pos, prev = [], 0, object()
    for x in full:
        key = round(x["spread"], 12)
        if key != prev:
            pos += 1
            prev = key
        out.append({**x, "position": pos, "tied": sum(round(y["spread"], 12) == key for y in full) > 1})
    out += [{**x, "position": None, "tied": False} for x in sorted(rows, key=lambda x: x["range_id"]) if not x["complete"]]
    return out


def envelope(sres: SensitivityResult, scenario_id: str, point_id: str) -> list:
    """Per date and arm at one point: the central value and the minimum and maximum over the central run and every evaluated
    perturbation of an input at this point. 'complete' is False when any such perturbation was not evaluated."""
    cres = sres.central.get(scenario_id)
    if cres is None or not cres.calculated:
        return []
    mine = [p for p in sres.perturbations if p.scenario_id == scenario_id and p.point_id == point_id]
    runs = {"central": cres.rows, **{p.run_id: p.rows for p in mine if p.evaluated}}
    complete = all(p.evaluated for p in mine)
    by: dict = {}
    for label, rows in runs.items():
        for x in rows:
            if x["point_id"] == point_id:
                by.setdefault((x["date"], x["sample"], x["arm"]), {})[label] = x["value"]
    out = []
    for x in cres.rows:
        if x["point_id"] != point_id:
            continue
        vals = by[(x["date"], x["sample"], x["arm"])]
        ext = _extremes(vals)
        out.append({"date": x["date"], "sample": x["sample"], "arm": x["arm"], "central": x["value"], "low_env": ext["min"],
                    "high_env": ext["max"], "min_from": ext["min_from"], "max_from": ext["max_from"],
                    "runs": len(vals), "failed": sum(not p.evaluated for p in mine), "complete": complete})
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Exports and replay

def csv_text(sres: SensitivityResult) -> str:
    """Rows at every varied point: the central run and each evaluated perturbation (other points are unchanged by
    construction, and checked). Failed perturbations have no rows; their status is in the record."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    fmt = lambda v: "" if v is None else (RT.CSV_FLOAT_FORMAT % v if isinstance(v, float) else v)   # noqa: E731
    for sid, cres in sorted(sres.central.items()):
        if not cres.calculated:
            continue
        pids = sorted({p.point_id for p in sres.perturbations if p.scenario_id == sid})
        cv = {_key(x): x["value"] for x in cres.rows}
        for pid in pids:
            for x in cres.rows:
                if x["point_id"] == pid:
                    w.writerow(["central", "", "central", sid, pid, "", "", "", x["date"], x["sample"], x["arm"],
                                fmt(x["value"]), fmt(x["value"]), fmt(0.0), cres.unit, cres.calculation_id])
            for p in sres.perturbations:
                if p.scenario_id != sid or p.point_id != pid or not p.evaluated:
                    continue
                for x in p.rows:
                    if x["point_id"] == pid:
                        c = cv[_key(x)]
                        w.writerow([p.run_id, p.range_id, p.bound, sid, pid, p.parameter, p.unit, fmt(p.value), x["date"],
                                    x["sample"], x["arm"], fmt(x["value"]), fmt(c), fmt(x["value"] - c + 0.0), cres.unit,
                                    p.calculation_id])
    return buf.getvalue()


def record(sres: SensitivityResult, ws: WS.Workspace, runtime: dict | None = None) -> dict:
    """Machine-readable sensitivity result. Identities, configuration, per-run status and summaries are separate from runtime
    provenance, which is never part of any identity."""
    by_range = {r.range_id: r for r in sres.ranges}
    return {
        "record_version": RECORD_VERSION, "label": WS.HYPOTHETICAL_LABEL, "method": AN.METHOD,
        "method_label": AN.METHOD_LABEL, "envelope_note": AN.ENVELOPE_NOTE, "settings": AN.SETTINGS,
        "workspace_id": sres.workspace_id, "workspace_identity": sres.workspace_identity,
        "analysis_identity": sres.analysis_identity, "sensitivity_sha256": sres.sensitivity_sha256,
        "limits": {"max_ranges": AN.MAX_RANGES, "max_runs": AN.MAX_RUNS, "max_rows": AN.MAX_ROWS},
        "plan": {"requested": sres.plan.requested, "runs_to_calculate": sres.plan.runs_to_calculate,
                 "reused_central": sres.plan.reused, "not_evaluable": sres.plan.not_evaluable,
                 "estimated_rows": sres.plan.estimated_rows},
        "counts": {"requested": sres.requested, "evaluated": sres.evaluated, "failed": sres.failed},
        "complete": sres.complete, "status_text": sres.status_text(), "notes": list(sres.notes),
        "central": {sid: {"status": c.status, "calculation_id": c.calculation_id,
                          "scenario_input_sha256": c.scenario_input_sha256} for sid, c in sorted(sres.central.items())},
        "ranges": [AN._range_dict(r) for r in sres.ranges],
        "runs": [{"run_id": p.run_id, "range_id": p.range_id, "bound": p.bound, "scenario_id": p.scenario_id,
                  "point_id": p.point_id, "role": p.role, "parameter": p.parameter, "unit": p.unit,
                  "central_value": p.central, "perturbed_value": p.value, "changed_field": p.field_path,
                  "input_origin": p.input_origin, "input_source_ref": p.source_ref,
                  "range_origin": by_range[p.range_id].origin, "perturbed_origin": p.perturbed_origin,
                  "status": p.status, "status_meaning": STATUSES[p.status], "reasons": list(p.reasons),
                  "calculation_id": p.calculation_id, "other_points_unchanged": p.other_points_unchanged}
                 for p in sres.perturbations],
        "summary": summary(sres, ws),
        "runtime_provenance": runtime if runtime is not None else WS.runtime_provenance(),
    }


def record_text(sres: SensitivityResult, ws: WS.Workspace, runtime: dict | None = None) -> str:
    return json.dumps(record(sres, ws, runtime), indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def compare_record(record_text_: str | bytes, sres: SensitivityResult) -> dict:
    """Replay check of a downloaded sensitivity record against a fresh evaluation: the sensitivity identity and each run's
    status and calculation ID (which covers that run's exact inputs and runner). The recalculation always wins; nothing in the
    record is used as input and its runtime provenance is ignored. Row values are compared through the CSV export."""
    data = record_text_.encode("utf-8") if isinstance(record_text_, str) else bytes(record_text_)
    if len(data) > RT.MAX_RECORD_BYTES:
        return {"status": "unreadable", "reason": f"the file is larger than {RT.MAX_RECORD_BYTES:,} bytes"}
    try:
        rec = json.loads(data.decode("utf-8-sig"), parse_constant=lambda c: None)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return {"status": "unreadable", "reason": "not a JSON sensitivity record"}
    if not isinstance(rec, dict) or rec.get("record_version") != RECORD_VERSION or not isinstance(rec.get("runs"), list):
        return {"status": "unreadable", "reason": f"not a {RECORD_VERSION} record"}
    mine = {p.run_id: (p.status, p.calculation_id) for p in sres.perturbations}
    theirs = {r.get("run_id"): (r.get("status"), r.get("calculation_id")) for r in rec["runs"] if isinstance(r, dict)}
    differing = sorted(k for k in set(mine) | set(theirs) if mine.get(k) != theirs.get(k))
    same_id = rec.get("sensitivity_sha256") == sres.sensitivity_sha256
    ok = same_id and not differing
    return {"status": "matches" if ok else "differs", "same_sensitivity_identity": same_id, "differing_runs": differing,
            "runs": len(mine)}
