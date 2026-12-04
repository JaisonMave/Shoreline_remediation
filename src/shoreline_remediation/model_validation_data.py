"""Data layer for the Model validation page (V5.2). No Streamlit, no scientific calculation.

Authority: `registry.governance_table()` is the only source of a model's state, scope, data, baseline, uncertainty and gates.
This module re-shapes that table and reads a few genuine result files that already exist in the repository. Every reader
returns {"available": False, "reason": ...} when its file is missing or unreadable, so the page says "unavailable" instead of
inventing a value. Nothing here promotes, demotes or recomputes a model state or a metric.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import registry

ROOT = Path(__file__).resolve().parents[2]
UNAVAILABLE = "unavailable"
STATE_ORDER = ("validated", "experimental")

HEURISTIC_CONFIDENCE_NOTE = ("The confidence or uncertainty score produced by scenario_runner.py is a heuristic. It is not a calibrated "
                             "probability and must not be read as one. Only intervals whose method, level and validation status are "
                             "shown beside them (below) carry that information.")

# Definitions of the P2 hold-out models, copied from docs/P2_BASIN_HOLDOUT_PLAN.md (the plan that defines them).
P2_MODEL_DEFINITIONS = {"M0": "no-predictor baseline (mean rate of the training basins)",
                        "M1": "exposure only (water 1 km and 250 m, log fetch, pre-spill rate)",
                        "M2": "M1 plus oiling class"}


def _read_csv(rel: str):
    path = ROOT / rel
    try:
        df = pd.read_csv(path, encoding="utf-8-sig")
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        return None, f"{rel} could not be read ({type(exc).__name__})"
    return (df, "") if len(df) else (None, f"{rel} is empty")


def _missing(reason: str, source: str) -> dict:
    return {"available": False, "reason": reason, "source": source}


# ---------------------------------------------------------------------------------------------------------------
# Inventory (registry is authoritative)

@lru_cache(maxsize=1)
def inventory() -> tuple:
    """One dict per registered model or card, in registry order, with the registry's own state. Adds counts only."""
    out = []
    for row in registry.governance_table():
        gates = row["gates"]
        out.append({**row, "n_gates": len(gates), "n_gates_failed": sum(1 for g in gates if not g.get("passed")),
                    "gap_count": len(row["governance_gaps"])})
    return tuple(out)


def state_counts() -> dict:
    counts: dict = {}
    for m in inventory():
        counts[m["state"]] = counts.get(m["state"], 0) + 1
    return counts


def sorted_inventory() -> list:
    """Validated models first, then experimental; stable within a state."""
    rank = {s: i for i, s in enumerate(STATE_ORDER)}
    return sorted(inventory(), key=lambda m: rank.get(m["state"], len(rank)))


# ---------------------------------------------------------------------------------------------------------------
# Result files

def edge_loss_holdout() -> dict:
    """Marsh-edge loss, whole-basin hold-out (P2): MAE of M0, M1, M2 on the held-out basins and pooled, 90% interval coverage."""
    src = "results/p2_basin_holdout/per_basin.csv and pooled.csv"
    per, why = _read_csv("results/p2_basin_holdout/per_basin.csv")
    pooled, why2 = _read_csv("results/p2_basin_holdout/pooled.csv")
    if per is None or pooled is None:
        return _missing(why or why2, src)
    need = {"basin", "tested", "cells", "heavy", "MAE_M0", "MAE_M1", "MAE_M2", "coverage_90"}
    if not need <= set(per.columns) or not {"MAE_M0", "MAE_M1", "MAE_M2", "cells", "coverage_90"} <= set(pooled.columns):
        return _missing("expected columns are missing", src)
    held = per[per["tested"].astype(str).str.lower() == "true"]
    rows = [{"basin": str(r["basin"]), "cells": int(r["cells"]), "heavy": int(r["heavy"]), "MAE_M0": float(r["MAE_M0"]),
             "MAE_M1": float(r["MAE_M1"]), "MAE_M2": float(r["MAE_M2"]), "coverage_90": float(r["coverage_90"])} for _, r in held.iterrows()]
    p = pooled.iloc[0]
    rows.append({"basin": "pooled", "cells": int(p["cells"]), "heavy": None, "MAE_M0": float(p["MAE_M0"]), "MAE_M1": float(p["MAE_M1"]),
                 "MAE_M2": float(p["MAE_M2"]), "coverage_90": float(p["coverage_90"])})
    return {"available": True, "rows": rows, "source": src, "unit": "m per year (mean absolute error)",
            "definitions": P2_MODEL_DEFINITIONS,
            "not_tested": [str(b) for b in per[per["tested"].astype(str).str.lower() != "true"]["basin"]],
            "scope": "Louisiana basins, 2010 to 2015, one spill. Basins listed as not tested were used for training only.",
            "verdict_file": "results/p2_basin_holdout/verdict.txt"}


