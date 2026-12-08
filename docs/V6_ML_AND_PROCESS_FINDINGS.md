# V6 Process v3 and ML / GP Benchmark Findings (Sessions 4–7)

Status: **research synthesis, branch `model_v6`**. Nothing described here is promoted. `models/registry.json`, `decision_pipeline.py`, the CWV-1.0 NO-GO and the closed EVTHD / Refugio items are unchanged. Every number below is read from a committed or deterministic artifact. The session-by-session ledger is [V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md) and the plan is [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md).

| Task | Question | Outer test | Reference | Result | Promotion status |
| --- | --- | --- | --- | --- | --- |
| Process v3 (Session 4) | Do erosion, burial and a sampled-horizon operator let the transport engine beat the empirical PAH decline curve? | 5-fold whole-station CV, 61 stations / 130 cells | `B_emp_fold` 0.7635 | `P_v3c` 0.7925; gate **FAIL** | `process_model_v3.json` experimental, `gate_pass: false`, not in the registry |
| ML-T1 (Session 5) | Can ML / GP beat `edge_loss_v1` OLS for marsh-edge loss in an unseen basin? | Leave-one-basin-out, 12,696 cells | `OLS_M1` 1.2956 m/yr | Best `Spline_GAM_L1` 1.2420; every model fails the interval gates | No candidate |
| ML-T2 (Session 6) | Can ML, an exact station GP or a process + GP hybrid beat `B_emp_fold` for soil PAH decline? | F5 v3 whole-station folds (core gated) + leave-one-state-out diagnostic | `B_emp_fold` 0.7635 | Best `HGBR_L1_Mono` 0.6759, CI below 0, but fails the heavy-bias gate | No candidate |
| ML-T3 (Session 5) | Can a learner beat the 4-category beach persistence baseline in an unseen state? | Leave-one-state-out, 1,007 SCAT series | Turnbull 4-category IBS 0.2156 | Baseline stays best | Diagnostic only |
| Phase C coupling (Session 7) | Does pre-period vegetation cover improve held-out marsh-edge retreat prediction, and does retreat export improve soil PAH prediction? | Leave-one-plot-out, 28 Bay Jimmy plots / 56 cells; F5 v3 core 61 stations | Exposure/baseline OLS `M0` 0.816 m/yr; `P_v3a_obs` 0.7995 | `M1` (+cover) 0.827 m/yr; `P_v3b_erosion` 0.8039; gate **FAIL** | Endpoints stay uncoupled |

Sources: [ablation_cv.csv](../results/f5_process_v3/ablation_cv.csv), [process_model_v3.json](../models/process_model_v3.json), [edge_loss_summary.txt](../results/ml_benchmarks/edge_loss_summary.txt), [pah_summary.txt](../results/ml_benchmarks/pah_summary.txt), [coupling_summary.txt](../results/ml_benchmarks/coupling_summary.txt).

---

## 1. Process model v3 (Session 4)

`adr_shoreline_transport_v1_2` adds opt-in marsh-edge erosion, burial below the sampled 0–2 cm horizon, seasonal forcing and a sampled-band observation operator. Mass balance closes to 4.4 × 10⁻⁸ relative error over 13,500 runs. The default v1_1 path is byte-identical.

| Set | `P_v3c` MAE | `B_emp_fold` MAE | Δ MAE [90% station bootstrap] | `P_v3c` moderate MAE | `B_emp_fold` moderate MAE | `P_v3c` heavy MAE | `B_emp_fold` heavy MAE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Core (gated), 61 st. / 130 cells | 0.7925 | 0.7635 | +0.0290 [−0.0036, +0.0624] | 0.8986 | 0.8240 | 0.7188 | 0.7215 |
| Extended, 85 st. / 188 cells | 0.7746 | 0.7220 | +0.0526 [+0.0122, +0.0934] | 0.8221 | 0.8132 | 0.7394 | 0.7171 |

- Physics helps heavy stations (core heavy MAE 0.7188 vs 0.7215), but moderate stations are **over-depleted**: core moderate bias −0.160 against +0.087 for `B_emp_fold`. One shared scenario per oiling class cannot represent the spread of moderate stations.
- The posterior-draw interval is far too narrow (core 5–95% coverage **0.139**, width 0.31 ln units). It carries parameter uncertainty only, not station-to-station or measurement variation. Whole-station cross-conformal intervals around the same median reach 0.900 coverage.

