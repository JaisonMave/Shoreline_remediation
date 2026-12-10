"""V8.2 WP16: stand-alone Evidence Assessment report bundle (HTML / JSON / CSV / ZIP). Streamlit-free, read-only.

Every number and statement here is copied from the DecisionReport that decision_pipeline.run_decision() returned. Nothing is
recomputed, re-ranked or re-classified, and no model is called. An unsupported, out-of-scope or no-model case is rendered as an
explicit abstention with no forecast numbers. The report is an Evidence Assessment (screening and scoped recommendations); it is
not a validated forecast and it never turns an extrapolation into a validated prediction.

Usage (Streamlit):  b = build_bundle(req, report); st.download_button("Report (HTML)", to_html(b), "assessment.html", "text/html")

PDF: no PDF library is in requirements.txt, so none is produced. The HTML is self-contained with print styling; use the
browser's "Print to PDF".

Reproducibility digest: sha256 of the canonical JSON (sorted keys, compact separators, non-finite floats as null) of the request
`req` (the run_decision inputs and keyword arguments). No digest function exists for run_decision requests (the scenario_studio
digests belong to the separate Scenario Studio contract), so this one is defined here and covers the request only.
"""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import io
import json
import zipfile
from html import escape

from src.shoreline_remediation import decision_pipeline as dp

BUNDLE_VERSION = "assessment-report-v1"
SECTIONS = ("executive_assessment", "site_and_spill", "map_and_environment", "intervention_screening", "trajectories", "evidence",
            "applicability", "uncertainty", "monitoring", "assumptions", "sources", "versions", "reproducibility", "limitations")
TITLES = {"executive_assessment": "Executive assessment", "site_and_spill": "Site and spill", "map_and_environment": "Map and environment",
          "intervention_screening": "Intervention screening", "trajectories": "Available trajectories", "evidence": "Evidence",
          "applicability": "Applicability", "uncertainty": "Uncertainty", "monitoring": "Monitoring", "assumptions": "Assumptions",
          "sources": "Sources", "versions": "Versions", "reproducibility": "Reproducibility", "limitations": "Limitations"}
ABSTAIN_TIERS = ("out_of_scope", "unsupported_habitat")
NO_FORECAST = ("No numerical forecast is shown: the platform has no validated or experimental outcome model for this case, or the "
               "case is outside what it can assess. This is an abstention, not a finding of no effect.")
GENERAL_LIMITATIONS = (
    "This is an Evidence Assessment: rule-based screening and scoped, cited recommendations. It is not a validated forecast and "
    "not operational permission to treat.",
    "Only edge_loss_v1 and pah_decline_v1 are validated, within Deepwater Horizon (northern Gulf) scope only. Other models carry "
    "their registry state (experimental) and are shown for transparency.",
    "Assessment categories are not measured treatment effects. Eligible means not ruled out by screening; it does not show that "
    "the option works.",
    "Forecasts outside a model's validated scope are extrapolations and are labelled as such; the scope tier is not raised by them.",
    "Prediction intervals are 90% model intervals with the validation status shown beside them; they are not calibrated "
    "probabilities for this site.",
    "Options are grouped by category and ordered by the pipeline's own display convention; the order is not a ranking.",
    "AI-proposed advisory notes are not reviewed by an expert. No expert review is claimed.",
)


# ------------------------------------------------------------------------------------------------ helpers

def _plain(x):
    """JSON-safe copy (dataclasses, sets, numpy scalars, NaN -> None) via the pipeline's own converter."""
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        x = dataclasses.asdict(x)
    elif hasattr(x, "to_dict") and not isinstance(x, dict):
        x = x.to_dict()
    return dp._jsonable(x)


def canonical_json(x) -> str:
    return json.dumps(_plain(x), sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True, default=str)


def request_digest(req) -> str:
    return hashlib.sha256(canonical_json(req).encode("ascii")).hexdigest()