def pah_holdout() -> dict:
    """Soil PAH-sum decline, whole stations held out: MAE (ln units) of M0 and M1, the difference and its 90% interval."""
    src = "results/pah_decline/summary.csv"
    df, why = _read_csv(src)
    if df is None:
        return _missing(why, src)
    need = {"outcome", "n_heldout_stations", "MAE_M0", "MAE_M1", "diff_M1_minus_M0", "diff_lo90", "diff_hi90", "pi90_coverage"}
    if not need <= set(df.columns):
        return _missing("expected columns are missing", src)
    hit = df[df["outcome"] == "PAH sum"]
    if hit.empty:
        return _missing("no 'PAH sum' row", src)
    r = hit.iloc[0]
    return {"available": True, "source": src, "unit": "ln units (mean absolute error)",
            "heldout_stations": int(r["n_heldout_stations"]), "MAE_M0": float(r["MAE_M0"]), "MAE_M1": float(r["MAE_M1"]),
            "diff": float(r["diff_M1_minus_M0"]), "diff_lo90": float(r["diff_lo90"]), "diff_hi90": float(r["diff_hi90"]),
            "pi90_coverage": float(r["pi90_coverage"]),
            "scope": "Deepwater Horizon marsh soil, 2011 to 2013, one spill. M0 is the no-change baseline."}


_F5_PATTERNS = {"prior": r"^\s*prior\s+([0-9.]+)", "empirical": r"^\s*empirical k\s+([0-9.]+)", "calibrated": r"^\s*calibrated\s+([0-9.]+)"}


def f5_comparison() -> dict:
    """F5 process model against the empirical PAH decline curve, from the numbers printed in results/f5_process/summary.txt."""
    src = "results/f5_process/summary.txt"
    try:
        text = (ROOT / src).read_text(encoding="utf-8")
    except OSError as exc:
        return _missing(f"{src} could not be read ({type(exc).__name__})", src)
    vals = {}
    for name, pat in _F5_PATTERNS.items():
        m = re.search(pat, text, flags=re.M)
        if not m:
            return _missing(f"could not find the '{name}' value", src)
        vals[name] = float(m.group(1))
    stations = re.search(r"stations\s+(\d+),\s*cells\s+(\d+)", text)
    gate_failed = "GATE: FAIL" in text
    return {"available": True, "source": src, "unit": "ln relative PAH (mean absolute error), held-out stations", **vals,
            "stations": int(stations.group(1)) if stations else None, "cells": int(stations.group(2)) if stations else None,
            "gate_failed": gate_failed, "beats_empirical": vals["calibrated"] < vals["empirical"]}


def _gate_number(description: str, pattern: str):
    m = re.search(pattern, description)
    return float(m.group(1)) if m else None


