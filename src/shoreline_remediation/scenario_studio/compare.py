"""Scenario Studio Stage S6: explicit comparisons and opt-in weighted summaries of calculated point outputs. Pure; no Streamlit.

Comparisons (analysis.Comparison): difference = second - first, at matching point IDs (or one named pair of points).
- Only the same endpoint, equation and output unit are compared. Retreat, cover and concentration are never put on one scale:
  there is no common 'benefit', lower is not universally better, and a hypothetical difference is not evidence that a treatment
  works.
- Chemistry additionally needs the same analyte (or analyte-sum) text, matrix, depth interval and unit, mass basis and
  concentration unit. The text is compared exactly; nothing is interpreted or converted.
- Retreat values are offsets of each point's own reference line. Absolute values of two different points have different origins,
  so a cross-point retreat comparison must use 'change_from_initial'.
- Common-time rule (COMMON_TIME_RULE): only dates present in both series are compared. Nothing is interpolated or
  extrapolated, and rows are never aligned by position. On an instantaneous chemistry event date the 'pre' and 'post' rows keep
  their order: a side with a pre/post pair is matched pre-to-pre and post-to-post, and a continuous series on that date is
  matched to both (its value has no jump there). Dates outside the overlap are reported, not filled.
- Differences in start dates, horizons and initial conditions are reported. Rows are listed by point and date: a display
  convention, never a ranking. Equal differences stay equal.

Weighted summaries (analysis.Aggregation), within one scenario and arm: sum(w_i * x_i) / sum(w_i) over the included points.
- A descriptive summary of hypothetical point outputs, never a total. An equal-point mean is not an area-weighted estimate;
  user-stated lengths or areas stay user assumptions and are never inferred from a point marker. Points are not assumed to be
  independent, representative or a sample of anything. An averaged concentration is not contaminant mass.
- Retreat: the default quantity is each point's change from its own initial state. Absolute retreat values are averaged only
  when a shared absolute datum is documented. Offsets are never summed.
- Missing points: a positive-weight point that is not in the scenario, or a scenario that was not calculated, withholds the
  summary by default. 'available_case' summarises the available points and discloses each omission and the renormalised
  weights. Nothing is renormalised silently.
- Sensitivity of a summary is computed by summarising each evaluated sensitivity run separately; per-point minima and maxima are
  never averaged into an envelope.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.shoreline_remediation.scenario_studio import analysis as AN, equations as EQ, retreat as RT, workspace as WS

COMMON_TIME_RULE = ("shared calendar dates only (no interpolation or extrapolation); on an instantaneous event date the pre "
                    "and post rows keep their order and a continuous series is matched to both")
CHEM_FIELDS = ("analyte", "matrix", "depth_top", "depth_bottom", "depth_unit", "mass_basis", "concentration_unit")
COMPARISON_LABEL = ("Hypothetical difference between two sets of assumptions (second minus first). It is not evidence of "
                    "treatment effectiveness, and a lower or higher value is not better by itself.")
AGG_LABEL = ("Weighted mean of hypothetical point outputs with the stated weights: a descriptive summary, not a total, not an "
             "area-weighted estimate unless you stated areas, and not a claim that the points represent a region.")
COMPARISON_STATUSES = {"compared": "compared on the shared dates", "incompatible": "not comparable; see the reasons",
                       "unavailable": "a scenario was not calculated or is not in the workspace",
                       "no_shared_points": "the two series share no point", "no_shared_dates": "the two series share no date"}
AGG_STATUSES = {"summarised": "weighted mean of every positive-weight point",
                "summarised_available_case": "weighted mean of the available points only; omissions disclosed",
                "withheld": "a positive-weight point is unavailable, so no summary is shown",
                "incompatible": "this summary is not meaningful for the endpoint; see the reasons",
                "unavailable": "the scenario was not calculated or is not in the workspace"}


def _side(sample: str) -> str:
    return "pre" if sample == "intervention_pre" else "post" if sample == "intervention_post" else ""


def series(rows: tuple, pid: str, arm: str, quantity: str) -> list:
    """[(date, side, value)] in row order for one point and arm. 'change_from_initial' subtracts the series' first value."""
    xs = [(x["date"], _side(x["sample"]), x["value"]) for x in rows if x["point_id"] == pid and x["arm"] == arm]
    if quantity == "change_from_initial" and xs:
        v0 = xs[0][2]
        xs = [(d, s, v - v0 + 0.0) for d, s, v in xs]
    return xs