def _d(report) -> dict:
    return report.to_dict() if hasattr(report, "to_dict") else _plain(report)


def _abstaining(d: dict) -> bool:
    return d.get("scope_tier") in ABSTAIN_TIERS or not d.get("options")


# ------------------------------------------------------------------------------------------------ sections

def _executive(d: dict) -> dict:
    ab = _abstaining(d)
    return {"headline": d["headline"], "decision_outcome": d.get("decision_outcome"), "decision_outcome_label": d.get("decision_outcome_label"),
            "scope_tier": d["scope_tier"], "scope_message": d["scope_message"], "evidence_state": d.get("evidence_state"),
            "evidence_state_label": d.get("evidence_state_label"), "abstained": ab,
            "recommendation_summary": d.get("recommendation_summary", {}),
            "abstention_text": (d["scope_message"] if ab else None),
            "statement": ("Evidence Assessment (screening and scoped recommendations). Not a validated forecast. Natural recovery "
                          "with monitoring remains the reference option unless the evidence below supports otherwise.")}


def _site(d: dict, req) -> dict:
    ch = d.get("characterisation") or {}
    keys = ("label", "habitat", "habitat_class", "esi_code", "cell", "oil_category", "oil_source", "oiling_class", "oiling_basis",
            "input_kind", "shoreline_type_for_rules", "noaa_oil_category", "noaa_oil_category_basis", "contaminant", "objective", "response_zone")
    out = {k: ch[k] for k in keys if k in ch}
    out["spill_note"] = ("Oil category and oiling class are as supplied or as mapped from the site record; see assumptions." if not _abstaining(d)
                         else "No site assessment was made for this case.")
    return out


def _map(d: dict, req) -> dict:
    ch = d.get("characterisation") or {}
    inputs = _plain(req).get("inputs") if isinstance(_plain(req), dict) and "inputs" in _plain(req) else _plain(req)
    coords = {k: v for k, v in (inputs.items() if isinstance(inputs, dict) else []) if str(k).lower() in ("lat", "lon", "latitude", "longitude", "x", "y")}
    env = {k: ch[k] for k in ("exposure", "access", "season", "sensitivity") if k in ch}
    return {"coordinates_from_request": coords or None,
            "coordinate_note": None if coords else "No coordinates were supplied with the request; none are inferred.",
            "environment": env or None, "habitat_descriptors": ch.get("habitat_descriptors"),
            "site_scope_flags": ch.get("site_scope_flags"), "scope_reasons": ch.get("scope_reasons")}


_SCREEN_COLS = ("option", "recommendation_category", "recommendation_category_label", "recommendation_class", "rank_in_class",
                "rule_verdict", "rule_id", "do_no_harm", "evidence_state_label", "evidence_verdict", "evidence_design", "evidence_label",
                "model_state", "benefit_lower_bound", "benefit_lower_bound_unit", "recommendation_category_reason", "rule_reason")


def _screening(d: dict) -> dict:
    rows = [{c: o.get(c) for c in _SCREEN_COLS} | {"exclusion_reasons": [r.get("detail") for r in o.get("exclusion_reasons", [])],
                                                   "harm_flags": [h.get("detail") if isinstance(h, dict) else h for h in o.get("harm_flags", [])],
                                                   "advisory_notes": list(o.get("advisory_notes", []))} for o in d.get("options", [])]
    return {"abstained": not rows, "abstention_text": None if rows else d["scope_message"], "rows": rows,
            "recommendation_summary": d.get("recommendation_summary", {}),
            "order_convention": ("Grouped by assessment category; alphabetical or by the pipeline's own basis within a group. "
                                 "A display convention, not a ranking."),
            "eligible_note": "Eligible means not ruled out by harm or feasibility screening. It does not show that the option works."}


