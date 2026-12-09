# V6.2 Regional diagnostic of marsh-edge retreat prediction (Session 3, Task A)

Branch `model_v6.2`. Read-only diagnosis of results that already exist. No model was fitted, tuned or promoted; no registry, card or `run_decision()` change; no network or imagery access. Software output here is a description of stored predictions, not validation.

- Script: `scripts/v6_2_regional_diagnostic.py` (runs in about 5 s). Outputs: `results/v6_2_regional/diagnostic/*.csv` and `summary.json`.
- Convention: error = forecast minus observed, m/yr; positive rate = land lost, negative = land gained. "No change" forecasts 0. "Local trend" forecasts the Landsat `pre_rate` (B1 as in HT-1.0).
- Texas outcomes (`results/txy_edge_v3/cell_results.csv`, 2012-2016 and 2012-2018) were opened under TXY-3.0 and HT-1.0 Tier 1. Every Texas number below is a **post-hoc diagnostic of already-opened data, never a new test**. Tier 2 was not touched.
- Calibration slopes, intraclass correlations and Moran's I are descriptive statistics of stored predictions, not fitted models.
- Intervals are bootstrapped over 2 km blocks (2,000 draws, seed 20261209) where stated; they describe the stored-sample spread only.

## 1. Louisiana leave-one-basin-out (LOBO)

Source: `data/demo/p5_sites.csv` (`lobo_pred`, 12,696 in-scope cells; matches `results/p2_basin_holdout/predictions.csv` M1 to 5e-5 on the 8,592 common cells) and card `models/p5_edge_loss_v1.json`. File: `la_basin_errors.csv`.

| Held-out basin | n cells | Obs mean / median | edge_loss_v1 MAE (bias) | No change | Local trend | Train-mean M0 (`ml_benchmarks`) | Diff vs no change (90% block CI) |
|---|---|---|---|---|---|---|---|
| Barataria | 5,386 | 0.37 / 0.31 | 1.306 (+0.01) | 1.473 | 1.476 | 1.499 | -0.166 (-0.208, -0.129) |
| Breton | 3,206 | 0.55 / 0.60 | 1.369 (+0.56) | 1.548 | 1.700 | 1.425 | -0.179 (-0.266, -0.090) |
| Terrebonne | 4,104 | 0.85 / 0.72 | 1.224 (-0.43) | 1.464 | 1.363 | 1.301 | -0.240 (-0.293, -0.186) |
| Pooled | 12,696 | 0.57 / 0.50 | 1.296 (+0.01) | 1.489 | 1.496 | 1.417 | -0.193 (-0.226, -0.161) |

- The model beats no change and the local trend in every held-out basin (about 13% pooled), with intervals clear of zero. The local trend is no better than no change pooled (1.496 vs 1.489).
- No single basin "drives" error: shares of pooled absolute error (0.43, 0.27, 0.31) track shares of cells (0.42, 0.25, 0.32). Basins differ in **bias sign**, not size: Breton over-predicts (+0.56; predicted mean 1.11 vs observed 0.55), Terrebonne under-predicts (-0.43), Barataria is near zero. Breton is the worst basin by MAE and the only one where training-mean M0 (1.425) is close to the model.
- Oiled classes are few outside Barataria (Breton Heavy n = 31, Terrebonne Heavy n = 20; `la_basin_by_oiling_class.csv`). Heavy cells are under-predicted in all three basins (-0.41, -0.90, -0.78).
- Ranking skill is modest: Spearman 0.43 pooled (0.49 / 0.43 / 0.46), R-squared of the prediction 0.08 pooled; Breton 0.004.

## 2. Texas transfer (post-hoc, opened data)

Source: `results/txy_edge_v3/cell_results.csv`, `txy_results.json`; file `tx_transfer_summary.csv`.

**Verified.** 2012-2018, n = 278 cells, 53 blocks: edge_loss_v1 MAE 2.129, no change 1.946, training-mean M0 2.197, local trend 2.234. M1 minus no change = +0.183 m/yr (90% block CI +0.115 to +0.264); worse than no change, interval above zero. For 2012-2016 (n = 279): 2.243 vs 2.130 (+0.112; +0.041 to +0.191).

What the stored data show:

