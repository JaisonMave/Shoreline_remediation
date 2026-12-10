"""Model performance transparency (V8.2 WP13; data layer, no Streamlit, no new calculation).

Shows, for every registered model plus process_model_v3: purpose, training and evaluation geography, independent
sample counts, design, baselines, the MAE / RMSE / bias / skill / interval coverage / width / Winkler values that the
committed artifacts actually hold, subgroup results, registry status, applicability, failed alternatives with their
gate result, limitations and a short account of why the model was kept.

Rules
- Every metric is read from a committed file; its `source` path and `locator` (JSON key path or CSV row filter and
  column) are recorded with it. Values are never recomputed, estimated or filled in: a quantity the artifact does not
  hold is None / listed under `not_reported`. Only float conversion is applied (rounding is a display matter).
- Metrics are grouped for comparison by (predicted quantity, metric, unit, evaluation set). `comparable_groups()` is
  the only comparison the UI offers, so a MAE in m/yr is never set beside a MAE in ln units, and numbers scored on
  different held-out sets are never put in one comparison.
- Status comes from the registry (through model_validation_data.inventory(), which applies the D20 promotion
  check). Nothing here promotes a model; process_model_v3 is not registered and says so.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import model_validation_data as MV

ROOT = Path(__file__).resolve().parents[2]

NOT_REPORTED = "not reported"
STANDARD_METRICS = ("MAE", "RMSE", "bias", "skill vs baseline", "90% interval coverage", "90% interval width",
                    "Winkler score")

# ---------------------------------------------------------------------------------------------------------------
# Reading with a recorded locator


@lru_cache(maxsize=None)
def _json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _csv(rel: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / rel, encoding="utf-8-sig")


def json_ref(source: str, *path) -> dict:
    return {"source": source, "kind": "json", "path": list(path)}


def csv_ref(source: str, where: dict, col: str) -> dict:
    return {"source": source, "kind": "csv", "where": dict(where), "col": col}


def resolve(ref: dict):
    """Read the value a locator points to (kind json_len: the length of a list or dict; a count read from the file).
    Returns a float / int / str, or None when the cell is empty."""
    if ref["kind"] in ("json", "json_len"):
        v = _json(ref["source"])
        for k in ref["path"]:
            v = v[k]
        if ref["kind"] == "json_len":
            return len(v)
    else:
        df = _csv(ref["source"])
        for c, val in ref["where"].items():
            df = df[df[c].astype(str) == str(val)]
        if len(df) != 1:
            raise KeyError(f"{ref['source']}: {ref['where']} matched {len(df)} rows")
        v = df.iloc[0][ref["col"]]
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, (bool, str)):
        return v
    return float(v) if not isinstance(v, int) else v


def _n(ref):
    return None if ref is None else resolve(ref)


def _m(model_id, metric, role, label, ref, unit, quantity, eval_set, design, subgroup=None,
       n_independent=None, n_kind=None, n_rows=None, baseline_name=None) -> dict:
    """One metric record. `n_independent` / `n_rows` are locators (or None when the artifact has no count)."""
    return {"model_id": model_id, "metric": metric, "role": role, "label": label, "value": resolve(ref), "unit": unit,
            "quantity": quantity, "evaluation_set": eval_set, "design": design, "subgroup": subgroup,
            "n_independent": _n(n_independent), "n_independent_kind": n_kind if n_independent else None,
            "n_rows": _n(n_rows), "baseline_name": baseline_name, "source": ref["source"], "locator": ref}


def group_key(m: dict) -> tuple:
    return (m["quantity"], m["metric"], m["unit"], m["evaluation_set"])


# ---------------------------------------------------------------------------------------------------------------
# Metric readers per model

EDGE_Q, EDGE_U = "marsh-edge retreat rate", "m/yr"
PAH_Q, PAHREL_Q, VEG_Q = "ln soil PAH sum", "ln relative soil PAH sum (PAH(t)/PAH(t0))", "ln vegetation cover ratio"
LN = "ln units"

_LB = "results/ml_benchmarks/edge_loss_leaderboard.csv"
_LB_SET = "Leave-one-basin-out, 3 Louisiana basins (12,696 cells)"
_LB_DESIGN = "Whole basins held out in turn (ML-T1); 90% cross-conformal intervals fitted inside training folds"
_P2_SET = "P2 held-out basins Barataria and Breton (8,592 cells)"
_P2_DESIGN = "Whole basins held out (Terrebonne used for training only)"
_CORE_SET = "DIVER core set, 61 stations / 130 cells, whole stations held out"


def _edge_loss_v1() -> list:
    mid, out = "edge_loss_v1", []
    card = "models/p5_edge_loss_v1.json"
    nbasin = {"source": card, "kind": "json_len", "path": ["training_cells_by_basin"]}
    rows = json_ref(card, "training_cells")
    for role, key, name in (("model", "OLS_M1", "Model (edge_loss_v1, OLS M1)"),
                            ("baseline", "M0", "Baseline (training-basin mean, M0)")):
        for metric, col, unit in (("MAE", "mae_pooled_3basin", EDGE_U), ("RMSE", "rmse_pooled_3basin", EDGE_U),
                                  ("bias", "bias_pooled_3basin", EDGE_U),
                                  ("90% interval coverage", "cross_conformal_coverage", "fraction"),
                                  ("90% interval width", "cross_conformal_width", EDGE_U),
                                  ("Winkler score", "cross_conformal_winkler", EDGE_U)):
            out.append(_m(mid, metric, role, name, csv_ref(_LB, {"model": key}, col), unit, EDGE_Q, _LB_SET, _LB_DESIGN,
                          n_independent=nbasin, n_kind="basins held out", n_rows=rows,
                          baseline_name=None if role == "baseline" else "training-basin mean (M0)"))
    p2 = "results/p2_basin_holdout/pooled.csv"
    pb = "results/p2_basin_holdout/per_basin.csv"
    for role, col, name in (("model", "MAE_M1", "Model (M1)"), ("baseline", "MAE_M0", "Baseline (M0)")):
        out.append(_m(mid, "MAE", role, name, csv_ref(p2, {"cells": "8592"}, col), EDGE_U, EDGE_Q, _P2_SET, _P2_DESIGN,
                      n_rows=csv_ref(p2, {"cells": "8592"}, "cells")))
    out.append(_m(mid, "skill vs baseline", "model", "Model (M1)", csv_ref(p2, {"cells": "8592"}, "skill_M1"),
                  "fraction (1 - MAE_model / MAE_baseline)", EDGE_Q, _P2_SET, _P2_DESIGN))
    out.append(_m(mid, "90% interval coverage", "model", "Model (M1)", csv_ref(p2, {"cells": "8592"}, "coverage_90"),
                  "fraction", EDGE_Q, _P2_SET, _P2_DESIGN))
    for basin in ("barataria", "breton"):
        sg = basin.capitalize()
        for metric, role, col, unit in (("MAE", "model", "MAE_M1", EDGE_U), ("MAE", "baseline", "MAE_M0", EDGE_U),
                                        ("RMSE", "model", "RMSE_M1", EDGE_U), ("RMSE", "baseline", "RMSE_M0", EDGE_U),
                                        ("skill vs baseline", "model", "skill_M1", "fraction (1 - MAE_model / MAE_baseline)"),
                                        ("90% interval coverage", "model", "coverage_90", "fraction")):
            out.append(_m(mid, metric, role, "Model (M1)" if role == "model" else "Baseline (M0)",
                          csv_ref(pb, {"basin": basin}, col), unit, EDGE_Q, _P2_SET, _P2_DESIGN, subgroup=sg,
                          n_rows=csv_ref(pb, {"basin": basin}, "cells")))
    return out


def _pah_decline_v1() -> list:
    mid, src = "pah_decline_v1", "results/pah_decline/summary.csv"
    where = {"outcome": "PAH sum"}
    es, ds = "DIVER stations, 196 held out (482 values)", "Whole sampling stations held out; stations never split"
    nind = csv_ref(src, where, "n_heldout_stations")
    nrow = csv_ref(src, where, "n_heldout_cells")
    out = []
    out.append(_m(mid, "MAE", "model", "Model (M1 Tobit decline)", csv_ref(src, where, "MAE_M1"), LN, PAH_Q, es, ds,
                  n_independent=nind, n_kind="stations held out", n_rows=nrow, baseline_name="no change (M0)"))
    out.append(_m(mid, "MAE", "baseline", "Baseline (M0, no change)", csv_ref(src, where, "MAE_M0"), LN, PAH_Q, es, ds,
                  n_independent=nind, n_kind="stations held out", n_rows=nrow))
    out.append(_m(mid, "90% interval coverage", "model", "Model (M1 Tobit decline)", csv_ref(src, where, "pi90_coverage"),
                  "fraction", PAH_Q, es, ds, n_independent=nind, n_kind="stations held out", n_rows=nrow))
    for metric, col in (("MAE difference (model - baseline)", "diff_M1_minus_M0"), ("MAE difference, 90% lower", "diff_lo90"),
                        ("MAE difference, 90% upper", "diff_hi90")):
        out.append(_m(mid, metric, "paired_difference", "Model minus baseline", csv_ref(src, where, col), LN, PAH_Q, es, ds))
    return out


def _veg_recovery_v1() -> list:
    mid, card = "veg_recovery_v1", "models/veg_recovery_v1.json"
    es, ds = "Leave-one-study-out, 37 study-year-zone units", "Each whole published study held out in turn"
    nind = {"source": card, "kind": "json_len", "path": ["training_studies"]}
    nrow = json_ref(card, "n_units")
    out = [_m(mid, "MAE", "model", "Model (M2 recovery curve)", json_ref(card, "study_averaged_mae", "M2"), LN, VEG_Q, es, ds,
              n_independent=nind, n_kind="studies held out in turn", n_rows=nrow, baseline_name="no trend (M0)"),
           _m(mid, "MAE", "baseline", "Baseline (M0, no trend)", json_ref(card, "study_averaged_mae", "M0"), LN, VEG_Q, es, ds,
              n_independent=nind, n_kind="studies held out in turn", n_rows=nrow)]
    for metric, k in (("MAE difference (model - baseline)", "diff"), ("MAE difference, 90% lower", "lo"),
                      ("MAE difference, 90% upper", "hi")):
        out.append(_m(mid, metric, "paired_difference", "Model minus baseline", json_ref(card, "m2_minus_m0", k), LN, VEG_Q, es, ds))
    return out


def _pah_hgbr() -> list:
    mid, card = "pah_hgbr_l1_mono_v1", "models/pah_hgbr_l1_mono_v1.json"
    lb = "results/ml_benchmarks/pah_hybrid_leaderboard.csv"
    ds = "Whole DIVER stations in 5 outer folds; class offsets, base fits and conformal offsets fitted inside training folds"
    nind = csv_ref(lb, {"set": "core", "model": "HGBR_L1_Mono"}, "n_stations")
    nrow = csv_ref(lb, {"set": "core", "model": "HGBR_L1_Mono"}, "n_cells")
    m_, b_ = "HGBR_L1_Mono_ClassMean", "B_emp_fold"
    out = []
    for role, key, name in (("model", m_, "Model (class-centred monotone HGBR L1)"),
                            ("baseline", b_, "Baseline (empirical decline curve, refitted per fold)")):
        base = None if role == "baseline" else "B_emp_fold"
        kw = dict(n_independent=nind, n_kind="stations held out", n_rows=nrow)
        out.append(_m(mid, "MAE", role, name, json_ref(card, "core_metrics", key, "MAE"), LN, PAHREL_Q, _CORE_SET, ds,
                      baseline_name=base, **kw))
        out.append(_m(mid, "bias", role, name, json_ref(card, "core_metrics", key, "bias"), LN, PAHREL_Q, _CORE_SET, ds, **kw))
        out.append(_m(mid, "Winkler score", role, name, json_ref(card, "core_metrics", key, "cross_conformal_winkler"), LN,
                      PAHREL_Q, _CORE_SET, ds, **kw))
        for cls in ("heavy", "moderate"):
            out.append(_m(mid, "90% interval coverage", role, name,
                          json_ref(card, "core_metrics", key, f"cross_conformal_coverage_{cls}"), "fraction", PAHREL_Q,
                          _CORE_SET, ds, subgroup=f"{cls} oiling", **kw))
            out.append(_m(mid, "bias", role, name, json_ref(card, "core_metrics", key, f"bias_{cls}"), LN, PAHREL_Q,
                          _CORE_SET, ds, subgroup=f"{cls} oiling", **kw))
    for cls in ("heavy", "moderate"):
        out.append(_m(mid, "MAE", "model", "Model (class-centred monotone HGBR L1)",
                      json_ref(card, "core_metrics", m_, f"MAE_{cls}"), LN, PAHREL_Q, _CORE_SET, ds, subgroup=f"{cls} oiling",
                      n_independent=nind, n_kind="stations held out", n_rows=nrow, baseline_name="B_emp_fold"))
    for metric, k in (("MAE difference (model - baseline)", "diff_vs_B_emp_fold"), ("MAE difference, 90% lower", "diff_lo90"),
                      ("MAE difference, 90% upper", "diff_hi90")):
        out.append(_m(mid, metric, "paired_difference", "Model minus baseline", json_ref(card, "core_metrics", m_, k), LN,
                      PAHREL_Q, _CORE_SET, ds))
    return out


def _process_models() -> list:
    """process_model_v2 (frozen F5 reproduction) and v3 from the V6 process benchmark, on the same core station set."""
    abl = "results/f5_process_v3/ablation_cv.csv"
    ds = "Whole DIVER stations held out (F5 protocol); empirical baseline refitted inside folds"
    out = []
    nind = csv_ref(abl, {"set": "core", "model": "B_emp_fold"}, "n_stations")
    nrow = csv_ref(abl, {"set": "core", "model": "B_emp_fold"}, "n_cells")
    spec = (("process_model_v2", "P_v2_repro_calibrated", "model", "Process model v2, calibrated"),
            ("process_model_v3", "P_v3c_burial_calibrated", "model", "Process model v3 (burial mode), calibrated"),
            ("process_model_v2", "B_emp_fold", "baseline", "Baseline (empirical decline curve, refitted per fold)"),
            ("process_model_v3", "B_emp_fold", "baseline", "Baseline (empirical decline curve, refitted per fold)"))
    for mid, key, role, name in spec:
        for metric, col in (("MAE", "MAE"), ("bias", "bias")):
            out.append(_m(mid, metric, role, name, csv_ref(abl, {"set": "core", "model": key}, col), LN, PAHREL_Q, _CORE_SET, ds,
                          n_independent=nind, n_kind="stations held out", n_rows=nrow,
                          baseline_name=None if role == "baseline" else "B_emp_fold"))
        if role == "model":
            for metric, col in (("MAE difference (model - baseline)", "diff_vs_B_emp_fold"),
                                ("MAE difference, 90% lower", "diff_lo90"), ("MAE difference, 90% upper", "diff_hi90")):
                out.append(_m(mid, metric, "paired_difference", "Model minus baseline",
                              csv_ref(abl, {"set": "core", "model": key}, col), LN, PAHREL_Q, _CORE_SET, ds))
    return out


def _hier_transfer() -> list:
    mid, card = "hier_transfer_v1", "models/hier_transfer_v1.json"
    es = "Texas Tier 1, 2012-2018 (diagnostic; Tier 2 blind test not run)"
    ds = "Texas cells with block cross-fitted calibration; development diagnostic, not a frozen protocol"
    nrow = json_ref(card, "diagnostics", "texas_tier1", "n")
    out = [_m(mid, "MAE", "model", "Model (HT-1.0 rev. 2)", json_ref(card, "diagnostics", "texas_tier1", "mae"), EDGE_U, EDGE_Q, es,
              ds, n_rows=nrow, baseline_name="no change"),
           _m(mid, "MAE", "baseline", "Baseline (no change)", json_ref(card, "diagnostics", "texas_tier1", "no_change_mae"),
              EDGE_U, EDGE_Q, es, ds, n_rows=nrow)]
    for b in ("barataria", "breton", "terrebonne"):
        out.append(_m(mid, "MAE", "model", "Model (calibrated)", json_ref(card, "diagnostics", "louisiana_lobo", b, "calibrated_mae"),
                      EDGE_U, EDGE_Q, "Louisiana leave-one-basin-out (diagnostic, 3 basins)", "Whole basin held out in turn",
                      subgroup=b.capitalize(), n_rows=json_ref(card, "diagnostics", "louisiana_lobo", b, "n")))
        out.append(_m(mid, "MAE", "reference", "Model (uncalibrated prior)",
                      json_ref(card, "diagnostics", "louisiana_lobo", b, "uncalibrated_mae"), EDGE_U, EDGE_Q,
                      "Louisiana leave-one-basin-out (diagnostic, 3 basins)", "Whole basin held out in turn",
                      subgroup=b.capitalize(), n_rows=json_ref(card, "diagnostics", "louisiana_lobo", b, "n")))
    return out


METRIC_READERS = {"edge_loss_v1": _edge_loss_v1, "pah_decline_v1": _pah_decline_v1, "veg_recovery_v1": _veg_recovery_v1,
                  "pah_hgbr_l1_mono_v1": _pah_hgbr, "hier_transfer_v1": _hier_transfer}


# ---------------------------------------------------------------------------------------------------------------
# Failed alternatives

def _lb_alternatives() -> list:
    df = _csv(_LB)
    out = []
    for _, r in df.iterrows():
        if r["verdict"] == "reference":
            continue
        out.append({"name": str(r["model"]), "family": str(r["family"]), "metric": "MAE", "unit": EDGE_U,
                    "value": float(r["mae_pooled_3basin"]), "evaluation_set": _LB_SET, "gate_result": str(r["verdict"]),
                    "gate_reason": None if pd.isna(r["verdict_reason"]) else str(r["verdict_reason"]),
                    "source": _LB, "locator": csv_ref(_LB, {"model": r["model"]}, "mae_pooled_3basin")})
    return out


def _pah_alternatives() -> list:
    src = "results/ml_benchmarks/pah_hybrid_leaderboard.csv"
    df = _csv(src)
    df = df[df["set"] == "core"]
    out = []
    for _, r in df.iterrows():
        if r["verdict"] == "reference":
            continue
        failed = [g for g, c in (("a_point", "gate_a_point"), ("b_bias", "gate_b_bias"), ("c_winkler", "gate_c_winkler"),
                                 ("d_class_coverage", "gate_d_class_coverage")) if not bool(r[c])]
        out.append({"name": str(r["model"]), "family": str(r["family"]), "metric": "MAE", "unit": LN,
                    "value": float(r["MAE"]), "evaluation_set": _CORE_SET, "gate_result": str(r["verdict"]),
                    "gate_reason": ("gates not passed: " + ", ".join(failed)) if failed else None,
                    "source": src, "locator": csv_ref(src, {"set": "core", "model": r["model"]}, "MAE")})
    return out


ALTERNATIVE_READERS = {"edge_loss_v1": _lb_alternatives, "pah_hgbr_l1_mono_v1": _pah_alternatives}

# Registry cards for work that was tried alongside a model and not adopted (their gate rows come from the registry).
RELATED_NOT_ADOPTED = {"edge_loss_v1": ("edge_loss_v2",), "composer_natural_recovery_v1": ("oil_excess_oos_v1",)}

# ---------------------------------------------------------------------------------------------------------------
# Why the model was kept (assembled from registry gates and artifact verdicts; documents cited)

SELECTION_DOCS = {
    "edge_loss_v1": ("docs/FINDINGS_2026-11-11.md", "docs/V6_ML_AND_PROCESS_FINDINGS.md", "results/ml_benchmarks/edge_loss_summary.txt"),
    "pah_decline_v1": ("docs/FINDINGS_2026-11-11.md", "docs/PAH_DECLINE_PLAN.md"),
    "veg_recovery_v1": ("docs/SCENARIO_PROGRAMME_PLAN.md",),
    "pah_hgbr_l1_mono_v1": ("docs/V6_1_REFINEMENT_RESULTS.md", "docs/V6_1_REFINEMENT_PROTOCOL.md"),
    "hier_transfer_v1": ("docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md",),
    "process_model_v2": ("docs/F5_PROCESS_MODEL_PLAN.md", "docs/FINDINGS_V4.md"),
    "process_model_v3": ("docs/V6_ML_AND_PROCESS_FINDINGS.md", "docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md"),
}


def _count(items, key):
    out: dict = {}
    for i in items:
        out[i[key]] = out.get(i[key], 0) + 1
    return out


def _selection(model_id: str, state: str, gates: list, alts: list) -> dict:
    docs = list(SELECTION_DOCS.get(model_id, ()))
    passed = [g["gate_id"] for g in gates if g.get("passed")]
    failed = [g["gate_id"] for g in gates if not g.get("passed")]
    parts = []
    if state == "validated":
        parts.append(f"Kept as the registry's validated model because its pre-specified gate(s) passed ({', '.join(passed) or 'none listed'}).")
    else:
        parts.append("Not promoted: the registry state is experimental" + (f" and gate(s) not passed: {', '.join(failed)}." if failed else "."))
    if alts:
        counts = _count(alts, "gate_result")
        parts.append(f"{len(alts)} alternatives were benchmarked on the same held-out design; their gate results: "
                     + "; ".join(f"{k} ({v})" for k, v in sorted(counts.items())) + ". None of them is substituted for this model.")
    return {"text": " ".join(parts), "docs": docs}


# ---------------------------------------------------------------------------------------------------------------
# Entries


def _registry_row(model_id: str):
    return next((m for m in MV.inventory() if m["model_id"] == model_id), None)


def _not_reported(metrics: list) -> list:
    have = {m["metric"] for m in metrics}
    return [k for k in STANDARD_METRICS if k not in have]


def _entry(model_id: str, row: dict | None) -> dict:
    metrics = METRIC_READERS[model_id]() if model_id in METRIC_READERS else []
    if model_id in ("process_model_v2", "process_model_v3"):
        metrics = [m for m in _process_models() if m["model_id"] == model_id]
    alts = ALTERNATIVE_READERS[model_id]() if model_id in ALTERNATIVE_READERS else []
    related = []
    for rid in RELATED_NOT_ADOPTED.get(model_id, ()):
        rr = _registry_row(rid)
        if rr is not None:
            related.append({"model_id": rid, "title": rr["title"], "state": rr["state"], "evidence_grade": rr["evidence_grade"],
                            "gates": [{k: g.get(k) for k in ("gate_id", "description", "passed", "source")} for g in rr["gates"]]})
    if row is not None:
        gates = [{k: g.get(k) for k in ("gate_id", "description", "passed", "blocks_promotion", "source")} for g in row["gates"]]
        status, status_source = row["state"], "models/registry.json (D20 promotion check applied by registry.governance_table)"
        base = {"title": row["title"], "declared_state": row["declared_state"], "evidence_grade": row["evidence_grade"],
                "purpose": row.get("intended_use"), "habitat_scope": row.get("habitat_scope"),
                "geographic_scope": row.get("geographic_scope"), "training_data": row.get("training_data"),
                "validation_data": row.get("validation_data"), "design": row.get("validation_design"),
                "baseline_text": row.get("baseline"), "interval_method": row.get("uncertainty_method"),
                "interval_status": row.get("interval_status"), "limitations": row.get("limitations"), "card": row.get("card")}
    else:  # process_model_v3: a research card, not registered
        c = _json("models/process_model_v3.json")
        gates = [{"gate_id": k, "description": "process_model_v3 gate component", "passed": bool(v), "blocks_promotion": True,
                  "source": "models/process_model_v3.json (gate)"} for k, v in c["gate"].items() if k != "gate_pass"]
        status, status_source = f"{c['status']} (not in the registry)", "models/process_model_v3.json (status)"
        base = {"title": "Shoreline process model v3 (illustrative; not registered)", "declared_state": c["status"],
                "evidence_grade": f"{c['status']}: {c['decision_path_statement']}",
                "purpose": "Illustrative advection-diffusion-reaction process model with opt-in erosion export and burial; outside the decision path.",
                "habitat_scope": "Salt marsh soil PAH (DIVER 0-2 cm), as benchmarked", "geographic_scope": "Deepwater Horizon, Louisiana stations only",
                "training_data": None, "validation_data": None, "design": "Whole DIVER stations held out",
                "baseline_text": "Empirical first-order decline curve refitted inside folds (B_emp_fold)", "interval_method": None,
                "interval_status": None, "limitations": c["limits"], "card": "models/process_model_v3.json"}
    sel = _selection(model_id, status.split(" ")[0], gates, alts)
    return {"model_id": model_id, "status": status, "status_source": status_source, "gates": gates, "metrics": metrics,
            "not_reported": _not_reported(metrics), "failed_alternatives": alts, "related_not_adopted": related,
            "selection": sel, **base}


@lru_cache(maxsize=1)
def entries() -> tuple:
    """One entry per registered model (registry order) followed by process_model_v3."""
    out = [_entry(m["model_id"], m) for m in MV.inventory()]
    out.append(_entry("process_model_v3", None))
    return tuple(out)


def entry(model_id: str) -> dict:
    for e in entries():
        if e["model_id"] == model_id:
            return e
    raise KeyError(model_id)


def all_metrics() -> list:
    return [m for e in entries() for m in e["metrics"]]


def comparable_groups(metrics: list | None = None) -> list:
    """Metrics grouped by (quantity, metric, unit, evaluation set). Only records inside one group may be compared.
    Each group: {quantity, metric, unit, evaluation_set, metrics, models}. Subgroup rows keep their own group via the
    `subgroup` field (the UI compares like with like inside a group)."""
    groups: dict = {}
    for m in (all_metrics() if metrics is None else metrics):
        if m["value"] is None:
            continue
        groups.setdefault(group_key(m), []).append(m)
    out = []
    for (q, metric, unit, es), ms in groups.items():
        out.append({"quantity": q, "metric": metric, "unit": unit, "evaluation_set": es, "metrics": ms,
                    "models": sorted({x["model_id"] for x in ms})})
    return out


def fmt(v, digits: int = 3) -> str:
    return NOT_REPORTED if v is None else f"{v:.{digits}f}"
