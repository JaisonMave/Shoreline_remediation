# Autonomous programme handoff (newest first)

## Session 1, final — 2026-12-09 (session_01MX3A3Szd5zYxfyHf3Ucofi): programme COMPLETE

**Outcome.** All 43 work packages are terminal (see `TASK_REGISTER.csv`). Final verdict in
`docs/V8_FINAL_RELEASE_REPORT.md`: CONDITIONAL GO for research release; no model promoted, registry unchanged at
2 validated (`edge_loss_v1`, `pah_decline_v1`, each in its documented scope) and 9 experimental.

**Done since the first entry (see `git log 678b264..HEAD` on `model_v6.3`):**
- V6.3: F1 to F1f scope-label defects fixed (PAH, vegetation curve, mangrove note, beach SCAT box, oiling basis);
  values unchanged. Foundation audit and milestone report.
- V6.4: preregistered E-V64-2a, 4a, 5a ran and are NO-GO; milestone report.
- V7.0: case tests, evidence filters, `multi_endpoint.py`, `trajectory_categories.py` (pure, not wired into UI).
- V7.5: batch applicability (`results/v7_5_batch/`), data-gap priorities (`results/v7_5_priorities/`),
  `assimilation.py` (same-quantity update, original forecast kept), descriptive Landsat monitoring pilot E-V75-3a
  (`results/v7_5_monitoring/`).
- V8.0: concept model, consolidation (no replacement), coupling NO-GO, integration tests, the eleven V8 reports.

**Tests.** Final suite at `74a53ea`, one process, `python -m pytest -q -p no:cacheprovider tests/`:
2,285 passed, 0 failed, 3 skipped (gitignored raw archives), 1,104 s, peak RSS 834 MB, exit 0. Files edited after
collection re-run: 64 passed.

**Open human items (cannot be done by agents):** B-01 to B-04 in `BLOCKERS.md`: B-01 independent human habitat
labels for HQ-1.1; B-02 new multi-site treated-vs-untreated data (M3/M4/M5); B-03 owner approval to spend the Texas
post-2018 hold-out; B-04 CWV-1.0 custodian answers Q1–Q7 (owner sends). Agents cannot promote models.

**Next action.** None for agents. The continuation schedule is to be disabled; if it fires, RESUME.md stops it at
`programme_status = COMPLETE`.

## Session 1 — 2026-12-09 (session_01MX3A3Szd5zYxfyHf3Ucofi)

**Git.** Baseline `model_v6.2` = `07dd524` verified (local = remote, clean tree). Master plan committed and pushed to
`model_v6.2` as `678b264`. `model_v6.3` created from it and pushed. Push permission to `model_v6.3` verified.

**Done (V63-1, in progress):**
- F1 fixed in `src/shoreline_remediation/decision_pipeline.py` (`PAH_DWH_STATION_BOX`, `_pah_scope`,
  `_pah_outside_fields`). PAH value unchanged; outside DWH context the row carries `outside_validated_scope`,
  `evidence_state = experimental (extrapolation…)`, `scope = outside training range` and reasons.
- Similar-defect audit: the vegetation-curve row claimed `in range` everywhere (F1b); now follows the same DWH context
  (state stays experimental, value unchanged). Edge-loss and composer rows were already correct. Mangrove rows use
  their own adapter scope.
- Tests: `tests/test_v6_3_f1_pah_scope.py` (8). Targeted run with related files: 84 passed.
- Persistent execution: `docs/autonomous/*`, `scripts/autonomous_guard.py`, `scripts/run_suite_per_file.sh`,
  CLAUDE.md section 14.
- Exit-137 diagnosis: per-file full-suite run in progress (scratch); results go to `docs/V6_3_FOUNDATION_AUDIT.md`.

**Next action:** see STATE.json `next_action`.