def _trajectories(d: dict) -> dict:
    plots = d.get("plots") or {}
    series = (plots.get("cumulative_edge_loss") or {}).get("series") or []
    paired = plots.get("paired_differences") or []
    ref = (d.get("natural_recovery") or {}).get("reference") or []
    has = bool(series or paired or any(r.get("value") is not None for r in ref))
    note = (plots.get("cumulative_edge_loss") or {}).get("note")
    return {"available": has, "abstention_text": None if has else NO_FORECAST,
            "cumulative_edge_loss": {"series": series, "unit": (plots.get("cumulative_edge_loss") or {}).get("unit"), "note": note,
                                     "outside_validated_scope": (plots.get("cumulative_edge_loss") or {}).get("outside_validated_scope", False),
                                     "extrapolation_note": (plots.get("cumulative_edge_loss") or {}).get("extrapolation_note")} if series else None,
            "paired_differences": paired, "natural_recovery_reference": ref,
            "label": "Model output as returned by the decision pipeline; trajectories are not validated forecasts unless the row's state says validated."}


def _evidence(d: dict) -> dict:
    return {"evidence_state": d.get("evidence_state"), "evidence_state_label": d.get("evidence_state_label"),
            "per_option": [{"option": o["option"], "evidence_verdict": o.get("evidence_verdict"), "evidence_source": o.get("evidence_source"),
                            "evidence_basis": o.get("evidence_basis"), "evidence_design": o.get("evidence_design"),
                            "evidence_label": o.get("evidence_label"), "caveats": o.get("caveats"), "source_ids": o.get("source_ids")}
                           for o in d.get("options", [])],
            "literature_notes": d.get("literature_notes", []), "evidence_matrix": (d.get("plots") or {}).get("evidence_matrix", [])}


def _applicability(d: dict) -> dict:
    ch = d.get("characterisation") or {}
    return {"scope_tier": d["scope_tier"], "scope_message": d["scope_message"], "scope_reasons": ch.get("scope_reasons", []),
            "site_scope_flags": ch.get("site_scope_flags"),
            "models": [{"quantity": r.get("quantity"), "model_id": r.get("model_id"), "state": r.get("state"), "scope": r.get("scope"),
                        "scope_reasons": r.get("scope_reasons"), "outside_validated_scope": r.get("outside_validated_scope", False),
                        "extrapolation_note": r.get("extrapolation_note")} for r in (d.get("natural_recovery") or {}).get("reference", [])],
            "abstentions": d.get("abstentions", [])}


def _uncertainty(d: dict) -> dict:
    rows = []
    for r in (d.get("natural_recovery") or {}).get("reference", []):
        if r.get("lo90") is not None or r.get("hi90") is not None:
            rows.append({"where": "natural_recovery_reference", "quantity": r.get("quantity"), "level": "90%", "lo": r.get("lo90"),
                         "hi": r.get("hi90"), "model_id": r.get("model_id"), "validation_state": r.get("state"), "scope": r.get("scope"),
                         "method": "model interval as returned by the pipeline (see model registry entry)"})
    for p in (d.get("plots") or {}).get("paired_differences", []):
        rows.append({"where": "paired_difference:" + str(p.get("option")), "quantity": f"{p.get('outcome')} year {p.get('year')}", "level": "90%",
                     "lo": p.get("lo90"), "hi": p.get("hi90"), "model_id": "scenario_composer", "validation_state": "experimental",
                     "scope": "one-site paired evidence", "method": "composer interval (R3 bias gate failed; experimental)"})
    return {"intervals": rows, "note": "Intervals are model intervals with their validation status; they are not calibrated probabilities for this site.",
            "abstention_text": None if rows else "No prediction interval is shown because no numerical forecast is available."}


def _monitoring(d: dict) -> dict:
    nat = d.get("natural_recovery") or {}
    return {"natural_recovery_monitoring": nat.get("monitoring"),
            "text": nat.get("monitoring") or ("Further monitoring or assessment is necessary; no site-specific forecast is available."
                                              if _abstaining(d) else None),
            "reference_option": "natural_attenuation (natural recovery) is the reference option" if not _abstaining(d) else "no intervention assessed"}


