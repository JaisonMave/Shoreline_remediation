"""Scenario Studio Stage S2: deterministic multi-point retreat calculation for equation retreat_piecewise_rate/1.

For each point, with t0 the scenario start date, R0 initial_cumulative_retreat (m), r retreat_rate (m/yr), and an optional
intervention with signed rate_change d (m/yr) from s to e:

    reference(t)    = R0 + r * (t - t0)
    intervention(t) = reference(t) + d * max(0, min(t, e) - max(s, t0))

- Time: calendar decimal years from actual dates (recovery_trajectories.decimal_year): year + day-of-year / days-in-year.
  A day counts 1/366 year in a leap year and 1/365 otherwise; 1 January to 1 January is exactly one year.
- Sign: positive = landward retreat. Negative rates and treated rates are assumed seaward advance. Nothing is clipped.
- Boundaries: the effect integrates over [s, e) clipped to the horizon. Values are continuous at s and e, so whether the
  boundary date itself is "in" the effect does not change any value. The reported rate in effect on a row is the rate
  over the interval ending at that date: r + d when s < date <= e. After e the reference rate resumes and the accumulated
  difference is kept.
- Grid: projections.projection.sample_dates. It includes the start date, regular cadence dates strictly inside the
  horizon, the intervention start and end dates when strictly inside the horizon, and the end date. Values depend on the
  date only, so the cadence cannot change any value at a shared date.

Reused kernels (unchanged): projection.additional_retreat (the exact integral of a piecewise-constant rate between
decimal-year boundaries), projection.sample_dates and recovery_trajectories.decimal_year. whatif.two_arms is not reused:
it needs a Bay Jimmy observation anchor and live screening, and it refuses negative treated rates. That refusal is a rule
of that what-if, not of this contract.

Execution is per scenario. An invalid workspace raises workspace.WorkspaceError and nothing is calculated. In a valid
workspace, each requested scenario receives exactly one status (STATUSES). A scenario that cannot be calculated in full
returns no rows. Other scenarios are unaffected.

This module never calls the Evidence Assessment pathway, screening or Streamlit and assigns no recommendation. Outputs are
hypothetical and conditional on the stated assumptions; they are not observations, forecasts or validated predictions.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field

from src.shoreline_remediation.projections import projection as P
from src.shoreline_remediation.recovery_trajectories import decimal_year
from src.shoreline_remediation.scenario_studio import (concentration as CC, cover as CV, equations as EQ, recovery as RC,
                                                       workspace as WS)

RUNNER_VERSION = "scenario-studio-retreat-runner/1"
CALCULATION_POLICY = "scenario-studio-calculation-identity/1"
RECORD_VERSION = "shoreline-scenario-calculation/1"
REFERENCE_ARM, INTERVENTION_ARM = "reference", "intervention"
CSV_FLOAT_FORMAT = "%.6f"

STATUSES = {
    "calculated": "every point of the scenario was calculated",
    "missing_inputs": "a required input is null (with its missing_reason); nothing was calculated and nothing was set to zero",
    "endpoint_not_implemented": "the endpoint is recognised but has no Scenario Studio equation yet",
    "unknown_scenario": "the requested scenario_id is not in the workspace",
    "calculation_error": "a computed value was not finite; no rows are returned for the scenario",
    "domain_error": "a trajectory leaves the equation's domain (for example cover outside 0-100 %); no rows are returned",
}
COLUMNS = ("workspace_id", "scenario_id", "point_id", "date", "arm", "decimal_year", "years_since_start", "endpoint", "unit",
           "value", "difference_from_reference", "rate_in_effect", "intervention_in_effect", "sample", "equation",
           "calculation_id", "point_input_sha256", "status_label")


class CalculationError(ArithmeticError):
    """A computed value was not finite."""


@dataclass(frozen=True)
class ScenarioResult:
    scenario_id: str
    status: str
    reasons: tuple = ()                          # actionable messages when status is not 'calculated'
    notes: tuple = ()                            # interpretation notes from readiness (scope, assumed advance, ...)
    rows: tuple = ()                             # dicts with COLUMNS, ordered by point_id, date, arm
    calculation_id: str = ""
    scenario_input_sha256: str = ""
    equation: str = ""
    endpoint: str = ""
    unit: str = ""
    inputs: dict = field(default_factory=dict)   # point_id -> role -> parameter -> value, unit, origin, source_ref, ...
    metadata: dict | None = None                 # S5: endpoint metadata of the scenario (None for retreat)
    unsupported: object | None = None            # projections.spec.Unsupported for endpoint_not_implemented

    @property
    def calculated(self) -> bool:
        return self.status == "calculated"


@dataclass(frozen=True)
class WorkspaceRun:
    workspace_id: str
    workspace_identity: dict
    requested: tuple
    results: tuple                               # one ScenarioResult per requested scenario, ordered by scenario_id

    def result(self, scenario_id: str) -> ScenarioResult | None:
        return next((r for r in self.results if r.scenario_id == scenario_id), None)

    @property
    def statuses(self) -> dict:
        return {r.scenario_id: r.status for r in self.results}

    def frame(self):
        """All calculated rows as a DataFrame (scenarios that were not calculated contribute none)."""
        import pandas as pd
        return pd.DataFrame([row for r in self.results for row in r.rows], columns=list(COLUMNS))


# ---------------------------------------------------------------------------------------------------------------------

def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def calculation_id(scenario_sha256: str, equation: str) -> str:
    """Identity of a calculation: the scenario's canonical inputs, the equation version and that equation's runner version.
    Runtime provenance and display names are not part of it. The retreat runner version is unchanged, so S2-S4 retreat
    calculation IDs are unchanged."""
    runner = EQ.CONTRACTS[equation].runner_version if equation in EQ.CONTRACTS else RUNNER_VERSION
    body = {"policy": CALCULATION_POLICY, "runner": runner, "equation": equation, "scenario_input_sha256": scenario_sha256}
    return hashlib.sha256(_canonical(body)).hexdigest()[:16]


def export_filename(ws_id: str, result: ScenarioResult) -> str:
    """A stable file name from IDs only, so renaming a point or scenario never overwrites another export."""
    return f"{ws_id}__{result.scenario_id}__{result.calculation_id or result.status}.csv"


def _inputs_meta(s: WS.Scenario, pid: str) -> dict:
    blocks = {"initial": s.initial_conditions, "reference": s.reference}
    if s.intervention is not None:
        blocks["intervention"] = s.intervention.parameters
    return {role: {k: {"value": i.value, "unit": i.unit, "origin": i.origin, "source_ref": i.source_ref, "as_of": i.as_of,
                       "support": i.support, "missing_reason": i.missing_reason} for k, i in sorted(b[pid].items())}
            for role, b in blocks.items()}


def _finite(x: float, what: str) -> float:
    if not math.isfinite(x):
        raise CalculationError(f"{what} is not finite. Choose a smaller rate, initial value or horizon.")
    return x


def _date(s: str):
    import datetime as dt
    return dt.date.fromisoformat(s)


def _calculate(ws: WS.Workspace, s: WS.Scenario, calc_id: str) -> tuple:
    c = EQ.CONTRACTS[s.equation]
    start, end = _date(s.start_date), _date(s.end_date)
    t0, t_end = decimal_year(start), decimal_year(end)
    iv = s.intervention
    extra = ()
    if iv is not None:
        iv_start, iv_end = _date(iv.start_date), _date(iv.end_date)
        extra = tuple(d for d in (iv_start, iv_end) if start < d < end)
        s_t, e_t = decimal_year(iv_start), decimal_year(iv_end)
    dates = P.sample_dates(start, end, s.cadence, extra)
    rows = []
    for pid in sorted(s.point_ids):
        point_sha = WS.point_input_sha256(ws, pid)
        r0 = s.initial_conditions[pid]["initial_cumulative_retreat"].value
        r = s.reference[pid]["retreat_rate"].value
        ref_segments = [(t0, t_end, r)]
        if iv is not None:
            delta = iv.parameters[pid]["rate_change"].value
            effect_segments = [(s_t, e_t, delta)]
        for d in dates:
            t = decimal_year(d)
            at_start = d == start
            add = 0.0 if at_start else P.additional_retreat(t, t0, ref_segments)
            ref = _finite(r0 + _finite(add, f"Point '{pid}' reference retreat on {d}"), f"Point '{pid}' reference value on {d}")
            sample = ("start" if at_start else "end" if d == end else
                      "intervention_start" if iv is not None and d == iv_start else
                      "intervention_end" if iv is not None and d == iv_end else "regular")
            base = {"workspace_id": ws.workspace_id, "scenario_id": s.scenario_id, "point_id": pid, "date": d.isoformat(),
                    "decimal_year": t, "years_since_start": t - t0, "endpoint": s.endpoint, "unit": c.unit,
                    "equation": s.equation, "calculation_id": calc_id, "point_input_sha256": point_sha, "sample": sample,
                    "status_label": WS.HYPOTHETICAL_LABEL}
            rows.append({**base, "arm": REFERENCE_ARM, "value": ref,
                         "difference_from_reference": 0.0 if iv is not None else None,
                         "rate_in_effect": None if at_start else r, "intervention_in_effect": None})
            if iv is not None:
                gained = 0.0 if at_start else P.additional_retreat(t, t0, effect_segments) + 0.0   # + 0.0 turns -0.0 into 0.0
                _finite(gained, f"Point '{pid}' intervention difference on {d}")
                value = _finite(ref + gained, f"Point '{pid}' intervention value on {d}")
                on = (not at_start) and iv_start < d <= iv_end
                rows.append({**base, "arm": INTERVENTION_ARM, "value": value, "difference_from_reference": gained,
                             "rate_in_effect": None if at_start else _finite(r + delta if on else r,
                                                                             f"Point '{pid}' treated rate"),
                             "intervention_in_effect": on})
    return tuple({k: row[k] for k in COLUMNS} for row in rows)


def _dispatch(ws: WS.Workspace, s: WS.Scenario, calc_id: str) -> tuple:
    """(rows, notes) from the scenario's equation. Endpoints never read each other's values."""
    if s.equation == EQ.RETREAT_EQUATION:
        return _calculate(ws, s, calc_id), ()
    c = EQ.CONTRACTS[s.equation]
    unit, t0 = c.output_unit(s.metadata), decimal_year(_date(s.start_date))

    def base_row(pid: str, d, t: float, sample: str) -> dict:
        return {"workspace_id": ws.workspace_id, "scenario_id": s.scenario_id, "point_id": pid, "date": d.isoformat(),
                "decimal_year": t, "years_since_start": t - t0, "endpoint": s.endpoint, "unit": unit, "equation": s.equation,
                "calculation_id": calc_id, "point_input_sha256": WS.point_input_sha256(ws, pid), "sample": sample,
                "status_label": WS.HYPOTHETICAL_LABEL}
    if s.equation == EQ.COVER_EQUATION:
        rows, notes = CV.calculate(ws, s, calc_id, base_row), ()
    elif s.equation == EQ.RETREAT_DECAY_EQUATION:
        rows, notes = RC.calculate_retreat(ws, s, calc_id, base_row), ()
    elif s.equation == EQ.COVER_LOGISTIC_EQUATION:
        rows, notes = RC.calculate_cover(ws, s, calc_id, base_row), ()
    else:
        rows, notes = CC.calculate(ws, s, calc_id, base_row)
    for r in rows:
        for k in ("value", "difference_from_reference"):
            if r[k] is not None:
                _finite(r[k], f"Point '{r['point_id']}' {k} on {r['date']}")
    return tuple({k: r[k] for k in COLUMNS} for r in rows), notes


def _as_workspace(workspace) -> WS.Workspace:
    """Validate whatever was supplied. A Workspace object is re-validated through its serialised form, so an object built
    without from_dict() cannot bypass the contract; the supplied object is never modified."""
    if isinstance(workspace, WS.Workspace):
        return WS.from_dict(WS.to_dict(workspace))
    if isinstance(workspace, (str, bytes, bytearray)):
        return WS.parse_text(workspace).workspace
    return WS.from_dict(workspace)


def run(workspace, scenario_ids=None) -> WorkspaceRun:
    """Calculate the requested scenarios (default: all). Raises WorkspaceError for an invalid workspace or request; otherwise
    every requested scenario receives exactly one ScenarioResult, ordered by scenario_id."""
    ws = _as_workspace(workspace)
    if scenario_ids is None:
        requested = tuple(sorted(s.scenario_id for s in ws.scenarios))
    else:
        if isinstance(scenario_ids, str) or not all(isinstance(x, str) for x in scenario_ids):
            raise WS.WorkspaceError([("scenario_ids", "must be a list of scenario ID strings")])
        requested = tuple(sorted(set(scenario_ids)))
        if not requested:
            raise WS.WorkspaceError([("scenario_ids", "request at least one scenario")])
    ready = {r.scenario_id: r for r in WS.readiness(ws)}
    results = []
    for sid in requested:
        s = ws.scenario(sid)
        if s is None:
            results.append(ScenarioResult(sid, "unknown_scenario", (f"Scenario '{sid}' is not in workspace "
                                                                   f"'{ws.workspace_id}'; defined: "
                                                                   + ", ".join(sorted(ready)) + ".",)))
            continue
        rd = ready[sid]
        sha = WS.scenario_input_sha256(ws, sid)
        common = dict(scenario_input_sha256=sha, equation=s.equation, endpoint=s.endpoint, notes=rd.notes, metadata=s.metadata,
                      inputs={pid: _inputs_meta(s, pid) for pid in sorted(s.point_ids)})
        if rd.status == "endpoint_not_implemented":
            results.append(ScenarioResult(sid, rd.status, (rd.unsupported.reason,), unsupported=rd.unsupported, **common))
            continue
        if rd.status != "inputs_complete":
            results.append(ScenarioResult(sid, rd.status, rd.missing, **common))
            continue
        calc = calculation_id(sha, s.equation)
        unit = EQ.CONTRACTS[s.equation].output_unit(s.metadata)
        try:
            rows, extra_notes = _dispatch(ws, s, calc)
        except (CalculationError, CC.CalculationError) as exc:
            results.append(ScenarioResult(sid, "calculation_error", (str(exc),), calculation_id=calc, unit=unit, **common))
            continue
        except CV.DomainError as exc:
            results.append(ScenarioResult(sid, "domain_error", (str(exc),), calculation_id=calc, unit=unit, **common))
            continue
        common["notes"] = tuple(common["notes"]) + tuple(extra_notes)
        results.append(ScenarioResult(sid, "calculated", (), rows=rows, calculation_id=calc, unit=unit, **common))
    return WorkspaceRun(ws.workspace_id, WS.input_identity(ws), requested, tuple(results))


# ---------------------------------------------------------------------------------------------------------------------
# Exports

def csv_text(result: ScenarioResult) -> str:
    """One scenario's rows as CSV (declared precision CSV_FLOAT_FORMAT, LF line endings)."""
    import pandas as pd
    return pd.DataFrame(list(result.rows), columns=list(COLUMNS)).to_csv(index=False, float_format=CSV_FLOAT_FORMAT,
                                                                         lineterminator="\n")