def bias_gates() -> dict:
    """Heavy-cell bias against the +/-0.25 m/yr gate, read from the registry gate descriptions (R3 and D32). Values the registry
    does not state in that wording come back as None and are shown as unavailable."""
    rows = []
    for m in inventory():
        for g in m["gates"]:
            if g["gate_id"] in ("R3-heavy-bias", "D32-heavy-bias"):
                desc = g.get("description", "")
                rows.append({"gate_id": g["gate_id"], "model_id": m["model_id"], "passed": bool(g.get("passed")),
                             "observed": _gate_number(desc, r"observed pooled ([+-]?\d+(?:\.\d+)?)"),
                             "limit": _gate_number(desc, r"\+/-(\d+(?:\.\d+)?)"), "description": desc, "source": g.get("source", "")})
    if not rows or any(r["observed"] is None or r["limit"] is None for r in rows):
        return _missing("bias gate values are not stated in the registry gate descriptions", "models/registry.json")
    return {"available": True, "rows": rows, "unit": "m per year", "source": "models/registry.json (gate descriptions)"}


# ---------------------------------------------------------------------------------------------------------------
# Edge-loss leave-one-basin-out predicted vs observed (V5.3)

SCATTER_MAX_POINTS = 4000
SCATTER_SOURCE = "data/demo/p5_sites.csv (columns lobo_pred and observed_rate; built by scripts/build_p5_demo.py)"
SCATTER_CAPTION = ("Each point is one in-scope marsh-edge cell. The prediction is leave-one-basin-out (trained on the other two basins): "
                   "no cell was predicted by a model that saw its own basin. Unit: m/yr of edge loss, 2010 to 2015. Scope: one spill, "
                   "northern Gulf salt marsh. Terrebonne is out-of-sample here but was not a P2 gate basin (too few heavily oiled cells). "
                   "The deployed model (models/p5_edge_loss_v1.json) is an all-cells refit and is NOT what is plotted. This chart is a "
                   "descriptive check of the hold-out predictions; it is not a new validation and does not change the model's registry state.")


def edge_loss_scatter(path: str = "data/demo/p5_sites.csv") -> dict:
    """Leave-one-basin-out M1 prediction (lobo_pred) against observed_rate, for rows where both are present. Reads only those columns
    (no other prediction column). MAE and n use every such row; `points` is a deterministic downsample for plotting only."""
    df, why = _read_csv(path)
    if df is None:
        return _missing(why, path)
    need = {"basin", "observed_rate", "lobo_pred"}
    if not need <= set(df.columns):
        return _missing("expected columns are missing", path)
    d = df[["basin", "observed_rate", "lobo_pred"]].copy()
    d["observed_rate"] = pd.to_numeric(d["observed_rate"], errors="coerce")
    d["lobo_pred"] = pd.to_numeric(d["lobo_pred"], errors="coerce")
    d = d.dropna(subset=["observed_rate", "lobo_pred"]).reset_index(drop=True)
    if d.empty:
        return _missing("no rows with both a prediction and an observation", path)
    d["abs_error"] = (d["lobo_pred"] - d["observed_rate"]).abs()
    nz = d[d["observed_rate"] != 0]
    pct = (nz["abs_error"] / nz["observed_rate"].abs() * 100.0) if len(nz) else None
    per = [{"basin": str(b), "n": int(len(g)), "MAE": float(g["abs_error"].mean())} for b, g in d.groupby("basin", sort=True)]
    pts = d if len(d) <= SCATTER_MAX_POINTS else d.sample(n=SCATTER_MAX_POINTS, random_state=0)
    lo = min(0.0, float(d[["observed_rate", "lobo_pred"]].min().min()))
    hi = float(d[["observed_rate", "lobo_pred"]].max().max())
    return {"available": True, "source": SCATTER_SOURCE, "unit": "m per year", "n": int(len(d)), "MAE": float(d["abs_error"].mean()),
            "n_nonzero_observed": int(len(nz)), "MAPE_pct": None if pct is None else float(pct.mean()),
            "per_basin": per, "points": pts[["basin", "observed_rate", "lobo_pred"]].reset_index(drop=True),
            "n_plotted": int(len(pts)), "axis_min": lo, "axis_max": hi, "caption": SCATTER_CAPTION}


