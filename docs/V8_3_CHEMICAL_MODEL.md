# V8.3 chemical pillar: PAH decline in oiled salt-marsh soil

Status: research results. No model is promoted. `pah_decline_v1` stays validated only within its recorded Deepwater
Horizon scope, and everything else stays experimental. Metrics are whole-station held-out (ML-T2) unless labelled
otherwise. Negative R² values are kept.

## 1. Target and benchmark (C-BENCH)
- **Cohort:** the ML-T2 core set from `validation/ml_pah_hybrid_benchmark.build_f5_set("core")`.
  - 61 DIVER stations (36 heavy, 25 moderate), 130 post-initial observations, all at 0–2 cm depth.
  - Elapsed time is 0.35–2.59 years after the first campaign (t0).
- **Folds:** the frozen precomputed whole-station 5 folds (12–13 stations per fold), with no station shared between
  training and test.
- **Primary target (change scale):** `obs = ln PAH(t) − ln PAH(t0)`.
- **Absolute scale:** `obs + ln PAH(t0)`. Absolute R² is reported but inflated, because the measured anchor
  ln PAH(t0) is part of both prediction and observation; it cannot pass a gate on its own (GC1).
- **Metrics:** R² = 1 − SSE/SST from prediction-level outputs, plus RMSE, MAE and bias; 90% intervals from a station
  cluster bootstrap with 2,000 replicates.
- **Code:** `src/shoreline_remediation/v8_3_metrics.py`, `validation/v8_3_chemical_experiments.py`.
- **Outputs:** `results/v8_3_experiments/chemical/`.

## 2. Reconstructed existing models (WP3)
Source: `results/v8_3_validation/pah/`.
- 30 of 38 model sets reproduce the frozen metrics exactly. XGB, RandomForest, extended GP_Exact and Hybrid_Bemp drift
  with the current library versions; this is flagged in the outputs.
- `pah_decline_v1` (M1) regenerates exactly. Its change-scale R² is 0.078 [0.015, 0.136], while its absolute-scale R²
  of 0.676 is the figure that earlier summaries quoted.

## 3. Models tested (X-C0, registered before running)
| ID | Structure | Fitted on training stations |
|---|---|---|
| C0 | no change | — |
| C1 (reference) | existing first-order `B_emp_fold`, k per oiling class | taken from reconstruction |
| C1r | refit class first-order through the origin (diagnostic) | k per class |
| C2 | two-pool: `ln(f e^{−k_f t} + (1−f) e^{−k_s t})`, f ∈ [0,1], k_f ∈ [0.5, 20], k_s ∈ [0, 0.5] /yr | f, k_f, k_s |
| C3 | environment-dependent first-order: `k = exp(b0 + b1(ln PAH0 − 7.5) + b2·heavy + b3·est_share0)` | b0–b3 |
| C4 | process-informed `P_v3c_burial_calibrated` (burial dilution) | reconstruction, post hoc |
| C5 | class first-order with empirical-Bayes shrinkage to the pooled k (deviation D4) | k per class |
| C6 | C3 plus an L1 HGBR residual learner on inner station-grouped out-of-fold C3 residuals | C3 + HGBR |
| ML | existing `HGBR_L1_Mono` | reconstruction, post hoc |

Data not represented in these models:
- Temperature, redox, soil organic carbon, microbial and molecular-composition data are not available per cell in
  this cohort, so no mechanism that depends on them is represented.
- Disappearance of total PAH is not evidence of biodegradation. Hopane-normalised decline is a separate diagnostic in
  `results/pah_decline/`.

## 4. Results (core, change scale)
| Model | R² [90%] | RMSE | MAE | Bias | R² diff vs C1 [90%] | Heavy / moderate RMSE | GC1 | GC2 | GC3 |
|---|---|---|---|---|---|---|---|---|---|
| C0 | −0.263 [−0.481, −0.116] | 1.209 | 0.894 | +0.551 | −0.300 | 1.106 / 1.328 | ✗ | ✗ | ✗ |
| **C1 B_emp_fold** | 0.038 [−0.062, 0.119] | 1.055 | 0.769 | +0.026 | ref | 0.918 / 1.208 | ref | ✓ | ref |
| C1r | 0.010 [−0.091, 0.093] | 1.070 | 0.782 | +0.001 | −0.028 [−0.053, −0.010] | 0.933 / 1.224 | ✗ | ✓ | ✓ |
| C2 two-pool | 0.069 [−0.015, 0.133] | 1.038 | 0.762 | −0.017 | +0.031 [0.001, 0.055] | 0.905 / 1.186 | ✓ | ✓ | ✓ |
| C3 env. k | 0.336 [0.184, 0.428] | 0.876 | 0.652 | +0.010 | +0.298 [0.129, 0.421] | 0.862 / 0.894 | ✓ | ✓ | ✓ |
| C5 shrinkage | 0.052 [−0.044, 0.129] | 1.047 | 0.765 | +0.015 | +0.014 [−0.002, 0.028] | 0.914 / 1.196 | ✗ | ✓ | ✓ |
| C6 C3 + residual | 0.348 [0.158, 0.451] | 0.869 | 0.684 | −0.007 | +0.310 [0.094, 0.464] | 0.877 / 0.858 | ✓ | ✓ | ✓ |
| C4 P_v3c (post hoc) | 0.028 [−0.097, 0.109] | 1.060 | 0.798 | −0.052 | −0.009 | 0.897 / 1.238 | ✗ | ✓ | ✓ |
| ML HGBR_L1_Mono (post hoc) | 0.324 [0.205, 0.406] | 0.884 | 0.650 | +0.025 | +0.286 [0.162, 0.385] | 0.833 / 0.945 | ✓ | ✓ | ✓ |

