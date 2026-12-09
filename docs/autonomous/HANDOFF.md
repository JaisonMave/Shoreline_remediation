# Autonomous programme handoff (newest first)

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
