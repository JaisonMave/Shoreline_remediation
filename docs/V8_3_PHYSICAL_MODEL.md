# V8.3 physical pillar: marsh-edge erosion

Status: research results. No model is promoted, and `edge_loss_v1` (OLS_M1) remains the deployed model. Every number
below is a held-out (leave-one-basin-out) result unless it is labelled otherwise. Predictive R² = 1 − SSE/SST is
computed on held-out predictions; negative values are kept.

## 1. Target and benchmark
- **Target:** NAIP marsh-edge retreat rate, 2010–2015, in m/yr per 100 m edge cell (positive = land lost).
- **Cells:** 12,696 in-scope Louisiana cells (Terrebonne 4,104, Barataria 5,386, Breton 3,206).
- **Protocol:** ML-T1, leave-one-basin-out (LOBO). Benchmark P-BENCH, gates in `docs/autonomous_v8_3/ACCEPTANCE_GATES.md` §1.
- **Forecast-time rule:** a predictor must be fixed at the 2010 NAIP imagery or earlier. Storm forcing inside the
  outcome window is retrospective and kept in a separate arm (R1).

## 2. Reconstructed existing models (WP3)
Source: `results/v8_3_validation/erosion/`. These are held-out predictions re-run in-process.
- 11 of 19 models reproduce the frozen MAE to 1e-6.
- Eight differ, attributed to library versions (see the README in that folder).

| Model | Held-out R² [90% block bootstrap] | RMSE (m/yr) | MAE | Bias | 90% cross-conformal coverage |
|---|---|---|---|---|---|
| M0 (training mean) | −0.012 [−0.018, −0.008] | 2.301 | 1.417 | +0.021 | 0.896 |
| OLS_M1 (edge_loss_v1, deployed) | **0.084** [0.061, 0.107] | **2.189** | 1.296 | +0.009 | 0.901 |
| Spline_GAM_L1 | 0.104 [0.082, 0.125] | 2.165 | 1.242 | +0.075 | 0.895 |
| XGB_Quantile_Mono (re-run, differs from frozen) | 0.105 [0.083, 0.126] | 2.164 | 1.251 | +0.044 | 0.897 |
| Quantile_L1 / Huber | 0.096 | 2.174 | 1.249 / 1.252 | +0.048 / +0.054 | 0.895 |
| HGBR_L1_Mono | 0.094 | 2.177 | 1.266 | +0.045 | 0.897 |
| GP_Block_Exact | −0.075 | 2.371 | 1.490 | −0.035 | 0.897 |

Notes:
- The prompt's reconstructed values (OLS 0.0842, Spline GAM L1 0.1037) are confirmed from prediction-level outputs.
- OLS_M1 by basin: Barataria R² 0.120, Terrebonne 0.060, Breton 0.005.
- Basin-equal-weighted R² is 0.073.
- On heavy-oiling cells R² is 0.103 (n = 552).

## 3. New process predictors (WP4, WP12)
These are leakage-safe predictors built from data dated before the outcome window.
- **Physical:** `data/external/v8_3_physical/`, script `scripts/v8_3_physical_features.py`.
  - **2010 NAIP land/water mosaic, 16 m, all three basins.**
    - 16-direction fetch; its mean matches the existing `fetch_mean_m` with r = 0.9999.
    - Shoreline orientation, land fraction at 100, 250 and 500 m, edge density, fragmentation.
  - **Wind climatology, NOAA CO-OPS 2005–2009.**
    - Grand Isle 8761724 and Pilots Station East 8760922.
    - These are the only two Louisiana stations with pre-2010 wind; there are gaps in 2007 and 2008.
  - **Fetch-limited shallow-water waves:**
    - Young & Verhagen (1996) form, fixed depth 1.5 m, with 1.0 and 2.5 m as sensitivity columns.
    - Wave power P = ρg²H²T/(64π).
    - Onshore wave power is P weighted by the cosine between the shore normal and the wave direction.
    - The formula coefficients are flagged "to verify" in `SOURCE.md`.
  - **HURDAT2 storm distances:**
    - Pre-2010 storms (Katrina, Rita, Gustav, Ike) are forecast-time predictors.
    - 2010–2015 storms (Isaac 2012 and others) are retrospective only.
- **Sediment, hydrology and vegetation:** `data/external/v8_3_crms_features/`.
  - CRMS samples up to 2009: bulk density, organic matter, organic density and moisture (0–24 cm); growing-season
    flooding, water level, salinity, NDVI and cover.
  - Values are inverse-distance-weighted from at most 3 CRMS sites within 10 km.
  - 382 sites with pre-2010 soil data. Cells in Breton borrow donors from another basin for 24%.
  - Sand, silt, clay and biomass exist only after 2016. They are kept in separate `post_` columns and are not used.

