"""V8.2 WP19: case-matrix verification. Runs the demonstration cases through run_decision() and checks governance
invariants on the report, the assessment record (WP16) and the monitoring checklist (WP10). Writes
results/v8_2_verification/case_matrix.csv. Software checks only; not scientific validation."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import assessment_report as AR  # noqa: E402
from src.shoreline_remediation import decision_pipeline as dp  # noqa: E402
from src.shoreline_remediation import monitoring_checklist as MC  # noqa: E402
from src.shoreline_remediation import research_layers as RL  # noqa: E402
from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402

OUT = ROOT / "results/v8_2_verification"


def cases():
    cell = se.load_sites().query("cell == '8018_32612'").iloc[0].to_dict()
    return {"bay_jimmy_marsh": (cell, {}),
            "rocky_bedrock": (Scenario(shoreline_type="bedrock", oil_category="heavy", oil_coverage=80.0, penetration_depth_cm=2.0), {}),
            "mangrove": (Scenario(shoreline_type="mangrove", oil_category="medium", oil_coverage=60.0), {"habitat": "mangrove"}),
            "unsupported_kelp": (Scenario(shoreline_type="kelp", oil_category="medium", oil_coverage=60.0), {}),
            "out_of_scope_chemical": (Scenario(shoreline_type="sand_beach"), {"contaminant": "chemical spill"})}


def check(name, inputs, kw) -> dict:
    rep = dp.run_decision(inputs, **kw)
    b = AR.build_bundle({"inputs": inputs, **kw}, rep)
    rows = MC.as_rows(rep)
    tier = str(rep.scope_tier)
    traj = b["trajectories"]
    n_traj = len(traj.get("series", traj.get("rows", []))) if isinstance(traj, dict) else len(traj or [])
    inv = {
        "never_validated_outside_dwh_marsh": name == "bay_jimmy_marsh" or tier != "validated",
        "abstains_or_no_options_when_unsupported": name not in ("unsupported_kelp", "out_of_scope_chemical")
            or not rep.options or bool(rep.abstentions),
        "natural_recovery_reference_present": name in ("unsupported_kelp", "out_of_scope_chemical") or bool(rep.natural_recovery),
        "report_sections_complete": list(b)[1:] == ["executive_assessment", "site_and_spill", "map_and_environment",
            "intervention_screening", "trajectories", "evidence", "applicability", "uncertainty", "monitoring", "assumptions",
            "sources", "versions", "reproducibility", "limitations"],
        "checklist_traced": all(r["source_field"] for r in rows),
        "no_ranking_column": not any(k in r for r in rows for k in ("rank", "priority")),
        "digest_stable": AR.request_digest({"inputs": inputs, **kw}) == b["reproducibility"]["request_sha256"],
    }
    return {"case": name, "scope_tier": tier, "evidence_state": rep.evidence_state, "n_options": len(rep.options),
            "n_abstentions": len(rep.abstentions), "n_checklist": len(rows), "trajectory_items": n_traj,
            **inv, "all_pass": all(inv.values())}


def main() -> list:
    out = [check(n, i, kw) for n, (i, kw) in cases().items()]
    far = RL.locate(30.5, -88.0, "edge_loss_v1")
    out.append({"case": "research_map_far_point", "scope_tier": "", "all_pass": (not far["mapped"]) and far["status"] is None})
    OUT.mkdir(parents=True, exist_ok=True)
    cols = list(dict.fromkeys(k for r in out for k in r))
    with (OUT / "case_matrix.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    return out


if __name__ == "__main__":
    for r in main():
        print(r["case"], r.get("scope_tier"), "PASS" if r["all_pass"] else f"FAIL {[k for k, v in r.items() if v is False]}")