def _assumptions(d: dict, req) -> dict:
    ch = d.get("characterisation") or {}
    return {"declared_assumptions": ch.get("assumptions", []), "ecological_score": [{"option": o["option"], "score_assumed": o.get("ecological_score_assumed"),
                                                                                  "basis": o.get("ecological_basis")} for o in d.get("options", [])],
            "noaa_oil_category_basis": ch.get("noaa_oil_category_basis"), "advisories": d.get("advisories", []),
            "request_parameters": {k: v for k, v in (_plain(req).items() if isinstance(_plain(req), dict) else []) if k != "inputs"},
            "note": "ASSUMED labels follow the pipeline. Advisories are AI-proposed and not expert reviewed."}


def _sources(d: dict) -> dict:
    ids = sorted({s for o in d.get("options", []) for s in (o.get("source_ids") or [])})
    steps = [{"step": t["step"], "name": t["name"], "sources": t.get("sources", [])} for t in d.get("trace", [])]
    rules = sorted({(o.get("rule_id"), o.get("rule_source")) for o in d.get("options", []) if o.get("rule_id")}, key=str)
    return {"source_ids": ids, "rule_sources": [{"rule_id": a, "source": b} for a, b in rules], "pipeline_step_sources": steps}


def _versions(d: dict) -> dict:
    v = d.get("version") or {}
    try:
        import importlib.metadata as md
        pkg = md.version("shoreline_remediation")
    except Exception:
        pkg = None
    return {"package_version": pkg or "not installed as a distribution (run from source tree)", "pipeline_version": v.get("pipeline_version"),
            "git_commit": v.get("git_commit"), "source_tree": v.get("source_tree"), "python": v.get("python"), "numpy": v.get("numpy"),
            "pandas": v.get("pandas"), "seed": v.get("seed"), "n_draws": v.get("n_draws"), "models": v.get("models", {}),
            "models_used": v.get("models_used", []), "knowledge_checksums": v.get("knowledge_checksums", {}), "report_bundle_version": BUNDLE_VERSION}


def _reproducibility(d: dict, req) -> dict:
    return {"request_sha256": request_digest(req), "digest_method": "sha256 of canonical JSON (sorted keys, compact separators) of the request",
            "pipeline_version": (d.get("version") or {}).get("pipeline_version"), "seed": (d.get("version") or {}).get("seed"),
            "n_draws": (d.get("version") or {}).get("n_draws"),
            "how_to_reproduce": "Call decision_pipeline.run_decision with the request recorded in assumptions.request_parameters and the inputs "
                                "digested here, at the git commit shown under versions; the pipeline is deterministic for a given seed.",
            "trace_steps": [t["name"] for t in d.get("trace", [])]}


def _limitations(d: dict) -> dict:
    extra = [a["text"] for a in d.get("abstentions", []) if a.get("text")]
    return {"general": list(GENERAL_LIMITATIONS), "case_specific": extra}


def request_from_spec(spec) -> dict:
    """The run_decision request behind a dashboard run spec (ui_pipeline.decision_for_site / decision_for_scenario):
    {"inputs": the site/scenario input dict, plus the keyword arguments actually passed}. Lets a bundle record the
    engine's own inputs (including cell coordinates) instead of the UI run record."""
    from src.shoreline_remediation.ui_constants import UI_DRAWS
    if not spec or spec[0] not in ("site", "scenario") or len(spec) < 3:
        return {}              # no engine run behind this record (e.g. an unsupported habitat): nothing to reproduce
    kind, *a = spec
    if kind == "site":
        items, oil, season, *rest = a
        return {"inputs": {k: v for k, v in items if v is not None}, "habitat": "salt_marsh", "oil": oil, "season": season,
                "n_draws": rest[0] if rest else UI_DRAWS}
    fields, oiling, oil, season, *rest = a
    habitat = rest[0] if rest else None
    return {"inputs": dict(fields), "habitat": habitat, "oiling_class": oiling, "oil": oil, "season": season,
            "n_draws": rest[1] if len(rest) > 1 else UI_DRAWS}