class AlignmentError(ValueError):
    """A series has an event state that the common-time rule cannot pair safely (reported, never guessed)."""


def _by_date(xs: list, which: str) -> dict:
    """{date: {side: value}}. Each date must hold exactly one continuous row ('') or exactly one pre/post pair."""
    out: dict = {}
    for d, s, v in xs:
        sides = out.setdefault(d, {})
        if s in sides:
            raise AlignmentError(f"the {which} series has two {s or 'continuous'} rows on {d}")
        sides[s] = v
    for d, sides in out.items():
        if set(sides) not in ({""}, {"pre", "post"}):
            raise AlignmentError(f"the {which} series has event state {sorted(sides)} on {d}; expected one continuous row "
                                 "or a pre/post pair")
    return out


def align(a: list, b: list) -> tuple:
    """Event-aware alignment on shared dates (COMMON_TIME_RULE). Returns ([(date, side, first, second)], excluded_first,
    excluded_second). A pre value is only ever paired with the other side's pre value or with its continuous value (which has
    no jump on that date); a post value likewise. Pre never pairs with post, and nothing is interpolated. Raises
    AlignmentError for an event state outside the contract."""
    da, db = _by_date(a, "first"), _by_date(b, "second")
    rows = []
    for d in sorted(set(da) & set(db)):
        sa, sb = da[d], db[d]
        if "" in sa and "" in sb:
            rows.append((d, "", sa[""], sb[""]))
            continue
        for s in ("pre", "post"):
            rows.append((d, s, sa[s] if s in sa else sa[""], sb[s] if s in sb else sb[""]))
    return rows, sorted(set(da) - set(db)), sorted(set(db) - set(da))


@dataclass(frozen=True)
class ComparisonResult:
    comparison_id: str
    status: str
    reasons: tuple = ()
    notes: tuple = ()
    unit: str = ""
    difference_unit: str = ""
    temporal_support: str = ""
    pairs: tuple = ()                    # (first point, second point)
    excluded_points: tuple = ()
    rows: tuple = ()                     # dicts: first_point, second_point, date, side, first, second, difference
    label: str = COMPARISON_LABEL


def _initial_values(s: WS.Scenario, pid: str) -> dict:
    return {k: (i.value, i.unit) for k, i in s.initial_conditions.get(pid, {}).items()}