Wave power correlates 0.95 with fetch, so most of its information was already in `edge_loss_v1`. What is new is the
directional weighting toward the dominant wave direction.

## 4. Structured experiment X-P0 (WP4, WP9)
- **Registration:** `docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv`, entered before results.
- **Cohort:** the fixed common cohort is the 11,048 cells with every predictor present (attrition: Barataria 487,
  Breton 522, Terrebonne 639 cells).
- **Protocol:** LOBO; all tuning inside training folds.
- **Source:** `results/v8_3_experiments/physical/leaderboard.csv`.

| Arm | OLS R² | Spline GAM L1 R² | HGBR L1 R² | Best ΔR² vs E0 OLS [90%] |
|---|---|---|---|---|
| E0 exposure (4 terms) | 0.080 | 0.103 | 0.084 | Spline +0.023 [0.011, 0.035] |
| E1 + hydrodynamics | **0.117** | −0.017 | 0.088 | OLS +0.037 [0.021, 0.053] |
| E2 + geomorphology | **0.118** | 0.008 | 0.103 | OLS +0.038 [0.019, 0.056] |
| E3 + CRMS sediment | 0.057 | −0.157 | 0.097 | HGBR +0.017 [0.001, 0.033] |
| E4 + CRMS vegetation/hydrology | −0.000 | −0.358 | 0.055 | none |
| E5 + SCAT oiling | 0.017 | −0.437 | 0.068 | none |
| E6 physics (b0 + a·P_onshore) + HGBR residual | – | – | 0.081 | +0.001 [−0.021, 0.023] |
| R1 retrospective storms (not forecast-time) | −3.935 | – | 0.090 | none |

Findings:
1. **Directional wave exposure and shoreline geometry are the only families that add transferable skill.**
   - Plain OLS improves R² by about 0.04.
   - Flexible learners do not exploit them across basins: the spline GAM degrades sharply because the basins occupy
     different parts of the predictor space, and its splines extrapolate.
2. **CRMS sediment, vegetation and hydrology fields reduce cross-basin skill.**
   - They are smooth regional interpolations from sparse inland sites.
   - Their between-basin differences act as basin identifiers. Within one basin they may carry information, but across
     basins they mostly transfer basin offsets.
   - These are measured negative results, not evidence that soil strength is unimportant. Cell-scale shear strength and
     erodibility were not available.
3. **The simple physical law E = b0 + a·P adds nothing beyond the OLS terms.**
   - Wave power at the available resolution (two wind stations, constant depth) explains little beyond fetch.
   - Calling E6 "mechanistic" would overstate it: it is a one-predictor physical calibration plus a residual learner.
4. **Storm forcing inside 2010–2015 (R1) is not usable as a cross-basin predictor.**
   - Isaac's distance is nearly constant within a basin and confounded with it, and OLS extrapolates catastrophically
     (R² −3.9).
   - Storm effects need event-resolved targets, not a 5-year mean rate.
5. **Oiling class (E5) does not add transferable skill**, which agrees with the V6.4 finding (F15).

## 5. Gate evaluation on P-BENCH (WP10)
Source: `results/v8_3_experiments/physical/gates.csv`, all 12,696 cells. This is a post-selection evaluation: the arms
were chosen after X-P0 on an overlapping cohort.

| Arm | R² | RMSE | MAE | Bias | ΔR² vs OLS_M1 [90%] | GP1 | GP2 | GP3 | GP4 | GP5 | GP6 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| OLS_M1 (reference) | 0.084 | 2.189 | 1.296 | +0.009 | – | – | – | – | – | – | – |
| E1 OLS | 0.125 | 2.139 | 1.257 | +0.159 | +0.041 [0.025, 0.057] | pass | pass | **fail** | pass | pass | pass |
| E2 OLS | **0.132** | **2.131** | 1.275 | +0.144 | +0.048 [0.029, 0.065] | pass | pass | **fail** | pass | pass | pass |
| E2 HGBR L1 | 0.104 | 2.165 | 1.287 | −0.182 | +0.020 [0.008, 0.032] | pass | pass | **fail** | pass | pass | pass |

**Verdict: no candidate.**
- The best forecast-time model (E2 OLS) raises held-out R² from 0.084 to 0.132 and lowers RMSE by 0.058 m/yr.
- Its mean bias is +0.14 m/yr, against a frozen limit of 0.059.
- The bias is a cross-basin intercept shift: held-out RMSE falls in all three basins, but held-out Barataria coverage
  falls to 0.81–0.84.