def build_bundle(req, report) -> dict:
    """Reformat an existing run_decision() report (and the request that produced it) into the ordered report bundle."""
    d = _d(report)
    b = {"bundle_version": BUNDLE_VERSION,
         "executive_assessment": _executive(d), "site_and_spill": _site(d, req), "map_and_environment": _map(d, req),
         "intervention_screening": _screening(d), "trajectories": _trajectories(d), "evidence": _evidence(d),
         "applicability": _applicability(d), "uncertainty": _uncertainty(d), "monitoring": _monitoring(d),
         "assumptions": _assumptions(d, req), "sources": _sources(d), "versions": _versions(d),
         "reproducibility": _reproducibility(d, req), "limitations": _limitations(d)}
    return json.loads(json.dumps(b, default=str, allow_nan=False))


# ------------------------------------------------------------------------------------------------ outputs

def to_json(bundle: dict) -> str:
    return json.dumps(bundle, indent=2, sort_keys=False, allow_nan=False)


def _csv(rows: list, cols: list) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for r in rows:
        w.writerow(["" if r.get(c) is None else (json.dumps(r[c]) if isinstance(r[c], (list, dict)) else r[c]) for c in cols])
    return buf.getvalue()


def to_csv_tables(bundle: dict) -> dict:
    """{name: csv text}: screening, trajectories (edge-loss series, paired differences, reference) and uncertainty tables."""
    sc = bundle["intervention_screening"]["rows"]
    cols = list(_SCREEN_COLS) + ["exclusion_reasons", "harm_flags", "advisory_notes"]
    tr = bundle["trajectories"]
    series = [{"kind": "cumulative_edge_loss_m", **r} for r in ((tr.get("cumulative_edge_loss") or {}).get("series") or [])]
    series += [{"kind": "paired_difference", **r} for r in tr["paired_differences"]]
    tcols = ["kind", "option", "outcome", "year", "median", "lo90", "hi90", "unit", "direction", "decision_point"]
    rcols = ["quantity", "value", "lo90", "hi90", "unit", "model_id", "state", "scope", "status", "reason"]
    ref = [{k: r.get(k) for k in rcols} for r in tr["natural_recovery_reference"]]
    return {"intervention_screening.csv": _csv(sc, cols), "trajectories.csv": _csv(series, tcols),
            "natural_recovery_reference.csv": _csv(ref, rcols),
            "uncertainty.csv": _csv(bundle["uncertainty"]["intervals"], ["where", "quantity", "level", "lo", "hi", "model_id", "validation_state", "scope", "method"])}


def _fmt(v) -> str:
    if v is None:
        return "&ndash;"
    if isinstance(v, float):
        return escape(f"{v:.4g}")
    if isinstance(v, (list, tuple)):
        return "; ".join(_fmt(x) for x in v) if v else "&ndash;"
    if isinstance(v, dict):
        return escape("; ".join(f"{k}: {x}" for k, x in v.items()))
    return escape(str(v))


def _table(rows: list, cols: list) -> str:
    if not rows:
        return ""
    head = "".join(f"<th>{escape(c.replace('_', ' '))}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{_fmt(r.get(c))}</td>" for c in cols) + "</tr>" for r in rows)
    return f"<div class='tw'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def _kv(d: dict) -> str:
    items = [(k, v) for k, v in d.items() if v not in (None, [], {}, "")]
    return "<dl>" + "".join(f"<dt>{escape(k.replace('_', ' '))}</dt><dd>{_fmt(v)}</dd>" for k, v in items) + "</dl>" if items else ""


