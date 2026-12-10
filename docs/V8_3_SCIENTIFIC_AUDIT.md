# V8.3 scientific audit (WP1)

**Branch:** `model_v8.1`. V8.3 is a release designation, not a new branch.
**Audit start:** V8.2 head `22be480`. Its baseline full suite, run per file, gave 145 files, 2,426 passed, 0 failed
and 3 skipped.

**Supporting files:**
- Model, registry and metric inventory: [`V8_3_MODEL_INVENTORY.md`](V8_3_MODEL_INVENTORY.md).
- Reconstructed held-out metrics: `results/v8_3_validation/`.
- Data sources: [`V8_3_DATA_INVENTORY.md`](V8_3_DATA_INVENTORY.md).

## 1. What is deployed, experimental, legacy and rejected
| Status | Models |
|---|---|
| Validated, Deepwater Horizon scope only | `edge_loss_v1` (OLS_M1 marsh-edge retreat), `pah_decline_v1` (censored first-order PAH decline) |
| Experimental | `veg_recovery_v1` (M2), oil-excess, sand-beach persistence, mangrove outcomes (one spill), composer |
| Failed promotion gates | F5 process v2/v3; D32 composer bias; ML-T1/ML-T2 learners; Phase C coupling; V6.4 hierarchical arms |
| Legacy, kept for comparison | rule-based learners on synthetic labels (`make_synthetic_dataset`, flagged F13); legacy 5/6 replay |
| Closed or reserved | EVTHD, Refugio, CWV-1.0, HT-1.0, Texas post-2018 hold-out (untouched in V8.3) |

V8.3 changed no registry status.

## 2. Reconstructed held-out metrics (WP3; R² = 1 − SSE/SST from prediction-level outputs)
### Erosion: P-BENCH, 2010–2015 edge retreat (m/yr), leave-one-basin-out, 12,696 cells
| Model | R² [90% block bootstrap] | RMSE | MAE | Bias |
|---|---|---|---|---|
| M0 training mean | −0.012 [−0.018, −0.008] | 2.301 | 1.416 | +0.021 |
| **OLS_M1 (edge_loss_v1, deployed)** | **0.0842 [0.061, 0.107]** | **2.189** | 1.296 | +0.009 |
| Spline_GAM_L1 | 0.1037 [0.082, 0.125] | 2.165 | 1.242 | +0.075 |
| XGB_Quantile_Mono (drifts, see below) | 0.1046 | 2.164 | 1.251 | +0.044 |
| GP_Block_Exact | −0.075 | 2.371 | 1.490 | −0.035 |

- The R² values quoted in the prompt (deployed ≈ 0.0842, best Spline GAM L1 ≈ 0.1037) are confirmed from predictions.
- 11 of 19 frozen MAEs reproduce to 1e-6. The 8 tree, boosting and GP models drift under scikit-learn 1.9.1 and
  xgboost 3.4.1; this is documented in `results/v8_3_validation/erosion/README.md`.
- Interval coverage of OLS_M1 is 0.9005, from out-of-fold cross-conformal intervals. The 0.90 on the card is
  calibrated in sample (flag F8).

### PAH: C-BENCH, core set, 61 stations / 130 observations, whole-station 5-fold
- Change-scale R² (ln PAH(t) − ln PAH(t0)):
  - B_emp_fold: 0.038 [−0.062, 0.119], RMSE 1.055.
  - `pah_decline_v1` regenerated: 0.078 [0.015, 0.136].
  - HGBR_L1_Mono: 0.324.
  - M0 (no change): −0.263.
- Absolute-scale R² is much higher (B_emp 0.481, `pah_decline_v1` 0.676) because the measured anchor ln PAH(t0) sits on
  both sides of the comparison. Earlier summaries quoted absolute-scale skill only.
- 30 of 38 frozen model sets reproduce exactly.

### Vegetation: B-BENCH, lnRR, leave-one-study-out (LOSO), 37 units / 9 studies
- The best study-weighted R² is M1 at 0.028.
- M0 −0.123, M2 (`veg_recovery_v1`) −0.017.
- Every model's R² is negative on the heavy-oiling subset.
- Every frozen study-averaged MAE reproduces exactly.

## 3. Diagnosis: why held-out R² is low
| Cause | Evidence | Pillar |
|---|---|---|
| Unstructured cell-scale variance (noise or sub-cell processes) | γ(100 m)/variance = 0.29–0.42 per basin for the observed retreat rate (X-D0): adjacent 100 m cells differ by a third of the total variance | Physical |
| Missing spatially structured processes | Held-out residual Moran's I 0.36–0.48 within 300 m, p = 0.005 in every basin, for both OLS_M1 and E2 OLS | Physical |
| Insufficient predictors | Hydrodynamic and geomorphic predictors add R² +0.037 to +0.048 (X-P0); soil, vegetation and oiling predictors worsen transfer | Physical |
| Transferability (basin heterogeneity) | Breton R² 0.005 for OLS_M1; bias by basin −0.43 to +0.56 m/yr; GP spatial kernels transfer worst | Physical |
| Sample size | Learning curve flattens (E2 OLS R² 0.106 at 50% of training blocks, 0.118 at 100%); 4 heavy-oiling vegetation studies; 61 PAH stations | All |
| Measurement noise in the anchor | Change-scale skill of C3 and HGBR (0.32–0.35) vanishes on later intervals that exclude the t0 measurement (R² ≈ 0) | Chemical |
| Structural inadequacy and non-identifiability | Two-pool PAH kinetics: k_slow at its 0 bound in 5/5 folds; asymptotic vegetation recovery does not pass GB1 | Chemical, biological |
| Leverage | Silliman 2010 zone-1 unit (lnRR −3.14) dominates vegetation errors in the first 1.5 years | Biological |
| Collinearity | Variance inflation factors of 97 (log directional fetch), 68 (log wave power) and 46 (log fetch) | Physical |

## 4. Leakage review
- All V8.3 fits are inside the training folds:
  - basin folds (erosion);
  - frozen station folds with no shared station, asserted in code (PAH);
  - study folds (vegetation).
- Physical residual learners (E6, C6) use inner grouped out-of-fold residuals: 2 km blocks for erosion, stations for
  PAH.
- Predictors are pre-2010 or forecast-time. Retrospective 2010–2015 storm columns are isolated in arm R1 and never gated.
- Two CRMS caveats:
  - CRMS values are interpolated by inverse distance within 10 km, and 24% of Breton cells borrow values from stations
    across the basin boundary. This is spatial, not target, leakage. It is disclosed, and those families worsened
    results.
  - CRMS post-2016 columns are excluded from models.
- PAH regression to the mean is not leakage, but it inflates change-scale skill. See
  [`V8_3_CHEMICAL_MODEL.md`](V8_3_CHEMICAL_MODEL.md) §5.

## 5. Missing metrics before V8.3 (now filled or still open)
- **Filled:**
  - held-out per-unit predictions for erosion, PAH and vegetation (flag F11), exported under
    `results/v8_3_validation/`;
  - R² and RMSE with block, station and study bootstrap intervals;
  - PAH change-scale metrics.
- **Still open:**
  - per-unit held-out outputs for the beach, mangrove, composer and V6.4 retreat models;
  - raw DIVER sample files needed to regenerate `pah_decline_v1` from source (flag F10).

## 6. Inventory flags carried forward
Flags F1–F15 in the model inventory remain open documentation and registry items, with two exceptions:
- F8 and F11 are addressed by the WP3 exports.
- F14 is resolved: all metrics are now recomputed under the WP2 engine.

No flag changes a registry status.
