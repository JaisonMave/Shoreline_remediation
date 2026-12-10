# V8.3 validation report

This report covers what was validated, how it was validated, and what the results mean. Full tables are in
[`V8_3_MODEL_COMPARISON.md`](V8_3_MODEL_COMPARISON.md); pillar detail is in the PHYSICAL, CHEMICAL and BIOLOGICAL model
documents.

## 1. Validation engine (WP2)
**Module:** `src/shoreline_remediation/v8_3_metrics.py`, tested by `tests/test_v8_3_metrics.py`. The tests cross-check
against scikit-learn and cover negative R², constant targets, missing values, weights and log transforms.

**Metrics:**
- **R²** = 1 − SSE/SST about the (weighted) observed mean. It is negative when the model is worse than the mean, and
  undefined (`None`, status `undefined_constant_target`) when SST = 0. It is never computed as squared correlation.
- **RMSE**, MAE, median absolute error.
- **Bias** = mean(predicted − observed).
- **nRMSE**, with the SD and the range as denominators.
- **Pearson r** and **Lin CCC**.
- **Skill** = 1 − RMSE / RMSE of a stated baseline.
- **Interval coverage**, width and Winkler score.

**Group metrics:**
- Group-weighted metrics give each group (basin, station or study) equal total weight. The weighted target mean uses
  the same weights.
- Uncertainty comes from a cluster bootstrap over the group unit: 2 km block, station or study.
- Paired differences use the same resamples for both models.

**Prediction exports:** written under `results/v8_3_validation/`, with a manifest (row count, SHA-256, protocol,
units, transform). Columns:
- observation ID, model and version;
- observed, predicted, baseline and residual values;
- target, units and transform;
- fold, protocol, group IDs, coordinates where available, oiling severity, bounds and provenance.

**Excluded from git:** long CSV and parquet copies over 50 MB. Compressed wide CSVs are committed instead.

## 2. Protocols
| Pillar | Benchmark | Unit held out | Groups | Notes |
|---|---|---|---|---|
| Physical | P-BENCH, 12,696 NAIP cells, 2010–2015 retreat | basin (ML-T1, leave-one-basin-out) | 3 | interval calibration is cross-conformal inside the training basins |
| Chemical | C-BENCH, 61 stations / 130 observations | station (ML-T2, frozen 5 folds) | 61 | change scale is primary; absolute scale is reported but cannot pass |
| Biological | B-BENCH, 37 units | study (leave-one-study-out) | 9 (heavy: 4) | study-weighted primary |

- Preprocessing, tuning, calibration and residual learners are all fitted inside the training folds (see
  [`V8_3_SCIENTIFIC_AUDIT.md`](V8_3_SCIENTIFIC_AUDIT.md) §4).
- Training and in-sample figures are reported only as diagnostics (`results/v8_3_experiments/training_fit.csv`).
- No temporal hold-out exists for erosion beyond the single 2010–2015 interval.
- The Texas post-2018 hold-out was not used.

## 3. Results against pre-registered gates (WP10)
The gates were registered before any V8.3 experiment (`docs/autonomous_v8_3/ACCEPTANCE_GATES.md`) and were not
changed afterwards.

| Pillar | Best new candidate | Gate outcome | Why |
|---|---|---|---|
| Physical | E2 OLS, hydrodynamic + geomorphic: held-out R² 0.132 vs 0.084 (Δ +0.048 [0.029, 0.065]), RMSE 2.131 vs 2.189 | **Fail** (GP3) | Pooled bias +0.144 m/yr exceeds the limit of \|bias_ref\| + 0.05 = 0.059. Coverage in Barataria is 0.815 |
| Chemical | C3 environment-dependent k: change R² 0.336 vs 0.038 (Δ +0.298 [0.129, 0.421]) | GC1–GC3 pass as written; **not put forward** | The gain disappears on later intervals that exclude the t0 measurement (R² 0.007), consistent with regression to the mean (post hoc check, D5) |
| Chemical | C2 two-pool | **Fail** (GC4) | Slow-pool rate at its bound in 5/5 folds |
| Biological | B3: study-weighted RMSE 0.587 vs 0.648 | **Fail** (GB1) | Δ RMSE −0.060 [−0.186, +0.053]; the interval includes 0 |
| Biological | B5 (heavy subset) | **Fail** (GB2) | Δ +0.002 [−0.003, 0.010] |
| Integrated | any coupling | **Not offered** | No coupling improves held-out skill; K3 is untestable |

**Research milestones for erosion** (R² ≥ 0.25 / 0.40 / 0.60): none reached. The best held-out R² on P-BENCH is
0.132.

## 4. Verification
- Every headline R² and RMSE in these documents was recomputed independently with scikit-learn from the saved held-out
  predictions:
  - erosion OLS_M1 and Spline_GAM_L1;
  - PAH C3, C6, HGBR and B_emp_fold;
  - vegetation M0 and M1.
- Frozen MAEs reproduce exactly:
  - erosion: 11 of 19;
  - PAH: 30 of 38 model sets;
  - vegetation: all.
- Every non-reproducing model is a tree-, boosting- or GP-based learner whose library version changed. The frozen files
  remain the record for those models.

## 5. Interpretation
- **Physical:** better wave-exposure and shoreline-geometry predictors give a small, statistically clear R² gain under
  basin transfer, but they introduce basin-level bias. Most remaining variance is either unstructured at 100 m or
  spatially structured by processes not represented (residual Moran's I 0.36–0.48).
- **Chemical:** no tested structure predicts PAH decline beyond a mean first-order rate once regression to the mean is
  removed.
- **Biological:** with 9 studies (4 heavy), no recovery curve transfers between studies better than the training mean
  in a way the data can confirm.
- These are transparent negative results. No model was promoted, and the deployed models remain the operational
  references within their recorded scope.