def run_csv_text(wrun: WorkspaceRun) -> str:
    """Every calculated row of a run as one CSV (same columns, precision and ordering as csv_text)."""
    return wrun.frame().to_csv(index=False, float_format=CSV_FLOAT_FORMAT, lineterminator="\n")


MAX_RECORD_BYTES = 20_000_000


def compare_record(record_text: str | bytes, wrun: WorkspaceRun) -> dict:
    """Replay check: compare a downloaded result_record() with a fresh calculation of the same workspace. Values are compared
    at the declared CSV precision; the recalculation always wins and nothing from the record is used as input. The record's
    runtime provenance is ignored."""
    data = record_text.encode("utf-8") if isinstance(record_text, str) else bytes(record_text)
    if len(data) > MAX_RECORD_BYTES:
        return {"status": "unreadable", "reason": f"the file is larger than {MAX_RECORD_BYTES:,} bytes"}
    try:
        rec = json.loads(data.decode("utf-8-sig"), parse_constant=lambda c: None)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return {"status": "unreadable", "reason": "not a JSON result record"}
    if not isinstance(rec, dict) or rec.get("record_version") != RECORD_VERSION or not isinstance(rec.get("results"), list):
        return {"status": "unreadable", "reason": f"not a {RECORD_VERSION} result record"}
    mine = {r.scenario_id: r for r in wrun.results}
    theirs = {r.get("scenario_id"): r for r in rec["results"] if isinstance(r, dict)}
    per = []
    for sid in sorted(set(mine) | set(theirs)):
        a, b = theirs.get(sid), mine.get(sid)
        if a is None or b is None:
            per.append({"scenario_id": sid, "match": False, "detail": "only in the " + ("recalculation" if a is None else "record")})
            continue
        rows_a = [r for r in a.get("rows", []) if isinstance(r, dict)]
        fmt = lambda v: CSV_FLOAT_FORMAT % v if isinstance(v, float) else v          # noqa: E731
        key = ("point_id", "date", "arm", "value", "difference_from_reference", "rate_in_effect")
        sa = [tuple(fmt(r.get(k)) for k in key) for r in rows_a]
        sb = [tuple(fmt(r.get(k)) for k in key) for r in b.rows]
        same = (a.get("status") == b.status and a.get("calculation_id") == b.calculation_id and sa == sb)
        detail = ("identical rows and calculation ID" if same else
                  f"status {a.get('status')} vs {b.status}; calculation ID {a.get('calculation_id')} vs {b.calculation_id}; "
                  f"{sum(x != y for x, y in zip(sa, sb)) + abs(len(sa) - len(sb))} differing rows")
        per.append({"scenario_id": sid, "match": same, "rows": len(sb), "detail": detail})
    ok = bool(per) and all(p["match"] for p in per)
    same_inputs = (rec.get("workspace_identity") or {}).get("input_sha256") == wrun.workspace_identity.get("input_sha256")
    return {"status": "matches" if ok and same_inputs else "differs", "same_inputs": same_inputs, "scenarios": per,
            "precision": CSV_FLOAT_FORMAT}


