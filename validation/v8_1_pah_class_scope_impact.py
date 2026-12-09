"""V8.1 W81-1: impact of the class-specific PAH scope rule on the 45,404 mapped Louisiana cells.

Re-runs the V7.5 batch cell assessment (validation/v7_5_batch_applicability.assess_cell, unchanged) with the corrected
applicability rule, and compares the pah_decline_v1 status with the frozen V8 output (results/v7_5_batch/, read only).
Writes results/v8_1_audit/pah_class_scope_impact.json. Labels only; no model value is computed or changed.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))

import v7_5_batch_applicability as B  # noqa: E402

from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402

OUT = ROOT / "results/v8_1_audit"


def _nearest(cells: pd.DataFrame, sites: pd.DataFrame) -> dict:
    """Distance (km) from each cell still validated for a class-specific half-life to the nearest station of its class.
    Information for the audit: the class box is necessary, not sufficient."""
    import numpy as np
    st = pd.read_csv(ROOT / "results/pah_decline/station_campaign.csv").groupby("station").first()
    m = cells.merge(sites[["cell", "lat", "lon", "max_oiling"]], on="cell")
    m["cls"] = m["max_oiling"].map(lambda v: A.PAH_CLASS_KEY.get(str(v).strip().lower()))
    m = m[(m["pah_decline_v1"] == A.VALIDATED) & m["cls"].notna()]
    out = {}
    for cls, g in m.groupby("cls"):
        s = st[st.oil_class == cls]
        la1, lo1 = np.radians(g.lat.values)[:, None], np.radians(g.lon.values)[:, None]
        la2, lo2 = np.radians(s.lat.values)[None, :], np.radians(s.lon.values)[None, :]
        a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
        d = (2 * 6371.0 * np.arcsin(np.sqrt(a))).min(axis=1)
        out[cls] = {"cells": int(len(g)), "median": round(float(np.median(d)), 2),
                    "p95": round(float(np.percentile(d, 95)), 2), "max": round(float(d.max()), 2)}
    return out


def main() -> dict:
    sites = se.load_sites()
    states = {m: A._registry_state(m) for m in B.MODELS}
    cells = pd.DataFrame([B.assess_cell(r, states) for r in sites.to_dict("records")])
    v8 = json.loads((ROOT / "results/v7_5_batch/summary.json").read_text(encoding="utf-8"))
    now = cells["pah_decline_v1"].value_counts().to_dict()
    moved = cells[(cells["pah_decline_v1"] == A.EXTRAPOLATION)
                  & cells["pah_decline_v1_reason"].str.contains("SCAT-class stations", regex=False)]
    out = {
        "rule": "class-specific PAH half-life in scope only inside the bounding box of the stations of its own SCAT class",
        "cells": int(len(cells)),
        "pah_decline_v1_status_v8": v8["applicability_counts"]["pah_decline_v1"],
        "pah_decline_v1_status_v8_1": {k: int(v) for k, v in sorted(now.items())},
        "moved_to_extrapolation_by_class_rule": int(len(moved)),
        "moved_by_basin": {k: int(v) for k, v in moved["basin"].value_counts().sort_index().items()},
        "moved_by_oiling_reason_class": {k: int(v) for k, v in moved["pah_decline_v1_reason"].str.extract(
            r"^the '([a-z_]+)'")[0].value_counts().sort_index().items()},
        "nearest_same_class_station_km_for_validated_cells": _nearest(cells, sites),
        "edge_loss_v1_status_v8_1": {k: int(v) for k, v in sorted(cells["edge_loss_v1"].value_counts().items())},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "pah_class_scope_impact.json"
    p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    (OUT / "SHA256SUMS.txt").write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  pah_class_scope_impact.json\n",
                                        encoding="utf-8")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
