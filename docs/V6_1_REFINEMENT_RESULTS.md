# V6.1 Refinement Results (diagnostic; nothing promoted)

Status: **complete; owner-reviewed.** Run 2026-12-04 on `model_v6` (base `a530ba1`). The owner decisions taken after review are under [Owner decisions after review](#owner-decisions-after-review).

- Pre-specification: [V6_1_REFINEMENT_PROTOCOL.md](V6_1_REFINEMENT_PROTOCOL.md). It was written before any score and has not been edited since. Its portable-text SHA-256, `0a4e780e...0335ee`, is recorded in `results/v6_1_refinements/v6_1_refinements.json`, and a test checks that it still matches.
- Runner: `validation/v6_1_refinement_experiments.py`. Official run: `--experiments C,A,B` with 1500 draws.
- Outputs: `results/v6_1_refinements/` only. The headline lines are in `summary.txt`; the full record is in `v6_1_refinements.json`, with per-experiment CSV and JSON files beside it.
- Runtime: Experiment A about 116 min (81,000 engine runs on 15 workers), B 6.5 min, C 10 min.
- The study run changed nothing in `results/f5_process_v3/`, `results/ml_benchmarks/`, `models/registry.json` or `decision_pipeline.py`, and promoted no model. The only later registry change is the owner-approved experimental card described below.

## Headline

| Experiment | Hypothesis | Gated verdict (primary arm) | In one line |
| --- | --- | --- | --- |
| A `P_v4_class_geometry` | H_A **PASS** | `bottleneck_reduced_fails_gates` (gate (a) FAIL) | Fixes the moderate over-depletion, but still does not beat `B_emp_fold` |
| B `Stack_LOTBO_9` | H_B1 **PASS**, H_B2 **PASS**: H_B supported | `point_gain_fails_gates`, the same Session 5 label as every ML-T1 model | Basin-grouped inner CV picks linear L1 models and is the best stack, but stays behind `Spline_GAM_L1` |
| C `HGBR_L1_Mono_ClassMean` | H_C1 **PASS**, H_C2 **PASS** | **`candidate_for_owner_promotion_review`** (gates (a)-(d) PASS) | Class-bias centring removes the heavy-class bias and keeps the 5/5-fold gain |
| C `Hybrid_Pv3_Plus_HGBR_Mono_ClassMean` | H_C1 **FAIL**, H_C2 **PASS** | `not_better_than_B_emp_fold` (gates (a) and (d) FAIL) | Bias fixed, but the point gain is lost |

**Reproduction checks: 30 of 30 passed.** These are hard assertions, and any failure would have aborted the run.

- A: 10 checks.
  - Default-geometry `F.calibrate`, `run_outer_cv` and `P_v4_default_only` predictions match the F5/v3 columns to within 2.2e-16.
  - The committed reference rows reproduce to 1e-6.
- B: 4 checks. The committed `OLS_M1`, `Spline_GAM_L1`, `Quantile_L1` and `Convex_Stack` rows reproduce to 1e-6, including all three per-basin MAEs, heavy bias and Winkler.
- C: 10 checks. The committed `B_emp_fold`, `P_v3c`, `HGBR_L1_Mono` and Hybrid rows reproduce on core and extended to 1e-6.

## Experiment A: class-specific process geometry (`P_v4_class_geometry`)

Core set: 130 cells, 61 stations, gated. Station-weighted log-ratio MAE and bias. Reference values are regenerated and identical to Session 4.

| Model | MAE | MAE heavy | MAE moderate | Bias | Bias heavy | Bias moderate | 90% hi (vs B_emp) | Folds better | Winkler | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `B_emp_fold` | 0.7635 | 0.7215 | 0.8240 | 0.0260 | -0.0163 | 0.0868 | – | – | 5.0285 | reference |
| `P_v3c_burial_calibrated` | 0.7925 | 0.7188 | 0.8986 | -0.0342 | 0.0532 | -0.1599 | 0.0624 | 1/5 | 4.6342 | reference |
| **`P_v4_class_geometry`** | **0.7708** | **0.7178** | **0.8472** | -0.0355 | -0.0412 | **-0.0273** | 0.0230 | 1/5 | 4.9252 | `bottleneck_reduced_fails_gates` |
| `P_v4_band_only` (diagnostic) | 0.7697 | 0.7165 | 0.8463 | -0.0357 | -0.0427 | -0.0257 | 0.0216 | 1/5 | 4.9242 | diagnostic |
| `P_v4_retreat_only` (diagnostic) | 0.7896 | 0.7169 | 0.8943 | -0.0499 | 0.0211 | -0.1522 | 0.0571 | 1/5 | 4.6987 | diagnostic |
| `P_v4_default_only` (diagnostic) | 0.7925 | 0.7188 | 0.8986 | -0.0342 | 0.0532 | -0.1599 | 0.0624 | 1/5 | 4.6342 | diagnostic; equals `P_v3c` exactly |

**H_A (all three must hold): PASS.**

| Condition | Result | Value |
| --- | --- | --- |
| Moderate MAE < 0.8986 | PASS | 0.8472 (-0.051) |
| \|moderate bias\| < 0.160 | PASS | 0.027 |
| Heavy MAE <= 0.7188 + 0.02 | PASS | 0.7178 |

**Gates:**

| Gate | Result | Detail |
| --- | --- | --- |
| (a) point | **FAIL** | MAE 0.7708 vs `B_emp_fold` 0.7635; 90% hi +0.023; only 1 of 5 folds better |
| (b) bias | PASS | Overall, heavy and moderate bias are all within their margins |
| (c) Winkler | PASS | 4.925 vs 5.029 |
| (d) class coverage | PASS | Heavy 0.932, moderate 0.877 |
| (e) mass balance | PASS | Maximum relative error 5.4e-8 over 81,000 runs |

**Extended set (188 cells, 85 stations; diagnostic).**

- MAE: `P_v4_class_geometry` 0.7400, `P_v3c` 0.7746, `B_emp_fold` 0.7220.
- Light-class MAE: 0.6864, `P_v3c` 0.7781.
- Light bias: -0.059, `P_v3c` -0.318. Light stations were over-depleted by a 5-cell default band in the same way moderate stations were.

**Interpretation.**

- **Band width, not retreat, is the bottleneck.**
  - `P_v4_band_only` does as well as the full grid: 0.7697 vs 0.7708.
  - `P_v4_retreat_only` barely moves the moderate class: 0.8943 vs 0.8986.
- **The posterior picks wide bands for every class, not a class-specific one.** Mean posterior mass on band 13-15 cells across the five folds is about 0.76 for heavy and 0.70 for moderate (light 0.82 on extended). The per-fold MAP geometry is band 10-15, mostly with `r_mult = 0.5`, for heavy, moderate and light alike, and the posterior favours slower retreat in every class (mass about 0.45 on 0.5, 0.35 on 1 and 0.20 on 2). The data therefore say that the engine's `coverage -> band` mapping is too narrow for moderate and light oiling. They do not say that classes need different geometries.
- **What this supports.** It is a credible follow-up hypothesis that a single, wider shared band mapping would fix `process_model_v3`. Testing that would need its own pre-specified protocol; it was not run here, and the grid was not changed after this run.
- **Why it stays a diagnostic.** `P_v4` narrows the gap to `B_emp_fold`, from +0.029 to +0.007 MAE, but does not close it. The class-mean bias behaviour improves materially, and intervals stay well calibrated through cross-conformal calibration. The native 5-95% intervals still cover only 17% (P_v3c 14%), so the process posterior remains overconfident.

## Experiment B: leave-one-training-basin-out stack (ML-T1 marsh-edge loss)

12,696 cells. Outer leave-one-basin-out over three basins. Cross-conformal intervals only.

| Model | Pooled MAE | Terrebonne | Barataria | Breton | Heavy bias | Winkler | Groups in band | Session 5 verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `OLS_M1` | 1.2956 | 1.2241 | 1.3065 | 1.3687 | -0.446 | 11.298 | 9/12 | reference |
| `Spline_GAM_L1` | **1.2420** | 1.1111 | 1.2837 | 1.3396 | -0.437 | 11.306 | 9/12 | `point_gain_fails_gates` |
| `Quantile_L1` | 1.2494 | 1.1218 | 1.2903 | 1.3441 | -0.480 | 11.385 | 9/12 | `point_gain_fails_gates` |
| `Convex_Stack` (Session 5) | 1.2637 | 1.1488 | 1.3027 | 1.3453 | -0.492 | 11.312 | 9/12 | `point_gain_fails_gates` |
| `Stack_BlockCV_9` (control) | 1.2556 | 1.1488 | 1.2837 | 1.3453 | -0.436 | 11.307 | 9/12 | `point_gain_fails_gates` |
| **`Stack_LOTBO_9`** | **1.2455** | 1.1218 | 1.2837 | 1.3396 | -0.440 | **11.298** | 9/12 | `point_gain_fails_gates` |

Stack choices for each outer fold (candidate, w):

| Outer fold | `Convex_Stack` (block CV) | `Stack_BlockCV_9` | `Stack_LOTBO_9` |
| --- | --- | --- | --- |
| Terrebonne | `HGBR_L1_Mono`, 0.95 | `HGBR_L1_Mono`, 0.95 | **`Quantile_L1`, 1.00** |
| Barataria | `XGB_L1_Mono`, 0.80 | `Spline_GAM_L1`, 1.00 | **`Spline_GAM_L1`, 1.00** |
| Breton | `HGBR_L1_Mono`, 0.90 | `HGBR_L1_Mono`, 0.90 | **`Spline_GAM_L1`, 1.00** |

**H_B1: PASS.** A linear L1 candidate was chosen with w > 0 in 3 of 3 folds.

**H_B2: PASS (all four).**

| Comparison | Result | Values |
| --- | --- | --- |
| MAE below `Stack_BlockCV_9` | PASS | 1.2455 < 1.2556 |
| MAE below `Convex_Stack` | PASS | 1.2455 < 1.2637 |
| Winkler at most `Stack_BlockCV_9` | PASS | 11.2982 <= 11.3072 |
| Winkler at most `Convex_Stack` | PASS | 11.2982 <= 11.3124 |

Overall: **H_B supported.**

- Paired 2 km-block bootstrap, `Stack_LOTBO_9` minus `Stack_BlockCV_9` pooled MAE: **-0.0102** (90% interval -0.0155 to -0.0048). This excludes 0.
- **Session 5 gates against `OLS_M1`:**
  - (a) and (b) pass: MAE better in all 3 basins, 90% hi -0.040.
  - (c) Winkler fails by **0.00012**: 11.29820 vs 11.29808.
  - (d) fails at 9/12 groups in band. The protocol stated in advance that (d) cannot be passed, because the `OLS_M1` reference itself has only 9/12.
  - Verdict: `point_gain_fails_gates`, the same as every Session 5 candidate.

**Interpretation.** The Session 5 diagnosis is confirmed:

- The inner CV regime, not the candidate pool, caused the stack to choose trees.
- Inner CV that matches cross-basin transfer selects the linear L1 learners the outer task rewards.
- Adding `Spline_GAM_L1` to a block-CV pool alone recovers only one fold (Barataria).

`Stack_LOTBO_9` is still slightly behind `Spline_GAM_L1` on its own (1.2455 vs 1.2420), because Terrebonne chose `Quantile_L1`. A stack therefore adds no accuracy over the best single linear L1 model on ML-T1. This is not a promotion case.

## Experiment C: training-fold class-bias-centred monotone boosting (ML-T2 soil PAH)

Core set: 130 cells, 61 stations, gated.

| Model | MAE | MAE heavy | MAE moderate | Bias | Bias heavy | Bias moderate | 90% hi | Folds better | Winkler | Coverage heavy / moderate | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `B_emp_fold` | 0.7635 | 0.7215 | 0.8240 | 0.0260 | -0.0163 | 0.0868 | – | – | 5.0285 | 0.932 / 0.877 | reference |
| `HGBR_L1_Mono` (Session 6) | 0.6759 | 0.6979 | 0.6442 | -0.0144 | **-0.1001** | 0.1090 | -0.0206 | 5/5 | 4.5476 | 0.945 / 0.912 | `point_gain_fails_gates` |
| **`HGBR_L1_Mono_ClassMean`** | **0.6834** | 0.6845 | 0.6818 | 0.0147 | **0.0251** | **-0.0004** | **-0.0143** | **5/5** | **4.4536** | 0.945 / 0.912 | **`candidate_for_owner_promotion_review`** |
| `Hybrid_Pv3_Plus_HGBR_Mono` (Session 6) | 0.7279 | – | – | 0.0538 | 0.0200 | 0.1025 | 0.0317 | 4/5 | 4.3498 | – | `not_better_than_B_emp_fold` |
| `Hybrid_Pv3_Plus_HGBR_Mono_ClassMean` | 0.7315 | 0.7141 | 0.7565 | 0.0355 | 0.0442 | 0.0230 | 0.0397 | 2/5 | 4.4425 | **0.973** / 0.895 | `not_better_than_B_emp_fold` |
| `HGBR_L1_Mono_ClassMedian` (diagnostic) | 0.7069 | – | – | -0.0090 | -0.0936 | 0.1128 | 0.0145 | 3/5 | 4.5423 | – | diagnostic |
| `Hybrid_Pv3_Plus_HGBR_Mono_ClassMedian` (diagnostic) | 0.7359 | – | – | -0.0024 | -0.0856 | 0.1174 | 0.0450 | 3/5 | 4.4228 | – | diagnostic |

**`HGBR_L1_Mono_ClassMean`: all gates pass.**

| Check | Result | Detail |
| --- | --- | --- |
| H_C1 / gate (a) | PASS | MAE 0.6834 < 0.7635; 90% hi -0.0143 < 0; 5/5 folds better |
| H_C2 / gate (b) | PASS | Heavy -0.100 -> +0.025, within 0.066; moderate 0.109 -> -0.000, within 0.137; overall 0.015, within 0.076 |
| Gate (c) | PASS | Winkler 4.454 vs 5.029 |
| Gate (d) | PASS | Heavy coverage 0.945, moderate 0.912 |

The bias fix costs +0.0075 MAE against the uncentred model.

**`Hybrid_Pv3_Plus_HGBR_Mono_ClassMean`.**

- H_C2 passes.
- H_C1 fails: only 2 of 5 folds better, and the 90% hi is +0.040.
- Gate (d) fails: heavy coverage is 0.973, above the 0.97 ceiling.

**Diagnostic median offsets.** They do not fix the heavy bias (-0.094 and -0.086). This is consistent with the gate measuring station-weighted *mean* bias.

**Extended set (188 cells; diagnostic).** `HGBR_L1_Mono_ClassMean` MAE 0.6512 vs `B_emp_fold` 0.7220. Bias: heavy +0.006, moderate -0.031, light +0.061; uncentred heavy -0.150, light +0.192. The extended set also earns the candidate label, as a diagnostic.

**Learned offsets (core, per outer fold, centred model).**

- Heavy offsets range from -0.190 to -0.085 in all five folds. The model consistently under-predicts heavy stations' mean, so the offset raises them.
- Moderate offsets range from -0.114 to +0.232.
- The full table is in `exp_c_class_offsets.csv`.

## What this means for the owner

1. **C is the only promotion-review candidate.** `HGBR_L1_Mono_ClassMean` is the first V6 ML-T2 model to pass every pre-specified gate.

   Before any promotion, the owner should weigh these limitations:
   - Small sample: 61 core stations, 5 folds.
   - Each offset is estimated from 26-32 heavy or 17-22 moderate training stations per fold.
   - Experiment C was designed after seeing Session 6's heavy-bias failure. The protocol fixed the arm and gates before this run, but the hypothesis is post hoc to Session 6.
   - It is an experimental, statistical, non-mechanistic predictor of the soil 0-2 cm PAH log-ratio. It is not wired into Scenario Studio or `run_decision()`.

   If the owner approves, promotion would be a separate, explicitly authorised change. It would add a versioned registry entry with an evidence link to this file.
2. **A diagnoses rather than fixes.** The process model's moderate and light over-depletion is a band-width (initial geometry) problem.
   - The suggested next step is a pre-registered test of one shared, wider `coverage -> band` mapping.
   - `process_model_v3` keeps its Session 4 status.
3. **B confirms the inner-CV diagnosis but changes nothing.** Basin-grouped inner CV is the right stacking regime for cross-basin transfer. Even so, the single `Spline_GAM_L1` remains at least as good, and ML-T1 remains without a model that passes the gates.

## Owner decisions after review

1. **Experiment C registered as an experimental card, not validated.**
   - `HGBR_L1_Mono_ClassMean` is recorded as the card [`models/pah_hgbr_l1_mono_v1.json`](../models/pah_hgbr_l1_mono_v1.json).
   - It is listed as `pah_hgbr_l1_mono_v1` under `cards_without_adapter` in `models/registry.json`, with `declared_state: "experimental"`.
   - Its governance record lists the four V6.1 gates (a) to (d) as passed. It also lists `independent-spill-or-prospective-holdout` as **not passed** with `blocks_promotion: true`.
   - The registry therefore holds it at `experimental`. Validated models stay at 2 (`edge_loss_v1`, `pah_decline_v1`) and experimental entries go from 7 to 8.
   - It has no adapter. It is not used by `run_decision()` or Scenario Studio, and `tests/test_v6_1_refinements.py` checks this.
2. **The shared wider-band `P_v4` follow-up is deferred.** It is recorded under [Backlog](#backlog) below and was not run.
3. **Readout.** Experiments A, B and C are shown on the Models page, tab "V6 process & ML benchmark", section "V6.1 Refinements".

## Backlog

- **Shared wider `coverage -> band` mapping for the process model (deferred by owner decision).**
  - Hypothesis: one wider initial-band mapping, shared by every oiling class, removes the over-depletion of moderate and light stations by `process_model_v3` without a class-specific geometry. Experiment A put posterior mass on bands of 10-15 cells, with slower retreat, for every class, and the band-only diagnostic (0.7697) matched the full class grid (0.7708).
  - Required before any run:
    - a new pre-specified protocol with a fixed band grid that extends beyond 15 cells;
    - the same gates (a) to (e) against `B_emp_fold`;
    - a stated correction for testing again on the same 61 DWH stations, or an independent hold-out.
  - Deferred because it would be another multi-hour engine grid on the same 61 stations, with a limited chance of clearing gate (a).
- **Independent test of `pah_hgbr_l1_mono_v1`.** Its promotion-blocking gate can be cleared only by an independent spill or by a prospective DWH hold-out collected after registration.

## Limitations

- **Single run.** The arms, grids and gates were fixed in advance. There is no repeated-seed variance study, and the bootstrap intervals are the only uncertainty reported.
- **Experiment A's grid is coarse.** It has 6 bands x 3 retreat multipliers. The posterior piles up at the upper band edge (15 cells), so the best band may lie outside the grid. This was not tuned.
- **Gate (d) in Experiment B** cannot be passed by construction. The protocol states this.
- **The B Winkler failure is 1.2e-4.** It is reported as a failure and was not rounded away.
- **Leakage tests.** Anti-leakage is shown by `tests/test_v6_1_refinements.py`: outer-test target corruption leaves every inner fit, weight, offset, stack choice and conformal residual bit-identical, and the non-vacuity, LOTBO-fold, exact-reduction and output-guard tests also pass. These tests use synthetic data. The real-data guarantee rests on the shared `run_outer_cv` contract.