- Under the frozen rules it cannot replace `edge_loss_v1`. The gate is not changed after the result.

The research milestone R² ≥ 0.25 is not reached by any forecast-time model.

## 6. Why erosion R² stays low, and what would raise it
- **Target noise:** a 5-year rate from two NAIP classifications.
  - The land-fraction change of a 100 m cell carries classification and tide-stage error.
  - V8.2 WP11 showed tide stage changes Landsat indicators in 2 of 6 blocks.
  - Much of the cell-to-cell variance is measurement noise that no predictor can explain.
- **Missing processes at cell scale:**
  - Edge-scarp height and bank elevation (3DEP/CoNED pre-2010 vintage only).
  - Sediment shear strength and erodibility; root biomass at the edge.
  - Boat wakes and channel proximity.
  - Event-resolved wave and surge exposure.
- **Heterogeneity between basins:** basin-level offsets dominate LOBO error. A hierarchical model with basin effects
  cannot predict a new basin without local calibration data.
- **Recommended next data, in priority order:**
  1. Repeat shoreline positions with uncertainty (USGS, CRMS), to estimate target noise and attenuation-corrected R².
  2. Pre-2010 topobathymetry (CoNED) for scarp height.
  3. Hindcast waves (WIS/WW3) at the edge, replacing two-station wind climatology.
  4. Field erodibility (CSM or jet tests).
- The Texas post-2018 hold-out remains unspent.

## 7. Diagnostics X-D0 (WP9; descriptive, selects nothing)
Source: `validation/v8_3_residual_diagnostics.py` → `results/v8_3_experiments/diagnostics/`.

**Semivariogram at 100 m**
- γ(100 m)/variance of the observed rate is 0.29–0.42 per basin. Adjacent 100 m cells already differ by about a third
  of the total variance.
- This is an indicator, not a formal measurement-error estimate. It is consistent with substantial unstructured
  cell-scale variance, which limits any cell-scale R².

**Residual autocorrelation**
- Held-out residual Moran's I within 300 m is 0.36–0.48 (permutation p = 0.005, the floor for 199 permutations) in
  every basin, for both OLS_M1 and E2 OLS.
- Spatially structured processes therefore remain unexplained.
- For E2 OLS, the residual semivariance still rises to 0.73–0.83 of the target variance at 5 km.

**Learning curve (E2 OLS, LOBO, training 2 km blocks subsampled, 5 seeds)**

| Share of training blocks | 10% | 25% | 50% | 100% |
|---|---|---|---|---|
| Held-out R² | −0.104 | 0.061 | 0.106 | 0.118 |

The curve is flattening. More cells from the same three basins are unlikely to add much; new basins or better
predictors would.

**Basin × oiling breakdown**
- Heavy cells in Terrebonne (n = 16) and moderate cells in Breton (n = 48) have negative R² under both models.
- Breton non-oiled cells are under-predicted by about 0.5 m/yr.

**Collinearity**
- Variance inflation factors: log directional fetch 97, log wave power 68, log fetch 46, Gustav/Ike distance about 19.
- Individual exposure coefficients are not interpretable. Only their combined prediction is evaluated.

## 8. Owner-requested R² programme (X-P1, X-S1, X-I1; pre-registered as D6)
Code: `validation/v8_3_physical_r2.py`. Outputs: `results/v8_3_experiments/physical_r2/`. The headline R² and RMSE
values were recomputed independently with scikit-learn.

**X-P1: spatial-context predictors**
- Predictors: means within a 300 m, 1 km and 2 km radius, a pre-rate standard deviation, and distance to open water.
- Cohort and folds: P-BENCH, 12,696 cells, leave-one-basin-out.
- Result: no arm beats OLS_M1, whose held-out R² is 0.084.

| Arm | Held-out R² | RMSE | ΔR² vs OLS_M1 [90%] |
|---|---|---|---|
| P1:ExtraTrees (best) | 0.074 | 2.201 | −0.011 [−0.026, +0.005] |
| P1:OLS | 0.057 | — | — |
| P1:HGBR | 0.058 | — | — |

- Bias-controlled variants do no better.
- The gate run on the best arm fails GP1, GP2 and GP3.
- Context features overfit basin-specific structure and do not transfer.

**X-S1: spatial support (separately labelled targets, never gated)**
- Aggregating to 500 m, 1 km or 2 km blocks does not raise R². OLS_M1 gives 0.078, 0.066 and 0.064; refits give
  0.05–0.07.
- The observed standard deviation falls only from 2.29 to 1.96 m/yr, so the unexplained variance is spatially coherent
  within each basin rather than independent cell noise.
- This qualifies the X-D0 noise reading.