# ---------------------------------------------------------------------------------------------------------------
# V6 process v3 and ML / GP benchmarks (Sessions 4 to 6). Read-only: these readers never change a registry state.

V6_FINDINGS_DOC = "docs/V6_ML_AND_PROCESS_FINDINGS.md"
V6_NOTE = ("Experimental benchmarks run on branch model_v6. They are diagnostics: none of the Session 4 to 6 models is in the model "
           "registry or the decision path, and none has been promoted. A gate shown as failed blocks owner review; 'candidate' would "
           "only mean eligible for owner review, never validated. After the V6.1 review the owner registered one Experiment C arm "
           "as the experimental card pah_hgbr_l1_mono_v1, outside the decision path.")
CANDIDATE = "candidate_for_owner_promotion_review"


def _verdict_counts(verdicts) -> dict:
    out: dict = {}
    for v in verdicts:
        v = str(v).replace("diagnostic:", "")
        out[v] = out.get(v, 0) + 1
    return out


def process_v3_gate() -> dict:
    """process_model_v3 (P_v3c_burial calibrated) against the fold-refitted empirical curve, F5 v3 ablation (Session 4)."""
    src = "results/f5_process_v3/ablation_cv.csv and models/process_model_v3.json"
    df, why = _read_csv("results/f5_process_v3/ablation_cv.csv")
    if df is None:
        return _missing(why, src)
    need = {"set", "model", "n_stations", "n_cells", "MAE", "bias", "diff_vs_B_emp_fold", "diff_lo90", "diff_hi90",
            "MAE_moderate", "MAE_heavy"}
    if not need <= set(df.columns):
        return _missing("expected columns are missing", src)
    try:
        card = json.loads((ROOT / "models/process_model_v3.json").read_text(encoding="utf-8"))
        gate_pass = bool(card["gate"]["gate_pass"])
        card_status = str(card.get("status", UNAVAILABLE))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return _missing(f"models/process_model_v3.json could not be read ({type(exc).__name__})", src)
    rows = []
    for s in ("core", "extended"):
        for m in ("B_emp_fold", "P_v3c_burial_calibrated"):
            hit = df[(df["set"] == s) & (df["model"] == m)]
            if hit.empty:
                return _missing(f"no {s} {m} row", src)
            r = hit.iloc[0]
            rows.append({"set": s, "model": m, "stations": int(r["n_stations"]), "cells": int(r["n_cells"]),
                         "MAE": float(r["MAE"]), "bias": float(r["bias"]), "diff": float(r["diff_vs_B_emp_fold"]),
                         "diff_lo90": float(r["diff_lo90"]), "diff_hi90": float(r["diff_hi90"]),
                         "MAE_moderate": float(r["MAE_moderate"]), "MAE_heavy": float(r["MAE_heavy"])})
    return {"available": True, "source": src, "rows": rows, "gate_pass": gate_pass, "card_status": card_status,
            "unit": "ln relative PAH sum (station-weighted mean absolute error), whole stations held out"}


def _ml_table(rel: str, need: set, keep: list) -> tuple:
    df, why = _read_csv(rel)
    if df is None:
        return None, why
    if not need <= set(df.columns):
        return None, "expected columns are missing"
    return df[[c for c in keep if c in df.columns]].copy(), ""


def ml_edge_loss() -> dict:
    """ML-T1 marsh-edge loss, leave-one-basin-out leaderboard (Session 5)."""
    rel = "results/ml_benchmarks/edge_loss_leaderboard.csv"
    keep = ["rank_pooled_mae", "model", "family", "mae_pooled_3basin", "mae_gated_pooled", "heavy_bias", "pooled_diff_hi90",
            "cross_conformal_coverage", "cross_conformal_winkler", "verdict"]
    df, why = _ml_table(rel, {"model", "mae_pooled_3basin", "mae_gated_pooled", "heavy_bias", "cross_conformal_coverage",
                              "cross_conformal_winkler", "verdict"}, keep)
    if df is None:
        return _missing(why, rel)
    df = df.sort_values("mae_pooled_3basin", kind="stable").reset_index(drop=True)
    ref = df[df["model"] == "OLS_M1"]
    return {"available": True, "source": rel, "table": df, "unit": "m per year (mean absolute error)",
            "reference": "OLS_M1 (edge_loss_v1 refitted per held-out basin)",
            "reference_mae": float(ref["mae_pooled_3basin"].iloc[0]) if len(ref) else None,
            "verdicts": _verdict_counts(df["verdict"]), "candidates": df.loc[df["verdict"] == CANDIDATE, "model"].tolist()}