- Absolute-scale R² for the same models: C1 0.481, C3 0.642, C6 0.648, HGBR 0.636, C0 0.319.
- The C3, C6, HGBR and C1 R² and RMSE values were re-checked independently with sklearn from the saved held-out
  predictions.
- **GC4:** C2 fails. The slow-pool rate k_s converged to its lower bound of 0 in 5 of 5 folds (f 0.60–0.85,
  k_f 0.57–1.16 /yr). Over 0.35–2.6 years the data cannot separate a slow pool from a persistent residue, so the
  two-pool structure is not identifiable.
- **C3 coefficients:**
  - b1 (ln PAH0) is +0.27 to +0.49 in every fold, meaning a faster apparent decline at higher initial concentration.
  - b2 (heavy) is negative in every fold.
  - b3 (est_share0) sits at or near its −50 bound in every fold. This coefficient is not identified: 75% of values
    are below 0.013, and a few stations drive it.
- **GC5:** not applicable; no intervals are offered.

## 5. Regression-to-the-mean check (post hoc, D5)
`obs` and `ln PAH0` share the t0 measurement error. A noisy high t0 value therefore predicts an apparent decline even
when the true concentration has not changed. Two checks were added after C3 passed:
1. **Decline rate versus ln PAH0** (station bootstrap, controlling for heavy and est_share0):
   - Intervals from t0 (130): slope −0.43 [−0.66, −0.18] /yr per ln unit.
   - Later intervals between two post-t0 campaigns, whose target excludes the t0 measurement (69 intervals, 40
     stations): slope −0.14 [−0.22, −0.06].
   - A smaller concentration-dependent component remains, but about two thirds of the t0-anchored slope is consistent
     with measurement error.
2. **Held-out skill on later intervals.** The predicted change between consecutive campaigns is the difference of
   held-out predictions:

| Model | R² [90%] | RMSE |
|---|---|---|
| C0 | −0.325 [−0.685, −0.132] | 0.833 |
| C1 B_emp_fold | 0.016 [−0.051, 0.067] | 0.718 |
| C2 | 0.026 [−0.063, 0.098] | 0.715 |
| C3 | 0.007 [−0.153, 0.111] | 0.721 |
| C5 | 0.027 [−0.041, 0.071] | 0.714 |
| C6 | −0.005 [−0.163, 0.110] | 0.726 |
| C4 P_v3c | −0.033 [−0.157, 0.049] | 0.736 |
| ML HGBR_L1_Mono | 0.023 [−0.140, 0.169] | 0.716 |

**Interpretation:**
- Once the t0 measurement is removed from the target, no model has detectable skill beyond a mean decline.
- The ~0.3 change-scale R² of C3, C6 and the existing HGBR therefore comes mainly from predicting the noise of the
  first sample, not from better representation of PAH loss processes.
- The figure is still a valid statement about predicting the next *measured* change from a measured baseline. It is
  not evidence of better process representation.
- Conclusion: although C3 and C6 pass GC1–GC3 as written, no chemical candidate is put forward. The gates were not
  changed.

## 6. Conclusions and research gaps
- The first-order class model remains the best-supported structure. Two-pool kinetics are not identifiable with
  ≤ 2.6 years of follow-up. Process-informed burial dilution (P_v3c) does not improve held-out skill.
- **Measurement error at t0 must be modelled.** Candidate approaches:
  - an errors-in-variables or state-space formulation with replicate-based measurement variance;
  - using the mean of replicate t0 cores where they exist.
- Additional data that could identify real concentration dependence and slow-pool persistence:
  - per-station temperature, redox, organic carbon and hopane-normalised composition;
  - follow-up beyond 3 years.
- The absolute-scale R² (0.48–0.68) must not be quoted as predictive skill.

## 7. Errors-in-variables follow-up (X-C1, owner-requested R² programme)
Code: `validation/v8_3_chemical_eiv.py`. Outputs: `results/v8_3_experiments/chemical_eiv/`.

**Estimating measurement error**
- There are no sample-level replicates. Each cell is the median of 1–6 cores, and the raw DIVER files are absent.
- Reliability λ of ln PAH0 was therefore estimated inside the training folds from the later/anchored slope ratio:
  0.96, 0.30, 0.17, 0.26 and 0.39 per fold.

