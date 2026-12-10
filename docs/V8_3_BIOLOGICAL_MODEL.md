# V8.3 biological pillar: salt-marsh vegetation recovery after oiling

Status: research results. No model is promoted. `veg_recovery_v1` (M2) remains experimental. Every metric is
leave-one-study-out (LOSO) held-out unless it is labelled otherwise. Negative R² values are kept.

## 1. Target and benchmark (B-BENCH)
- **Target:** `lnRR = ln((oiled cover + 1) / (reference cover + 1))` per study, zone and year.
- **Time:** t = years since 2010 + 0.5.
- **Units:** 37 units from 9 study groups; heavy-oiling subset 22 units from 4 studies.
- **Source:** `results/veg_recovery/units.csv`, from the Zengel 2022 compilation.
- **Weighting:** study-weighted metrics give each study equal weight; observation-weighted metrics weight each unit
  equally.
- **Secondary target:** relative cover (oiled/reference), from exp(lnRR). This is a median back-transform with no
  smearing, stated explicitly.

## 2. Reconstructed existing models (WP3)
Source: `results/v8_3_validation/vegetation/`. Every frozen study-averaged MAE reproduces exactly, including the
prompt's M0 0.4495, M1 0.4103, M2 0.4173, M3 0.4257 and heavy M2 0.5882 vs M0 0.5003.

| Model | Study-weighted R² (lnRR) | Study-weighted RMSE | Observation R² | Heavy study-weighted R² / RMSE |
|---|---|---|---|---|
| M0 training mean | −0.123 | 0.648 | −0.066 | −0.048 / 0.747 |
| M1 | **0.028** | **0.603** | −0.031 | −0.196 / 0.798 |
| M2 (veg_recovery_v1) | −0.017 | 0.616 | −0.074 | −0.278 / 0.825 |
| M3 | −0.190 | 0.667 | −0.141 | −0.099 / 0.765 |
| M4 / M5 / M6 (V6.4) | −0.102 / −0.044 / −0.002 | 0.642 / 0.625 / 0.612 | −0.198 / −0.111 / −0.046 | −0.438 / −0.330 / −0.291 |

No vegetation model explains held-out variance across studies; the best study-weighted R² is 0.03. On the
relative-cover scale every model except heavy M3 has negative R².

## 3. New models (X-B0, WP6)
Registered before results. Source: `results/v8_3_experiments/biological/`.
- **B2:** asymptotic recovery with incomplete recovery allowed, `V(t) = V∞ − (V∞ − V0)·exp(−k t)`.
  - Bounded least squares, V∞ ∈ [−3, 0.5].
  - M2 is the special case V∞ = 0.
- **B3:** B2 with partial pooling by study, so each study carries equal total weight. This is the shrinkage available
  without study covariates for a held-out study.
- **B5:** penalised natural spline in log t, with the ridge penalty chosen by inner LOSO.
- **B6:** B2 anchored on the held-out study's first measured survey. It is a different cohort (later units only) and
  cannot be gated.
- **B4 (Bayesian hierarchical) and B7 (process ML):** NO-GO for sample size. Nine studies cannot identify study-level
  variance in three curve parameters.

| Model | Study-weighted RMSE | Δ vs M0 [90% study bootstrap] | Study-weighted R² | Heavy ΔRMSE vs M0 [90%] | Studies worse than M0 |
|---|---|---|---|---|---|
| M1 | 0.603 | −0.045 [−0.156, +0.069] | 0.028 | +0.051 [−0.039, +0.159] | 4 / 9 |
| B2 | 0.607 | −0.041 [−0.151, +0.068] | 0.015 | +0.074 [−0.031, +0.203] | 3 / 9 |
| **B3** | **0.588** | −0.060 [−0.186, +0.053] | **0.076** | +0.074 [−0.026, +0.200] | 4 / 9 |
| B5 | 0.607 | −0.040 [−0.135, +0.036] | 0.013 | +0.002 [−0.003, +0.010] | 4 / 9 |

**Gate verdict: no candidate.**
- **GB1 (study-weighted RMSE interval below 0):** no model passes.
- **GB2 (heavy oiling not worse):** B5 is closest, at +0.002 with upper bound 0.010, but its point difference is above
  0. B2 and B3 are worse on heavy oiling.

B6 anchoring on the first survey is worse than the population curve (later-unit RMSE 0.61 vs M0 0.40). Persistence of
the first survey value is far worse (RMSE 1.14). Measured first-year damage is a poor guide to later recovery.

## 4. Why heavy-oiling performance is poor (diagnosis)
- **Errors concentrate in the first 1.5 years.**
  - Held-out RMSE for 0–1.5 y units is about 1.0 for M0 and 1.13 for M2 on the heavy subset.
  - For units older than 3.5 y it is 0.26–0.34.
- **One extreme early unit dominates the error.** Silliman 2010 zone 1 (lnRR −3.14; cover 2.6% vs 81%) shows
  near-complete dieback at heavily oiled marsh edges.
  - When it is held out, curves fitted to the other studies predict mild damage.
  - When it is in training, its leverage pulls the fitted damage amplitude down for every other study.
- **Only 4 heavy studies.**
  - A curve family with 2–3 parameters cannot learn how damage amplitude depends on exposure.
  - Initial damage is not predictable from the information available (oiling class alone).
- **Recovery dynamics differ in shape between studies.**
  - Some show recovery within 2 years, others none by year 3 (Willis, Hester).
  - Some show overshoot (Hughes and Cebrian, lnRR > 0 at 5–6 years).
  - No single population curve fits both.

## 5. What would raise skill
1. Covariates of initial damage at the unit level: PAH or TPH in sediment, oiling thickness, and whether treatment
   occurred (cutting, raking).
   - These need the unit-level Zengel/NRDA tables linked to the cover units.
   - The current panel carries oiling class only.
2. More independent studies of heavily oiled marsh: at least 8–10 for a hierarchical model with partial pooling of V∞
   and k.
3. Remote-sensing time series (Landsat/Sentinel-2 NDVI) calibrated against field cover at the same plots.
   - NDVI is not cover, so the calibration must be fitted and validated first.
   - The V8.2 Landsat indicators are tide-confounded in 2 of 6 blocks.
4. A separate model of the mortality versus no-mortality outcome (classification) before the recovery curve. The
   heavy-oiling error is mostly about whether dieback happened.

## 6. Site process predictors (X-B1, pre-registered; D13): BLOCKED
Only 2 of the 9 B-BENCH studies have documented site coordinates in the repository: Zengel (B), and Zengel (A) with an
unverified label match. Both are at Bay Jimmy. The rule set before scoring required at least 5 located studies, so no
model was scored. Coordinates were not geocoded from study names.

To unblock: site coordinates for Cebrian, Hester, Hughes, McClenahan, Rabalais, Silliman and Willis, taken from the
original publications and verified by a person. Even then, 9 study groups limit any leave-one-study-out (LOSO) R².