def ml_pah() -> dict:
    """ML-T2 soil PAH leaderboard on the F5 v3 core (gated) and extended (diagnostic) sets, plus the per-state diagnostic (Session 6)."""
    rel = "results/ml_benchmarks/pah_hybrid_leaderboard.csv"
    keep = ["set", "rank_MAE", "model", "family", "MAE", "bias", "MAE_heavy", "bias_heavy", "MAE_moderate", "bias_moderate",
            "diff_vs_B_emp_fold", "diff_lo90", "diff_hi90", "folds_better", "cross_conformal_coverage", "cross_conformal_winkler",
            "native_coverage", "native_winkler", "verdict"]
    df, why = _ml_table(rel, {"set", "model", "MAE", "bias", "MAE_heavy", "MAE_moderate", "bias_moderate", "diff_hi90",
                              "cross_conformal_coverage", "cross_conformal_winkler", "verdict"}, keep)
    if df is None:
        return _missing(why, rel)
    core = df[df["set"] == "core"].sort_values("MAE", kind="stable").reset_index(drop=True)
    ext = df[df["set"] == "extended"].sort_values("MAE", kind="stable").reset_index(drop=True)
    if core.empty:
        return _missing("no core-set rows", rel)
    loso_rel = "results/ml_benchmarks/pah_loso_state_diagnostic.csv"
    loso, loso_why = _ml_table(loso_rel, {"model", "holdout", "MAE", "label"}, ["model", "holdout", "n_stations", "MAE", "bias", "label"])
    if loso is not None:
        loso = loso[loso["label"] == "diagnostic_only"].pivot_table(index="model", columns="holdout", values="MAE").reset_index()
        loso = loso.sort_values("pooled", kind="stable").reset_index(drop=True) if "pooled" in loso.columns else loso
    ref = core[core["model"] == "B_emp_fold"]
    return {"available": True, "source": rel, "core": core, "extended": ext, "unit": "ln relative PAH sum (station-weighted MAE)",
            "reference_mae": float(ref["MAE"].iloc[0]) if len(ref) else None, "verdicts": _verdict_counts(core["verdict"]),
            "candidates": core.loc[core["verdict"] == CANDIDATE, "model"].tolist(),
            "loso": loso, "loso_source": loso_rel, "loso_reason": loso_why}


def ml_beach() -> dict:
    """ML-T3 sand-beach persistence, leave-one-state-out pooled Integrated Brier Score (Session 5)."""
    rel = "results/ml_benchmarks/beach_loso_diagnostic.csv"
    df, why = _ml_table(rel, {"model", "holdout", "ibs", "diagnostic_verdict"},
                        ["model", "holdout", "ibs", "abs_diff_365_pp", "diagnostic_verdict"])
    if df is None:
        return _missing(why, rel)
    pooled = df[df["holdout"] == "pooled"].drop(columns=["holdout"]).sort_values("ibs", kind="stable").reset_index(drop=True)
    if pooled.empty:
        return _missing("no pooled rows", rel)
    base = pooled[pooled["model"] == "Baseline_Turnbull_4cat"]
    return {"available": True, "source": rel, "table": pooled, "unit": "Integrated Brier Score (lower is better)",
            "baseline_ibs": float(base["ibs"].iloc[0]) if len(base) else None,
            "baseline_best": bool(len(base)) and pooled["model"].iloc[0] == "Baseline_Turnbull_4cat"}


