# V8.2 Release report

Branch `model_v8.1` (no new branch, as instructed), 10 December 2026. Baseline `dcbcbc7` (V8.1 complete). Plan:
`docs/autonomous_v8_2/MASTER_PLAN.md`; register `docs/autonomous_v8_2/TASK_REGISTER.csv`. **Research platform, not
operational.** No model promoted, no gate changed, no protected dataset or outcome opened, no correspondence sent, no
public deployment, no licence chosen, no human task marked complete by an agent.

## What changed for users
- **Guided assessment** (WP02): a step panel (location, habitat, oil and oiling, screening, recovery, report,
  monitoring) with provenance, opening automatically when something needs attention.
- **Research layers** (WP03/04): one section at a time (tab 3,893 → 1,348 px), status and basin filters, and a
  coordinate lookup that never infers applicability from proximity.
- **Several sites (compare)** (WP05/06): CSV import (≤200 sites), saved groups as JSON, site profiles with explicit
  "Unavailable" rows and per-model applicability, batch export (engine runs ≤25); listed in input order, never ranked;
  missing is never low risk.
- **Remediation Advisor** (WP07/08/10/16): option profile (potential harm, prerequisites, evidence strength,
  availability of a quantitative effect), PAH-decline extrapolation label outside the station/oiling-class box (values
  unchanged), research monitoring checklist (traced to report fields, CSV), and an assessment record ZIP (HTML readable
  without the app, JSON, CSV, versions and a reproducibility digest) that reformats the same run.
- **Model performance** tab (WP13): 80 metrics read from committed artifacts with their sources; comparisons only
  within the same quantity, unit and evaluation set; failed alternatives and gates shown.
- **Observation updating** (WP10): optional spatial support, period, matrix and depth checks; labelled experimental.
- **Tide-controlled Landsat indicator** (WP11) next to the original.

## Science (details: `docs/V8_2_SCIENTIFIC_FINDINGS.md`)
- E-V82-11a, pre-registered (`83e14e7`): C0 reproduced V7.5 exactly; the frozen rule selected the fixed tide band C1
  (the tide-adjusted regression met its criterion in 2 of 6 blocks, 4 needed). Descriptive only.
- Environmental features: 14 candidates audited, 11 rejected; E1/E2 drafted, not run.
- Data acquisition: no primary data obtained; M3/M4/M5 remain 0/0/0.
- Human verification: blind reviewer packages ready (HQ-1.1 92 chips; 318 treatment rows); no labels exist.
- Model status unchanged: `git diff dcbcbc7 -- models/` is empty.

## Verification (WP19)
- Full suite, one file per process (`scripts/run_suite_per_file.sh`): 145 files, **2,429 tests: 2,417 passed,
  9 failed, 3 skipped** on the first run. All 9 failures were in tests pinning earlier UI facts (two map modes, 11 tabs,
  a warning phrase, the run_decision caller list, the missing release report) or in one real robustness gap (the new
  Model performance tab raised an error when result files are missing; it now shows a warning). After the fixes the
  affected files were re-run individually and all passed: **2,426 passed, 0 failed, 3 skipped** overall
  (`results/v8_2_verification/suite_summary.md`).
- Case matrix (`scripts/v8_2_case_matrix.py`): Bay Jimmy validated, rocky rules-and-literature, mangrove experimental,
  kelp unsupported, chemical spill out of scope, far map point no status: all invariants pass.
- Browser (Playwright Chromium, desktop and phone): all four pages with 0 exceptions and 0 page errors; multi-site
  import, Model performance tab and Advisor run to the ZIP button and checklist checked interactively
  (`results/v8_2_verification/browser_checks.json`, screenshots `docs/v8_2_screenshots/final/`).
- Performance: same-script before/after shows no regression; no speed-up claimed (`docs/V8_2_PERFORMANCE_REPORT.md`).

## Work packages
All 20 delivered (status in the register). WP15 and the human parts of WP14/WP18 end at "ready for people": reviewers,
data owners and licence/distribution decisions are owner actions (`docs/V8_2_OWNER_ACTION_GUIDE.md`).

## Documents
`V8_2_ARCHITECTURE`, `USER_GUIDE`, `DASHBOARD_GUIDE`, `SCIENTIFIC_FINDINGS`, `MODEL_VALIDATION_REPORT`,
`TIDE_CONTROLLED_MONITORING` (+ `_PROTOCOL`), `DATA_ACQUISITION_REPORT`, `PERFORMANCE_REPORT`, `REPRODUCIBILITY_REPORT`,
`PUBLIC_DISTRIBUTION_AUDIT`, `DEPLOYMENT_GUIDE`, `OWNER_ACTION_GUIDE`, `MANUSCRIPT_DRAFT`, `FUTURE_WORK`, plus
`ENVIRONMENTAL_FEATURES`, `HUMAN_VERIFICATION_PACKAGES`, `ADVISOR_RECOVERY_STUDIO_AUDIT`; README, ROADMAP_STATUS and
CHANGELOG updated.

## Known limitations
Site-profile elevation, slope, inundation, connectivity and sensitivity are unavailable everywhere; the treatment review
app has no restore function; response-stage grouping of interventions is not supported by the catalogue; Scenario
Studio keeps labelled illustrative starters (owner decision); accessibility checks are automated only; agent review is
not independent scientific review.
