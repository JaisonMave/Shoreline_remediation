"""Scenario Studio Stage S6: a standalone, readable HTML report of one calculated snapshot. Pure; no Streamlit.

The report is built only from a snapshot: the validated workspace and analysis the results were calculated from, the central
run, the optional sensitivity result, and comparisons and summaries computed from that same run. It never reads the live draft,
so later unsaved edits cannot appear in it.

Safety: every user-provided or imported string is HTML-escaped. The page has no script, no external resource, no form and no
link built from imported text (source URLs and locators are printed as escaped text, never as links). Runtime provenance is the
repository's source_provenance() (commit, working-tree state and counts) plus the Python version and time: no local path,
user name or secret. Same conventions as ui_report.build_html (inline style, escaped f-strings, provenance.revision_text).
"""
from __future__ import annotations

from html import escape

from src.shoreline_remediation import provenance as PV
from src.shoreline_remediation.scenario_studio import (analysis as AN, badges as BG, compare as CP, equations as EQ,
                                                       retreat as RT, screening as SC, sensitivity as SE, workspace as WS)

REPORT_VERSION = "shoreline-scenario-report/1"
# Delimiters of the only report blocks that may legitimately differ between two renderings of the same snapshot (S7
# verification): runtime provenance (time, Python, revision and working-tree state) and the adopted-evidence source recheck,
# which depends on the evidence files present where the report is made, not on the calculation.
RUNTIME_BEGIN, RUNTIME_END = "<!--runtime-provenance:begin-->", "<!--runtime-provenance:end-->"
SOURCE_BEGIN, SOURCE_END = "<!--source-recheck:begin-->", "<!--source-recheck:end-->"
PURPOSE = ("This report records hypothetical scenario calculations. Every number holds only if the stated assumptions hold. "
           "Nothing here is an observation, a forecast, a validated prediction, a probability or a treatment "
           "recommendation, and no option is ranked by an assumed benefit.")
LIMITATIONS = (
    "Hypothetical arithmetic at a location or habitat does not extend any model's validated scope. Evidence Assessment "
    "screening, exclusions and recommendations are separate: they never change a value here, and their habitat-level "
    "exclusions and harm warnings appear only as read-only annotations of interventions mapped to a technique.",
    "The reference is a user-defined no-intervention reference, not measured natural recovery.",
    "Intervention effects are user assumptions (or values adopted from evidence elsewhere); they are not measured treatment "
    "effects at these points.",
    "Assumed interventions are screened only when the user mapped an explicit technique, and then only at habitat level (oil "
    "category, oiling class and wave exposure as offered by the Evidence Assessment, site-default season), not for these "
    "points' actual conditions. An intervention without a mapped technique is not screened, has not passed operational "
    "screening and may be excluded there. Not excluded is not a recommendation or an efficacy claim.",
    "Points are independent: no spatial coupling, transport, hydrodynamics or ecological interaction is modelled.",
    "Sensitivity is one input at a time over user-chosen bounds. It is not a confidence or prediction interval, has no "
    "probability distribution, is not a guaranteed bound and is not the joint range from varying inputs together.",
    "Weighted summaries are descriptive means with stated weights; equal-point means are not area-weighted estimates, and "
    "averaged concentrations are not contaminant mass.",
    "One intervention per scenario. No vegetation growth or succession, persistent cover effects, concentration increases or "
    "other chemical processes.",
)
UNAVAILABLE = ("Probabilistic or joint (all-inputs-together) sensitivity", "Calibrated uncertainty or prediction intervals",
               "Treatment ranking or recommendation", "Replay from a command line or a saved run directory",
               "Bay Jimmy observation adapter; site-specific (point-level or season-specific) Evidence Assessment screening")
_CSS = ("body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#1B2A30;line-height:1.45}"
        "table{border-collapse:collapse;margin:.5rem 0 1rem;font-size:.85rem;display:block;max-width:100%;overflow-x:auto}th,td{border:1px solid #c8d3d8;padding:.25rem .5rem;"
        "text-align:left;vertical-align:top}th{background:#eef3f5}.muted{color:#56666e;font-size:.9rem}"
        ".flag{border-left:4px solid #b4572f;padding:.4rem .8rem;background:#fbf1ec}.note{border-left:4px solid #28B8A5;"
        "padding:.4rem .8rem;background:#eef8f6}code{font-size:.85em}h2{margin-top:2rem;border-bottom:1px solid #c8d3d8}")