# ---------------------------------------------------------------------------------------------------------------
# V6.1 refinement study (pre-specified diagnostics A, B, C). Read-only.

V61_RESULTS_DOC = "docs/V6_1_REFINEMENT_RESULTS.md"
V61_SOURCE = "results/v6_1_refinements/v6_1_refinements.json"
V61_CARD_ID = "pah_hgbr_l1_mono_v1"
_V61_A_MODELS = ("B_emp_fold", "P_v3c_burial_calibrated", "P_v4_class_geometry", "P_v4_band_only")
_V61_B_MODELS = ("OLS_M1", "Spline_GAM_L1", "Convex_Stack", "Stack_BlockCV_9", "Stack_LOTBO_9")
_V61_C_MODELS = ("B_emp_fold", "HGBR_L1_Mono", "HGBR_L1_Mono_ClassMean", "Hybrid_Pv3_Plus_HGBR_Mono_ClassMean")
_V61_PAH_KEYS = ("MAE", "bias", "MAE_heavy", "bias_heavy", "MAE_moderate", "bias_moderate", "diff_hi90", "folds_better",
                 "cross_conformal_winkler", "verdict")
_V61_EDGE_KEYS = ("mae_pooled_3basin", "heavy_bias", "pooled_diff_hi90", "cross_conformal_coverage", "cross_conformal_winkler",
                  "verdict")


def _v61_rows(block: dict, models: tuple, keys: tuple) -> list:
    rows = []
    for m in models:
        r = block.get(m)
        if r is None:
            continue
        rows.append({"model": m, **{k: r.get(k) for k in keys}})
    return rows


def v6_1_refinements() -> dict:
    """Experiments A (class geometry, process), B (leave-one-training-basin-out stack, ML-T1) and C (class-bias-centred
    monotone boosting, ML-T2) from the committed V6.1 summary, plus the registry state of the one registered card."""
    try:
        j = json.loads((ROOT / V61_SOURCE).read_text(encoding="utf-8"))
        e = j["experiments"]
        a, b, c = e["A"], e["B"], e["C"]
        out = {"available": True, "source": V61_SOURCE, "doc": V61_RESULTS_DOC, "status": str(j.get("status", "")),
               "A": {"primary": a["primary"], "verdict": a["verdict"], "H_A_holds": bool(a["H_A_holds"]),
                     "gates": dict(a["gates"]), "rows": _v61_rows(a["core"], _V61_A_MODELS, _V61_PAH_KEYS)},
               "B": {"primary": b["primary"], "verdict": b["rows"][b["primary"]]["verdict"], "H_B_supported": bool(b["H_B_supported"]),
                     "bootstrap": dict(b["lotbo_vs_blockcv9_block_bootstrap"]),
                     "rows": _v61_rows(b["rows"], _V61_B_MODELS, _V61_EDGE_KEYS)},
               "C": {"primary": c["primary"] if isinstance(c["primary"], str) else list(c["primary"])[0],
                     "hypotheses": {k: dict(v) for k, v in c["hypotheses"].items()},
                     "rows": _v61_rows(c["core"], _V61_C_MODELS, _V61_PAH_KEYS),
                     "extended": _v61_rows(c["extended"], ("B_emp_fold", "HGBR_L1_Mono_ClassMean"), _V61_PAH_KEYS)}}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        return _missing(f"{V61_SOURCE} could not be read ({type(exc).__name__})", V61_SOURCE)
    if not (out["A"]["rows"] and out["B"]["rows"] and out["C"]["rows"]):
        return _missing("expected V6.1 rows are missing", V61_SOURCE)
    card = next((m for m in inventory() if m["model_id"] == V61_CARD_ID), None)
    out["card"] = None if card is None else {"model_id": V61_CARD_ID, "state": card["state"], "card": card["card"],
                                             "failed_gates": list(card["failed_gates"])}
    return out