**X-I1: within-basin interpolation (quarantined, not transfer)**
- Even with observed cells in the same basin, the best model (HGBR on P1 features) reaches only R² 0.204 pooled
  (0.18–0.22 per basin).
- A spatial residual model adds nothing.

**Implication for the owner's 0.7 target**
- No model, feature set or support scale reaches it with the current predictors and single-interval target. Neither
  transfer nor interpolation exceeds 0.21.
- The variance that remains is coherent at kilometre scale but is not explained by any available forecast-time
  predictor.
- The next step is new data: a second NAIP interval for a temporal test (2015 and 2019 imagery is reachable; see
  `docs/V8_3_DATA_ACQUISITION_R2.md`), and hydrodynamic forcing. The WIS hindcast is blocked here.

## 9. Temporal repeatability and transfer (X-T1, pre-registered)
Code: `validation/v8_3_temporal.py`. Outputs: `results/v8_3_experiments/temporal/`. The panel is the existing Barataria
NAIP panel, 2010 / 2015 / 2017, 4,241 cells. Of these, 3,773 are shared with P-BENCH, and their 2010–2015 rates are
identical to P-BENCH.

**Repeatability**
- Cell retreat in 2015–2017 is unrelated to retreat in 2010–2015: Pearson 0.004, Spearman 0.22, out-of-fold R² −0.012.
  Block means behave the same way.
- Persistence (predicting the earlier rate) gives R² −0.31, worse than the training mean.

**Temporal transfer**
- OLS models fitted on 2010–2015 predict 2015–2017 with R² 0.032 [0.010, 0.051] (E0) and 0.035 (E2).
- This is small but beats both baselines.

**Within-Barataria interpolation** (2 km-block CV; not transfer)
- E2 R² 0.250 for the 2010–2015 target.
- E2 R² 0.274 for 2010–2017. This is a different target, and it overlaps the first.

**Reading**
- At cell scale, the retreat rate measured over 2–5 years is not a repeatable property of a cell.
- Two things cannot be separated with these data: measurement noise in short-interval NAIP rates, and genuine changes
  in rate regime (for example storms such as Isaac in 2012).
- Either way, the empirical ceiling for a cell-scale forecast of a short-interval rate is far below 0.7. A held-out R²
  of 0.7 is not attainable for this target with any model.
- Higher R² would need a different, more repeatable target, measured with repeat surveys and error estimates. Examples:
  multi-decadal shoreline-position change, or area loss per marsh segment. That target would be specified, labelled and
  validated as a new benchmark.

## 10. Long-interval and segment-scale target (X-LT1) and wave-power laws (X-LT2), pre-registered
Code: `validation/v8_3_long_term.py`. Outputs: `results/v8_3_experiments/long_term/`. Tests: `tests/test_v8_3_long_term.py`.
NAIP 2023 land fractions were extracted for the P-BENCH cells with the unchanged classifier
(`data/external/v8_3_naip_lt/`). Targets:
- **LT-cell:** 2010–2023 retreat rate per cell, with the P-BENCH filters. 11,224 of the 12,696 cells pass at the
  registered 0.10 tile-QC threshold; the block-share filter removes most of the rest.
- **LT-seg:** mean per SCAT segment, segments with at least 5 cells (n = 418).
- **LT-1km:** mean per 1 km block, blocks with at least 5 cells (n = 803).

**Repeatability: 2010–2015 vs 2015–2023 rates**

| Level | n | Pearson | Spearman | OOF R² |
|---|---|---|---|---|
| cell | 11,224 | 0.088 | 0.286 | 0.004 |
| segment | 418 | 0.129 | 0.315 | −0.004 |
| 1 km | 803 | 0.220 | 0.342 | 0.046 |

Even with an 8-year second interval, and even after aggregation, retreat rates barely repeat between periods. This
confirms X-T1 (§9) on all three basins.

**Held-out results, leave one basin out** (best arm per target, selected after scoring and therefore optimistic)

| Target | E0 OLS comparator | Best arm | R² | ΔR² vs E0 OLS [90% CI] | Gates |
|---|---|---|---|---|---|
| LT-cell | 0.101 | E2 HGBR_L1_Mono | 0.161 | +0.059 [0.043, 0.077] | fail GP3 (bias −0.17), GP4 |
| LT-seg | 0.059 | E2 ExtraTrees | 0.074 | +0.014 [−0.027, 0.054] | fail GP1, GP2 |
| LT-1km | 0.033 | E0 ExtraTrees | 0.087 | +0.053 [0.019, 0.095] | fail GP2 |
| 2010–2015 cell (reference) | 0.084 | PM3 | 0.089 | +0.005 [−0.009, 0.019] | fail GP1 |

