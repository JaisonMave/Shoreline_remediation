# V6.1 Refinement Protocol (pre-specified diagnostic study)

Status: **fixed before any score was computed.**
Written 2026-12-04 on `model_v6` at `a530ba1`, before `validation/v6_1_refinement_experiments.py` existed.

The only engine calls made before this file was written did two things:

1. Timed one engine run (about 0.21 s).
2. Checked that a `band_m` override equal to a class's default band reproduces the `P_v3c_burial` run bit for bit.

Neither call compared a prediction with any target.

The runner writes the SHA-256 of this file into `results/v6_1_refinements/v6_1_refinements.json`. If the protocol is edited after the run, that mismatch becomes visible.

This is a **diagnostic study**. Its rules:

- It promotes nothing.
- It never writes to `results/f5_process_v3/`, `results/ml_benchmarks/` or `models/`.
- It never touches `models/registry.json` or `decision_pipeline.py`.
- It never changes any committed V6 Session 4-6 number.
- Outputs go only to `results/v6_1_refinements/`. Partial or smoke runs must use another `--out`.
- A `candidate_for_owner_promotion_review` verdict means **eligible for owner review**. It does not mean promoted.

## 0. Common rules

- **Seeds.** `SEED = 20261114` everywhere. Process draws are the Session 4 draws (`f5_process_v3.base_draws(1500)`, `extra_draws(1500)`).
- **Training-fold-only rule.** Everything a model learns is fitted on the outer-training rows only:
  - importance weights;
  - geometry posteriors;
  - stack weights and candidate choice;
  - inner out-of-fold (OOF) predictions;
  - class offsets;
  - conformal offsets.

  Outer-test rows reach `predict` with the target column removed. This is the `ml_benchmark.run_outer_cv` contract, and the new models implement the same `Model` protocol.
- **Outer folds are unchanged.**
  - ML-T2 and the process experiment use the precomputed F5 station folds (5).
  - ML-T1 uses leave-one-basin-out over Terrebonne, Barataria and Breton.
- **Reproduction checks are hard assertions.** Before a new arm is scored, the runner regenerates the committed reference models through the same code path. It aborts if any regenerated reference differs from the committed value:

  | Experiment | Reference regenerated | Committed source | Tolerance |
  | --- | --- | --- | --- |
  | A | `B_emp_fold` and `P_v3c_burial_calibrated` predictions | `results/f5_process_v3/station_predictions.csv` | 1e-9 |
  | B | `OLS_M1`, `Spline_GAM_L1`, `Quantile_L1` and the Session 5 `Convex_Stack`: pooled MAE and cross-conformal Winkler | `results/ml_benchmarks/edge_loss_leaderboard.csv` | 1e-6 |
  | C | `B_emp_fold`, `P_v3c_burial_calibrated`, `HGBR_L1_Mono` and `Hybrid_Pv3_Plus_HGBR_Mono`: MAE, bias by class, folds better and Winkler | `results/ml_benchmarks/pah_hybrid_leaderboard.csv` | 1e-6 |

- **Gates and decisions.**
  - Each experiment has one **primary arm**, and only primary arms are gated.
  - Rows labelled `diagnostic` are reported for interpretation and can never earn a candidate verdict.
  - The ML-T1 and ML-T2 verdict code is reused unchanged from Sessions 5 and 6.
  - No threshold, grid, prior or arm may be changed after the first full run. A failed gate is reported as failed.

## 1. Experiment A: `P_v4_class_geometry` (process model)

**Bottleneck (Session 4).**
`P_v3c_burial` uses one shared parameter vector for every oiling class.

- Heavy stations: core MAE 0.7188 against `B_emp_fold` 0.7215.
- Moderate stations: 0.8986 against 0.8240, with station-weighted bias -0.160.

The moderate band starts narrower (8 cells against 13) and thinner, so a shared parameter vector depletes it too fast.