**Results on the primary metric, later-interval R²** (69 intervals, 40 stations)

| Model | Later-interval R² | Difference from B_emp_fold [90%] |
|---|---|---|
| B_emp_fold (reference) | 0.016 | — |
| C3 with shrunken baseline | 0.006 | — |
| C1 with regression-to-the-mean correction | −0.026 | — |
| Later-interval first-order | 0.030 | +0.014 [−0.089, 0.108] |

- The shrinkage is absorbed by the coefficient in the C3 and later-interval forms, so it changes nothing there.
- Post hoc, the ratio estimator proved biased low on synthetic data. A moment estimator was added as a labelled
  sensitivity analysis; the conclusion is unchanged.

**Conclusion:** with current data, no PAH model has detectable skill beyond a mean first-order decline. Raising PAH R²
needs replicate t0 samples and longer series, not model structure.

## 8. Station process predictors (X-C2, pre-registered; D13)
Code: `validation/v8_3_chem_process.py`. Features: `data/external/v8_3_site_features/` (`scripts/v8_3_site_features.py`).
Outputs: `results/v8_3_experiments/x_c2/`.

**Features, per station**
- CoNED elevation and inundation depth.
- Tidal range. The tide stations are 31–109 km away, so this is coarse.
- Fetch, wave power and distance to open water, from NAIP 2010.
- Nearest CRMS organic matter and bulk density.
- Distance to the Mississippi channel.

**Models**
- K1: first-order decay with k = k0·exp(b′x), ridge-fitted.
- K2: K1 with sign constraints set a priori.
- HGBR_L1: depth 2.

**Later-interval R²** (primary; 69 intervals, 40 stations; 90% station bootstrap)

| Model | R² |
|---|---|
| C1 | 0.016 [−0.051, 0.067] |
| HGBR_L1 | 0.001 [−0.189, 0.172] |
| K2 | −0.127 |
| K1 | −0.472 |

No candidate beats C1. GC1 fails, and none is put forward.

K2's wave-exposure coefficients sit at their zero bound. Disclosure: a key bug in the K2 sign map was found and fixed
after a first run had been seen. The a priori signs were not changed, and the first numbers were discarded.

**Conclusion.** Static site conditions do not explain PAH decline between campaigns in this cohort. With 69 intervals,
the remaining variation is indistinguishable from measurement and sampling noise. An R² near 0.7 would need replicate
cores (measurement variance) and longer follow-up. It cannot be obtained from more covariates.

## 9. Hierarchical measurement-error decay model (X-C3, pre-registered; D15)
Code: `validation/v8_3_x_c3.py`. Outputs: `results/v8_3_experiments/x_c3/`. Tests: `tests/test_v8_3_x_c3.py` (6 passed).

**Model**
- Mixed model of ln PAH against time since each station's first sample, with:
  - a random intercept per station;
  - a common slope;
  - optionally, a random slope and station features on the slope and intercept.
- Variance components are fitted by REML on training stations only.
- A held-out station's later value is predicted from its own samples up to t_i only, which a unit test checks. This is a
  legitimate forecast that uses the station's own past.
- Arms:
  - H0: shrinkage only, no features.
  - H0r: H0 plus a random slope. Added before scoring.
  - H1: X-C2 features on the slope.
  - H2: H1 plus features on the intercept.
  - H1_sign: H1 with the K2 signs.

**Later-interval change** (primary, 69 intervals, R², 90% station-cluster CI)

| Model | R² | ΔR² vs C1 [90%] |
|---|---|---|
| C0 (no change) | −0.325 | |
| C1 | 0.016 | reference |
| HGBR_L1 (X-C2) | 0.001 | |
| H0 | −0.002 | −0.018 [−0.365, 0.203] |
| H0r | 0.040 | +0.024 [−0.265, 0.208] |
| H1 | −0.690 | |
| H2 | −0.427 | |
| H1_sign | −0.140 | |

**Decomposition**
- Correcting measurement noise alone (H0 against C0) gives ΔR² +0.32 [0.001, 0.632]. This only brings the model up to
  C1.
- Station features on the decay rate reduce held-out skill (H1 against H0: −0.69 [−1.50, −0.19]).
- No arm passes GC1.
- On the secondary first-to-later change scale, H0 reaches R² 0.29 and passes GC1–GC3. That gain is the correction of
  the noisy first sample (regression to the mean) on a target registered as contaminated by it. It is not process
  skill, and it is not the primary target.

**Not run.** The compound-ratio target needs analyte-level data. The repository holds summed PAH only for these
stations, and the EVTHD analyte file was not opened because that track is closed.

**Checks**
- The orchestrator recomputed R² with sklearn, and the values match.
- The observed changes are identical to X-C2's.
- The comparators reproduce X-C2 to within 5e-8.

**Reading.** With 61 stations and one to three post-spill samples each, PAH decline between later campaigns is not
predictable beyond noise correction. The station-level random slope variance is unidentified in most folds.
