"""Scenario Studio Stage S6: the optional analysis configuration, shoreline-scenario-analysis/1. Pure; no Streamlit.

An analysis document sits beside a workspace; it is never part of it. It holds three optional, explicitly versioned parts:

- sensitivity: user-chosen low/high bounds for numeric equation inputs, evaluated one input at a time (scenario_studio.sensitivity);
- comparisons: explicitly requested differences between two calculated series (scenario_studio.compare);
- aggregations: opt-in weighted means of point outputs with stated weights (scenario_studio.compare).

Compatibility: the workspace schema (shoreline-scenario-workspace/1), its input identity, every scenario_input_sha256 and every
calculation ID are unchanged, whether or not an analysis exists. A workspace imported without an analysis has an empty one.

Rules kept here (structural validation; workspace-relative checks are made when the analysis is evaluated):
- A range needs both bounds, chosen by the user: finite, low <= high, in the input's unit. Nothing is defaulted, inferred from
  benchmark errors or widened. A missing bound is an error, never zero. Low <= central <= high is checked against the workspace.
- A range is a user assumption ('user_assumption', or 'demonstration_fixture' in a labelled demonstration workspace) even when
  the central value was adopted from evidence; that input keeps its own origin and source.
- Only numeric equation inputs can be varied. Dates, endpoint metadata and intervention schedules stay fixed.
- Weights are finite and non-negative with a positive total. An equal-point basis needs equal positive weights. Any other basis
  needs a written explanation. Normalisation is always 'divide by the total weight of the included points'.

Identity: identity() hashes the calculation-relevant parts of each block (display text such as a range's basis is excluded, as
for workspace identities), together with the scenario_input_sha256 of every scenario they read. Runtime provenance is never part
of it. Import accepts JSON only, with size limits, duplicate-key and NaN rejection; source references stay inert text.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import dataclass, field

from src.shoreline_remediation.scenario_studio import workspace as WS

SCHEMA_VERSION = "shoreline-scenario-analysis/1"
EXPORT_VERSION = "shoreline-scenario-analysis-export/1"
IDENTITY_POLICY = "scenario-analysis-identity/1"
METHOD = "one_input_at_a_time/1"
METHOD_LABEL = "One-input-at-a-time scenario sensitivity."
ENVELOPE_NOTE = ("The band spans the evaluated perturbations only: each input moved to its low and to its high bound while "
                 "every other input stays central. It is not a confidence interval, a prediction interval, a probability "
                 "distribution, a guaranteed bound or the joint range from varying all inputs together.")
SUMMARY_SUPPORT = "scenario_end_date"
SETTINGS = {"summary_date": SUMMARY_SUPPORT, "duplicate_bounds": "reuse_central_result",
            "perturbed_origin": "range_origin", "combinations": "none"}
RANGE_ORIGINS = {"user_assumption": "bounds chosen by the user as a what-if assumption",
                 "demonstration_fixture": "synthetic bounds in a labelled demonstration workspace"}
ARMS = ("reference", "intervention")
COMPARISON_QUANTITIES = {"value": "the series values as calculated",
                         "change_from_initial": "each series minus its own value at its scenario start"}
AGG_QUANTITIES = {"change_from_initial": "each point's value minus its own value at the scenario start",
                  "value": "the point values as calculated",
                  "difference_from_reference": "each point's intervention minus its own reference"}
WEIGHT_BASES = {"equal_points": "every included point has the same weight: a descriptive equal-point mean",
                "user_stated_shoreline_length": "a shoreline length stated by the user for each point (an assumption)",
                "user_stated_area": "an area stated by the user for each point (an assumption, never inferred from a marker)",
                "user_stated_other": "another user-stated weight, explained in the explanation"}
NORMALIZATION = "divide_by_total_weight"
MISSING_POLICIES = {"withhold": "withhold the summary if any positive-weight point is unavailable (default)",
                    "available_case": "summarise the available points only, disclosing every omission and the changed weights"}
MAX_RANGES = 30
MAX_RUNS = 40                   # perturbation runs that need a calculation (bounds equal to the central value are reused)
MAX_ROWS = 1_000_000            # rows across those runs, from the central row counts (perturbations keep the date grid)
MAX_COMPARISONS = 20
MAX_AGGREGATIONS = 10
MAX_IMPORT_BYTES = 2_000_000


class AnalysisError(ValueError):
    """Invalid analysis configuration, or a request beyond the workload limits. `problems` lists (path, message) pairs."""

    def __init__(self, problems: list):
        self.problems = list(problems)
        super().__init__("Invalid scenario analysis:\n" + "\n".join(f"  - {p}: {m}" for p, m in self.problems))


@dataclass(frozen=True)
class Range:
    range_id: str
    scenario_id: str
    point_id: str
    parameter: str
    unit: str
    low: float
    high: float
    origin: str
    basis: str
    active: bool = True


@dataclass(frozen=True)
class SeriesRef:
    scenario_id: str
    arm: str
    point_id: str = ""              # empty: match points by ID; set on both sides to compare one named pair


@dataclass(frozen=True)
class Comparison:
    comparison_id: str
    first: SeriesRef
    second: SeriesRef
    quantity: str
    note: str = ""


@dataclass(frozen=True)
class Aggregation:
    aggregation_id: str
    scenario_id: str
    arm: str
    quantity: str
    weights: tuple                  # ((point_id, weight), ...) in the order given
    weight_basis: str
    explanation: str
    normalization: str = NORMALIZATION
    missing_policy: str = "withhold"
    shared_datum: str = ""          # retreat 'value' only: the documented shared absolute datum


@dataclass(frozen=True)
class Analysis:
    schema_version: str
    workspace_id: str
    ranges: tuple = ()
    comparisons: tuple = ()
    aggregations: tuple = ()
    method: str = METHOD

    @property
    def active_ranges(self) -> tuple:
        return tuple(r for r in self.ranges if r.active)


def empty(workspace_id: str) -> dict:
    """A new, empty analysis document for a workspace."""
    return {"schema_version": SCHEMA_VERSION, "workspace_id": workspace_id,
            "sensitivity": {"method": METHOD, "ranges": []}, "comparisons": [], "aggregations": []}


# ---------------------------------------------------------------------------------------------------------------------
# Parsing

def _num(p, path: str, v, *, lo: float | None = None) -> float | None:
    if v is None:
        p.add(path, "is required; a missing bound or weight is never treated as zero")
        return None
    return p.number(path, v, lo=lo)


def _range(p, i: int, raw) -> Range | None:
    path = f"sensitivity.ranges[{i}]"
    r = p.obj(path, raw, ("range_id", "scenario_id", "point_id", "parameter", "unit", "low", "high", "origin", "basis"),
              ("active",))
    if r is None:
        return None
    rid = p.ident(f"{path}.range_id", r.get("range_id"))
    sid = p.ident(f"{path}.scenario_id", r.get("scenario_id"))
    pid = p.ident(f"{path}.point_id", r.get("point_id"))
    param = p.ident(f"{path}.parameter", r.get("parameter"))
    unit = p.text(f"{path}.unit", r.get("unit"), required=True)
    lo, hi = _num(p, f"{path}.low", r.get("low")), _num(p, f"{path}.high", r.get("high"))
    if lo is not None and hi is not None and lo > hi:
        p.add(f"{path}.low", f"low {lo:g} is above high {hi:g}; swap them (nothing is reordered automatically)")
    origin = r.get("origin")
    if origin not in RANGE_ORIGINS:
        p.add(f"{path}.origin", f"{origin!r} is not one of {', '.join(RANGE_ORIGINS)}: a range is a user assumption")
    basis = p.text(f"{path}.basis", r.get("basis"), required=True, limit=WS.MAX_LONG_TEXT)
    active = r.get("active", True)
    if not isinstance(active, bool):
        p.add(f"{path}.active", "must be true or false")
        active = True
    return Range(rid, sid, pid, param, unit, lo if lo is not None else math.nan, hi if hi is not None else math.nan,
                 origin if isinstance(origin, str) else "", basis, active)


def _series(p, path: str, raw) -> SeriesRef | None:
    r = p.obj(path, raw, ("scenario_id", "arm"), ("point_id",))
    if r is None:
        return None
    sid = p.ident(f"{path}.scenario_id", r.get("scenario_id"))
    arm = r.get("arm")
    if arm not in ARMS:
        p.add(f"{path}.arm", f"{arm!r} is not one of {', '.join(ARMS)}")
    pid = r.get("point_id") or ""
    if pid:
        p.ident(f"{path}.point_id", pid)
    return SeriesRef(sid, arm if isinstance(arm, str) else "", pid if isinstance(pid, str) else "")


def _comparison(p, i: int, raw) -> Comparison | None:
    path = f"comparisons[{i}]"
    r = p.obj(path, raw, ("comparison_id", "first", "second", "quantity"), ("note",))
    if r is None:
        return None
    cid = p.ident(f"{path}.comparison_id", r.get("comparison_id"))
    a, b = _series(p, f"{path}.first", r.get("first")), _series(p, f"{path}.second", r.get("second"))
    q = r.get("quantity")
    if q not in COMPARISON_QUANTITIES:
        p.add(f"{path}.quantity", f"{q!r} is not one of {', '.join(COMPARISON_QUANTITIES)}")
    if a and b:
        if bool(a.point_id) != bool(b.point_id):
            p.add(f"{path}.second.point_id", "name a point on both sides (one named pair) or on neither (match by point ID)")
        if a == b:
            p.add(f"{path}.second", "compares a series with itself")
    note = p.text(f"{path}.note", r.get("note"), limit=WS.MAX_LONG_TEXT)
    return Comparison(cid, a or SeriesRef("", ""), b or SeriesRef("", ""), q if isinstance(q, str) else "", note)


def _aggregation(p, i: int, raw) -> Aggregation | None:
    path = f"aggregations[{i}]"
    r = p.obj(path, raw, ("aggregation_id", "scenario_id", "arm", "quantity", "weights", "weight_basis", "explanation",
                          "normalization", "missing_policy"), ("shared_datum",))
    if r is None:
        return None
    aid = p.ident(f"{path}.aggregation_id", r.get("aggregation_id"))
    sid = p.ident(f"{path}.scenario_id", r.get("scenario_id"))
    arm, q = r.get("arm"), r.get("quantity")
    if arm not in ARMS:
        p.add(f"{path}.arm", f"{arm!r} is not one of {', '.join(ARMS)}")
    if q not in AGG_QUANTITIES:
        p.add(f"{path}.quantity", f"{q!r} is not one of {', '.join(AGG_QUANTITIES)}")
    if q == "difference_from_reference" and arm != "intervention":
        p.add(f"{path}.arm", "a difference from the reference is read from the intervention arm")
    raw_w = p.lst(f"{path}.weights", r.get("weights"), WS.MAX_POINTS, "weights")
    if "weights" in r and not raw_w:
        p.add(f"{path}.weights", "select at least one point and give it a weight")
    weights = []
    for j, w in enumerate(raw_w):
        wp = f"{path}.weights[{j}]"
        o = p.obj(wp, w, ("point_id", "weight"))
        if o is None:
            continue
        pid = p.ident(f"{wp}.point_id", o.get("point_id"))
        v = _num(p, f"{wp}.weight", o.get("weight"))
        if v is not None and v < 0:
            p.add(f"{wp}.weight", f"{v:g} is negative; weights must be zero or positive")
            v = None
        weights.append((pid, v))
    p.unique(f"{path}.weights", [w[0] for w in weights], "point")
    vals = [v for _pid, v in weights if v is not None]
    if len(vals) == len(weights) and weights and not sum(vals) > 0:
        p.add(f"{path}.weights", "the total weight must be positive; at least one point needs a weight above zero")
    basis = r.get("weight_basis")
    if basis not in WEIGHT_BASES:
        p.add(f"{path}.weight_basis", f"{basis!r} is not one of {', '.join(WEIGHT_BASES)}")
    explanation = p.text(f"{path}.explanation", r.get("explanation"), limit=WS.MAX_LONG_TEXT)
    if basis == "equal_points":
        if vals and (len(set(vals)) != 1 or vals[0] <= 0):
            p.add(f"{path}.weight_basis", "an equal-point mean needs the same positive weight for every listed point; "
                                          "remove a point instead of giving it weight 0, or choose a user-stated basis")
    elif basis in WEIGHT_BASES and not explanation.strip():
        p.add(f"{path}.explanation", "explain where these weights come from; they are your assumption")
    if r.get("normalization") != NORMALIZATION:
        p.add(f"{path}.normalization", f"must be '{NORMALIZATION}' (the only rule offered)")
    mp = r.get("missing_policy")
    if mp not in MISSING_POLICIES:
        p.add(f"{path}.missing_policy", f"{mp!r} is not one of {', '.join(MISSING_POLICIES)}")
    datum = p.text(f"{path}.shared_datum", r.get("shared_datum"), limit=WS.MAX_LONG_TEXT)
    return Aggregation(aid, sid, arm if isinstance(arm, str) else "", q if isinstance(q, str) else "",
                       tuple((pid, v if v is not None else math.nan) for pid, v in weights),
                       basis if isinstance(basis, str) else "", explanation, NORMALIZATION,
                       mp if isinstance(mp, str) else "", datum)


def from_dict(raw) -> Analysis:
    """Structural validation of an analysis document. Raises AnalysisError listing every problem."""
    p = WS._P()
    r = p.obj("(root)", raw, ("schema_version", "workspace_id"), ("sensitivity", "comparisons", "aggregations"))
    if r is None:
        raise AnalysisError(p.problems)
    if r.get("schema_version") != SCHEMA_VERSION:
        raise AnalysisError([("schema_version", f"{r.get('schema_version')!r} is not supported; expected {SCHEMA_VERSION}")])
    wid = p.ident("workspace_id", r.get("workspace_id"))
    ranges = []
    sens = r.get("sensitivity")
    if sens is not None:
        s = p.obj("sensitivity", sens, ("method", "ranges"))
        if s is not None:
            if s.get("method") != METHOD:
                p.add("sensitivity.method", f"{s.get('method')!r} is not supported; expected {METHOD}")
            raw_r = p.lst("sensitivity.ranges", s.get("ranges"), MAX_RANGES, "ranges")
            ranges = [x for x in (_range(p, i, x) for i, x in enumerate(raw_r)) if x is not None]
            p.unique("sensitivity.ranges", [x.range_id for x in ranges], "range_id")
            seen: dict = {}
            for x in ranges:
                t = (x.scenario_id, x.point_id, x.parameter)
                if t in seen:
                    p.add("sensitivity.ranges", f"ranges '{seen[t]}' and '{x.range_id}' vary the same input; keep one")
                seen.setdefault(t, x.range_id)
    raw_c = p.lst("comparisons", r.get("comparisons"), MAX_COMPARISONS, "comparisons")
    comps = [x for x in (_comparison(p, i, x) for i, x in enumerate(raw_c)) if x is not None]
    p.unique("comparisons", [x.comparison_id for x in comps], "comparison_id")
    raw_a = p.lst("aggregations", r.get("aggregations"), MAX_AGGREGATIONS, "aggregations")
    aggs = [x for x in (_aggregation(p, i, x) for i, x in enumerate(raw_a)) if x is not None]
    p.unique("aggregations", [x.aggregation_id for x in aggs], "aggregation_id")
    if p.problems:
        raise AnalysisError(p.problems)
    return Analysis(SCHEMA_VERSION, wid, tuple(ranges), tuple(comps), tuple(aggs))


def check(raw) -> tuple:
    """(Analysis or None, problems), without raising."""
    try:
        return from_dict(copy.deepcopy(raw)), []
    except AnalysisError as exc:
        return None, exc.problems


# ---------------------------------------------------------------------------------------------------------------------
# Serialisation and identity

def _range_dict(x: Range) -> dict:
    return {"range_id": x.range_id, "scenario_id": x.scenario_id, "point_id": x.point_id, "parameter": x.parameter,
            "unit": x.unit, "low": x.low, "high": x.high, "origin": x.origin, "basis": x.basis, "active": x.active}


def _series_dict(s: SeriesRef) -> dict:
    return {"scenario_id": s.scenario_id, "arm": s.arm, **({"point_id": s.point_id} if s.point_id else {})}


def _comparison_dict(c: Comparison) -> dict:
    return {"comparison_id": c.comparison_id, "first": _series_dict(c.first), "second": _series_dict(c.second),
            "quantity": c.quantity, "note": c.note}


def _aggregation_dict(a: Aggregation) -> dict:
    return {"aggregation_id": a.aggregation_id, "scenario_id": a.scenario_id, "arm": a.arm, "quantity": a.quantity,
            "weights": [{"point_id": pid, "weight": w} for pid, w in a.weights], "weight_basis": a.weight_basis,
            "explanation": a.explanation, "normalization": a.normalization, "missing_policy": a.missing_policy,
            "shared_datum": a.shared_datum}


def to_dict(a: Analysis) -> dict:
    return {"schema_version": a.schema_version, "workspace_id": a.workspace_id,
            "sensitivity": {"method": a.method, "ranges": [_range_dict(x) for x in a.ranges]},
            "comparisons": [_comparison_dict(c) for c in a.comparisons],
            "aggregations": [_aggregation_dict(x) for x in a.aggregations]}


def dumps(a: Analysis) -> str:
    return json.dumps(to_dict(a), indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def _sha(obj) -> str:
    return hashlib.sha256(WS._canonical(obj)).hexdigest()


def _scenario_shas(ws: WS.Workspace, sids) -> dict:
    return {sid: (WS.scenario_input_sha256(ws, sid) if ws.scenario(sid) is not None else None) for sid in sorted(set(sids))}


def sensitivity_identity_dict(ws: WS.Workspace, a: Analysis) -> dict:
    """What determines the sensitivity results: the canonical central inputs of every varied scenario, the active ranges'
    targets, bounds and origins, the method and its evaluation settings. Inactive ranges and the basis text are excluded."""
    act = sorted(a.active_ranges, key=lambda x: x.range_id)
    return {"identity_policy": IDENTITY_POLICY, "block": "sensitivity", "method": a.method, "settings": SETTINGS,
            "scenarios": _scenario_shas(ws, [x.scenario_id for x in act]),
            "ranges": [{k: v for k, v in _range_dict(x).items() if k not in ("basis", "active")} for x in act]}


def identity(ws: WS.Workspace, a: Analysis) -> dict:
    """Per-block and overall analysis identity. The central calculation identities are not changed by any of it."""
    comps = sorted(a.comparisons, key=lambda c: c.comparison_id)
    aggs = sorted(a.aggregations, key=lambda x: x.aggregation_id)
    blocks = {
        "sensitivity": sensitivity_identity_dict(ws, a),
        "comparisons": {"identity_policy": IDENTITY_POLICY, "block": "comparisons",
                        "scenarios": _scenario_shas(ws, [s for c in comps for s in (c.first.scenario_id, c.second.scenario_id)]),
                        "comparisons": [{k: v for k, v in _comparison_dict(c).items() if k != "note"} for c in comps]},
        "aggregations": {"identity_policy": IDENTITY_POLICY, "block": "aggregations",
                         "scenarios": _scenario_shas(ws, [x.scenario_id for x in aggs]),
                         "aggregations": [{k: v for k, v in _aggregation_dict(x).items() if k != "explanation"}
                                          for x in aggs]},
    }
    shas = {f"{k}_sha256": _sha(v) for k, v in blocks.items()}
    overall = _sha({"identity_policy": IDENTITY_POLICY, "schema_version": a.schema_version,
                    "workspace_input_sha256": WS.input_identity(ws)["input_sha256"], **shas})
    return {"identity_policy": IDENTITY_POLICY, **shas, "analysis_sha256": overall, "analysis_id": overall[:16]}


def export_record(ws: WS.Workspace, a: Analysis, runtime: dict | None = None) -> dict:
    """The complete analysis configuration: workspace, analysis, both identities and runtime provenance in separate blocks."""
    return {"export_version": EXPORT_VERSION, "label": WS.HYPOTHETICAL_LABEL, "workspace": WS.to_dict(ws),
            "analysis": to_dict(a), "identity": {"workspace": WS.input_identity(ws), "analysis": identity(ws, a)},
            "runtime_provenance": runtime if runtime is not None else WS.runtime_provenance()}


def export_text(ws: WS.Workspace, a: Analysis, runtime: dict | None = None) -> str:
    return json.dumps(export_record(ws, a, runtime), indent=2, ensure_ascii=False, allow_nan=False) + "\n"


@dataclass(frozen=True)
class AnalysisImport:
    workspace: WS.Workspace
    analysis: Analysis
    workspace_identity: dict
    analysis_identity: dict
    recorded: dict | None = None            # identities from an export record; never trusted, only compared
    notes: tuple = field(default_factory=tuple)

    @property
    def identity_matches(self) -> bool | None:
        if self.recorded is None:
            return None
        return ((self.recorded.get("workspace") or {}).get("input_sha256") == self.workspace_identity["input_sha256"]
                and (self.recorded.get("analysis") or {}).get("analysis_sha256") == self.analysis_identity["analysis_sha256"])


def parse_text(data: str | bytes) -> AnalysisImport:
    """Import an analysis export, a workspace export or a plain workspace file. A file without an analysis gets an empty one, so
    every S1-S5 file imports unchanged. Raises WorkspaceError or AnalysisError; nothing is executed, opened or fetched."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, (bytes, bytearray)):
        raise AnalysisError([("(file)", "expected JSON text or bytes")])
    if len(data) > MAX_IMPORT_BYTES:
        raise AnalysisError([("(file)", f"the file is {len(data):,} bytes; the import limit is {MAX_IMPORT_BYTES:,} bytes")])
    try:
        raw = json.loads(bytes(data).decode("utf-8-sig"), object_pairs_hook=WS._no_duplicates,
                         parse_constant=WS._reject_constant)
    except UnicodeDecodeError as exc:
        raise AnalysisError([("(file)", f"not UTF-8 text ({exc})")]) from None
    except json.JSONDecodeError as exc:
        raise AnalysisError([("(file)", f"not valid JSON: {exc}")]) from None
    except RecursionError:
        raise AnalysisError([("(file)", "the JSON is nested too deeply")]) from None
    if not (isinstance(raw, dict) and raw.get("export_version") == EXPORT_VERSION):
        imp = WS.parse_text(data)                                   # S1-S5 workspace file or workspace export
        a = from_dict(empty(imp.workspace.workspace_id))
        return AnalysisImport(imp.workspace, a, imp.identity, identity(imp.workspace, a), None,
                              imp.notes + ("No analysis configuration in this file; the analysis starts empty.",))
    extra = sorted(set(raw) - {"export_version", "label", "workspace", "analysis", "identity", "runtime_provenance"})
    if extra:
        raise AnalysisError([(k, "unknown field in the analysis export") for k in extra])
    ws = WS.from_dict(raw.get("workspace"))
    a = from_dict(raw.get("analysis"))
    if a.workspace_id != ws.workspace_id:
        raise AnalysisError([("analysis.workspace_id", f"'{a.workspace_id}' does not match the workspace "
                                                       f"'{ws.workspace_id}' in the same file")])
    recorded = raw.get("identity") if isinstance(raw.get("identity"), dict) else None
    out = AnalysisImport(ws, a, WS.input_identity(ws), identity(ws, a), recorded,
                         ("Runtime provenance in the export was not used as input.",))
    if out.identity_matches is False:
        out = AnalysisImport(ws, a, out.workspace_identity, out.analysis_identity, recorded, out.notes + (
            "The recorded identities differ from the imported content: it was edited after export.",))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Draft editing (used by the page; plain dicts, validated by from_dict before anything is evaluated)