**Process laws (X-LT2)**

| Target | PM1: R = a·P + b, a ≥ 0 | PM2: R = c·P^m·E^k (log fit) | PM3: PM1 + E2 residual |
|---|---|---|---|
| LT-cell | 0.052 | 0.066 | 0.156 |
| LT-seg | −0.009 | 0.057 | −0.109 |
| LT-1km | −0.107 | 0.038 | −0.179 |
| 2010–2015 cell | 0.062 | 0.054 | 0.089 |

P is onshore wave power and E is edge density. All values are R² under leave-one-basin-out. Onshore wave power alone,
whether linear or power law, predicts held-out retreat worse than E0 OLS. PM3's gain on LT-cell comes entirely from
the residual learner, and PM3 collapses at segment and 1 km scale. The citations behind the hypothesis (Marani et al.
2011; Leonardi et al. 2016) are still unverified.

**Interpolation within basins** (2 km-block CV; not transfer): best R² 0.244 (LT-cell), 0.178 (LT-seg), 0.247 (LT-1km).

**0.20 QC sensitivity.** LT-cell R² is 0.184, and the best arm then passes all six gates because its bias shrinks
(−0.17 → −0.005). The registered primary is 0.10, so this is reported as sensitivity to the QC threshold, not as a gate
pass.

**Reading**
- The longer interval improves the cell-scale transfer R² from 0.084 to 0.161. That is a real gain (its CI excludes 0)
  but a small one.
- No arm reaches the 0.25 milestone, let alone 0.70.
- Aggregation does not help transfer.
- Representing the physics as a single wave-power law makes things worse. Wave power estimated at cell scale does not
  carry the between-basin signal.
- The limit is still the target: rates are not repeatable between periods. An R² of 0.7 for held-out retreat is not
  attainable with these data and predictors.

## 11. Multi-epoch trend target, reliability ceiling and process domains (X-LT3, pre-registered; D10, D11)
Code: `validation/v8_3_x_lt3.py`. Outputs: `results/v8_3_experiments/x_lt3/`. Tests: `tests/test_v8_3_x_lt3.py` (13 passed).
New data:
- `data/external/v8_3_naip_lt/` holds NAIP epochs 2013, 2017, 2019, 2021 and 2025. 2022 has no items (D11).
- `data/external/v8_3_process/` holds CoNED elevation, CO-OPS tidal datums and inundation depth, NHD river distance,
  and HURDAT2 storms for 2010–2025. The storm columns are hindcast only.

**Target.** T3 is the OLS trend of land fraction over the 8 epochs from 2010 to 2025.
- 11,188 cells pass the filters. 9,821 cells with complete features form the common modelling cohort.
- Aggregates: 366 segments and 696 1 km blocks.

**Reliability.** The split-half compares interleaved epoch halves, A = {2010, 2015, 2019, 2025} and B = {2013, 2017, 2021, 2023}.

| Scale | Pearson r | Spearman–Brown rho, ≈ R² ceiling |
|---|---|---|
| cell | 0.50 | 0.67 [0.63, 0.70] |
| segment | 0.48 | 0.65 |
| 1 km | 0.54 | 0.70 |

The orchestrator recomputed the cell value from the raw epoch files, on the common cohort, and got rho 0.653.

The multi-epoch trend is much more reliable than a two-date difference. Even so, a perfect predictor would reach only
about 0.65–0.70. An R² of 0.7 is at or above the measurement ceiling of this target.

Temporal stability is poor. The 2010–2017 slope versus the 2017–2025 slope gives Pearson −0.09 and Spearman +0.08 at
cell scale. So the 15-year trend is reliably measured, but it is not a stable rate: loss is episodic.

**Held-out R² on the common cohort.** These are the best arms, picked after scoring.

| Target | E0 OLS | Best forecast, LOBO | Best hindcast (E7), LOBO | PM-D, LOBO | Best interpolation |
|---|---|---|---|---|---|
| cell | 0.090 | 0.147 (E6 HGBR; ΔR² +0.057 [0.020, 0.093]) | 0.140 | 0.027 | 0.333 (E6 HGBR) |
| segment | 0.025 | 0.095 (E0 HGBR) | 0.102 | 0.019 | 0.236 |
| 1 km | −0.030 | 0.085 (E6 ExtraTrees) | 0.088 | −0.126 | 0.344 |

- No transfer arm reaches 0.25. Interpolation reaches 0.33–0.34; that is within-basin, not transfer.
- E6 and E7 OLS extrapolate catastrophically across basins. They are reported, not hidden.
- The realised storm forcing (hindcast) adds nothing under transfer.
- PM-D, the process-domain model, does not beat E0 OLS under transfer. The single-mechanism laws (edge wave erosion,
  interior drowning) do not carry across basins with these inputs.
