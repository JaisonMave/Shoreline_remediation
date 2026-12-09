"""V7.5-5: data-gap and field-verification priorities from the batch applicability (no new predictions).

Each mapped Louisiana cell's edge_loss_v1 applicability reason (validation/v7_5_batch_applicability.py) is turned into
the action that would change it:

  acquire_inputs       abstains because an essential input is missing (e.g. no pre-spill Landsat trend)
  verify_habitat       abstains because habitat is not established (imagery and ESI disagree)
  recheck_imagery      extrapolation because imagery failed quality checks or 2010 aerial and Landsat disagree
  outside_model_domain not a marsh edge in 2010 or active river delta: no data action makes the model apply
  none                 validated in scope

Blocks are listed per action by the number of affected cells. That order is a display convention (a count), not a
value-of-information ranking: no validated loss function or decision cost exists to compute one.

Run: python validation/v7_5_priorities.py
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

OUT = ROOT / "results/v7_5_priorities"
ORDER_NOTE = ("Order within an action = number of affected cells (display convention); not a value-of-information "
              "ranking and not an operational prescription.")
RECHECK = {"image_quality", "measurement_disagreement"}
NO_ACTION = {"not_edge_2010", "river_delta"}


def action_of(status: str, applicability: str, reason: str) -> str:
    if applicability == A.VALIDATED:
        return "none"
    if status in NO_ACTION:
        return "outside_model_domain"
    if applicability == A.ABSTAIN and reason.startswith("habitat not established"):
        return "verify_habitat"
    if applicability == A.ABSTAIN and reason.startswith("missing or invalid essential input"):
        return "acquire_inputs"
    if applicability == A.EXTRAPOLATION and status in RECHECK:
        return "recheck_imagery"
    return "other"


def main() -> dict:
    sites = se.load_sites()
    states = {m: A._registry_state(m) for m in B.MODELS}
    cells = pd.DataFrame([B.assess_cell(r, states) for r in sites.to_dict("records")])
    cells["action"] = [action_of(s, a, r) for s, a, r in zip(cells.status, cells.edge_loss_v1, cells.edge_loss_v1_reason)]
    OUT.mkdir(parents=True, exist_ok=True)
    by_block = (cells[cells.action.isin(["acquire_inputs", "verify_habitat", "recheck_imagery"])]
                .groupby(["action", "basin", "cell_2km"]).size().rename("n_cells").reset_index()
                .sort_values(["action", "n_cells", "cell_2km"], ascending=[True, False, True]))
    by_block.to_csv(OUT / "priorities_by_block.csv", index=False)
    counts = cells.groupby(["action", "status"]).size().rename("n_cells").reset_index()
    counts.to_csv(OUT / "action_by_status.csv", index=False)
    summary = {"n_cells": int(len(cells)), "action_counts": cells.action.value_counts().to_dict(),
               "top_blocks": {a: g.head(5)[["cell_2km", "basin", "n_cells"]].to_dict("records")
                              for a, g in by_block.groupby("action")},
               "order_note": ORDER_NOTE,
               "value_of_information": "not computed: no validated loss function or decision cost exists"}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    files = ("priorities_by_block.csv", "action_by_status.csv", "summary.json")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256((OUT / f).read_bytes()).hexdigest()}  {f}\n"
                                                for f in files), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