**Engine fact used.** With the band fixed through the `band_m` override, the oiling class changes the sampled 0-2 cm trajectory by less than 2e-6. In this engine and operator, class-specific initial geometry therefore means band width, and the class-specific erosion exposure means the retreat rate.

**Model.**

1. **Geometry grid G (18 points), the same for every class.**
   - `band_m` in {3, 5, 8, 10, 13, 15} cells.
   - Retreat multiplier `r_mult` in {0.5, 1, 2}.
   - The class's run uses retreat rate `clip(r_mult * retreat_rate_i, 0.1, 6.0)` m/yr, with the Session 4 prior bounds.
   - The grid contains each class's default geometry (heavy 13, moderate 8, light 5, each with `r_mult = 1`). That point reproduces `P_v3c_burial` exactly.
2. **Prior.** Uniform over the 18 geometries, independently per class, crossed with the 1500 Session 4 draws theta_i.
   - The draws theta_i are **shared across classes**, as in `P_v3c`.
   - Only the geometry is class-specific.
3. **Engine runs.** 1500 draws x 18 geometries x 3 classes = 81,000 runs of the `P_v3c_burial` configuration: retreat plus burial plus seasonal forcing, `penetration_depth_cm = 2`, scenarios from `f5_process_v3.scenario_for`.
4. **Calibration on training rows only.**
   - For class c, `ll_c(i, g)` is the Session 4 station log-likelihood (`process_uncertainty._station_loglik`, the same SIGMA) summed over that class's training stations.
   - The joint weight factorises: `w(i, g_1, ..., g_C) ∝ prod_c exp(ll_c(i, g_c))`.
   - Predictions for a class-c cell use the marginal over `(i, g_c)`:
     `W_c(i, g) ∝ exp(ll_c(i, g)) * prod_{c' != c} sum_{g'} exp(ll_{c'}(i, g'))`.
   - The point prediction is the weighted median over all 27,000 `(i, g)` pairs, and the native interval is the weighted 5-95% quantile range.
   - A class with no training station gets `ll_c = 0`, a flat geometry prior.
5. **Cross-conformal intervals.** Built exactly as in ML-T2: nested station `GroupKFold(4)` residuals of the training rows and the finite-sample rank correction.

**Arms.**

| Arm | Role |
| --- | --- |
| `P_v4_class_geometry` (full 6 x 3 grid) | **primary** |
| `P_v4_band_only` (`r_mult = 1`, 6 bands) | diagnostic |
| `P_v4_retreat_only` (default band, 3 multipliers) | diagnostic |
| `P_v4_default_only` (default geometry) | diagnostic; must reproduce `P_v3c_burial_calibrated` to 1e-9 |
| `B_emp_fold`, `P_v3c_burial_calibrated` | references |

**Sets.**

- core: heavy + moderate, 130 cells / 61 stations. This set is gated.
- extended: light + moderate + heavy, 188 cells / 85 stations. Reported as `diagnostic:`.

**Gates (core, primary arm).**

- (a) to (d) are the ML-T2 gates against `B_emp_fold`:
  - (a) MAE below `B_emp_fold`, the paired station-bootstrap 90% upper bound below 0, and at least 3 of 5 folds better;
  - (b) |bias| overall, heavy and moderate each at most |`B_emp_fold` value| + 0.05;
  - (c) cross-conformal Winkler at most `B_emp_fold`'s;
  - (d) heavy and moderate cross-conformal coverage in [0.80, 0.97].
- (e) mass balance: the maximum relative mass-balance error over all 81,000 runs is below 1e-6.

**Hypothesis H_A (bottleneck addressed).** All three must hold on core:

- moderate MAE < 0.8986 (the `P_v3c` value);
- |moderate bias| < 0.160;
- heavy MAE <= 0.7188 + 0.02.

**Verdicts.**

- `candidate_for_owner_promotion_review` requires (a) to (e).
- `bottleneck_reduced_fails_gates` means H_A holds but a gate fails.
- `not_supported` means H_A fails.