## 2. ML-T1 marsh-edge loss (Session 5)

Outer leave-one-basin-out over Barataria, Breton and Terrebonne. `OLS_M1` reproduces the `edge_loss_v1` card exactly (MAE 1.2955798504036).

| Model | 3-basin MAE | Gated MAE | Heavy bias | Δ vs OLS [90%] | Cross-conformal coverage / Winkler | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `Spline_GAM_L1` | 1.2420 | 1.3045 | −0.437 | −0.054 [−0.066, −0.042] | 0.895 / 11.31 | point gain, gates fail |
| `Quantile_L1` | 1.2494 | 1.3104 | −0.480 | −0.046 [−0.057, −0.036] | 0.895 / 11.38 | point gain, gates fail |
| `Huber` | 1.2522 | 1.3126 | −0.464 | −0.043 [−0.053, −0.034] | 0.896 / 11.37 | point gain, gates fail |
| `HGBR_L1_Mono` | 1.2662 | 1.3230 | −0.490 | −0.029 [−0.041, −0.018] | 0.897 / 11.35 | point gain, gates fail |
| `GP_Nystroem` | 1.2781 | 1.3149 | −0.436 | −0.018 [−0.027, −0.009] | 0.898 / 11.35 | point gain, gates fail |
| `OLS_M1` | 1.2956 | 1.3297 | −0.446 | reference | 0.901 / 11.30 | reference |
| `Hybrid_OLS_Plus_BlockGP` | 1.4275 | 1.4836 | −0.432 | +0.132 | 0.904 / 11.58 | not better |
| `GP_Block_Exact` | 1.4896 | 1.5463 | −0.555 | +0.194 | 0.897 / 11.96 | not better |

The full 19-model table is in [edge_loss_leaderboard.csv](../results/ml_benchmarks/edge_loss_leaderboard.csv).

- Every point-gain model fails both interval gates:
  - (c) its Winkler score is above OLS's 11.298;
  - (d) the Terrebonne Light / Very_Light groups under-cover and the Breton Very_Light group over-covers. Gate (d) also fails for OLS itself.
- Heavy-oiled cells are under-predicted by every model (heavy bias −0.35 to −0.56 m/yr).

## 3. ML-T2 soil PAH decline (Session 6)

**Design.** Pre-specified in the [ml_pah_hybrid_benchmark.py](../validation/ml_pah_hybrid_benchmark.py) docstring before the first full run.
- The target is ln(PAH_sum(t)/PAH_sum(t0)) at 0–2 cm.
- Outer folds are the precomputed whole-station `fold` column of [station_predictions.csv](../results/f5_process_v3/station_predictions.csv); they are asserted, not recomputed.
- MAE and bias are station-weighted (the F5 convention), with a paired 90% station bootstrap against `B_emp_fold`.
- All tuning, inner out-of-fold base residuals, stack weights and conformal offsets use inner whole-station `GroupKFold(4)` on outer-training stations only.

**How the inner base residuals are formed** (tested in `tests/test_ml_pah_hybrid.py` by corrupting outer-test targets: every artifact, residual, weight `w` and offset stays bit-identical):
- **`B_emp_fold`.** `fit_m1` is refitted on the DIVER station × campaign cells minus every evaluation station not in the current training frame. At the outer level this excludes the outer-test stations, which reproduces F5 exactly. Inside an inner fold it also excludes the inner-validation stations.
- **`P_v3c`.** The 1,500 gated-mode engine draws are re-weighted by the station likelihood of the current training rows only, i.e. `f5_process_v3.calibrate` with a training mask. This equals F5 fold by fold, and inner OOF residuals re-weight on inner-training rows only. The draws themselves are the prior and use no targets.

**Reproduction.** `B_emp_fold` 0.7635 / 0.7220 and `P_v3c` 0.7925 / 0.7746, including native p05/p95: max |diff| to F5 v3 is 2.2 × 10⁻¹⁶. A rerun to a temporary folder was byte-identical for all four output files.

### Core set (gated): heavy + moderate, 61 stations / 130 cells