def _p(text) -> str:
    return f"<p>{escape(str(text))}</p>" if text else ""


def _ul(items) -> str:
    return "<ul>" + "".join(f"<li>{escape(str(i))}</li>" for i in items) + "</ul>" if items else ""


def _section_html(name: str, s: dict) -> str:
    if name == "executive_assessment":
        h = f"<div class='box'><strong>{escape(s['headline'])}</strong></div>"
        if s["abstained"]:
            h += f"<div class='abstain'><strong>Abstention.</strong> {escape(s['abstention_text'])}</div>"
        h += _kv({k: s[k] for k in ("decision_outcome_label", "scope_tier", "evidence_state_label")})
        h += _kv({k.replace("_", " "): v for k, v in s["recommendation_summary"].items() if v})
        return h + _p(s["statement"])
    if name == "intervention_screening":
        if s["abstained"]:
            return f"<div class='abstain'><strong>Abstention.</strong> No option is screened or recommended. {escape(s['abstention_text'])}</div>"
        cols = ["option", "recommendation_category_label", "rule_verdict", "do_no_harm", "evidence_state_label", "evidence_design", "model_state", "exclusion_reasons", "harm_flags"]
        return _p(s["eligible_note"]) + _p(s["order_convention"]) + _table(s["rows"], cols)
    if name == "trajectories":
        if not s["available"]:
            return (f"<div class='abstain'><strong>Abstention.</strong> {escape(s['abstention_text'])}</div>"
                    + _table(s["natural_recovery_reference"], ["quantity", "status", "reason"]))
        h = _p(s["label"])
        ce = s["cumulative_edge_loss"]
        if ce:
            if ce.get("outside_validated_scope"):
                h += f"<div class='warn'><strong>Extrapolation.</strong> {escape(ce.get('extrapolation_note') or '')}</div>"
            h += "<h3>Cumulative marsh-edge loss</h3>" + _p(ce.get("note")) + _table(ce["series"], ["option", "year", "median", "lo90", "hi90"])
        if s["natural_recovery_reference"]:
            h += "<h3>Natural-recovery reference</h3>" + _table(s["natural_recovery_reference"], ["quantity", "value", "lo90", "hi90", "unit", "model_id", "state", "scope", "status", "reason"])
            for r in s["natural_recovery_reference"]:
                if r.get("extrapolation_note"):
                    h += f"<div class='warn'><strong>Extrapolation.</strong> {escape(r['extrapolation_note'])}</div>"
        if s["paired_differences"]:
            h += "<h3>Option minus natural recovery (experimental, one site)</h3>" + _table(s["paired_differences"], ["option", "outcome", "year", "median", "lo90", "hi90", "direction"])
        return h
    if name == "evidence":
        return _p(s["evidence_state_label"]) + _table(s["per_option"], ["option", "evidence_verdict", "evidence_source", "evidence_design", "evidence_label"]) + \
            _ul([n if isinstance(n, str) else json.dumps(n) for n in s["literature_notes"]])
    if name == "applicability":
        h = _p(s["scope_message"]) + _kv({"scope_tier": s["scope_tier"]}) + _ul(s["scope_reasons"])
        h += _table(s["models"], ["quantity", "model_id", "state", "scope", "outside_validated_scope"])
        return h + _ul([f"{a.get('kind')}: {a.get('text')}" for a in s["abstentions"]])
    if name == "uncertainty":
        return _p(s["note"]) + (_table(s["intervals"], ["where", "quantity", "level", "lo", "hi", "model_id", "validation_state", "scope"]) or
                                f"<div class='abstain'>{escape(s['abstention_text'])}</div>")
    if name == "monitoring":
        return _p(s["text"]) + _p(s["reference_option"])
    if name == "assumptions":
        return _ul([json.dumps(a) if not isinstance(a, str) else a for a in s["declared_assumptions"]]) + _ul(s["advisories"]) + \
            _kv(s["request_parameters"]) + _table(s["ecological_score"], ["option", "score_assumed", "basis"]) + _p(s["note"])
    if name == "sources":
        return _ul(s["source_ids"]) + _table(s["rule_sources"], ["rule_id", "source"]) + _table(s["pipeline_step_sources"], ["step", "name", "sources"])
    if name == "versions":
        return _kv({k: v for k, v in s.items() if k not in ("models", "knowledge_checksums")}) + \
            _table([{"model": m, **v} for m, v in s["models"].items()], ["model", "state", "version"]) + \
            _table([{"table": k, "sha256_12": v} for k, v in s["knowledge_checksums"].items()], ["table", "sha256_12"])
    if name == "reproducibility":
        return _kv({k: v for k, v in s.items() if k != "trace_steps"}) + _ul(s["trace_steps"])
    if name == "limitations":
        return _ul(s["general"]) + _ul(s["case_specific"])
    if name == "site_and_spill":
        return _kv(s)
    if name == "map_and_environment":
        return _kv({k: v for k, v in s.items() if k != "habitat_descriptors"}) + _kv(s.get("habitat_descriptors") or {})
    return _kv(s)