| Check | Finding |
|---|---|
| Edge-band absence (land fraction 2012 outside 0.1-0.9: 111 of 279; 67 water-only, 44 land-only) | **Not the explanation.** In band (n = 167) M1 is still worse than no change (2.182 vs 2.054); out of band 2.050 vs 1.784. Excluding out-of-band cells would not rescue the model. |
| Rate distribution shift | Observed 2012-2018: mean -0.94 (net land gain), median 0.00, SD 3.23; 18.7% exactly 0, 47.5% negative. Louisiana: mean +0.57, SD 2.29. M1 predicts mean +0.04, SD 0.74. The Texas target is dominated by noise and gain, and the predictions barely vary (SD ratio 0.23). |
| Intercept bias | Mean error +0.97, median +0.46 (M1 over-predicts loss against a gain-or-zero outcome). No-change has mean error +0.94 as well, so the bias is mostly the outcome distribution, not the model's intercept. |
| Feature signal collapse | Spearman with observed (n = 278): fetch -0.02 (LA 0.43), water_1km -0.15 (LA 0.28), water_250m -0.28 (LA 0.24, wrong sign), pre_rate +0.18 (LA 0.35); M1 prediction 0.05 (LA 0.43). In band: 0.06. |
| Noise ceiling | The two stored Texas outcomes (2016 and 2018, overlapping periods) correlate only 0.49 (Spearman; mean absolute difference between the two periods 2.10 m/yr, the same size as the model's MAE 2.13). The observed per-cell rate is itself not reproducible. |
| Sensor / period mismatch | Training: NAIP 2010-2015 (4.8 y), trend Landsat 5 1999-2009. Texas: NAIP 2012 to 2018 (6.5 y), Landsat 5 trend 2001-2010, per-tile Otsu on 16 m. Not separable from the above with existing data (no tide, season or classifier-agreement test). |
| Interval | Card interval covers 0.766 (in band 0.725), not 0.90. |

Reading: the failure is consistent with (a) a target that has a different distribution and low reproducibility in Texas and (b) exposure and trend features that carry no detectable rank signal there. It is not consistent with an edge-band artefact alone. The evidence cannot separate real geomorphic difference from classification noise.

## 3. Grand Bay (MPX-1.0 units; frozen GB-1.0 for context)

Sources: `results/map_point_external_check_v1/unit_forecasts.csv`, `transect_rates_GB-1.0.csv`, `location_metrics.csv`; `results/grand_bay_gps/summary.txt`. Files `gb_unit_errors.csv`, `gb_by_habitat_category.csv`, `summary.json`.

- Eleven 300 m units (136 GPS transects, windows 4.6 to 7.2 y, origin 2013-09 to 2015-02, last survey 2020-11-13). Observed mean 2.01 m/yr (median 2.04); edge_loss_v1 mean 1.48. **Sign: under-prediction**; mean error -0.53, median -0.40, 7 of 11 units under-predicted. MAE 0.75 vs no change 2.01 (the stored 90% CI of the difference excludes zero: -1.51 to -0.99). HT-1.0 rev. 2: MAE 0.84, mean error -0.73.
- The two largest misses are units with observed 4.0 and 2.9 m/yr (errors -2.46, -1.37). Spearman prediction vs observation 0.65 (n = 11, descriptive only); `pre_rate` 0.16; fetch 0.83. Under-prediction concentrates in the exposed, long-fetch, fast-eroding end; the model compresses its range (SD 0.29 vs 1.05, calibration slope 2.3, n = 11).
- Observation unit vs model cell: scoring the same forecasts against individual transects gives MAE 0.85 (vs 0.75 at unit level); within-unit transect SD median 0.56 vs between-unit SD 1.05, so unit averaging removes about half the sampling noise but not the bias.
- Period mismatch: observations are 2013/15 to 2020 RTK-GPS vegetation-water boundary; inputs are WorldCover 2021 and Landsat 8 (2014 vs 2021), different sensors from training. 48 of 259 external points sit outside the training `water_1km` range (audit). Every forecast is labelled an extrapolation.
- Habitat (Session 2) for the 11 units: 6 have no inventory point within 300 m, 4 are `probable_marsh_edge`, 1 `qualified_marsh_edge` (`input_grade` uncertain for all matched). Mean error -0.64 / -0.27 / -0.91; n too small to separate categories.
- Frozen GB-1.0 (`protocol_GB-1.0_frozen.md`) scored a different thing: persistence (A), the constant Bay Jimmy rate 2.19 m/yr (B) and local calibration (C) in metres, not `edge_loss_v1`. Site-balanced identical set: A MAE 4.45 m (bias -4.09), B 2.42 (+0.67), C 3.90 (-2.72). That is persistence badly under-predicting, a different statement from MPX-1.0.
- Not assessed: Guadalete (MPX-1.0 0 units, 52 excluded for valid fraction < 90%; GV-1.0 observed pooled changes are about 0, persistence MAE 0.26 m vs Bay Jimmy rate 6.30 m), Massachusetts (MPX Ram Island n = 1, Wild Harbor n = 0; IV-2 scored the Bay Jimmy rate, not `edge_loss_v1`).

## 4. Habitat and edge-cell eligibility

- Louisiana: only in-band cells (`status = in_scope`, 12,696) have scored outcomes; 11,828 `not_edge_2010` ESI 10A cells have none. **In-band vs out-of-band error is not assessed for Louisiana.**
- Louisiana NWI sample (Session 2, 200 in-scope cells; `la_error_by_nwi_label.csv`): NWI-edge n = 161: MAE 1.085 vs no change 1.160; not marsh n = 35: MAE 1.591 vs 2.106, bias -0.63, observed mean 1.42; marsh-no-edge n = 4. Non-marsh cells have much larger observed loss and errors, but n is small and the sample is not a test.
- Texas: band effect shown in section 2: the model underperforms no change in every band stratum (water-only 2.577 vs 2.339; land-only 1.247 vs 0.940). Observed rates differ by band (water-only mean -2.20, land-only +0.84), i.e., cells outside the band contain whole-cell gain or loss, not edge migration.
- External: Session 2 reports habitat precision about 0.93 (P0) with no demonstrated gain from P1 (`V6_2_HABITAT_QUALITY_REPORT.md`); the habitat gate has no scored-error link beyond the 11 Grand Bay units above.

## 5. Feature resolution and temporal mismatches

Sources: `V6_2_GEOSPATIAL_DATA_AUDIT.md`, `V6_2_INPUT_UNCERTAINTY_REPORT.md`.

| Region | Land / exposure input | Trend input | Outcome and horizon |
|---|---|---|---|
| Louisiana (train) | NAIP 2010, 2 m cell grid, 16 m exposure | Landsat 5 SWIR1, 1999.55 to 2008.55 | NAIP 2010-2015, 4.8 y |
| Texas | NAIP 2012, 16 m (first-valid fill) | Landsat 5, 2001 to 2010 | NAIP to 2016 / 2018 (4 / 6.5 y) |
| Map points (US) | WorldCover 2021, 10 m to 8 m to 16 m | Landsat 8, 2014 to 2021 | GPS or aerial, 4 to 15 y |

Measured input differences (not errors against truth): Landsat 8 vs NAIP trend on 139 US points: bias -1.20, MAE 1.46 m/yr, Spearman -0.07, same sign 39%. `fetch_mean_m` MAE 312 m. Edge status changes between products for 9% (external), 11-28% (Louisiana) and 28-36% (Texas) of cells. No source controls tide or season. `pre_rate` is the weakest input; it is also the one the local-trend baseline uses.

## 6. Spatial autocorrelation and effective sample size

File: `spatial_autocorrelation.csv`, `la_semivariogram_residuals.csv`. Moran's I uses 8 nearest neighbours (median spacing 0.10 km in Louisiana), 499 permutations.

| Set | n | Moran's I of residual | p (perm) | ICC by 2 km block | Blocks | Design effect | n_eff |
|---|---|---|---|---|---|---|---|
| LA pooled | 12,696 | 0.45 | 0.002 | 0.33 | 575 | 8.0 | about 1,590 |
| Barataria / Breton / Terrebonne | 5,386 / 3,206 / 4,104 | 0.44 / 0.43 / 0.42 | 0.002 | 0.30 / 0.30 / 0.34 | 230 / 184 / 161 | 7.8 / 6.0 / 9.2 | 692 / 534 / 446 |
| TX 2012-2018 (M1 residual) | 278 | 0.35 | 0.002 | 0.28 | 53 | 2.2 | about 126 |

- Residuals are strongly clustered. The semivariogram rises from 2.2 (under 0.5 km) to the sample variance (4.7) at about 20 km; the range is roughly 15-20 km, far larger than a 2 km block. The independent units for Louisiana inference are 3 basins (transfer) or about 575 blocks (within-basin); the ICC-based n_eff (about 1,600) is an approximation and the true spatial n_eff is lower, so the cell-count intervals elsewhere are over-confident. Block bootstrap intervals above partly account for this (2 km blocks only).
- Texas has 53 blocks and roughly 126 effective cells; Grand Bay 11 units (spatially correlated within one reserve, 11 sites in GB-1.0).

## 7. Systematic bias and regression to the mean

Files: `bias_by_quantile.csv`, `calibration_summary.csv`.

- By **observed** quintile the pattern is textbook regression to the mean: pooled Louisiana lowest quintile (obs mean -2.18) is over-predicted by +2.45, highest (+3.38) under-predicted by -2.21. Texas: -6.01 over by +5.89; +2.28 under by -2.28. This is expected from conditioning on the outcome and is not by itself evidence of a fixable bias.
- By **predicted** quintile (the fair conditional check) pooled Louisiana bias is small (-0.29 to +0.12). Calibration slope of observed on predicted 0.83 pooled; by basin 1.28 (Barataria), 0.73 (Breton), 0.86 (Terrebonne); Texas 0.21; Grand Bay 2.3 (n = 11). Predictions use only about 36% of the spread of the outcome in Louisiana (SD ratio 0.36), 23% in Texas, 29% at Grand Bay.
- By region: Louisiana mean error +0.01, median -0.07; Texas +0.97 / +0.46; Grand Bay -0.53 / -0.40. The sign flips between regions, so a single transferable intercept or scale correction is not supported.

## 8. Prediction interval coverage

File: `interval_coverage.csv` (stored intervals and stored card offsets only; offsets -3.159 / +2.882 m/yr, width 6.04).

| Set | n | Nominal | Empirical | Note |
|---|---|---|---|---|
| LA pooled, card offsets | 12,696 | 0.90 | 0.900 | Calibrated on these same residuals: true by construction |
| Barataria / Breton / Terrebonne | 5,386 / 3,206 / 4,104 | 0.90 | 0.897 / 0.891 / 0.911 | |
| Basin x oiling class, n >= 100 | 11 groups | 0.90 | 0.758 (Terrebonne Moderate) to 0.990 (Breton Very_Light) | `V5_P0` reports the same range |
| TX 2012-2018 / 2012-2016 | 278 / 279 | 0.90 | 0.766 / 0.760 | In band 0.725 / 0.691 |
| GB-1.0 units (MPX stored interval) | 11 | 0.90 | 1.00 | Mean width 6.04; n too small to judge |
| `ml_benchmarks` OLS_M1 cross-conformal, per-class | 12,696 | 0.90 | 0.900 (basins 0.919 / 0.902 / 0.875) | Stored |

Intervals are too narrow in Texas and cover everything at Grand Bay mainly because they are wide (6 m/yr) relative to a typical 1-2 m/yr signal; they say little about skill.

## 9. Input-data problems vs model-structure problems

| Issue | Type | Evidence | Strength |
|---|---|---|---|
| Trend `pre_rate` sensor, epoch and sign disagreement | Input | Landsat 8 vs NAIP same sign 39%, Spearman -0.07 (US points); `pre_rate` rank signal 0.35 LA but 0.18 TX | Strong (measured) |
| Sensor change (NAIP/Landsat 5 to WorldCover/Landsat 8, 16 m Otsu) | Input | 48/259 points outside training range; fetch MAE 312 m; edge status changes 9-36% | Strong for inputs, weak for effect on error (not isolated) |
| Edge cells that are not edges (Texas land-only/water-only, MP upland/pond edges) | Input | 111/279 TX; 14 of 25 rejected edge points upland or built (visual check, AI interpretation) | Strong that cells are mislabelled; but TX band strata show no rescue, so weak as cause of the loss |
| Outcome noise and non-reproducibility | Input/target | TX 2016 vs 2018 rho 0.49, MAE between periods 2.10 m/yr; transect SD at Grand Bay 1.2 m/yr | Moderate |
| Different target distribution (Texas gain/zero) | Input/target, possibly real process | TX mean -0.94, 19% zeros | Strong (descriptive) |
| Strongly clustered residuals (range 15-20 km) | Model structure (missing spatial or local state) | Moran's I 0.45, ICC 0.33 | Strong |
| Low explained variance, compressed predictions | Model structure (4-term linear) | R-squared 0.08, SD ratio 0.36; underprediction at the fast-eroding tail | Strong |
| Basin-specific intercept offsets (Breton +0.56, Terrebonne -0.43) | Model structure | Bias flips sign across basins and again in Texas and Grand Bay | Strong |
| No local calibration in new regions | Model structure | Single global intercept; HT-1.0 site term `gamma = 0` in Texas | Moderate |
| Exposure features lose rank signal outside Louisiana | Either (input shift or real change in process) | TX fetch rho -0.02, wrong-sign water_250m; GB fetch 0.83 (n = 11) | Moderate, cannot separate |

The evidence supports both. The strongest single cause of the Texas failure is a target with little or no reproducible signal in the model's inputs; the Grand Bay shortfall is a modest, partly scale-related under-prediction on 11 units. Neither is established as an input error or as a structural error alone.

## 10. What could plausibly be gained

What `results/ml_benchmarks/` already found (`edge_loss_summary.txt`, `edge_loss_leaderboard.csv`; Louisiana only, outer LOBO over 12,696 cells, 3 basins; no Texas or external data used):

- Best: Spline_GAM_L1 pooled MAE 1.242 vs OLS_M1 (= edge_loss_v1) 1.2956: -0.054 (90% block CI -0.066 to -0.042, about 4%); Quantile_L1 1.249; Huber 1.252; monotone HGBR/XGBoost L1 1.266-1.268; Ridge 1.281; RandomForest 1.307; GP_Nystroem 1.278; Hybrid_OLS_Plus_BlockGP 1.427 and GP_Block_Exact 1.490 (worse than the training mean 1.416).
- On the gated Barataria + Breton folds the gain falls to 1.3045 vs 1.3297 (about 2%). Most of the gain is in Terrebonne (1.111 vs 1.224). The best gain is mainly from loss alignment (L1 / median), which moves the typical bias, not from non-linearity: tree, spline and GP families land within about 0.03 m of each other.
- Verdict for every model: `point_gain_fails_gates` or `not_better_than_OLS_M1`; "Candidates for owner promotion: none" (pre-specified gates include a Winkler score no worse than OLS (11.298; best 11.306) and per-class interval coverage in 0.80-0.97, which fails at Terrebonne Very_Light / Light). The within-basin block-CV diagnostic (not transfer) ranks models the same way.

Headroom, honestly:

- Robust (L1/quantile) and spline GAM regression may buy about 0.05 m/yr (4%) Louisiana cross-basin MAE; this is below the cell noise (SD of observed rate 2.3) and below the Breton-Terrebonne bias swing (about 1.0). It addresses none of the Texas or Grand Bay failure modes because it was never tested there and the Texas features carry no rank signal. A refit on Louisiana alone is unlikely to change the Texas finding.
- Hierarchical regional adaptation (HT-1.0) was already tried: Louisiana LOBO about 1.30 / 1.31 / 1.10 (basin MAE; edge_loss_v1 1.31 / 1.37 / 1.22), but Texas Tier 1 skill vs no change -0.007 with gamma at or near 0, so the shared structure is switched off there. Development is stopped by owner decision.
- Where signal might exist: spatial clustering of residuals (range 15-20 km, ICC 0.33) says regional state is missing, but that is within-basin interpolation (quarantined in CLAUDE.md as not transfer evidence) and `Hybrid_OLS_Plus_BlockGP` did not help across basins.
- Data limit: independent held-out units are 3 basins (Louisiana), 53 blocks / one state (Texas, opened), 11 Grand Bay units and 0-1 units elsewhere. A new model could not be validated on non-Louisiana data without new outcome evidence; Texas Tier 2 is prohibited. The current data cannot support a claim that any new regional model transfers. The defensible gains are presentation ones: show the no-change and local-baseline references next to forecasts (D4/D9), report the regional bias sign and the 4-term model's compressed spread, and keep out-of-scope forecasts labelled as extrapolations.

## 11. Limits of this diagnostic

- Texas results are post-hoc on opened data. Grand Bay has 11 units and 7 underpredicted; ranking and sign statistics there are descriptive.
- Louisiana errors use the stored LOBO predictions of the frozen model (3 held-out basins); basin bootstrap intervals use 2 km blocks and understate spatial dependence at the 15-20 km range.
- Moran's I, ICC and the semivariogram use residuals in a locally projected plane (km) and a 4,000-cell random subsample for the variogram.
- Habitat categories overlap only the 11 Grand Bay units (6 unmatched within 300 m) and the 200-cell NWI Louisiana sample.
- Input and structure attributions are inferences from descriptive patterns; none was tested by an intervention on the data.