| Rank | Model | MAE | Bias | Δ vs `B_emp_fold` [90%] | Folds better | MAE heavy / moderate | Bias heavy / moderate | Cross-conformal cov. / Winkler | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `HGBR_L1_Mono` (= `HGBR_Quantile_Mono` point) | 0.6759 | −0.014 | −0.088 [−0.152, −0.021] | 5/5 | 0.698 / 0.644 | −0.100 / +0.109 | 0.931 / 4.548 | point gain, fails bias (b) |
| 3 | `XGB_L1_Mono` | 0.6802 | −0.026 | −0.083 [−0.159, −0.007] | 4/5 | 0.706 / 0.643 | −0.087 / +0.063 | 0.931 / 4.532 | point gain, fails bias (b) |
| 4 | `XGB_Quantile_Mono` | 0.6920 | −0.008 | −0.072 [−0.147, +0.006] | 4/5 | 0.723 / 0.648 | −0.082 / +0.100 | 0.931 / 4.532 | not better |
| 5 | `ExtraTrees` | 0.7004 | −0.025 | −0.063 [−0.122, −0.004] | 4/5 | 0.682 / 0.727 | −0.073 / +0.043 | 0.900 / 4.680 | point gain, fails bias (b) |
| 6 | `Quantile_L1` | 0.7039 | −0.068 | −0.060 [−0.141, +0.022] | 4/5 | 0.762 / 0.621 | −0.122 / +0.010 | 0.908 / 4.168 | not better |
| 7 | `Ridge` | 0.7130 | −0.027 | −0.051 [−0.123, +0.024] | 4/5 | 0.751 / 0.659 | −0.078 / +0.047 | 0.900 / 4.316 | not better |
| 8 | `RandomForest` | 0.7138 | −0.005 | −0.050 [−0.123, +0.025] | 3/5 | 0.707 / 0.723 | −0.100 / +0.133 | 0.908 / 4.677 | not better |
| 9 | `Hybrid_Pv3_Plus_HGBR_Mono` | 0.7279 | +0.054 | −0.036 [−0.103, +0.032] | 4/5 | 0.723 / 0.736 | +0.020 / +0.103 | 0.923 / 4.350 | not better |
| 10 | `Spline_GAM_Ridge` | 0.7355 | −0.003 | −0.028 [−0.104, +0.051] | 3/5 | 0.763 / 0.696 | +0.019 / −0.035 | 0.946 / 4.208 | not better |
| 11 | `Huber` | 0.7409 | −0.011 | −0.023 [−0.110, +0.066] | 3/5 | 0.801 / 0.655 | −0.053 / +0.050 | 0.885 / 4.225 | not better |
| 12 | `Convex_Stack` | 0.7457 | −0.031 | −0.018 [−0.089, +0.055] | 3/5 | 0.776 / 0.702 | −0.121 / +0.100 | 0.915 / 4.597 | not better |
| 13 | `Spline_GAM_L1` | 0.7510 | −0.036 | −0.013 [−0.075, +0.053] | 3/5 | 0.770 / 0.724 | −0.102 / +0.059 | 0.900 / 4.560 | not better |
| 14 | **`B_emp_fold`** | **0.7635** | +0.026 | reference | – | 0.722 / 0.824 | −0.016 / +0.087 | 0.908 / 5.029 | reference |
| 15 | `GP_Exact` | 0.7776 | +0.116 | +0.014 [−0.067, +0.089] | 1/5 | 0.797 / 0.750 | +0.083 / +0.164 | 0.877 / 4.576 | not better |
| 16 | **`P_v3c_burial_calibrated`** | **0.7925** | −0.034 | +0.029 [−0.004, +0.062] | 1/5 | 0.719 / 0.899 | +0.053 / −0.160 | 0.900 / 4.634 | reference |
| 17 | `Hybrid_Pv3_Plus_ExactGP` | 0.8210 | +0.087 | +0.057 [−0.018, +0.138] | 2/5 | 0.818 / 0.825 | +0.106 / +0.061 | 0.931 / 4.818 | not better |
| 18 | `Hybrid_Bemp_Plus_ExactGP` | 0.8487 | +0.081 | +0.085 [+0.011, +0.165] | 1/5 | 0.852 / 0.843 | +0.005 / +0.189 | 0.931 / 4.926 | not better |
| 19 | `M0_zero` | 0.8809 | +0.499 | +0.117 [+0.036, +0.195] | 0/5 | 0.876 / 0.888 | +0.473 / +0.537 | 0.915 / 4.857 | reference |