- Gate analogues:
  - the best forecast cell arm fails GP3;
  - the hindcast arms pass the analogues, but they are hindcast arms, selected after scoring, with R² ≤ 0.14, and they
    cannot be promoted.
- The 0.20 QC and inverse-variance-weighted sensitivity runs do not change the conclusions.
- HGBR with L1 loss is only approximately monotone (deviation D12).

**Reading**
1. Target noise was a real problem, and X-LT3 largely removed it. The target is now about 65–70% reliable.
2. The bottleneck has moved to the predictors. They explain about 0.15 of the variance across basins and about 0.33
   within basins, against a ceiling of about 0.67.
3. The missing signal is episodic. Loss in the two halves of the period is uncorrelated. Static predictors (elevation,
   fetch, soils, wave climate), and even storm proximity, do not locate where and when the episodes occur.
4. A held-out R² of 0.7 is not attainable on this target: it equals the measurement ceiling. A transfer R² well above
   0.15 would need predictors of episodic loss that are known before the outcome. These do not exist in open data at
   cell scale today. Examples: storm surge and wave fields at cell scale, and marsh condition from imagery before the
   loss. The latter needs annual or better imagery.

## 12. Oiling inputs and heavy-cell weighting (X-LT4, pre-registered; D12)
Code: `validation/v8_3_x_lt4.py`. Outputs: `results/v8_3_experiments/x_lt4/`. Tests: `tests/test_v8_3_x_lt4.py` (7 passed).

**Question.** Does adding SCAT 2010 oiling classes (+OIL), and/or a fixed weight of 3 on heavy-oiled cells in training
(+W), remove the X-LT1 GP4 failure? That failure was a heavy-oiled MAE of 1.009 against 0.913 for the comparator.

**Design**
- Three cohort sets, each with its own refitted E0 OLS comparator:
  - LT-cell E2 cohort (primary): 11,224 cells, 495 heavy;
  - LT-cell E6 cohort: 9,914 cells, 472 heavy;
  - T3-cell: 9,821 cells, 498 heavy.
- The "552 / 501" figure in D12 refers to the full 12,696-cell panel. In these cohorts about 454 of the heavy cells lie in
  Barataria.

**Primary result: leave-one-basin-out, LT-cell, E2 cohort** (comparator E0 OLS: R² 0.101, heavy MAE 0.913)

| Arm | R² | Heavy MAE | Bias | Gates |
|---|---|---|---|---|
| E2 HGBR (base) | 0.161 | 1.009 | −0.172 | GP3 and GP4 fail |
| + OIL | 0.177 | 0.920 | −0.115 | GP3 fails |
| + W | 0.181 | 0.792 (Δ vs E0 −0.121 [−0.166, −0.074]) | +0.071 | GP3 fails (bias limit 0.063) |
| + OIL + W | 0.175 | 0.790 | +0.070 | GP3 fails |
| E2 OLS + OIL + W | 0.148 | 0.816 | +0.116 | GP3 fails |

**Other cohorts**
- LT-cell, E6 cohort: all 8 arms pass the GP1–GP6 analogues. HGBR variants cut heavy MAE by 0.05–0.085 relative to
  E0 OLS. R² is 0.150–0.164.
- T3-cell: E6 HGBR +OIL, +W and +OIL+W pass all the analogues, with R² 0.150–0.154.

**Interpolation.** Within-basin results are reported in the CSV and are not transfer. There, +OIL and +W change almost
nothing, because in-basin models already see oiled neighbours.

**Reading**
- Heavy-cell weighting fixes the heavy-oiled error the gate review flagged: −22% MAE on heavy cells under transfer.
  Pooled R² does not fall; it rises slightly, by +0.021 [−0.002, 0.042] against the base arm.
- On the primary cohort the fix shifts bias positive overall, including +0.34 on moderate-oiled cells. GP3 still fails,
  narrowly.
- R² stays at 0.15–0.18. X-LT4 improves accuracy where it matters most. It does not change the R² ceiling of §11.
- All gate results were obtained after selection, on the same cells. No arm can be promoted by an agent.

## 13. Combined erosion model with pre-2010 land-loss history (X-LT5, pre-registered; D13)
Code: `validation/v8_3_x_lt5.py`. Outputs: `results/v8_3_experiments/x_lt5/`. Tests: 9 passed.

**Data.** HIST predictors come from the USGS coastal Louisiana land-area composites, 1985–2009, at 11 periods; no scene
is dated 2010 or later. Source: `data/external/v8_3_history/`.

