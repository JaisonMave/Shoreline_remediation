"""V8.1 W81-8: data for the dashboard's "Research layers" tab (no Streamlit, no predictions).

Reads only committed, checksummed outputs:

- `results/v8_1_dashboard/` (validation/v8_1_dashboard_layers.py): applicability and monitoring-priority counts per
  2 km block under the V8.1 audit rules, and the tide stage at each Landsat scene time (NOAA CO-OPS).
- `results/v7_5_monitoring/` (V7.5 E-V75-3a): descriptive Landsat water-fraction and NDVI trends per cell.

What is deliberately absent: treatment rankings, treatment-effect estimates and cross-endpoint coupled predictions.
`DISCONNECTED` names them so the UI and the tests can state and check it.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import applicability as A
from . import trajectory_categories as TC

ROOT = Path(__file__).resolve().parents[2]
LAYERS = ROOT / "results/v8_1_dashboard"
MONITORING = ROOT / "results/v7_5_monitoring"
MODELS = ("edge_loss_v1", "pah_decline_v1")
MODEL_LABELS = {"edge_loss_v1": "Marsh-edge retreat (edge_loss_v1)", "pah_decline_v1": "Soil PAH decline (pah_decline_v1)"}
STATUS_LABELS = {
    A.VALIDATED: "Validated in scope",
    A.EXPERIMENTAL: "Experimental in scope",
    A.EXTRAPOLATION: "Extrapolation (number shown, not validated here)",
    A.ABSTAIN: "Abstain (no number: habitat or inputs missing)",
}
STATUS_RGB = {A.VALIDATED: (40, 184, 165), A.EXPERIMENTAL: (78, 155, 232), A.EXTRAPOLATION: (232, 176, 75),
              A.ABSTAIN: (120, 130, 145)}
ACTIONS = {
    "acquire_inputs": "Acquire missing model inputs",
    "verify_habitat": "Verify habitat (imagery and ESI disagree or habitat unknown)",
    "recheck_imagery": "Recheck imagery (quality or measurement disagreement)",
}
DISCONNECTED = ("treatment ranking", "treatment-effect prediction", "coupled cross-endpoint prediction")
DISCONNECTED_TEXT = ("Not shown here, by design: treatment rankings, treatment-effect predictions and coupled "
                     "cross-endpoint predictions. Treatment evidence stays below its frozen gates (M3/M4/M5), and "
                     "coupling is gated behind held-out validation.")


@lru_cache(maxsize=1)
def blocks() -> pd.DataFrame:
    """One row per 2 km block: centroid, cell counts per applicability status per model, and per priority action."""
    return pd.read_csv(LAYERS / "block_layers.csv", dtype={"cell_2km": str})


@lru_cache(maxsize=1)
def summary() -> dict:
    return json.loads((LAYERS / "summary.json").read_text(encoding="utf-8"))


def dominant_status(model_id: str) -> pd.DataFrame:
    """Blocks with the status covering most of their cells for `model_id` (ties: the more cautious status wins)."""
    if model_id not in MODELS:
        raise ValueError(f"unknown model {model_id!r}")
    b = blocks()
    cautious_first = (A.ABSTAIN, A.EXTRAPOLATION, A.EXPERIMENTAL, A.VALIDATED)
    cols = [f"{model_id}__{s}" for s in cautious_first]
    counts = b[cols].to_numpy()
    idx = counts.argmax(axis=1)                    # argmax returns the first maximum: the most cautious on a tie
    out = b[["basin", "cell_2km", "lat", "lon", "n_cells"]].copy()
    out["status"] = [cautious_first[i] for i in idx]
    out["share"] = (counts.max(axis=1) / b["n_cells"]).round(3)
    out["status_label"] = out["status"].map(STATUS_LABELS)
    out["color"] = [list(STATUS_RGB[s]) + [210] for s in out["status"]]
    return out


def status_totals(model_id: str) -> pd.DataFrame:
    tot = summary()["applicability_counts"][model_id]
    rows = [{"Applicability": STATUS_LABELS[s], "Cells": int(tot.get(s, 0)),
             "What is shown": "no number" if s == A.ABSTAIN else TC.label(TC.category_of_applicability(s))}
            for s in A.STATUSES]
    return pd.DataFrame(rows)


def priority_blocks(action: str, top: int = 15) -> pd.DataFrame:
    """Blocks with the most cells needing `action`. The order is a display convention (cell count), not a ranking."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}")
    col = f"action__{action}"
    b = blocks()
    d = b[b[col] > 0][["basin", "cell_2km", "lat", "lon", col, "n_cells"]].rename(columns={col: "cells_needing_action"})
    return d.sort_values(["cells_needing_action", "cell_2km"], ascending=[False, True]).head(top).reset_index(drop=True)