**Gates.** Gates (c) Winkler ≤ `B_emp_fold` and (d) heavy / moderate coverage in [0.80, 0.97] pass for almost every model. Gate (a), the point gain, is passed by `HGBR_L1_Mono`, `HGBR_Quantile_Mono`, `XGB_L1_Mono` and `ExtraTrees`. All four fail gate (b), because their heavy-class bias (−0.073 to −0.100) exceeds |−0.016| + 0.05. **There are no candidates for owner promotion review.**

### Interval comparison, core (cell level, nominal 90%)

| Model | Native coverage / width / Winkler | Whole-station cross-conformal coverage / width / Winkler |
| --- | --- | --- |
| `GP_Exact` (posterior mean ± 1.645 sd, incl. White noise) | 0.762 / 2.44 / 5.01 | 0.877 / 3.04 / 4.58 |
| `Hybrid_Pv3_Plus_ExactGP` (P_v3c + GP posterior) | 0.800 / 2.74 / 4.86 | 0.931 / 3.47 / 4.82 |
| `Hybrid_Bemp_Plus_ExactGP` | 0.746 / 2.79 / 5.41 | 0.931 / 3.64 / 4.93 |
| `Quantile_L1` (q05 / q95) | 0.862 / 2.81 / 4.30 | 0.908 / 3.26 / 4.17 |
| `HGBR_Quantile_Mono` (q05 / q95) | 0.715 / 1.88 / 5.38 | 0.931 / 3.28 / 4.55 |
| `XGB_Quantile_Mono` | 0.746 / 2.04 / 5.28 | 0.931 / 3.26 / 4.53 |
| `P_v3c_burial_calibrated` (weighted 5–95% of draws) | 0.139 / 0.31 / 13.47 | 0.900 / 3.46 / 4.63 |
| `B_emp_fold` | – | 0.908 / 3.53 / 5.03 |

**Exact GP posterior intervals under-cover** (0.76 core, 0.84 extended). With about 100 training cells and 8 ARD length-scales fitted by marginal likelihood, the posterior variance is likely too optimistic. Quantile and tree quantile intervals under-cover too. Whole-station cross-conformal is the only family that holds about 90% for every model, and its Winkler is the lowest. The full per-class table is in [pah_intervals.csv](../results/ml_benchmarks/pah_intervals.csv).

### Does an exact GP correct `P_v3c`'s moderate over-depletion?

**Partly, and at too high a cost.** `Hybrid_Pv3_Plus_ExactGP` learns the moderate residual:
- moderate bias goes from **−0.160 to +0.061** and moderate MAE from **0.899 to 0.825**, without any post-hoc physics edit;
- but the GP residual degrades heavy stations, with MAE 0.719 → 0.818 and bias +0.053 → +0.106;
- overall MAE worsens from 0.7925 to 0.8210.

The monotone boosting residual (`Hybrid_Pv3_Plus_HGBR_Mono`) is better: 0.7279, the only hybrid that passes bias gate (b). It still does not beat `B_emp_fold` (Δ upper bound +0.032).

### Extended set (diagnostic): adds light oiling, 85 stations / 188 cells

| Model | MAE | Δ vs `B_emp_fold` [90%] | Folds better | Diagnostic verdict |
| --- | --- | --- | --- | --- |
| `XGB_L1_Mono` | 0.6223 | −0.100 [−0.166, −0.033] | 5/5 | point gain, gates fail |
| `HGBR_L1_Mono` | 0.6264 | −0.096 [−0.166, −0.027] | 5/5 | point gain, gates fail |
| `Quantile_L1` | 0.6420 | −0.080 [−0.143, −0.019] | 5/5 | point gain, gates fail |
| `ExtraTrees` | 0.6438 | −0.078 [−0.126, −0.032] | 5/5 | point gain, gates fail |
| `Hybrid_Pv3_Plus_HGBR_Mono` | 0.6512 | −0.071 [−0.140, −0.005] | 5/5 | point gain, gates fail |
| `Convex_Stack` | 0.6527 | −0.069 [−0.134, −0.010] | 5/5 | point gain, gates fail |
| `GP_Exact` | 0.6746 | −0.047 [−0.125, +0.028] | 4/5 | not better |
| `B_emp_fold` | 0.7220 | reference | – | reference |
| `Hybrid_Pv3_Plus_ExactGP` | 0.7317 | +0.010 [−0.076, +0.096] | 2/5 | not better |
| `P_v3c_burial_calibrated` | 0.7746 | +0.053 [+0.012, +0.093] | 1/5 | reference |