The posterior geometry per class and fold is reported, together with the class-marginal effective sample size (ESS).

## 2. Experiment B: leave-one-training-basin-out stack (ML-T1, marsh-edge loss)

**Bottleneck (Session 5).**
`Convex_Stack` = (1 - w) * `OLS_M1` + w * candidate chose w with 2 km block `GroupKFold(5)` inside the two training basins. That inner CV measures within-basin interpolation, so it favoured flexible boosting (w = 0.80-0.95, `HGBR_L1_Mono` or `XGB_L1_Mono`).

The outer task is cross-basin transfer, where linear L1 models did best:

- `Spline_GAM_L1`: MAE 1.2420, Winkler 11.306;
- `Quantile_L1`: MAE 1.2494;
- `Convex_Stack`: MAE 1.2637, Winkler 11.312;
- `OLS_M1`: MAE 1.2956, Winkler 11.298.

**Arms.** Every arm uses the same w grid {0, 0.05, ..., 1}, the same tie rule and the same base model, `OLS_M1`.

| Arm | Role | Candidate pool | Inner CV |
| --- | --- | --- | --- |
| `Convex_Stack` | reference; must reproduce the committed row | Session 5 pool of 8 | 2 km block `GroupKFold(5)` |
| `Stack_BlockCV_9` | control | the 8 plus `Spline_GAM_L1` | 2 km block `GroupKFold(5)` |
| `Stack_LOTBO_9` | **primary** | the same 9 | leave-one-training-basin-out |
| `OLS_M1`, `Spline_GAM_L1`, `Quantile_L1` | references | – | – |

Notes on the arms:

- The Session 5 pool of 8 is `Quantile_L1`, `Huber`, `Spline_GAM_Huber`, `HGBR_L1_Mono`, `XGB_L1_Mono`, `GP_Block_Exact`, `Hybrid_OLS_Plus_BlockGP` and `Hybrid_OLS_Plus_HGBR_Mono`. The 9-candidate pool adds `Spline_GAM_L1` with its Session 5 settings.
- In `Stack_LOTBO_9`, the base and every candidate are fitted on one training basin and predict the other. That gives 2 inner folds per outer fold, and the OOF predictions choose the candidate and w.
- Candidates keep their own internal tuning unchanged.
- **Fallback, fixed in advance.** When the stack is fitted on rows from a single basin, LOTBO is impossible and the stack uses 2 km block `GroupKFold(5)`. This happens in the cross-conformal nested fits, which leave one training basin out.

**Intervals.** Cross-conformal only, with leave-one-training-basin-out residuals as in Session 5. The split-conformal scheme is not run in V6.1.

**Hypotheses.**

- **H_B1.** `Stack_LOTBO_9` selects a linear L1 candidate (`Quantile_L1` or `Spline_GAM_L1`) with w > 0 in at least 2 of the 3 outer folds.
- **H_B2.** `Stack_LOTBO_9` has pooled 3-basin MAE below both `Stack_BlockCV_9` and the committed `Convex_Stack` (1.2637). Its pooled cross-conformal Winkler is also at most both of theirs.

The paired 2 km-block bootstrap of `Stack_LOTBO_9` against `Stack_BlockCV_9` is reported, but H_B2 uses point estimates.

**Gates.** The Session 5 verdict (a) to (d) against `OLS_M1` is applied unchanged.

Gate (d) requires every basin x class group with n >= 100 to have cross-conformal coverage in [0.80, 0.97]. The `OLS_M1` reference has only 9 of 12 such groups in band. Gate (d) therefore cannot be passed by a model whose intervals behave like the reference's. This is stated here in advance and not relaxed.

**Verdicts.**

- The Session 5 labels.
- `H_B supported` when both H_B1 and H_B2 hold; otherwise `H_B not supported`, with the failing part named.

## 3. Experiment C: training-fold class-bias-centred monotone boosting (ML-T2, PAH)

