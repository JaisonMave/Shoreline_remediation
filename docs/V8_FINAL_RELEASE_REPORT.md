# V8 final release report

Branch `model_v6.3`, 9 December 2026. Programme: `docs/MASTER_PLAN_V6_3_TO_V8.md` (43 work packages, V6.3 to V8.0).
Baseline `model_v6.2` at `07dd524`. Agent work, not independent human review. Agents cannot approve promotion or
release; this report gives a recommendation for the owner.

## Verdict

**CONDITIONAL GO for a research release. Not for operational use.**

Conditions:
1. The owner acknowledges that V8 adds **no validated predictive capability** over V6.2. Its gains are scope
   enforcement, auditing, negative results and research tooling.
2. The owner acknowledges the label changes F1, F1b–F1f. Values are unchanged, but more rows now read
   "extrapolation".
3. Before any external publication, human authors check the claims and numbers. In particular, the AI-extracted
   treatment rows (100) and the 318-row review package need human verification.

## Work packages

All 43 packages are in a terminal state: `python scripts/autonomous_guard.py state`.

| Milestone | Verified | Scientific NO-GO | Blocked (external) | Not applicable | Report |
| --- | --- | --- | --- | --- | --- |
| V6.3 (8) | 7 | — | 1 (V63-3 human labels) | — | `docs/V6_3_MILESTONE_REPORT.md` |
| V6.4 (7) | 3 | 2 (V64-2 retreat, V64-5 vegetation) | 2 (V64-3 transfer, V64-4 contaminants) | — | `docs/V6_4_MILESTONE_REPORT.md` |
| V6.5 (7) | 3 | 2 (V65-3, V65-5) | — | 2 (V65-4 causal ML, V65-6) | `docs/V6_5_TREATMENT_RESPONSE_REPORT.md` |
| V7.0 (7) | 7 | — | — | — | `docs/V7_0_MILESTONE_REPORT.md` |
| V7.5 (6) | 6 | — | — | — | `docs/V7_5_MILESTONE_REPORT.md` |
| V8.0 (8) | 6 | 1 (V80-5 coupling) | — | 1 (V80-6 joint uncertainty) | this report and `docs/V8_*.md` |

## Capability classification at V8

| Capability | Class |
| --- | --- |
| Marsh-edge retreat rate, three Louisiana basins (`edge_loss_v1`) | **Demonstrated within scope** (validated before V6.3) |
| Soil PAH decline, DWH marsh stations, 0–2 cm (`pah_decline_v1`) | **Demonstrated within scope** (validated before V6.3) |
| Applicability status with reasons for every model and query; batch over 45,404 cells | **Implemented, not a model** (software behaviour tested) |
| Evidence screening, exclusions and harm warnings; natural recovery as reference | Implemented; rules and literature (unchanged) |
| Vegetation recovery, mangrove damage, beach persistence, composer | **Experimental** |
| Forecasts outside validated scope | **Extrapolation** (labelled; uncalibrated) |
| Scenario Studio arithmetic | **Hypothetical** |
| Same-quantity observation updating; Pareto / user-weighted comparison | **Implemented, not validated, not wired** |
| Landsat water-fraction and NDVI monitoring | **Experimental, descriptive** (pilot, 534 cells) |
| Hierarchical/oiling retreat, vegetation curve families, two-pool PAH, endpoint coupling | **Unsuccessful** (preregistered gates failed) |
| Treatment effect estimates, causal ML | **Unsuccessful / not applicable** (M3 = M4 = 0; one site) |
| HQ-1.1 habitat qualification, Texas transfer, independent PAH evaluation | **Blocked** (human labels, owner decision, data) |

## V6.2 → V8 comparison (comparable metrics only)

| Measure | V6.2 | V8 | Source |
| --- | --- | --- | --- |
| Validated models | 2 | 2 | registry |
| Experimental models | 9 | 9 | registry |
| `edge_loss_v1` LOBO MAE (m/yr) | 1.296 | 1.296 (reproduced) | card; E-V64-2a |
| `pah_decline_v1` held-out ln-MAE | 0.592 | 0.592 | card |
| Treatment cells passing M3/M4 | 0 / 0 | 0 / 0 (byte-identical) | V6.5 |
| Rows labelled "in range" outside their model's place | at least 4 kinds | 0 found | F1–F1d audit |
| Mapped cells with an explicit applicability status and reason | not computed | 45,404 | `results/v7_5_batch/` |
| Preregistered experiments recorded | — | 4 (3 NO-GO, 1 descriptive) | `EXPERIMENT_REGISTER.csv` |
| Full test suite, single process | killed (exit 137) | see Tests | below |

No metric moved because of a model change. The differences are in labelling, evidence auditing and coverage.

## Tests

Final suite at `74a53ea`, one process (`python -m pytest -q -p no:cacheprovider tests/`): **2,285 passed, 0 failed, 3 skipped** (the skips are the gitignored raw Grand Bay, Guadalete and Refugio archives); 1,104 s; peak RSS 834 MB; exit 0.
Files edited after collection (documentation and test-encoding fixes) were re-run separately: **64 passed, 0 failed**.

## Failures and blockers preserved

- Negative results: E-V64-2a, E-V64-4a, E-V64-5a, V80-5 coupling, V6.5 treatment estimation
  (`docs/V8_SCIENTIFIC_FINDINGS.md`).
- Blockers (`docs/autonomous/BLOCKERS.md`):
  - B-01: human labellers.
  - B-02: treatment data.
  - B-03: owner approval for the Texas hold-out.
  - B-04: CWV custodian answers.
- Protected assets: unchanged (guard PASS at every commit). Closed tracks (EVTHD, Refugio, CWV, HT-1.0, Texas
  post-2018) not opened.

## Report set

| Report | Content |
| --- | --- |
| `docs/V8_SCIENTIFIC_FINDINGS.md` | Structural, negative and positive findings |
| `docs/V8_SCIENTIFIC_LIMITATIONS.md` | Limits on every output |
| `docs/V8_MODEL_VALIDATION_REPORT.md` | Registry, experiments, allowed uncertainty statements |
| `docs/V8_DATA_AND_PROVENANCE_REPORT.md` | Datasets considered, provenance, protected assets |
| `docs/V8_REPRODUCIBILITY_REPORT.md` | Commands, seeds, environment, checksums |
| `docs/V8_ARCHITECTURE.md` | Modules and the single engine |
| `docs/V8_MODEL_CONSOLIDATION.md` | Physical, chemical and biological consolidation; coupling; joint uncertainty |
| `docs/V8_PROCESS_MODEL_CONCEPT.md` | Mechanisms vs hypotheses with sources |
| `docs/V8_RESEARCH_PUBLICATION_READINESS.md` | What could be published and what is missing |
| `docs/V8_STAKEHOLDER_SUMMARY.md` | Plain-language summary |
| `docs/V8_FUTURE_WORK.md` | What would unblock each limitation |
| Inventories | `docs/V6_2_DATA_AND_MODEL_INVENTORY.md`, `docs/V6_3_FEATURE_DICTIONARY.md`, `docs/autonomous/DATA_REGISTER.csv`, treatment matrix `results/v6_2_treatment/` |

## Git

Verified remote tip: recorded in `docs/autonomous/STATE.json` (`last_verified_remote_sha`) after the final push.