On the extended set the flexible learners pass the point test. The four best pure learners (`XGB_L1_Mono`, `HGBR_L1_Mono`, `Quantile_L1`, `ExtraTrees`) over-predict light stations (light bias +0.17 to +0.26 against +0.12 for `B_emp_fold`) and under-predict heavy ones (−0.10 to −0.15 against −0.003). `Hybrid_Pv3_Plus_HGBR_Mono` has the smallest class biases among the point-gain models (heavy −0.064, light +0.071).

### Leave-one-state-out (diagnostic; 196 stations / 482 cells; `P_v3c` not applicable outside LA)

| Model | LA | MS | AL | FL | Pooled |
| --- | --- | --- | --- | --- | --- |
| `Convex_Stack` | 0.6227 | 0.6026 | 0.4279 | 0.5048 | **0.6017** |
| `ExtraTrees` | 0.6535 | 0.5668 | 0.4183 | 0.4993 | 0.6227 |
| `B_emp_fold` | 0.6463 | 0.5885 | 0.4509 | 0.5312 | 0.6229 |
| `HGBR_L1_Mono` | 0.6526 | 0.6045 | 0.4474 | 0.5198 | 0.6277 |
| `M0_zero` | 0.6523 | 0.6192 | 0.4591 | 0.5292 | 0.6306 |
| `GP_Exact` | 0.7195 | 0.5919 | 0.4724 | 0.4951 | 0.6828 |
| `Ridge` | 1.7506 | 0.6087 | 0.4181 | 0.5511 | 1.5169 |
| `Quantile_L1` | 1.9921 | 0.6017 | 0.4614 | 0.5398 | 1.7153 |
| `Spline_GAM_L1` | 2.5766 | 0.5653 | 0.4245 | 0.6686 | 2.1874 |

The full table is in [pah_loso_state_diagnostic.csv](../results/ml_benchmarks/pah_loso_state_diagnostic.csv).

- Across states, nothing beats `B_emp_fold` by a material margin. `Convex_Stack` gains 0.021 pooled, which is diagnostic with no CI.
- Linear and spline models break down when Louisiana is held out (MAE 1.75–2.58; pooled bias −0.85 to −1.51; cross-conformal coverage 0.39–0.50). Their `lat`/`lon` and `ln_pah0` slopes extrapolate outside the training support, whereas trees saturate.
- The exact GP is worse than `B_emp_fold` overall (0.6828 against 0.6229), and its leave-one-state-out cross-conformal coverage is 0.82.

## 4. ML-T3 sand-beach persistence (Session 5)

Leave-one-state-out (AL / MS / FL), 1,007 SCAT series, inner county `GroupKFold`.

| Model | Pooled IBS | 365-day error (pp) |
| --- | --- | --- |
| **`Baseline_Turnbull_4cat`** | **0.2156** | 14.06 |
| `Convex_Baseline_PE` | 0.2242 | 15.15 |
| `Logistic_Horizon_CountyTuned` | 0.2506 | 19.61 |
| `HGBC_Mono_Horizon` | 0.2572 | 18.51 |
| `PE_Ridge_CountyTuned` | 0.2587 | 22.59 |
| `PE_Survival` | 0.2837 | 20.16 |
| `XGB_AFT_secondary` | 0.3174 | 23.10 |

The 4-category baseline has the best pooled IBS and is best in MS and FL. `HGBC_Mono_Horizon` beats it only in AL (0.2408 against 0.2555), so 1 of 3 states. Every challenger is `diagnostic_not_better_than_baseline`. `Convex_Baseline_PE` has the best 365-day calibration MAE (20.06 pp against 23.69) but a worse IBS.

---

## 5. Cross-cutting lessons

### When L1 / median beats OLS / mean, and when it matters

- **ML-T1 (n = 12,696, heavy-tailed retreat).** Median regression wins MAE reliably (pooled 90% CI wholly below 0 for `Quantile_L1`, `Huber` and `Spline_GAM_L1`), but squared error barely moves (leave-one-basin-out RMSE 2.165–2.174 against 2.189 for OLS). Pooled bias shifts from +0.009 to +0.05–0.08, and heavy-cell bias for `Quantile_L1` worsens (−0.480 against −0.446). The model estimates the conditional median, which is lower than the conditional mean for right-skewed retreat.
  - For a typical-cell screening value scored by absolute error, L1 is better.
  - For anything summed or budgeted (shoreline totals, mass removed, carbon or sediment loss), the mean is the right target and OLS stays appropriate.