_PRINT_CSS = ("body{background:#fff;color:#111;font-family:Segoe UI,Helvetica,Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;line-height:1.45}"
              "h1{font-size:1.6rem}h2{border-bottom:2px solid #28B8A5;padding-bottom:4px;margin-top:28px}h3{margin-bottom:4px}"
              ".tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.85rem}th,td{border:1px solid #bbb;padding:4px 6px;text-align:left;vertical-align:top}"
              "th{background:#eef3f2}dt{font-weight:600;float:left;clear:left;width:230px}dd{margin:0 0 4px 240px}"
              ".box{background:#eef6f4;border-left:4px solid #28B8A5;padding:8px 12px;margin:8px 0}"
              ".abstain{background:#fff4e0;border-left:4px solid #c77700;padding:8px 12px;margin:8px 0}"
              ".warn{background:#fdeeee;border-left:4px solid #b03030;padding:8px 12px;margin:8px 0}"
              "nav a{margin-right:10px;font-size:.85rem}@media print{nav{display:none}h2{page-break-after:avoid}table{page-break-inside:auto}}")


def to_html(bundle: dict, title: str = "Shoreline Evidence Assessment report") -> str:
    """Self-contained HTML (inline CSS only, no external resources, no scripts). Prints to PDF from any browser."""
    nav = "".join(f"<a href='#{n}'>{escape(TITLES[n])}</a>" for n in SECTIONS)
    body = "".join(f"<section id='{n}'><h2>{i}. {escape(TITLES[n])}</h2>{_section_html(n, bundle[n])}</section>" for i, n in enumerate(SECTIONS, 1))
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{escape(title)}</title>"
            f"<style>{_PRINT_CSS}</style></head><body><h1>{escape(title)}</h1>"
            f"<p><em>Evidence Assessment (screening and scoped recommendations), not a validated forecast. Report bundle {escape(bundle['bundle_version'])}; "
            f"request digest {escape(bundle['reproducibility']['request_sha256'][:16])}.</em></p><nav>{nav}</nav>{body}</body></html>")


def to_zip(bundle: dict) -> bytes:
    """ZIP with report.html, report.json and the CSV tables (no PDF: print the HTML to PDF)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def put(name, text):
            zi = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))     # fixed timestamp: the zip is byte-stable for a given bundle
            zi.compress_type = zipfile.ZIP_DEFLATED               # ZipInfo defaults to STORED and overrides the archive setting
            z.writestr(zi, text.encode("utf-8"))
        put("report.html", to_html(bundle))
        put("report.json", to_json(bundle))
        for k, v in to_csv_tables(bundle).items():
            put(k, v)
    return buf.getvalue()