def _e(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return escape(f"{v:.6g}")
    return escape(str(v))


def _table(rows: list, cols: list, caption: str = "") -> str:
    if not rows:
        return "<p class=\"muted\">None.</p>"
    head = "".join(f"<th scope=\"col\">{escape(c)}</th>" for c, _k in cols)
    body = "".join("<tr>" + "".join(f"<td>{_e(r.get(k))}</td>" for _c, k in cols) + "</tr>" for r in rows)
    cap = f"<caption class=\"muted\">{escape(caption)}</caption>" if caption else ""
    return f"<table>{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _inputs(ws: WS.Workspace, s: WS.Scenario) -> str:
    rows = []
    blocks = [("initial", s.initial_conditions), ("reference", s.reference)]
    if s.intervention is not None:
        blocks.append(("intervention", s.intervention.parameters))
    for pid in sorted(s.point_ids):
        for role, b in blocks:
            for k, i in sorted(b.get(pid, {}).items()):
                ad = i.adoption
                rows.append({"point": pid, "role": role, "parameter": k, "value": i.value, "unit": i.unit,
                             "badge": BG.label(BG.badge_of(i)), "origin": i.origin,
                             "source": i.source_ref, "as_of": i.as_of, "support": i.support,
                             "missing": i.missing_reason,
                             "adoption": f"{ad.candidate_id} ({ad.status}; {ad.source_artifact}; sha256 {ad.source_sha256[:12]})"
                             if ad else ""})
    return _table(rows, [("Point", "point"), ("Role", "role"), ("Parameter", "parameter"), ("Value", "value"),
                         ("Unit", "unit"), ("Provenance", "badge"), ("Origin", "origin"), ("Source ref", "source"),
                         ("As of", "as_of"), ("Support", "support"), ("Missing reason", "missing"),
                         ("Adoption record", "adoption")])


def _screening_block(ws: WS.Workspace, s: WS.Scenario) -> str:
    """V6 S2: read-only Evidence Assessment annotation of the intervention (never a value or an identity)."""
    a = SC.annotate(ws, s)
    if a is None:
        return ""
    css = "note" if a["state"] == "not_excluded" else "flag"
    out = [f"<div class=\"{css}\"><b>Evidence Assessment screening: {escape(a['state_label'])}.</b> "
           + (f"Mapped technique <code>{escape(a['technique_code'])}</code> ({escape(a['technique_label'])}). "
              if a["technique_code"] else "") + f"{escape(a['message'])}</div>"]
    reasons = [{"esi": h["esi"], "kind": r["kind"].replace("_", " "), "rule": r["rule_id"], "detail": r["detail"],
                "n": f"{r['combinations']} of {h['combinations']}"} for h in a["habitats"] for r in h["reasons"]]
    if reasons:
        out.append(_table(reasons, [("ESI", "esi"), ("Kind", "kind"), ("Rule", "rule"), ("Detail", "detail"),
                                    ("Combinations", "n")],
                          "Exclusion and harm reasons from the Evidence Assessment (habitat-level input combinations)"))
    return "".join(out)


def _screening_section(ws: WS.Workspace) -> str:
    cat = SC.catalogue()
    groups = BG.coinciding_starter_groups(WS.to_dict(ws))
    starter = ("<div class=\"flag\"><b>Identical starter assumptions.</b> " + escape(BG.IDENTICAL_STARTER) + " Scenarios: "
               + escape("; ".join(", ".join(g) for g in groups)) + ".</div>") if groups else ""
    return (f"<p class=\"muted\">{escape(SC.CAVEAT)} Catalogue {escape(cat['catalogue_version'])} "
            f"(sha256 <code>{escape(SC.catalogue_sha256())}</code>, {escape(SC.HASH_POLICY)}), built from Evidence "
            f"Assessment pipeline {escape(cat['pipeline_version'])}. {escape(cat['season_note'])}</p>{starter}"
            "<p class=\"muted\">Provenance labels: " + escape("; ".join(f"{v[0]}: {v[1]}" for v in BG.BADGES.values()))
            + "</p>")


def _scenario_block(ws: WS.Workspace, s: WS.Scenario, r) -> str:
    c = EQ.CONTRACTS.get(s.equation)
    md = s.metadata or {}
    iv = s.intervention
    parts = [f"<h3>{escape(s.name)} <code>{escape(s.scenario_id)}</code></h3>",
             f"<p>Endpoint {escape(EQ.ENDPOINT_LABELS.get(s.endpoint, s.endpoint))}, equation <code>{escape(s.equation)}</code>"
             + (f", runner <code>{escape(c.runner_version)}</code>" if c else "")
             + f". Dates {escape(s.start_date)} to {escape(s.end_date)}, {escape(s.cadence)} output. Points: "
             + escape(", ".join(sorted(s.point_ids))) + ".</p>"]
    if c:
        parts.append(f"<p class=\"muted\">Formula: {escape(c.formula)}. Sign: {escape(c.sign_convention)}. Time: "
                     f"{escape(c.time_convention)}.</p>")
    if md:
        parts.append("<p>Endpoint metadata: " + escape("; ".join(f"{k} = {v}" for k, v in sorted(md.items()))) + ".</p>")
    if iv is not None:
        when = ", ".join(f"{k} {v}" for k, v in (("start", iv.start_date), ("peak", iv.peak_date), ("end", iv.end_date)) if v)
        parts.append(f"<p>Assumed intervention <b>{escape(iv.name)}</b> <code>{escape(iv.intervention_id)}</code> ({escape(when)})."
                     f" Basis: {escape(iv.basis)}</p>")
        parts.append(_screening_block(ws, s))
    else:
        parts.append("<p>No intervention.</p>")
    parts.append(_inputs(ws, s))
    keys = BG.workspace_scenario_badges(s)
    parts.append(f"<p class=\"muted\">Trajectory provenance: {escape(BG.summary_text(keys))}.</p>")
    if r is not None:
        parts.append(f"<p>Status: <b>{escape(r.status)}</b> ({escape(RT.STATUSES.get(r.status, ''))}). Calculation ID "
                     f"<code>{escape(r.calculation_id or '-')}</code>.</p>")
        if r.reasons:
            parts.append("<div class=\"flag\">" + "<br>".join(escape(x) for x in r.reasons) + "</div>")
        if r.calculated:
            end = [x for x in r.rows if x["date"] == s.end_date]
            parts.append(_table(end, [("Point", "point_id"), ("Arm", "arm"), ("Date", "date"), ("Value", "value"),
                                      ("Unit", "unit"), ("Difference from reference", "difference_from_reference")],
                                "Central results at the end date (all rows are in the analysis export and results CSV)"))
        for n in r.notes:
            parts.append(f"<p class=\"muted\">{escape(n)}</p>")
    return "".join(parts)


def _sensitivity(ws: WS.Workspace, sres) -> str:
    if sres is None:
        return "<p>No sensitivity analysis was run for these inputs.</p>"
    parts = [f"<p><b>{escape(AN.METHOD_LABEL)}</b> Method <code>{escape(AN.METHOD)}</code>; settings "
             + escape(", ".join(f"{k} = {v}" for k, v in AN.SETTINGS.items()))
             + f"; sensitivity identity <code>{escape(sres.sensitivity_sha256[:16])}</code>.</p>",
             f"<div class=\"note\">{escape(AN.ENVELOPE_NOTE)}</div>",
             f"<p class=\"{'note' if sres.complete else 'flag'}\">{escape(sres.status_text())}</p>"]
    parts.append(_table([AN._range_dict(r) for r in sres.ranges],
                        [("Range", "range_id"), ("Scenario", "scenario_id"), ("Point", "point_id"),
                         ("Parameter", "parameter"), ("Unit", "unit"), ("Low", "low"), ("High", "high"),
                         ("Range origin", "origin"), ("Basis", "basis")], "Bounds (user assumptions)"))
    runs = [{"run": p.run_id, "field": p.field_path, "central": p.central, "value": p.value, "input_origin": p.input_origin,
             "source": p.source_ref, "status": p.status, "reason": "; ".join(p.reasons), "calc": p.calculation_id,
             "indep": p.other_points_unchanged} for p in sres.perturbations]
    parts.append(_table(runs, [("Run", "run"), ("Changed field", "field"), ("Central", "central"), ("Perturbed", "value"),
                               ("Input origin", "input_origin"), ("Input source", "source"), ("Status", "status"),
                               ("Reason", "reason"), ("Calculation ID", "calc"), ("Other points unchanged", "indep")],
                        "Every requested perturbation and its status"))
    rows = SE.summary(sres, ws)
    parts.append(_table(rows, [("Range", "range_id"), ("Point", "point_id"), ("Parameter", "parameter"),
                               ("Quantity", "quantity"), ("Unit", "unit"), ("Date", "date"), ("Central", "central"),
                               ("At low", "low_value"), ("At high", "high_value"), ("Change at low", "low_change"),
                               ("Change at high", "high_change"), ("Evaluated min", "min"), ("From", "min_from"),
                               ("Evaluated max", "max"), ("From", "max_from"), ("Status", "status"), ("Detail", "detail")],
                        "Summary at each scenario end date; min/max come from the evaluated results, not from the bound "
                        "order"))
    return "".join(parts)


def _comparisons(comps: list) -> str:
    if not comps:
        return "<p>No comparison was requested.</p>"
    parts = [f"<p class=\"muted\">{escape(CP.COMPARISON_LABEL)} Common-time rule: {escape(CP.COMMON_TIME_RULE)}.</p>"]
    for c, res in comps:
        parts.append(f"<h3>Comparison <code>{escape(c.comparison_id)}</code></h3><p>First {escape(c.first.scenario_id)} / "
                     f"{escape(c.first.arm)}{(' / ' + escape(c.first.point_id)) if c.first.point_id else ''}; second "
                     f"{escape(c.second.scenario_id)} / {escape(c.second.arm)}"
                     f"{(' / ' + escape(c.second.point_id)) if c.second.point_id else ''}; quantity {escape(c.quantity)}. "
                     f"Status <b>{escape(res.status)}</b>.</p>")
        if c.note:
            parts.append(f"<p>{escape(c.note)}</p>")
        if res.reasons:
            parts.append("<div class=\"flag\">" + "<br>".join(escape(x) for x in res.reasons) + "</div>")
        for n in res.notes:
            parts.append(f"<p class=\"muted\">{escape(n)}</p>")
        if res.rows:
            parts.append(f"<p class=\"muted\">Temporal support: {escape(res.temporal_support)}. Difference unit: "
                         f"{escape(res.difference_unit)}.</p>")
            parts.append(_table(list(res.rows), [("First point", "first_point"), ("Second point", "second_point"),
                                                 ("Date", "date"), ("Event side", "side"), ("First", "first"),
                                                 ("Second", "second"), ("Second minus first", "difference")]))
    return "".join(parts)


def _aggregations(aggs: list) -> str:
    if not aggs:
        return "<p>No weighted summary was requested.</p>"
    parts = [f"<p class=\"muted\">{escape(CP.AGG_LABEL)}</p>"]
    for g, res in aggs:
        parts.append(f"<h3>Summary <code>{escape(g.aggregation_id)}</code></h3><p>Scenario {escape(g.scenario_id)}, arm "
                     f"{escape(g.arm)}, quantity {escape(g.quantity)}, basis {escape(g.weight_basis)}, missing-point policy "
                     f"{escape(g.missing_policy)}. Status <b>{escape(res.status)}</b>.</p>")
        parts.append(_table(list(res.weights), [("Point", "point_id"), ("Stated weight", "stated_weight"),
                                                ("Included", "included"), ("Why", "why"),
                                                ("Normalised (stated)", "normalized_weight_stated"),
                                                ("Normalised (used)", "normalized_weight_used")], "Weights"))
        for x in res.reasons:
            parts.append(f"<div class=\"flag\">{escape(x)}</div>")
        for n in res.notes:
            parts.append(f"<p class=\"muted\">{escape(n)}</p>")
        if res.rows:
            parts.append(f"<p class=\"muted\">Temporal support: {escape(res.temporal_support)}. Unit {escape(res.unit)}.</p>")
            parts.append(_table(list(res.rows), [("Date", "date"), ("Event side", "side"), ("Weighted mean", "value")]))
        if res.sensitivity:
            parts.append(f"<p class=\"muted\">{escape(res.sensitivity_note)}</p>")
            parts.append(_table(list(res.sensitivity), [("Run", "run_id"), ("Status", "status"),
                                                        ("Varied point", "varied_point"), ("Summary at end", "value"),
                                                        ("Change from central", "change")]))
    return "".join(parts)


def build_html(ws: WS.Workspace, a: AN.Analysis, wrun: RT.WorkspaceRun, sres=None, comparisons=(), aggregations=(),
               source_checks=(), runtime: dict | None = None) -> str:
    """The report. `comparisons` and `aggregations` are (config, result) pairs computed from `wrun`; `source_checks` are the
    editor.reverify() items of the snapshot (adopted-evidence recheck status)."""
    runtime = runtime if runtime is not None else WS.runtime_provenance()
    wid, aid = WS.input_identity(ws), AN.identity(ws, a)
    loc = ws.location
    pts = [{"id": p.point_id, "name": p.name, "lat": p.lat, "lon": p.lon, "habitat": p.habitat, "designation": p.designation,
            "method": p.coordinate_provenance.method, "source": p.coordinate_provenance.source_ref,
            "station": p.station_id} for p in ws.points]
    refs = [{"id": e.ref_id, "kind": e.kind, "target": e.target, "citation": e.citation, "locator": e.locator, "url": e.url}
            for e in ws.evidence_refs]
    checks = [{"where": i.get("where"), "record": i.get("candidate_id"), "status": i.get("status"), "detail": i.get("detail")}
              for i in source_checks]
    scen = "".join(_scenario_block(ws, s, wrun.result(s.scenario_id)) for s in ws.scenarios)
    rt = [{"field": k, "value": v} for k, v in sorted(runtime.items()) if k != "source_tree_changes"]
    title = f"Scenario report: {ws.title}"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>{_CSS}</style></head>
<body><h1>{escape(title)}</h1>
<p class="muted">Report format {REPORT_VERSION}. Workspace <code>{escape(ws.workspace_id)}</code>, input ID
<code>{escape(wid['input_id'])}</code>, analysis ID <code>{escape(aid['analysis_id'])}</code>.
{'Demonstration workspace: values are synthetic. ' if ws.demonstration else ''}This report describes exactly the calculated
snapshot with these identities, not later edits.</p>
<div class="note"><b>Purpose.</b> {escape(PURPOSE)}</div>
<h2>Location and points</h2>
<p>{escape(loc.name)} <code>{escape(loc.location_id)}</code>: {escape(loc.origin)}{(' (' + escape(loc.study_ref) + ')') if loc.study_ref else ''};
reference point {_e(loc.context_lat)}, {_e(loc.context_lon)} ({escape(loc.context_kind)}; not a sampling station); CRS {escape(loc.crs)}.</p>
{_table(pts, [("Point ID", "id"), ("Name", "name"), ("Lat", "lat"), ("Lon", "lon"), ("Habitat", "habitat"),
              ("Designation", "designation"), ("Coordinate method", "method"), ("Coordinate source", "source"),
              ("Station", "station")])}
<h2>Scenarios, assumptions and central results</h2>
<p class="muted">Reference: {escape(WS.REFERENCE_LABEL)}. {escape(WS.HYPOTHETICAL_LABEL)}</p>
<h3>Evidence Assessment screening and provenance</h3>{_screening_section(ws)}
{scen}
<h2>Sensitivity</h2>{_sensitivity(ws, sres)}
<h2>Comparisons</h2>{_comparisons(list(comparisons))}
<h2>Weighted summaries</h2>{_aggregations(list(aggregations))}
<h2>Evidence references and source recheck</h2>
<p class="muted">References are stored as text and were never fetched or opened from an imported file.</p>
{_table(refs, [("Ref", "id"), ("Kind", "kind"), ("Target", "target"), ("Citation", "citation"), ("Locator", "locator"),
               ("URL (text only)", "url")])}
{SOURCE_BEGIN}{_table(checks, [("Where", "where"), ("Record", "record"), ("Recheck", "status"), ("Detail", "detail")],
        "Adopted-evidence source recheck at report time") if checks else '<p>No adopted evidence values in this workspace.</p>'}{SOURCE_END}
<h2>Identities and runtime provenance</h2>
{_table([{"k": f"workspace {k}", "v": v} for k, v in wid.items()] + [{"k": f"analysis {k}", "v": v} for k, v in aid.items()],
        [("Identity", "k"), ("Value", "v")])}
{RUNTIME_BEGIN}<p class="muted">{escape(PV.revision_text(runtime))}</p>
{_table(rt, [("Runtime field", "field"), ("Value", "value")], "Runtime provenance is never part of any identity")}{RUNTIME_END}
<h2>Limitations</h2><ul>{''.join(f'<li>{escape(x)}</li>' for x in LIMITATIONS)}</ul>
<h2>Not available in this version</h2><ul>{''.join(f'<li>{escape(x)}</li>' for x in UNAVAILABLE)}</ul>
</body></html>
"""


def snapshot(ws: WS.Workspace, a: AN.Analysis, wrun: RT.WorkspaceRun, sres=None) -> tuple:
    """(comparisons, aggregations) computed from one run, for the report and the page."""
    comps = [(c, CP.compare(ws, wrun, c)) for c in a.comparisons]
    use = sres if sres is not None and sres.sensitivity_sha256 == AN.identity(ws, a)["sensitivity_sha256"] else None
    aggs = [(g, CP.aggregate(ws, wrun, g, use)) for g in a.aggregations]
    return comps, aggs