- **ML-T2 (n ≈ 100 training cells).** `Quantile_L1` gains 0.060 MAE but the CI crosses 0 (+0.022). Its heavy-class bias (−0.122) is the worst of the linear models. With so few stations the L1 advantage is not distinguishable from noise, and the bias gate catches the cost.
- **Rule used.** Report MAE, RMSE, median AE and signed bias together, and gate on bias for the decision-relevant class. An MAE gain alone is never enough.

### Why cross-basin GP fails while station-level and within-basin GP behave differently

- **Cross-basin (ML-T1).** A stationary kernel in environmental space interpolates near training data and reverts to the prior mean elsewhere. A held-out basin's blocks lie off the training manifold, so `GP_Block_Exact` (1.4896) is worse than the no-predictor `M0` (1.4165). The residual GP's short length-scales encode basin-specific structure, which hurts OLS (1.4275).
- **Within a basin (ML-T1, quarantined diagnostic).** The same residuals are spatially autocorrelated. A spatial-coordinate block-GP residual on OLS almost removes the heavy-cell bias (−0.045 against −0.363 for OLS) and has the lowest RMSE (2.1005). This is interpolation, not transfer.
- **Station level (ML-T2).** The exact GP sees whole held-out stations whose covariates are inside the training range (same marsh system, same campaigns).
  - It is competitive on the extended set (0.6746 against 0.7220, CI crossing 0).
  - It is worse than `B_emp_fold` on the core set (0.7776) and across states (0.6828 against 0.6229). With about 100 cells and 8 ARD length-scales the type-II maximum-likelihood fit is data-hungry, and posterior intervals under-cover (0.76).
  - As a residual learner on `P_v3c` it corrects the moderate class but transfers that correction to heavy stations, where it is wrong.
- **Conclusion.** A GP helps only where the held-out unit lies inside the training covariate support and the residual field is smooth across that support. Neither holds for new basins or new states.

### Physics + ML

- The process model's errors are structured by oiling class: heavy is good, moderate is over-depleted. A shallow monotone tree on its inner-OOF residuals (`Hybrid_Pv3_Plus_HGBR_Mono`) removes most of the structure (0.7925 → 0.7279) and passes the bias gate. This is the most promising physics-informed direction, but it does not beat the empirical curve.
- The empirical curve `B_emp_fold` remains the reference to beat for soil PAH. The best pure learners beat it on point error but bias heavy stations low, and heavy stations are the decision-relevant class.

### Intervals

- Native model intervals cannot be trusted here: process draws cover 0.14, GP posteriors 0.76, quantile boosting 0.72.
- Group-aware cross-conformal intervals (whole-station, leave-one-basin-out or leave-one-state-out inner calibration) are the only family near nominal everywhere, and they give the lowest Winkler for most models.
- Remaining failures are distribution shifts between basins or states, which no per-class offset fixed: Terrebonne Light under-coverage, Louisiana linear extrapolation.

---

## 6. Promotion status

| Item | Status | Gate |
| --- | --- | --- |
| `process_model_v3` (`P_v3c_burial_calibrated`) | `experimental`, `decision_path: false`, not in the registry | Session 4 gate **FAIL** (MAE > `B_emp_fold`) |
| ML-T1 learners (19) | Benchmark rows only | None passes the interval gates; **no candidate** |
| ML-T2 learners and hybrids (19) | Benchmark rows only | 4 pass the point gate, all fail heavy-bias gate (b); **no candidate** |
| ML-T3 learners (6 + baseline) | Diagnostic only | Baseline best pooled (beaten only in AL by `HGBC_Mono_Horizon`) |
| `models/registry.json` | Unchanged by Sessions 4–7: 2 validated, 7 experimental. V6.1 owner decision: +1 experimental card `pah_hgbr_l1_mono_v1` (2 validated, 8 experimental; section 8) | – |
| `decision_pipeline.py` | Unchanged; decision-report parity with `HEAD` verified each session | – |
| Cross-endpoint coupling (Phase C) | Not offered; Scenario Studio endpoints stay uncoupled | Gate **FAIL** for cover → retreat and retreat → PAH (section 7) |