def compare(ws: WS.Workspace, wrun: RT.WorkspaceRun, c: AN.Comparison) -> ComparisonResult:
    sa, sb = ws.scenario(c.first.scenario_id), ws.scenario(c.second.scenario_id)
    ra, rb = wrun.result(c.first.scenario_id), wrun.result(c.second.scenario_id)
    cid = c.comparison_id
    absent = [f"scenario '{ref.scenario_id}' is not in the workspace" for ref, s in ((c.first, sa), (c.second, sb))
              if s is None]
    if absent:
        return ComparisonResult(cid, "unavailable", tuple(absent))
    reasons = []                         # structural compatibility first: it does not depend on whether anything ran
    for ref, s in ((c.first, sa), (c.second, sb)):
        if ref.arm == RT.INTERVENTION_ARM and s.intervention is None:
            reasons.append(f"scenario '{s.scenario_id}' has no intervention arm")
    if sa.endpoint != sb.endpoint or sa.equation != sb.equation:
        reasons.append(f"different endpoints ({EQ.ENDPOINT_LABELS.get(sa.endpoint, sa.endpoint)} vs "
                       f"{EQ.ENDPOINT_LABELS.get(sb.endpoint, sb.endpoint)}) are never compared: there is no common scale "
                       "or 'benefit' across retreat, cover and concentration")
    unit_of = (lambda s: EQ.CONTRACTS[s.equation].output_unit(s.metadata) if s.equation in EQ.CONTRACTS else "")
    ua, ub = unit_of(sa), unit_of(sb)
    if not reasons and ua != ub:
        reasons.append(f"different units ('{ua}' vs '{ub}'); nothing is converted")
    if not reasons and sa.endpoint == EQ.CONC_ENDPOINT:
        ma, mb = sa.metadata or {}, sb.metadata or {}
        for f in CHEM_FIELDS:
            if ma.get(f) != mb.get(f):
                reasons.append(f"chemistry '{f}' differs ({ma.get(f)!r} vs {mb.get(f)!r}); concentrations of different "
                               "analytes, matrices, depths, bases or units are not compared (exact text, nothing interpreted)")
    if c.first.point_id:
        pairs = [(c.first.point_id, c.second.point_id)]
        excluded = []
        for ref, s in ((c.first, sa), (c.second, sb)):
            if ref.point_id not in s.point_ids:
                reasons.append(f"point '{ref.point_id}' is not in scenario '{s.scenario_id}'")
    else:
        shared = sorted(set(sa.point_ids) & set(sb.point_ids))
        pairs = [(p, p) for p in shared]
        excluded = sorted(set(sa.point_ids) ^ set(sb.point_ids))
    if not reasons and sa.endpoint == EQ.RETREAT_ENDPOINT and c.quantity == "value" and any(p != q for p, q in pairs):
        reasons.append("absolute retreat offsets of different points are measured from different reference lines; compare "
                       "'change_from_initial' instead")
    if reasons:
        return ComparisonResult(cid, "incompatible", tuple(reasons), excluded_points=tuple(excluded))
    missing = [f"scenario '{ref.scenario_id}' was not calculated ({r.status if r else 'not run'})"
               for ref, r in ((c.first, ra), (c.second, rb)) if r is None or not r.calculated]
    if missing:
        return ComparisonResult(cid, "unavailable", tuple(missing))
    if not pairs:
        return ComparisonResult(cid, "no_shared_points", (f"no point is in both '{sa.scenario_id}' and '{sb.scenario_id}'",),
                                excluded_points=tuple(excluded))
    notes, rows = [], []
    dunit = "percentage points" if sa.endpoint == EQ.COVER_ENDPOINT else ua
    if excluded:
        notes.append("Points in only one scenario are not compared: " + ", ".join(excluded) + ".")
    if (sa.start_date, sa.end_date) != (sb.start_date, sb.end_date):
        notes.append(f"Horizons differ: first {sa.start_date} to {sa.end_date}, second {sb.start_date} to {sb.end_date}. Only "
                     "shared dates are compared; nothing is extrapolated.")
    if sa.cadence != sb.cadence:
        notes.append(f"Output intervals differ ({sa.cadence} vs {sb.cadence}); only dates present in both are compared.")
    support = []
    for p, q in pairs:
        ia, ib = _initial_values(sa, p), _initial_values(sb, q)
        if ia != ib:
            diff = ", ".join(f"{k} {ia.get(k, (None,))[0]} vs {ib.get(k, (None,))[0]}" for k in sorted(set(ia) | set(ib))
                             if ia.get(k) != ib.get(k))
            notes.append(f"Initial conditions differ ({p} vs {q}: {diff})"
                         + (": absolute differences include this starting difference." if c.quantity == "value"
                            else "; each series is measured from its own start."))
        try:
            xs, ex_a, ex_b = align(series(ra.rows, p, c.first.arm, c.quantity), series(rb.rows, q, c.second.arm, c.quantity))
        except AlignmentError as exc:
            return ComparisonResult(cid, "incompatible", (f"{p} vs {q}: {exc}",), tuple(notes), ua, dunit, COMMON_TIME_RULE,
                                    tuple(pairs), tuple(excluded))
        if ex_a or ex_b:
            notes.append(f"{p} vs {q}: {len(ex_a)} date(s) only in the first series and {len(ex_b)} only in the second were "
                         "excluded.")
        for d, s, va, vb in xs:
            rows.append({"first_point": p, "second_point": q, "date": d, "side": s, "first": va, "second": vb,
                         "difference": vb - va + 0.0})
        if xs:
            support.append(f"{p}/{q}: {len(xs)} rows from {xs[0][0]} to {xs[-1][0]}")
    if not rows:
        return ComparisonResult(cid, "no_shared_dates", ("the two series share no calendar date",), tuple(notes), ua, dunit,
                                COMMON_TIME_RULE, tuple(pairs), tuple(excluded))
    if c.quantity == "change_from_initial":
        notes.append("Quantity: each series minus its own value at its scenario start.")
    return ComparisonResult(cid, "compared", (), tuple(notes), ua, dunit,
                            COMMON_TIME_RULE + ". " + "; ".join(support), tuple(pairs), tuple(excluded), tuple(rows))


