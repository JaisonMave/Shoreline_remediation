"""V7.5-2: bounded regional batch applicability over every mapped Louisiana NAIP cell (no new predictions).

For each of the 45,404 cells in data/demo/p5_sites.csv the unified applicability interface is asked about the two
validated models (edge_loss_v1, pah_decline_v1). Nothing is predicted or filled: a cell whose habitat or inputs are
missing abstains, a cell outside the validated scope is an extrapolation, and the reason is kept. Outputs are
aggregated to the units chosen in docs/V7_5_SPATIAL_UNITS.md (basin, cell_2km block); the per-cell table is
reproducible from this script and is not committed.

Habitat: ESI 10A -> salt_marsh, 3A/6A -> sand_beach, 10D -> mangrove (ESI class only; the habitat table maps 10D to
mangrove/scrub-shrub), anything else -> not established. A cell whose status is `not_salt_marsh` is treated as habitat not
established (imagery and ESI disagree), so it abstains rather than being forced into salt marsh.

Run: python validation/v7_5_batch_applicability.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import applicability as A  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402

OUT = ROOT / "results/v7_5_batch"
MODELS = ("edge_loss_v1", "pah_decline_v1")
HABITAT_OF_ESI = {"10A": "salt_marsh", "3A": "sand_beach", "6A": "sand_beach", "10D": "mangrove"}
INPUTS = ("water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate")


def habitat_of(row) -> str | None:
    if row["status"] == "not_salt_marsh":
        return None
    return HABITAT_OF_ESI.get(str(row["esi_main"]))


def assess_cell(row, states: dict) -> dict:
    hab = habitat_of(row)
    extra = [] if row["status"] == "in_scope" else [se.STATUS_TEXT.get(row["status"], row["status"])]
    inputs = {k: row[k] for k in INPUTS}
    oiling = row["max_oiling"] if isinstance(row["max_oiling"], str) and row["max_oiling"] else None
    inputs["oiling_class"] = oiling
    out = {"cell": row["cell"], "basin": row["basin"], "cell_2km": row["cell_2km"], "status": row["status"],
           "habitat_class": hab or "not_established"}
    for m in MODELS:
        a = A.assess(m, habitat_class=hab, lat=row["lat"], lon=row["lon"], inputs=inputs,
                     extra_reasons=extra if m == "edge_loss_v1" else [], registry_state=states[m],
                     site_confirmed=row["status"] == "in_scope")   # V8.1: mapped in-scope cell (status from the cell table)
        out[m] = a.status
        out[m + "_reason"] = (a.abstain_reasons or a.reasons or [""])[0]
    return out


def main() -> dict:
    sites = se.load_sites()
    states = {m: A._registry_state(m) for m in MODELS}
    cells = pd.DataFrame([assess_cell(r, states) for r in sites.to_dict("records")])
    OUT.mkdir(parents=True, exist_ok=True)

    by_basin = (cells.melt(id_vars=["basin"], value_vars=list(MODELS), var_name="model_id", value_name="applicability")
                .groupby(["model_id", "basin", "applicability"]).size().rename("n_cells").reset_index())
    by_basin.to_csv(OUT / "by_basin.csv", index=False)

    blocks = []
    for (basin, block), g in cells.groupby(["basin", "cell_2km"]):
        row = {"basin": basin, "cell_2km": block, "n_cells": len(g)}
        for m in MODELS:
            c = Counter(g[m])
            for s in A.STATUSES:
                row[f"{m}__{s}"] = c.get(s, 0)
        blocks.append(row)
    blocks = pd.DataFrame(blocks).sort_values(["basin", "cell_2km"])
    blocks.to_csv(OUT / "by_block.csv", index=False)

    reasons = (cells.melt(id_vars=[], value_vars=[m + "_reason" for m in MODELS], var_name="model_id", value_name="reason")
               .assign(model_id=lambda d: d.model_id.str.replace("_reason", "", regex=False))
               .query("reason != ''").groupby(["model_id", "reason"]).size().rename("n_cells").reset_index()
               .sort_values(["model_id", "n_cells"], ascending=[True, False]))
    reasons.to_csv(OUT / "reasons.csv", index=False)

    summary = {
        "source": "data/demo/p5_sites.csv",
        "source_sha256": hashlib.sha256((ROOT / "data/demo/p5_sites.csv").read_bytes()).hexdigest(),
        "n_cells": int(len(cells)), "n_blocks": int(cells.cell_2km.nunique()), "registry_states": states,
        "habitat_class_counts": cells.habitat_class.value_counts().to_dict(),
        "applicability_counts": {m: cells[m].value_counts().to_dict() for m in MODELS},
        "note": ("Applicability only: no prediction is made or stored. Cells outside Louisiana are not in this table and are "
                 "not covered; absence from the map is not evidence of anything."),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    sums = "".join(f"{hashlib.sha256((OUT / f).read_bytes()).hexdigest()}  {f}\n"
                   for f in ("by_basin.csv", "by_block.csv", "reasons.csv", "summary.json"))
    (OUT / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
