"""Programme guard for the autonomous V6.3-V8 programme (docs/autonomous/).

Subcommands
  protected   Verify that no protected path differs from the V6.2 baseline commit (Gate A).
  state       Validate STATE.json and TASK_REGISTER.csv (schema, statuses, expected package count).

Set AUTONOMOUS_DIR=docs/autonomous_v8_1 for V8.1 or docs/autonomous_v8_2 for V8.2 (which also protects the V8.1 record); the default is docs/autonomous (V6.3-V8).
  write-state KEY=VALUE ...  Atomically update top-level STATE.json fields (write temp file, then os.replace).
  set-task TASK_ID FIELD=VALUE ...  Update fields of one TASK_REGISTER.csv row (atomic replace).

Exit code 0 = pass, 1 = fail. Uses only the standard library and git.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# AUTONOMOUS_DIR selects the programme directory (default: the historical V6.3-V8 record).
# V8.1 uses AUTONOMOUS_DIR=docs/autonomous_v8_1. STATE.json may set "expected_packages".
AUTO = ROOT / os.environ.get("AUTONOMOUS_DIR", "docs/autonomous")
BASELINE_SHA = "07dd524885fa78f5248b93e040a6e5bab569148d"   # model_v6.2 release candidate (verified 2026-12-09)

PROTECTED = [
    "results/projection_baseline", "results/f5_process", "results/p2_basin_holdout", "results/pah_decline",
    "results/v5_p0", "results/v5_beach", "results/intl_validation", "results/intl_validation_iv2",
    "results/intl_validation_iv2_1", "results/grand_bay_gps", "results/guadalete_gv", "results/evthd_qualification",
    "results/refugio_qualification", "results/txy_edge_v1", "results/txy_edge_v2", "results/txy_edge_v3",
    "results/external_beach_mangrove_v1", "results/external_beach_v2_exploratory", "results/external_chem_v1",
    "results/external_chem_v2", "results/external_chem_v3", "results/f5_process_v3", "results/ml_benchmarks",
    "results/v6_1_refinements", "results/hier_transfer_v1", "results/map_point_external_check_v1",
    "results/v6_2_habitat_eval", "results/v6_2_regional", "results/v6_2_treatment", "results/v6_2_input_quality",
    "models", "docs/CWV_FIELD_TRANSECT_PROTOCOL.md", "docs/CWV_FIELD_TRANSECT_PROTOCOL.sha256",
    "docs/V6_2_HABITAT_EVALUATION_PROTOCOL.md", "docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md",
    "docs/PAH_DECLINE_PLAN.md", "docs/P2_BASIN_HOLDOUT_PLAN.md", "docs/GUADALETE_GV_1_0_PROTOCOL.md",
    "docs/GRAND_BAY_GPS_PROTOCOL.md", "docs/GALVESTON_TXY_EDGE_PROTOCOL.md", "docs/INTERNATIONAL_VALIDATION_PROTOCOL.md",
    "docs/EXTERNAL_RETREAT_PROTOCOL.md", "docs/EXTERNAL_RETREAT_PROTOCOL_V2.md", "docs/EXTERNAL_RETREAT_PROTOCOL_V3.md",
    "docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL.md", "docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V2.md",
    "docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V3.md", "docs/EXTERNAL_BEACH_MANGROVE_PROTOCOL.md",
    "docs/EXTERNAL_BEACH_MANGROVE_PROTOCOL_V2.md", "docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md",
]
# Historical V6.3-V8 completion record (final verified commit on model_v6.3). Corrections go to V8.1 errata.
V8_RECORD_SHA = "31ce711174d622660c4d3d2a41d47490b54cef5a"
V8_RECORD = ["docs/autonomous", "docs/MASTER_PLAN_V6_3_TO_V8.md", "docs/V8_FINAL_RELEASE_REPORT.md",
             "docs/V8_SCIENTIFIC_FINDINGS.md", "docs/V8_MODEL_VALIDATION_REPORT.md", "docs/V8_FUTURE_WORK.md",
             "docs/V8_SCIENTIFIC_LIMITATIONS.md", "docs/V8_REPRODUCIBILITY_REPORT.md", "docs/V8_ARCHITECTURE.md",
             "docs/V8_DATA_AND_PROVENANCE_REPORT.md", "docs/V8_STAKEHOLDER_SUMMARY.md",
             "docs/V8_RESEARCH_PUBLICATION_READINESS.md", "docs/V8_MODEL_CONSOLIDATION.md",
             "docs/V8_PROCESS_MODEL_CONCEPT.md"]
# Historical V8.1 completion record (final verified commit on model_v8.1, 2026-12-10). V8.2 must not change it.
V8_1_RECORD_SHA = "dcbcbc7baf2e8d103fa8aea472210188b7837acf"
V8_1_RECORD = ["docs/autonomous_v8_1", "docs/V8_1_RELEASE_REPORT.md", "docs/V8_1_RELEASE_AUDIT.md",
               "docs/V8_1_HQ_1_1_SAMPLE_CLARIFICATION.md", "docs/V8_1_TEXAS_HOLDOUT_READINESS.md",
               "docs/V8_1_PAH_INDEPENDENT_VALIDATION_READINESS.md", "docs/V8_1_TREATMENT_DATA_SEARCH.md",
               "docs/V8_1_COLLABORATION_DRAFTS.md", "results/v8_1_audit", "results/v8_1_hq11",
               "results/v8_1_dashboard", "results/v8_1_treatment_search"]
# Historical V8.2 completion record (model_v8.1 at the V8.3 baseline, 2026-12-10). V8.3 must not change it.
V8_2_RECORD_SHA = "d3e075764c676849b66cb210844f6ad5e41f46ef"
V8_2_RECORD = ["docs/V8_2_RELEASE_REPORT.md", "results/v8_2_tide", "results/v8_2_features", "results/v8_2_verification"]
# Explicitly authorised exceptions (path -> reason). Empty unless a committed decision records one.
AUTHORISED_CHANGES: dict[str, str] = {}

STATUSES = {"NOT_STARTED", "READY", "IN_PROGRESS", "IMPLEMENTED", "UNDER_REVIEW", "VERIFIED", "COMPLETE",
            "BLOCKED_EXTERNAL", "NO_GO_SCIENTIFIC", "FAILED_RETRYABLE", "SUPERSEDED", "NOT_APPLICABLE"}
TERMINAL = {"VERIFIED", "COMPLETE", "BLOCKED_EXTERNAL", "NO_GO_SCIENTIFIC", "SUPERSEDED", "NOT_APPLICABLE"}
PROGRAMME = {"IN_PROGRESS", "COMPLETE", "BLOCKED"}
STATE_KEYS = ["programme_status", "baseline_sha", "branch", "milestone", "current_task", "next_action", "pending_tests",
              "blockers", "last_verified_remote_sha", "updated_utc"]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def check_protected() -> int:
    present = [p for p in PROTECTED if (ROOT / p).exists()]
    changed = [l for l in _git("diff", "--name-only", BASELINE_SHA, "--", *present).splitlines() if l]
    untracked = [l for l in _git("ls-files", "--others", "--exclude-standard", "--", *present).splitlines() if l]
    bad = [p for p in changed + untracked if p not in AUTHORISED_CHANGES]
    print(f"protected paths checked: {len(present)} present of {len(PROTECTED)}; baseline {BASELINE_SHA[:7]}")
    for p in bad:
        print(f"  CHANGED: {p}")
    # Freezes made during the programme: every results/v6_3*/**/protocol_freeze.txt lists "sha256  path" lines.
    import hashlib
    for fz in sorted(ROOT.glob("results/v*_*/**/protocol_freeze.txt")):
        if not any(part.startswith(("v6_3", "v6_4", "v6_5", "v7_", "v8_")) for part in fz.relative_to(ROOT).parts):
            continue
        for line in fz.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2 and len(parts[0]) == 64:
                f = ROOT / parts[1]
                ok = f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == parts[0]
                print(f"  freeze {'ok ' if ok else 'BAD'} {parts[1]}")
                if not ok:
                    bad.append(parts[1])
    # The V6.3-V8 completion record is historical from V8.1 on: it may not change after its final commit.
    rec = [l for l in _git("diff", "--name-only", V8_RECORD_SHA, "--", *V8_RECORD).splitlines() if l]
    print(f"V8 completion record checked against {V8_RECORD_SHA[:7]}: {len(rec)} changed")
    for p in rec:
        print(f"  CHANGED (V8 record): {p}")
    bad += rec
    if os.environ.get("AUTONOMOUS_DIR", "") not in ("", "docs/autonomous", "docs/autonomous_v8_1"):
        rec1 = [l for l in _git("diff", "--name-only", V8_1_RECORD_SHA, "--", *V8_1_RECORD).splitlines() if l]
        print(f"V8.1 completion record checked against {V8_1_RECORD_SHA[:7]}: {len(rec1)} changed")
        for p in rec1:
            print(f"  CHANGED (V8.1 record): {p}")
        bad += rec1
    if os.environ.get("AUTONOMOUS_DIR", "") not in ("", "docs/autonomous", "docs/autonomous_v8_1",
                                                    "docs/autonomous_v8_2"):
        rec2 = [l for l in _git("diff", "--name-only", V8_2_RECORD_SHA, "--", *V8_2_RECORD).splitlines() if l]
        print(f"V8.2 completion record checked against {V8_2_RECORD_SHA[:7]}: {len(rec2)} changed")
        bad += rec2
    print("PASS" if not bad else f"FAIL ({len(bad)} changed)")
    return 0 if not bad else 1


def check_state() -> int:
    errors = []
    state = json.loads((AUTO / "STATE.json").read_text(encoding="utf-8"))
    for k in STATE_KEYS:
        if k not in state:
            errors.append(f"STATE.json missing {k}")
    if state.get("programme_status") not in PROGRAMME:
        errors.append(f"bad programme_status {state.get('programme_status')}")
    with open(AUTO / "TASK_REGISTER.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    pkgs = [r for r in rows if r["level"] == "package"]
    expected = int(state.get("expected_packages", 43))
    if len(pkgs) != expected:
        errors.append(f"expected {expected} packages, found {len(pkgs)}")
    for r in rows:
        if r["status"] not in STATUSES:
            errors.append(f"{r['task_id']}: bad status {r['status']}")
    if state.get("programme_status") == "COMPLETE":
        open_ = [r["task_id"] for r in pkgs if r["status"] not in TERMINAL]
        if open_:
            errors.append(f"COMPLETE but non-terminal packages: {open_}")
    for e in errors:
        print("  " + e)
    n_term = sum(r["status"] in TERMINAL for r in pkgs)
    print(f"packages: {len(pkgs)}; terminal: {n_term}; " + ("PASS" if not errors else f"FAIL ({len(errors)})"))
    return 0 if not errors else 1


def write_state(pairs: list[str]) -> int:
    path = AUTO / "STATE.json"
    state = json.loads(path.read_text(encoding="utf-8"))
    for p in pairs:
        k, v = p.split("=", 1)
        try:
            state[k] = json.loads(v)
        except json.JSONDecodeError:
            state[k] = v
    state["updated_utc"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    fd, tmp = tempfile.mkstemp(dir=AUTO, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(state, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)
    print(f"STATE.json updated: {', '.join(p.split('=')[0] for p in pairs)}")
    return 0


def set_task(task_id: str, pairs: list[str]) -> int:
    path = AUTO / "TASK_REGISTER.csv"
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        cols, rows = reader.fieldnames, list(reader)
    hit = [r for r in rows if r["task_id"] == task_id]
    if len(hit) != 1:
        print(f"task {task_id} not found")
        return 1
    for p in pairs:
        k, v = p.split("=", 1)
        if k not in cols:
            print(f"unknown field {k}")
            return 1
        if k == "status" and v not in STATUSES:
            print(f"bad status {v}")
            return 1
        hit[0][k] = v
    fd, tmp = tempfile.mkstemp(dir=AUTO, suffix=".tmp")
    with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)
    print(f"{task_id}: " + ", ".join(p.split("=")[0] for p in pairs))
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "protected":
        sys.exit(check_protected())
    if cmd == "state":
        sys.exit(check_state())
    if cmd == "set-task":
        sys.exit(set_task(sys.argv[2], sys.argv[3:]))
    if cmd == "write-state":
        sys.exit(write_state(sys.argv[2:]))
    print(__doc__)
    sys.exit(2)
