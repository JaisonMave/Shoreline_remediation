# V6.3 foundation audit

Branch `model_v6.3`, 9 December 2026. Package V63-1 of `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work, not independent
human review.

## 1. Baseline, branch and governance

- Baseline `model_v6.2` = `07dd524`. Local and remote agreed, and the tree was clean. The master plan was committed to
  `model_v6.2` as `678b264`, and `model_v6.3` was created from it (AD-001).
- Push permission to `origin/model_v6.3` was verified by pushing. No other branch was changed after `678b264`.
- Governance: CLAUDE.md §14 was added (additive only). `docs/autonomous/` holds state, registers and gates.
  `scripts/autonomous_guard.py protected` diffs the 50 protected paths against `07dd524` and checks the frozen protocol
  hashes. It passed before every commit in this session.

## 2. F1 and the similar-defect audit (scope labels; no value changed)

| Id | Defect | Fix | Test |
| --- | --- | --- | --- |
| F1 (owner D3) | `pah_decline_v1` half-life row claimed DWH scope at any site | Row labelled an extrapolation unless the located site lies inside the bounding box of the 200 DWH PAH stations (AD-002) | `tests/test_v6_3_f1_pah_scope.py` |
| F1b | Vegetation-curve row said `in range` everywhere | Same DWH context rule | same |
| F1c | Mangrove rows carried no outside-scope label (the model describes one 1986 spill in Panama) | Always outside scope, with an extrapolation note (AD-010) | same |
| F1d | Sand-beach persistence reference said `in range` at any location | Follows the SCAT box (MS/AL/FL) (AD-012) | same |
| F1e | Mangrove and beach outside-scope rows had no `extrapolation_note`, so the decision board would show an empty warning | Notes added | same |
| F1f | A site dict with no SCAT `max_oiling` ran as "NOO" with basis "site max_oiling (SCAT)" | Basis and assumptions now say the oiling was not given (AD-013); all 45,404 packaged sites have `max_oiling` | `tests/test_v7_0_cases.py` |

Checked and found correct: edge-loss rows (owner decision of 8 December 2026 already applied) and composer rows (own
experimental label). `ui_evidence.reference_grade` already caps any outside-scope value below "validated".

## 3. Pre-existing test breaks on the V6.2 baseline

- F17: `tests/test_p5_demo.py::test_dashboard_scenario_view_still_runs` navigated to the removed `legacy` top-level page.
  Reproduced on a clean `07dd524` worktree. Fixed the navigation only; assertions unchanged (AD-006).
- F18: `tests/test_v54_results.py::test_models_page_caption_...` had the same break for `models` (AD-009).

## 4. Full test suite

Both runs used Python 3.13.18, pytest 9.1.1, pandas 3.0.5, numpy 2.5.3 and streamlit 1.68.0, on a 4-CPU, 16 GB Linux
container.

| Run | Source | Files | Result | Peak memory | Time |
| --- | --- | --- | --- | --- | --- |
| Per file (`scripts/run_suite_per_file.sh`), one process per file | `b6d28be`-era tree | 114 | 2,182 passed, 2 failed (F17, F18; both fixed afterwards), 3 skipped | 518 MB (`test_dashboard_v5`) | 1,414 s |
| Single process (`pytest tests/`) with memory sampling every 15 s | started just before `81c9225`, with its changes already in the working tree. Tests added later are covered by targeted runs | all collected | **2,232 passed, 0 failed, 3 skipped** | 850 MB RSS; lowest available system memory 14.1 GB | 1,120 s, exit 0 |

The 3 skips are raw archives that are gitignored (Grand Bay, Guadalete, Refugio), not missing code.

### Exit-137 diagnosis

The V6.2 single-process run was killed with exit 137 (SIGKILL, usually the out-of-memory killer). Here, the same
single-process run peaked at 850 MB and finished normally. A single process grows to roughly 1.6 times the largest
per-file peak, and there is no runaway growth. Conclusion: the suite does not need more than about 1 GB. The V6.2
kill came from the environment, not the suite: a smaller memory limit, or other processes running at the same time.
That cannot be confirmed from here because the V6.2 environment is not available. This run even shared the machine with a second pytest batch for part of its time. The per-file runner stays the
documented default (AD-003), since it bounds memory to about 0.5 GB and isolates failures.

## 5. Persistent execution

- State: `docs/autonomous/STATE.json` (atomic writes, lock with a 3-hour stale limit), `TASK_REGISTER.csv`,
  `HANDOFF.md` and `RESUME.md`.
- Continuation: Claude Code scheduled task `trig_01F6L8dmENryBehVvRVEFqJ9` (AD-005). Each run starts a fresh session
  that follows `RESUME.md`. It stops when the programme is COMPLETE or BLOCKED.

## 6. Open items carried forward

- B-01: HQ-1.1 needs two independent human labellers (V63-3).
- Human row-level verification of the treatment table (318-row package) has not been done; agents cannot supply it.