**Families.** E6, E8 = E6 + oil + HIST, and E8_nooil. Arms: OLS, HGBR, HGBR+W, ExtraTrees, and STACK (equal-weight
mean of HGBR and ExtraTrees).

**Leave-one-basin-out R²** (the best arm is chosen after scoring and is therefore optimistic; ceiling ρ from X-LT3)

| Target | E0 OLS | E6 HGBR | Best arm | R² | ΔR² vs E0 OLS [90%] | R²/ρ |
|---|---|---|---|---|---|---|
| T3-cell | 0.090 | 0.147 | E8_nooil STACK | 0.187 | +0.097 | 0.29 |
| T3-seg | 0.025 | 0.059 | E8 STACK | 0.133 | +0.108 [0.032, 0.194] | 0.20 |
| T3-1km | −0.030 | 0.044 | E8 STACK | 0.151 | | 0.21 |
| LT-cell | 0.093 | 0.163 | E8_nooil HGBR | 0.196 | | |

- **Interpolation** (within-basin, not transfer): up to 0.364 (T3-cell) and 0.408 (T3-1km).
- **Most important features:** onshore wave power, then the pre-2010 250 m loss rate. The oil one-hots add nothing.
- **Breton** transfer stays poor (T3-cell R² ≈ 0.04).
- **OLS** on the large families collapses across basins (R² −0.5 to −0.96).
- **Gate analogues:** E8 STACK and E8_nooil STACK pass on T3-cell. These comparisons are against a weak E0 OLS
  comparator and selected after scoring, so they cannot support promotion.

**Reading**
- Pre-2010 history is the most useful predictor added in V8.3. Transfer R² on the reliable target rises from 0.147 to
  0.187, about 29% of the measurement ceiling.
- It still falls far short of 0.7, because the episodic component of loss is not predictable from pre-2010 information.

## 14. Extra Louisiana training basins (X-LT6, pre-registered; D13, D14)
Code: `validation/v8_3_x_lt6.py`. Outputs: `results/v8_3_experiments/x_lt6/`. Tests: `tests/test_v8_3_x_lt6.py`.

**Data.** Training-only cells from three basins outside the DWH study area, built by `scripts/v8_3_extra_basins.py`
(the HIST predictors come from `scripts/v8_3_extra_basins_history.py`). Data in `data/external/v8_3_extra_basins/`.

| Basin | T3 cohort cells | 1 km units |
|---|---|---|
| Pontchartrain / Biloxi | 3,734 | 221 |
| Teche-Vermilion | 3,826 | 290 |
| Mermentau | 4,035 | 276 |

- **Exclusions:** Texas is excluded by the Louisiana mask, and no cell lies within 5 km of an original cell.
- **Not built:** Calcasieu-Sabine (time).
- **HIST check:** recomputing 40 original cells through the wrapper reproduces the shipped values exactly.
- **T3 check:** recomputation matches the stored T3 to 6.6e-5. The stored land fractions are rounded to 4 d.p.

**Design (D14).**
- **Families:** EP = E2 + F1–F3, and EPH = EP + HIST. The new basins have no CRMS, SCAT segment or oiling, so E6 and E8
  cannot be used.
- **Arms:** OLS, HGBR_L1_Mono, ExtraTrees and STACK.
- **Training sets:**
  - (a) the other two original basins (comparator);
  - (b) (a) plus every extra-basin cohort cell;
  - (c) (a) plus the extra cells with P-BENCH status *in_scope* only. This is a sensitivity declared in `summary.json`;
    it is not a D14 arm.
- **Scoring:** only the original three basins, by LOBO, on exactly the X-LT5 rows (9,821 cells, 696 1 km units). The
  targets are identical to X-LT5 (max difference 0).

**Pooled LOBO R², T3-cell** (n = 9,821)

| Arm | (a) | (b) | (c) | ΔR² (b)−(a) [90%] |
|---|---|---|---|---|
| E0 OLS (context) | 0.090 | 0.084 | 0.092 | −0.006 [−0.026, 0.014] |
| EP HGBR_L1_Mono | 0.105 | 0.162 | 0.172 | +0.057 [0.027, 0.088] |
| EP STACK | 0.151 | 0.144 | 0.147 | −0.007 [−0.030, 0.017] |
| EPH OLS | −1.000 | 0.184 | 0.187 | +1.18 (rescue of a failed baseline) |
| EPH HGBR_L1_Mono | 0.151 | **0.203** | 0.204 | +0.052 [0.016, 0.089] |
| EPH ExtraTrees | 0.130 | 0.135 | 0.140 | +0.005 [−0.022, 0.031] |
| EPH STACK | 0.170 | 0.183 | 0.188 | +0.013 [−0.015, 0.042] |