def _equation_meta(r: ScenarioResult) -> dict:
    """S5: the equation's runner version and endpoint metadata (analyte, matrix, depth, basis, unit, decay) in the record."""
    if r.equation not in EQ.CONTRACTS or r.equation == EQ.RETREAT_EQUATION:
        return {}
    return {"runner_version": EQ.CONTRACTS[r.equation].runner_version, "endpoint_metadata": dict(r.metadata or {})}


def result_record(wrun: WorkspaceRun, runtime: dict | None = None) -> dict:
    """JSON-compatible record. Calculation identity, outputs and runtime provenance are kept in separate blocks; runtime
    provenance is never part of any identity."""
    return {
        "record_version": RECORD_VERSION, "runner": RUNNER_VERSION, "label": WS.HYPOTHETICAL_LABEL,
        "reference_label": WS.REFERENCE_LABEL, "workspace_id": wrun.workspace_id, "workspace_identity": wrun.workspace_identity,
        "requested": list(wrun.requested),
        "results": [{"scenario_id": r.scenario_id, "status": r.status, "status_meaning": STATUSES[r.status],
                     "reasons": list(r.reasons), "notes": list(r.notes), "calculation_id": r.calculation_id,
                     "scenario_input_sha256": r.scenario_input_sha256, "endpoint": r.endpoint, "equation": r.equation,
                     "unit": r.unit, **_equation_meta(r), "inputs": r.inputs,
                     "rows": [dict(x) for x in r.rows]} for r in wrun.results],
        "runtime_provenance": runtime if runtime is not None else WS.runtime_provenance(),
    }