def trajectory_categories() -> pd.DataFrame:
    rows = [{"Category": c, "Meaning": TC.label(c)} for c in TC.CATEGORIES]
    rows.append({"Category": "abstain", "Meaning": "No number is shown: habitat or essential inputs are missing"})
    return pd.DataFrame(rows)


@lru_cache(maxsize=1)
def monitoring_by_block() -> pd.DataFrame:
    """Descriptive Landsat trends (V7.5) per monitored block, joined with the scene tide-stage check (V8.1)."""
    t = pd.read_csv(MONITORING / "cell_trends.csv", dtype={"block": str})
    agg = (t.groupby(["block", "basin"]).agg(cells=("cell", "size"), years=("n_years", "median"),
                                             water_trend=("water_fraction_trend_per_yr", "median"),
                                             ndvi_trend=("ndvi_trend_per_yr", "median")).reset_index())
    tide = pd.read_csv(LAYERS / "tide_stage_by_block.csv", dtype={"block": str})
    out = agg.merge(tide[["block", "station_name", "station_km", "n_with_tide", "median_level_m", "trend_m_per_yr",
                          "spearman_rho_year", "spearman_p"]], on="block", how="left")
    return out.round({"water_trend": 4, "ndvi_trend": 4})


@lru_cache(maxsize=1)
def monitoring_summary() -> dict:
    return json.loads((MONITORING / "summary.json").read_text(encoding="utf-8"))


def scene_tide() -> pd.DataFrame:
    return pd.read_csv(LAYERS / "scene_tide_stage.csv", dtype={"block": str})


def data_availability() -> pd.DataFrame:
    """What is missing, and where, from the committed layers (counts of cells)."""
    s = summary()
    acts = s["action_counts"]
    mon = monitoring_summary()
    km = pd.read_csv(LAYERS / "tide_stage_by_block.csv")["station_km"]
    return pd.DataFrame([
        {"Item": "Mapped Louisiana marsh cells", "Count": s["n_cells"], "Note": f"{s['n_blocks']} blocks of 2 km"},
        {"Item": "Cells missing an essential edge-loss input", "Count": acts.get("acquire_inputs", 0),
         "Note": "abstain until the input is acquired"},
        {"Item": "Cells whose habitat is not established", "Count": acts.get("verify_habitat", 0),
         "Note": "abstain for both models"},
        {"Item": "Cells with imagery flags", "Count": acts.get("recheck_imagery", 0), "Note": "extrapolation"},
        {"Item": "Cells outside the edge-loss model domain", "Count": acts.get("outside_model_domain", 0),
         "Note": "not a 2010 edge cell, or river delta"},
        {"Item": "Cells with Landsat monitoring trends", "Count": mon["n_cells_in_blocks"],
         "Note": "6 pilot blocks; descriptive; tide not controlled"},
        {"Item": "Landsat scenes with a CO-OPS tide level", "Count": s["tide"]["n_with_tide"],
         "Note": (f"of {s['tide']['n_scenes']} scenes; nearest gauge with data "
                  f"{km.min():.0f}–{km.max():.0f} km from the block")},
    ])