**T3-1 km** (n = 696)

| Arm | (a) | (b) | (c) |
|---|---|---|---|
| EPH HGBR | 0.144 | 0.206 | 0.193 |
| EPH STACK | 0.158 | 0.200 | 0.200 |
| EP OLS | −4.41 | 0.214 | 0.212 |
| EPH OLS | −3.80 | 0.212 | 0.228 |

The full table, including per-basin values, is in `leaderboard.csv` and `paired.csv`. The orchestrator recomputed every
R² with sklearn from the stored predictions, and the values match.

**Reading**
- The extra basins help the gradient-boosting arm: about +0.05 on T3-cell, with a CI excluding 0.
- They rescue unregularised OLS, which fails without them (Breton R² −9.5).
- They do not measurably help ExtraTrees or the stack on T3-cell.
- The best T3-cell value, 0.203 (EPH HGBR, b), is about 31% of the measurement ceiling (ρ = 0.653).
  - It is chosen after scoring, so it is optimistic.
  - It is the highest transfer R² in V8.3, against X-LT5's best of 0.187, but the designs differ.
- Breton improves to about 0.17 (EPH HGBR).
- Under (b) the extra rows push the bias negative, by about −0.1 to −0.3. This is consistent with their lower exposure
  (covariate shift).

**Limitations**
- The extra cells are imagery-selected edge cells, not SCAT shoreline.
- They have no habitat mask and an elevation cap of 1.2 m.
- Their wind comes from Grand Isle, at a median of 85–255 km. Tides come from the nearest station.

**Not run:** gate analogues, interpolation and permutation importance. No arm is selected, and no promotion is possible.

## 15. WIS wave climate (X-LT7, pre-registered; D15)
Code: `scripts/v8_3_wis_features.py` and `validation/v8_3_x_lt7.py`. Outputs: `results/v8_3_experiments/x_lt7/`.
Tests: `tests/test_v8_3_x_lt7.py`.

**Data.** USACE WIS Gulf of Mexico hindcast, 25 save points (depth 5–23 m), hourly from 1980 to 2025. Each cell uses its
nearest node, at a median distance of 28–87 km depending on the basin (maximum 127 km).

**Features**, recorded in `data/external/v8_3_wis/SOURCE.md` before any model run
- Wave power P = ρg²Hs²Te/64π, with Te = 0.9 Tp. This is an approximation.
- P95 Hs.
- Onshore-projected power: cos⁺ of the wave direction against the cell's shore normal.
- Onshore storm hours above the node's pre-2010 P95.
  - Deviation: the registered within-window P95 would give 5% by construction.
- Windows:
  - W-pre: 1980–2009, forecast-time. A test checks that changing post-2009 data leaves it unchanged.
  - W-hind: 2010–2025, labelled hindcast.

**Part 1**: leave-one-basin-out on the original three basins. The scored rows are identical to X-LT6; ΔR² is against the
same arm without WIS.

| Arm | T3-cell R² | + W-pre ΔR² [90%] | + W-hind ΔR² (hindcast) |
|---|---|---|---|
| X-LT6 EPH HGBR (with extra basins) | 0.203 | +0.005 [−0.002, 0.013] | +0.006 [−0.000, 0.012] |
| X-LT6 EPH STACK | 0.183 | −0.001 [−0.007, 0.006] | +0.002 |
| X-LT5 E8_nooil HGBR | 0.178 | +0.003 [−0.002, 0.009] | −0.011 [−0.017, −0.005] |
| X-LT5 E8_nooil STACK | 0.187 | −0.003 | −0.008 [−0.011, −0.005] |

At 1 km, W-pre lowers R² in every arm, by −0.003 to −0.027. The CI excludes 0 for three of the four arms.

**Part 2** (descriptive hindcast): interval panel of 66,768 cell × epoch-interval rows.
- Pooled R² is about 0 for every arm: static −0.002 and static + interval wave energy −0.003.
- 95.5% of the variance in interval loss rate lies within cells, and interval wave energy does not explain it.

**Checks**
- The no-WIS arms reproduce the X-LT5 and X-LT6 values to 5e-7.
- The orchestrator recomputed the T3-cell R² with sklearn, and they match.
- The observed values are identical to X-LT6.

**Reading**
- Offshore wave climate from nodes tens of kilometres away adds nothing beyond the existing fetch and wave-exposure
  predictors.
- Epoch-to-epoch loss is not explained by interval wave energy at this resolution.
- To be useful, wave forcing would need nearshore transformation to each shoreline, for example SWAN-type modelling.

**Environment note.** `netCDF4` was pip-installed only for the download stage. It is not a runtime dependency and was not
added to the requirements.