Possible next steps (owner decisions, not done here; the first three were tested as the pre-specified V6.1 study, section 8):
- Leave-one-training-basin-out inner CV for ML-T1.
- A heavy-class bias-penalised or class-reweighted boosting objective for ML-T2, pre-specified before any rerun.
- More moderate-class process scenarios instead of a single shared scenario.
- Collecting the paired treatment records that Session 3's readiness matrix shows are missing.

## 7. Phase C cross-endpoint coupling check (Session 7)

`validation/coupling_check.py`, pre-specified in its docstring, writes [coupling_summary.txt](../results/ml_benchmarks/coupling_summary.txt)
and [coupling_check.json](../results/ml_benchmarks/coupling_check.json). Diagnostic only; endpoints stay uncoupled by default
whatever the verdict, and a passing coupling could only ever be offered as a separate, versioned research equation chosen by
the owner.

**(a) Vegetation cover → marsh-edge retreat.** The only paired data in the repository are the Bay Jimmy plots: Zengel 2022
DSAS annual retreat (33 plots × 5 periods, m/yr), with pre-spill DSAS rates (1956–2004, 2005–2010), wave power and oiling as
exposure/baseline, and Zengel 2015 total vegetation cover, available only as **treatment-group means** (autumn 2011 and 2012).
CRMS has 6,439 site-years of cover but no retreat variable (0 eligible pairs). Leak-free rule: a period starting in year S uses
cover surveyed in a year Y < S with S − Y ≤ 1, so the primary set is 2012–2013 and 2013–2015; planted plots (Spartina cover
only) are excluded. Leave-one-plot-out OLS, plot-weighted MAE, paired 90% plot bootstrap.

| Set | Plots / cells | `M_mean` MAE | `M0` exposure/baseline MAE (bias) | `M1` + cover MAE (bias) | `M1` − `M0` [90% CI] | + group indicators: `M1g` − `M0g` |
| --- | --- | --- | --- | --- | --- | --- |
| Primary (gated) | 28 / 56 | 0.790 | 0.816 (−0.040) | 0.827 (−0.022) | +0.011 [−0.038, +0.062] | +0.013 [−0.054, +0.080] |
| Same-season cover (diagnostic) | 28 / 84 | 1.003 | 0.999 (+0.023) | 1.003 (+0.005) | +0.004 [−0.045, +0.056] | +0.033 [−0.009, +0.078] |
| Any lag (diagnostic) | 28 / 84 | 0.815 | 0.830 (−0.043) | 0.838 (−0.036) | +0.008 [−0.010, +0.028] | +0.007 [−0.006, +0.019] |

Cover does not improve held-out retreat prediction in any set (gate: data sufficient, `M1` not better than `M0`, bias within
margin → **FAIL**). Neither linear model beats the per-period mean on the primary set: year-to-year storm variation dominates
these plots.

**(b) Shoreline retreat → soil PAH export.** Cross-reference of Session 4 (not re-fitted; MAE reproduced from
`station_predictions.csv` to 1e-9 and the `B_emp_fold` interval reproduced exactly).

| Set | `B_emp_fold` | `P_v3a_obs` | `P_v3b_erosion` | `P_v3b` − `P_v3a` [90% CI] | `P_v3b` − `B_emp_fold` [90% CI] |
| --- | --- | --- | --- | --- | --- |
| Core (61 st. / 130 cells) | 0.7635 | 0.7995 | 0.8039 | +0.0043 [−0.0077, +0.0171] | +0.0403 [+0.0028, +0.0781] |
| Extended (85 st. / 188 cells) | 0.7220 | 0.7744 | 0.7749 | +0.0005 [−0.0039, +0.0049] | +0.0529 [+0.0132, +0.0930] |

Adding retreat export does not improve the observation-operator model and is worse than the empirical curve: **not supported**.

**Verdict: coupling gate FAIL.** Scenario Studio's three-outcome bundle states "Uncoupled" and derives no endpoint from another.
Limitations: cover is a group-level proxy (4 groups × 2 years) at one site, so (a) has little power to detect a plot-level
effect; a fair test needs plot-level cover paired with retreat at more sites.

## 8. V6.1 addendum: pre-specified refinements of the Session 4–6 bottlenecks

