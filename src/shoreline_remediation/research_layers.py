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


# V8.2 WP04: map filters and coordinate lookup (pure functions; presentation in ui_research_layers).
BLOCK_HALF_DIAGONAL_KM = 1.42      # a 2 km block's centre-to-corner distance


def filter_blocks(d: pd.DataFrame, statuses=None, basins=None) -> pd.DataFrame:
    """Rows of `d` whose status and basin are in the given selections (None keeps all; an empty selection keeps none)."""
    keep = pd.Series(True, index=d.index)
    if statuses is not None:
        keep &= d["status"].isin(list(statuses))
    if basins is not None:
        keep &= d["basin"].isin(list(basins))
    return d[keep]


def _km(lat1, lon1, lat2, lon2):
    import numpy as np
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(a))


def _utm15n(lat: float, lon: float) -> tuple[float, float]:
    """WGS84 UTM zone 15N (EPSG:32615) easting/northing in metres (Krueger series; no pyproj runtime dependency).

    The 2 km blocks of the mapped cells are defined on this grid (scripts/build_edge_cells.py: cell_2km =
    floor(x/2000)_floor(y/2000)), so containment is decided on that grid, not by distance to a block centroid.
    """
    import math
    a, f, k0, lon0 = 6378137.0, 1 / 298.257223563, 0.9996, math.radians(-93.0)
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    alpha = (n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16, 13 * n ** 2 / 48 - 3 * n ** 3 / 5, 61 * n ** 3 / 240)
    e = math.sqrt(f * (2 - f))
    phi, dl = math.radians(lat), math.radians(lon) - lon0
    t = math.sinh(math.atanh(math.sin(phi)) - e * math.atanh(e * math.sin(phi)))
    xi = math.atan2(t, math.cos(dl))
    eta = math.atanh(math.sin(dl) / math.sqrt(1 + t * t))
    xs = xi + sum(alpha[j] * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta) for j in range(3))
    es = eta + sum(alpha[j] * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta) for j in range(3))
    return 500000.0 + k0 * A * es, k0 * A * xs


def block_id_of(lat: float, lon: float) -> str:
    """cell_2km id of the 2 km square (UTM 15N grid) that contains the coordinate."""
    import math
    x, y = _utm15n(lat, lon)
    return f"{math.floor(x / 2000)}_{math.floor(y / 2000)}"


def locate(lat: float, lon: float, model_id: str) -> dict:
    """The mapped block containing a coordinate, if any, and its dominant status for `model_id`.

    Containment is decided by the block's own 2 km square on the UTM 15N grid: a point outside every mapped square is
    reported as "not mapped" (no status), never given the nearest block's status. A point inside a block gets the
    block's dominant cell status, which is a screening summary, not the status of that exact point: the Remediation
    Advisor computes the point's own status from its inputs.
    """
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("latitude must be in [-90, 90] and longitude in [-180, 180]")
    d = dominant_status(model_id)
    km = _km(lat, lon, d["lat"].to_numpy(), d["lon"].to_numpy())
    bid = block_id_of(lat, lon)
    hit = d.index[d["cell_2km"].astype(str) == bid]
    contained = len(hit) > 0
    i = int(d.index.get_loc(hit[0])) if contained else int(km.argmin())
    row = d.iloc[i]
    nearest = {"cell_2km": row["cell_2km"], "basin": row["basin"], "km": round(float(km[i]), 2)}
    if not contained:
        j = int(km.argmin())
        nearest = {"cell_2km": d.iloc[j]["cell_2km"], "basin": d.iloc[j]["basin"], "km": round(float(km[j]), 2)}
        return {"mapped": False, "status": None, "nearest": nearest,
                "message": f"Not in a mapped Louisiana block (nearest block centre {nearest['km']:.1f} km away). No "
                           "applicability status is inferred from proximity; open the Remediation Advisor with this "
                           "point's own inputs."}
    return {"mapped": True, "status": row["status"], "status_label": row["status_label"], "share": float(row["share"]),
            "nearest": nearest,
            "message": f"Inside block {row['cell_2km']} ({row['basin']}): {row['status_label']} for "
                       f"{row['share']:.0%} of its {int(row['n_cells'])} cells. Block summary, not this exact point."}


# V8.2 WP11: tide-controlled comparison (E-V82-11a, protocol committed in 83e14e7 before the comparison was run).
TIDE_CONTROL = ROOT / "results/v8_2_tide"


@lru_cache(maxsize=1)
def tide_control_summary() -> dict:
    return json.loads((TIDE_CONTROL / "summary.json").read_text(encoding="utf-8"))


def tide_control_by_block() -> pd.DataFrame:
    """Per block: median cell trend for the original indicator (C0) and the selected control (C1, scenes within
    +/-0.15 m of the block's median scene tide), cells kept, scenes kept, and the share of cells whose trend sign changed."""
    b = pd.read_csv(TIDE_CONTROL / "block_summary.csv", dtype={"block": str})
    r = pd.read_csv(TIDE_CONTROL / "retention.csv", dtype={"block": str})
    p = pd.read_csv(TIDE_CONTROL / "paired_change.csv", dtype={"block": str})
    t = pd.read_csv(TIDE_CONTROL / "tide_effect.csv", dtype={"block": str})
    out = b[b.control == "C0"][["block", "n_cells", "median_trend"]].rename(columns={"n_cells": "cells_c0", "median_trend": "trend_c0"})
    c1 = b[b.control == "C1"][["block", "n_cells", "median_trend", "ci90_lo", "ci90_hi"]].rename(
        columns={"n_cells": "cells_c1", "median_trend": "trend_c1", "ci90_lo": "c1_ci90_lo", "ci90_hi": "c1_ci90_hi"})
    sc = r[r.control.isin(["C0", "C1"])].pivot(index="block", columns="control", values="scenes_selected").reset_index()
    sc.columns = ["block", "scenes_c0", "scenes_c1"]
    sign = p[p.control == "C1"][["block", "share_sign_change"]]
    out = out.merge(c1, on="block").merge(sc, on="block").merge(sign, on="block", how="left").merge(
        t[["block", "median_tide_coef", "share_pos_sig"]], on="block", how="left")
    return out