def _next(items: list, key: str, prefix: str, floor: int = 1) -> str:
    used = {x.get(key) for x in items}
    n = floor
    while f"{prefix}-{n}" in used:
        n += 1
    return f"{prefix}-{n}"


def add_range(draft: dict, scenario_id: str, point_id: str, parameter: str, unit: str, low, high, origin: str, basis: str,
              *, floor: int = 1) -> str:
    """Append a range exactly as entered. Bounds are never defaulted: None stays None and fails validation."""
    ranges = draft.setdefault("sensitivity", {"method": METHOD, "ranges": []}).setdefault("ranges", [])
    rid = _next(ranges, "range_id", "rng", floor)
    ranges.append({"range_id": rid, "scenario_id": scenario_id, "point_id": point_id, "parameter": parameter, "unit": unit,
                   "low": None if low is None else float(low), "high": None if high is None else float(high),
                   "origin": origin, "basis": basis, "active": True})
    return rid


def set_range_field(draft: dict, range_id: str, field_: str, value) -> None:
    for r in draft.get("sensitivity", {}).get("ranges", []):
        if r["range_id"] == range_id:
            r[field_] = (None if value is None else float(value)) if field_ in ("low", "high") else value


def remove_item(draft: dict, kind: str, item_id: str) -> None:
    """Remove a range, comparison or aggregation by ID."""
    if kind == "range":
        s = draft.get("sensitivity", {})
        s["ranges"] = [r for r in s.get("ranges", []) if r["range_id"] != item_id]
    elif kind == "comparison":
        draft["comparisons"] = [c for c in draft.get("comparisons", []) if c["comparison_id"] != item_id]
    else:
        draft["aggregations"] = [g for g in draft.get("aggregations", []) if g["aggregation_id"] != item_id]