# ---------------------------------------------------------------------------------------------------------------------
# Weighted summaries

@dataclass(frozen=True)
class AggregationResult:
    aggregation_id: str
    status: str
    reasons: tuple = ()
    notes: tuple = ()
    unit: str = ""
    weights: tuple = ()                  # dicts: point_id, stated_weight, included, normalized_weight, why
    rows: tuple = ()                     # dicts: date, side, value
    sensitivity: tuple = ()              # dicts: run_id, status, value at the end date, change from central
    sensitivity_note: str = ""
    temporal_support: str = ""
    label: str = AGG_LABEL

    @property
    def shown(self) -> bool:
        return self.status in ("summarised", "summarised_available_case")


def _agg_quantity_rows(rows: tuple, pid: str, arm: str, quantity: str) -> list:
    if quantity == "difference_from_reference":
        return [(x["date"], _side(x["sample"]), x["difference_from_reference"]) for x in rows
                if x["point_id"] == pid and x["arm"] == arm]
    return series(rows, pid, arm, quantity)


def _weighted(rows: tuple, weights: dict, arm: str, quantity: str) -> list:
    """[(date, side, weighted mean)] over the given points (all from one scenario, so the date grid is shared)."""
    per = {pid: _agg_quantity_rows(rows, pid, arm, quantity) for pid in weights}
    total = sum(weights.values())
    keys = None
    for pid, xs in per.items():                       # keyed by (date, event side), never by position alone
        k = [(d, s) for d, s, _v in xs]
        if keys is None:
            keys = k
        elif k != keys or len(set(k)) != len(k):
            raise AlignmentError(f"point '{pid}' does not share the scenario's date and event grid")
    vals = {pid: {(d, s): v for d, s, v in xs} for pid, xs in per.items()}
    return [(d, s, sum(weights[pid] * vals[pid][(d, s)] for pid in weights) / total) for d, s in (keys or [])]