**Bottleneck (Session 6).** On core, `HGBR_L1_Mono` beat `B_emp_fold` in 5 of 5 folds: MAE 0.6759 against 0.7635, 90% upper bound -0.021. It failed bias gate (b) on heavy: -0.100 against the allowed 0.066. An L1 loss estimates the conditional median of skewed log-ratios, while gate (b) checks station-weighted mean bias.

**Model.** `ClassBiasCentered(base)` wraps a base model:

1. It computes inner OOF predictions of the base on the outer-training rows. The inner folds are whole stations, `GroupKFold(4)`, the same `spec.inner_splits` and block column as the ML-T2 hybrids.
2. Error = OOF - observed.
3. The offset per oiling class is the **station-weighted mean** OOF error: the mean over that class's training stations of each station's mean cell error. This matches the gate (b) metric.
4. The base model is then fitted on all outer-training rows.
5. Prediction = base prediction - offset[class].
6. A class with no training station uses the pooled station-weighted offset.

The cross-conformal offsets refit the whole wrapper inside each nested fold, so the class offsets are also re-estimated without the calibration rows.

**Arms.**

| Arm | Role |
| --- | --- |
| `HGBR_L1_Mono_ClassMean` | **primary** |
| `Hybrid_Pv3_Plus_HGBR_Mono_ClassMean` | **primary** |
| `HGBR_L1_Mono_ClassMedian`, `Hybrid_Pv3_Plus_HGBR_Mono_ClassMedian` | diagnostic: station-weighted median offset instead of mean |
| `B_emp_fold`, `P_v3c_burial_calibrated`, `HGBR_L1_Mono`, `Hybrid_Pv3_Plus_HGBR_Mono` | references |

Each primary arm uses the Session 6 HGB settings: depth 2, leaf 10, L2 1, learning rate 0.05, 200 iterations, monotone -1 on elapsed time.

**Sets.**

- core: gated.
- extended: `diagnostic:`.
- The leave-one-state-out set is not run. It has no process scenario for the none/unknown classes, and it is not part of this question.

**Gates.** The ML-T2 verdict (a) to (d) against `B_emp_fold` is applied unchanged; the gate definitions are listed under Experiment A.

**Hypotheses (core, per primary arm).**

- **H_C1.** Gate (a) holds. For `HGBR_L1_Mono_ClassMean` this must include 5 of 5 folds better, preserving the Session 6 fold record.
- **H_C2.** Gate (b) holds: heavy and moderate bias within the margin.

**Verdicts.**

- The ML-T2 labels.
- An arm earns `candidate_for_owner_promotion_review` only if (a) to (d) all hold.

## 4. Anti-leakage tests (`tests/test_v6_1_refinements.py`)

1. **Corrupted outer-test targets.** Corrupting the outer-test targets must leave every inner fit, offset, weight, stack choice and conformal residual **bit-identical**. The check runs through `run_outer_cv(keep_artifacts=True)` for each new model class: `ClassGeometryProcessModel`, `BasinGroupedConvexStack` and `ClassBiasCentered`.
2. **Non-vacuity.** Corrupting outer-training targets changes those artefacts.
3. **Inner folds.** LOTBO inner folds are exactly leave-one-basin-out when there are at least 2 training basins, and block `GroupKFold` otherwise.
4. **Default-geometry reduction.** With one geometry, the class-geometry model's weights equal `ProcessModel`'s weights exactly.
5. **Output guard.** The runner refuses `results/f5_process_v3/`, `results/ml_benchmarks/` and `models/` as output directories. Partial runs cannot write to `results/v6_1_refinements/`.

## 5. Reporting

`docs/V6_1_REFINEMENT_RESULTS.md` records:

- every hypothesis and gate as pass or fail, with the numbers read from `results/v6_1_refinements/`;
- the reproduction checks;
- the limitations.

Nothing is added to `models/registry.json` until the owner reviews and approves.