The protocol, [V6_1_REFINEMENT_PROTOCOL.md](./V6_1_REFINEMENT_PROTOCOL.md), was written and hashed before any score. The full results and limitations are in [V6_1_REFINEMENT_RESULTS.md](./V6_1_REFINEMENT_RESULTS.md). The outputs are in `results/v6_1_refinements/` only, and the Session 4–6 artifacts above are unchanged. Every score uses the same whole-station or whole-basin folds as Sessions 4–6.

| Experiment | Primary arm | Key numbers (core) | Verdict |
| --- | --- | --- | --- |
| A: class-specific band and retreat geometry, calibrated on training folds (process) | `P_v4_class_geometry` | MAE 0.7708 vs `P_v3c` 0.7925 and `B_emp_fold` 0.7635; moderate MAE 0.8472 (bias −0.027) vs 0.8986 (−0.160) | Bottleneck reduced; gate (a) **FAIL** |
| B: leave-one-training-basin-out inner CV for the stack (ML-T1) | `Stack_LOTBO_9` | Pooled MAE 1.2455 vs block-CV stack 1.2556 and `Convex_Stack` 1.2637; Winkler 11.2982 vs `OLS_M1` 11.2981 | H_B supported; gates (c) and (d) **FAIL** |
| C: per-oiling-class bias centring on training folds (ML-T2) | `HGBR_L1_Mono_ClassMean` | MAE 0.6834 vs `B_emp_fold` 0.7635, 5/5 folds; heavy bias +0.0251 and moderate −0.0004 (uncentred −0.100 and +0.109); Winkler 4.4536 vs 5.0285 | Gates (a)–(d) **PASS** |

- **A.** The band-only diagnostic (0.7697) does as well as the full class grid. The process model's bottleneck is the width of the initial band, not geometry specific to each class.
  - The follow-up, one shared wider `coverage -> band` mapping, is **deferred to the backlog** by owner decision. It needs its own protocol.
- **B.** Basin-grouped inner CV is the right stacking regime for transfer across basins, but no ML-T1 model passes the gates. `Spline_GAM_L1` (1.2420) remains at least as good as the stack.
- **C.** Centring each oiling class on its training-fold mean residual removes Session 6's heavy-bias failure and keeps the 5/5 fold gain. On the extended set, which is a diagnostic only, MAE is 0.6512 vs 0.7220.
  - By owner decision it is registered as the **experimental** card [`pah_hgbr_l1_mono_v1`](../models/pah_hgbr_l1_mono_v1.json). It is not validated.
  - The card has a promotion-blocking `independent-spill-or-prospective-holdout` gate, which is not passed. The validated count stays at 2.
  - It has no adapter and is not used by `run_decision()` or Scenario Studio.
  - The hypothesis is post hoc to Session 6 and was tested on the same 61 Deepwater Horizon stations. There is no treatment variable and only one spill.

## Reproduce

```text
python validation/f5_process_v3.py                 # Session 4 (run-once guarded; gated files already committed)
python validation/ml_edge_loss_benchmark.py        # Session 5, writes results/ml_benchmarks/edge_loss_* and beach_loso_diagnostic.csv
python validation/ml_pah_hybrid_benchmark.py       # Session 6, writes results/ml_benchmarks/pah_* (about 4 min with the engine-draw cache)
python validation/coupling_check.py                # Session 7 Phase C, writes results/ml_benchmarks/coupling_* (seconds)
python -m pytest tests/test_f5_process_v3.py tests/test_ml_benchmark.py tests/test_ml_pah_hybrid.py tests/test_coupling_check.py
```

Fold assignment does not depend on the installed scikit-learn: `ml_benchmark.grouped_folds` implements the unshuffled
`GroupKFold` rule that produced the committed results. scikit-learn 1.9 changed the order in which groups of equal size
are placed, which moved stations between folds (for example `Quantile_L1` MAE 0.6942 instead of 0.7039). Model choices
that tie to within 12 decimals are resolved by candidate order, not by floating-point noise. In the Phase C check,
plots whose errors differ by less than `1e-9` m/yr are counted as tied (`plots_tied`).

The Models page ("V6 process & ML benchmark" tab) reads these files read-only through `model_validation_data.process_v3_gate`, `ml_edge_loss`, `ml_pah` and `ml_beach`. If a file is missing, the page shows an "unavailable" notice instead of numbers.