def aggregate(ws: WS.Workspace, wrun: RT.WorkspaceRun, g: AN.Aggregation, sens=None) -> AggregationResult:
    """One weighted summary. `sens` (a sensitivity.SensitivityResult for the same inputs) adds the summary of every evaluated
    sensitivity run of this scenario."""
    s, r = ws.scenario(g.scenario_id), wrun.result(g.scenario_id)
    gid = g.aggregation_id
    if s is None or r is None or not r.calculated:
        return AggregationResult(gid, "unavailable", (f"scenario '{g.scenario_id}' " + (
            "is not in the workspace" if s is None else f"was not calculated ({r.status if r else 'not run'})"),))
    reasons = []
    if g.arm == RT.INTERVENTION_ARM and s.intervention is None:
        reasons.append(f"scenario '{s.scenario_id}' has no intervention arm")
    if s.endpoint == EQ.RETREAT_ENDPOINT and g.quantity == "value" and not g.shared_datum.strip():
        reasons.append("absolute retreat offsets are measured from each point's own reference line; average each point's "
                       "change from its initial state, or document a shared absolute datum")
    if reasons:
        return AggregationResult(gid, "incompatible", tuple(reasons))
    stated = dict(g.weights)
    positive = {pid: w for pid, w in stated.items() if w > 0}
    unavailable = sorted(pid for pid in positive if pid not in s.point_ids)
    available = {pid: w for pid, w in positive.items() if pid in s.point_ids}
    total_stated, total_avail = sum(positive.values()), sum(available.values())
    table = []
    for pid, w in g.weights:
        why = ("weight 0: excluded" if w == 0 else "unavailable: not in this scenario" if pid in unavailable else "included")
        inc = w > 0 and pid not in unavailable
        table.append({"point_id": pid, "stated_weight": w, "included": inc, "why": why,
                      "normalized_weight_stated": (w / total_stated) if w > 0 else 0.0,
                      "normalized_weight_used": (w / total_avail) if inc and total_avail > 0 else 0.0})
    not_listed = sorted(set(s.point_ids) - set(stated))
    notes = [f"Normalisation: each included weight divided by the total included weight ({AN.NORMALIZATION})."]
    if not_listed:
        notes.append("Points in the scenario but not listed in the weights are not included: " + ", ".join(not_listed) + ".")
    if g.weight_basis == "equal_points":
        notes.append("Equal-point mean: a descriptive summary, not an area-weighted estimate.")
    else:
        notes.append(f"Weight basis: {AN.WEIGHT_BASES[g.weight_basis]}. {g.explanation}")
    if s.endpoint == EQ.CONC_ENDPOINT:
        notes.append("An averaged concentration is not a contaminant mass or inventory.")
    if s.endpoint == EQ.RETREAT_ENDPOINT and g.quantity == "value":
        notes.append(f"Absolute offsets averaged against the documented shared datum: {g.shared_datum}")
    unit = ("percentage points" if s.endpoint == EQ.COVER_ENDPOINT and g.quantity in ("difference_from_reference",
                                                                                      "change_from_initial")
            else r.unit)
    support = f"the scenario's own dates, {s.start_date} to {s.end_date} ({s.cadence}); event rows keep their order"
    if unavailable and g.missing_policy == "withhold":
        return AggregationResult(gid, "withheld", (
            "positive-weight point(s) unavailable: " + ", ".join(unavailable) + ". The summary is withheld rather than "
            "silently renormalised; choose 'available_case' to summarise the rest with disclosed weights.",),
            tuple(notes), unit, tuple(table), temporal_support=support)
    if not available:
        return AggregationResult(gid, "withheld", ("no positive-weight point is available",), tuple(notes), unit,
                                 tuple(table), temporal_support=support)
    status = "summarised"
    if unavailable:
        status = "summarised_available_case"
        notes.insert(0, "Available-case summary: omitted " + ", ".join(f"{p} (weight {stated[p]:g})" for p in unavailable)
                     + f"; included weights renormalised from a total of {total_stated:g} to {total_avail:g}.")
    rows = tuple({"date": d, "side": sd, "value": v} for d, sd, v in _weighted(r.rows, available, g.arm, g.quantity))
    sens_rows, sens_note = (), ""
    if sens is not None and g.scenario_id in sens.central:
        runs = [p for p in sens.perturbations if p.scenario_id == g.scenario_id]
        central_end = rows[-1]["value"]
        out = [{"run_id": "central", "status": "calculated", "varied_point": "", "value": central_end, "change": 0.0}]
        for p in runs:
            if not p.evaluated:
                out.append({"run_id": p.run_id, "status": p.status, "varied_point": p.point_id, "value": None,
                            "change": None})
                continue
            v = _weighted(p.rows, available, g.arm, g.quantity)[-1][2]
            out.append({"run_id": p.run_id, "status": p.status, "varied_point": p.point_id, "value": v,
                        "change": v - central_end + 0.0})
        sens_rows = tuple(out)
        relevant = [p for p in runs if p.point_id in available]
        failed = [p.run_id for p in relevant if not p.evaluated]
        vals = [x["value"] for x in out if x["value"] is not None]
        sens_note = (f"Summary at {s.end_date} recomputed for each evaluated sensitivity run (not from per-point minima and "
                     f"maxima): evaluated span {min(vals):.6g} to {max(vals):.6g} {unit}. " + AN.ENVELOPE_NOTE
                     + (" INCOMPLETE: not evaluated " + ", ".join(failed) + "." if failed else ""))
    return AggregationResult(gid, status, (), tuple(notes), unit, tuple(table), rows, sens_rows, sens_note, support)