def add_comparison(draft: dict, first: dict, second: dict, quantity: str, *, floor: int = 1) -> str:
    comps = draft.setdefault("comparisons", [])
    cid = _next(comps, "comparison_id", "cmp", floor)
    comps.append({"comparison_id": cid, "first": dict(first), "second": dict(second), "quantity": quantity, "note": ""})
    return cid


def add_aggregation(draft: dict, scenario_id: str, point_ids: list, arm: str, quantity: str, *, floor: int = 1) -> str:
    """A new opt-in summary with equal weights 1 for the listed points (a visible starting choice the user can change)."""
    aggs = draft.setdefault("aggregations", [])
    gid = _next(aggs, "aggregation_id", "agg", floor)
    aggs.append({"aggregation_id": gid, "scenario_id": scenario_id, "arm": arm, "quantity": quantity,
                 "weights": [{"point_id": p, "weight": 1.0} for p in point_ids], "weight_basis": "equal_points",
                 "explanation": "", "normalization": NORMALIZATION, "missing_policy": "withhold", "shared_datum": ""})
    return gid


def set_aggregation_field(draft: dict, aggregation_id: str, field_: str, value) -> None:
    for g in draft.get("aggregations", []):
        if g["aggregation_id"] == aggregation_id:
            g[field_] = value


def set_weight(draft: dict, aggregation_id: str, point_id: str, weight) -> None:
    for g in draft.get("aggregations", []):
        if g["aggregation_id"] == aggregation_id:
            for w in g["weights"]:
                if w["point_id"] == point_id:
                    w["weight"] = None if weight is None else float(weight)
