# V8.3 regression and prediction model inventory (audit input)

Repository: /home/user/Shoreline_remediation. Date of inspection: 2026-12-10. Read-only; no repository file was edited.
Method: model cards (models/*.json), models/registry.json, result files under results/, and validation/ and scripts/ docstrings and code. Numbers are copied from those files. "NOT FOUND" means no such file or field exists in the checkout.

## 0. Repository state during inspection

- HEAD moved during the task: `d48a9c7` at start, then `a218b67` and `cf28d54` ("V8.3 WP2: standardised validation metrics engine (R2, RMSE primary)"). `git diff d48a9c7 cf28d54 -- models results validation data docs/autonomous` is empty, so every model and result file read here is identical in both commits.
- Uncommitted edits present (not inspected, not changed): modified src/shoreline_remediation/{assessment_report,multisite,research_layers,review_agreement,site_profile,ui_multisite,ui_pipeline,ui_results}.py; untracked scripts/v8_3_physical_features.py, src/shoreline_remediation/ui_constants.py, tests/test_v8_3_bugfixes.py.
- Pillar key: P = physical (edge loss, retreat, transport); C = chemical (PAH); B = biological (vegetation, mangrove). Sand-beach oil persistence is listed under P because it is shoreline-based; it is not one of the three named pillars.

## 1. Registry status and card inventory

`models/registry.json` lists 6 models with adapters and 5 card-only entries (`cards_without_adapter`). Two model JSON files are in neither list (see flag F6).

| Model id | Card | Registry state | Pillar | Status and gate outcome (source) |
|---|---|---|---|---|
| edge_loss_v1 | models/p5_edge_loss_v1.json | validated (listed) | P | Validated on P2 held-out basins only; LOBO MAE 1.2956 vs no-predictor 1.4165 (card) |
| composer_natural_recovery_v1 | models/p5_edge_loss_clean_v1.json | experimental (listed) | P | R3 heavy-cell bias gate failed (results/scenario_composer/c1b_coverage.csv, c2b) |
| veg_recovery_v1 | models/veg_recovery_v1.json | experimental (listed) | B | Verdict "suggestive"; M2 minus M0 interval crosses zero |
| pah_decline_v1 | models/pah_decline_v1.json | validated, DWH scope only (listed) | C | Validated within Deepwater Horizon (one spill); pooled 90% interval coverage 0.89 |
| mangrove_damage_v1 | models/mangrove_damage_v1.json | experimental (listed) | B | Card per-outcome "validated" labels are one-spill test verdicts, not promotion (registry note); root_oil_cover "not usable" |
| beach_sand_persistence_v1 | models/beach_sand_persistence_v1.json | experimental (listed) | P (sand beach) | Gates B-1 and B-2 failed; baseline_beaten false |
| oil_excess_oos_v1 | models/oil_excess_oos_v1.json | experimental, card-only | P | Gate failed (heavy-cell MAE not below baseline in held-out basins; state text in card) |
| p5_edge_loss_v2 | models/p5_edge_loss_v2.json | experimental, card-only | P | Interval gate FAILED: coverage 0.990 (breton Very_Light), 0.795 (terrebonne Light), 0.756 (terrebonne Very_Light); Winkler failure in breton |
| process_model_v2 | models/process_model_v2.json | experimental, label "illustrative", card-only | C (transport) | F5 gate FAIL: beats_empirical false (0.7748 calibrated vs 0.7499 empirical) |
| pah_hgbr_l1_mono_v1 | models/pah_hgbr_l1_mono_v1.json | experimental, card-only | C | Card arm HGBR_L1_Mono_ClassMean passes gates (a)-(d) (post hoc, see F1); promotion-blocking independent-spill gate not passed |
| hier_transfer_v1 | models/hier_transfer_v1.json | experimental, card-only | P | Readiness "NOT READY"; Texas Tier-1 MAE 1.9598 vs no-change 1.9462; development stopped at rev. 2 |
| process_model_v3 | models/process_model_v3.json | NOT in registry.json | C | F5 v3 gate FAIL: beats_B_emp_fold false; decision_path false |
| oil_excess_d32 | models/oil_excess_d32.json | NOT in registry.json | P | Pooled D32 oil-excess estimate from 5 studies; DL interval not computed (fewer than 3 studies with SE) |

Registry/pillar cross-check: registry validated count = 2 (edge_loss_v1, pah_decline_v1), matching docs/V8_MODEL_VALIDATION_REPORT.md and docs/autonomous/PROTECTED_ASSETS.md.

## 2. Specification per model

Algorithms, hyperparameters, targets, predictors, training data and validation protocol. "Producer" is the script that writes the result files named.

| Model / family | Algorithm and hyperparameters | Target (units) | Predictors | Training data (rows / groups) | Validation protocol | Producer | Result files and held-out granularity |
|---|---|---|---|---|---|---|---|
| edge_loss_v1 | OLS, no tuning. Coefficients: const -3.8103, water_1km_2010 -0.01214, water_250m_2010 -0.05460, log_fetch 0.62819, pre_rate 0.22228; fetch_offset_m 16 | NAIP marsh-edge loss 2010-2015, m/yr per 100 m edge cell (+ = land lost) | water_1km_2010, water_250m_2010, log(fetch_mean_m + 16), pre_rate | 12,696 cells: Terrebonne 4,104, Barataria 5,386, Breton 3,206 (card); panels in data/external/p2/{basin}/ | Leave-one-basin-out (3 folds); 90% interval = 5th/95th percentiles of LOBO residuals | P2 pipeline validation/p2_basin_holdout.py (ML-T1 reproduces its M1 exactly, results/ml_benchmarks/edge_loss_summary.txt) | results/p2_basin_holdout/predictions.csv: per-cell held-out M0-M3 (8,592 rows, Barataria + Breton only; Terrebonne is training-only in P2); pooled.csv, per_basin.csv |
| p5_edge_loss_clean_v1 (composer base) | Same OLS, fitted on clean cells (NOO and Very_Light only) | Same | Same | 10,772 cells: Terrebonne 3,828, Barataria 3,949, Breton 2,995 | LOBO; residuals over all cells | Fit: not located as a dedicated writer; card cites docs/R3_OIL_DOUBLE_COUNT_PLAN.md; diagnostic validation/r3_oil_double_count_diagnostic.py | results/scenario_composer/summary_v4_r3.txt (coefficients and LOBO MAE 1.294 vs no-predictor 1.384) |
| p5_edge_loss_v2 | Same point model as v1; split-conformal per-class offsets with finite-sample rank correction | Same | Same | 12,696 cells | LOBO residuals per oiling class; nested tests | validation/v5_p0_intervals.py (card run line) | results/v5_p0/interval_by_basin.csv, interval_by_basin_class.csv, interval_coverage_gate.csv; card names results/v5_p0/interval_cells.csv (NOT OPENED here) |
| ML-T1 benchmark (19 learners) | Settings fixed in docstring: HGBR_{L1,Quantile}_Mono and XGB_{L1,Quantile}_Mono depth 3, min leaf/child weight 50, L2 1, lr 0.05, 300 rounds, monotone + on log_fetch and pre_rate; RF/ET depth 6, min leaf 50; GP_Block_Exact (Matern-3/2 ARD on 2 km block means, blocks of at least 5 cells); GP_Nystroem (400 RBF landmarks, ridge alpha tuned; selected 100); Spline GAM L1/Huber/Ridge (cubic B-splines, 5 quantile knots, penalty tuned by inner CV); Ridge/Huber penalty by inner CV (Ridge selected 1000); Quantile_L1 q=0.5; Convex_Stack (1-w)*OLS + w*candidate, w step 0.05 | Rate, m/yr | The four edge_loss_v1 exposure terms | 12,696 cells, same panel as P2; training basins = two of three per fold | LOBO (outer); within-basin GroupKFold(5) by 2 km block is a quarantined diagnostic, not transfer | validation/ml_edge_loss_benchmark.py (writes results/ml_benchmarks/) | edge_loss_leaderboard.csv (aggregates); edge_loss_per_basin.csv (95 rows, aggregates); edge_loss_intervals.csv (840 rows, group-level coverage/width/Winkler); edge_loss_within_basin_diagnostic.csv (56 rows). Per-cell held-out predictions: NOT FOUND |
| pah_decline_v1 | M1: censored (Tobit) mixed model, random intercept per station, class-specific decline k; half-life = ln2/k; M0 = no change | ln(PAH sum), 0-2 cm; also PAH sum/hopane (not in registry) | Oiling class (none, very_light, light, moderate, heavy, unknown); time since 20 Apr 2010; depth effect when enough deep cells; TOC and campaign (card) | 684 station x campaign cells, 200 stations (results/pah_decline/station_campaign.csv, tracked). Raw DIVER input cwvp_*_samples.csv: NOT PRESENT (see section 6) | Whole-station grouped 5-fold, seed 20261112; 196 of 200 stations held out; bootstrap over stations for the difference | validation/pah_decline.py | summary.csv, by_oiling_class.csv, sensitivity.csv, station_campaign.csv (cells, not predictions). Held-out per-cell predictions: NOT FOUND |
| ML-T2 benchmark (19 core + 19 extended arms) | Small-n settings (docstring): HGBR depth 2, min leaf 10, L2 1, lr 0.05, 200 iter, monotone -1 on elapsed; XGB depth 2, min child weight 10, 200 rounds, subsample 0.8; RF/ET depth 4, min leaf 10; exact station GP (C*Matern nu=1.5 ARD + White, 2 restarts); linear quantile L1, Ridge, Huber, spline GAM; Convex_Stack; P_v3c process arm and hybrids. All penalties fitted inside outer training rows (inner whole-station GroupKFold(4)) | ln(PAH_sum(t)/PAH_sum(t0)), 0-2 cm | elapsed, t0, ln_pah0, est_share0, d_scat_m (not for LOSO), oil_ord, lat, lon (loso adds oil_unknown) | core 61 stations / 130 cells (heavy + moderate, LA; gated). extended 85 / 188 (adds light; diagnostic). LOSO 196 / 482 (diagnostic) | Outer folds: the precomputed whole-station 5-fold `fold` column of results/f5_process_v3/station_predictions.csv; LOSO by state (LA, MS, AL, FL) | validation/ml_pah_hybrid_benchmark.py (writes results/ml_benchmarks/pah_*) | pah_hybrid_leaderboard.csv (core/extended aggregates); pah_intervals.csv (182 rows, group-level); pah_loso_state_diagnostic.csv (81 rows); pah_summary.txt. Per-station held-out predictions of ML arms: NOT FOUND |
| HGBR_L1_Mono_ClassMean (card arm of pah_hgbr_l1_mono_v1) | HistGradientBoostingRegressor, loss absolute_error, max_depth 2, min_samples_leaf 10, l2 1.0, lr 0.05, max_iter 200, monotone -1 on elapsed; plus per-oiling-class bias centring fitted on training folds (docs/V6_ML_AND_PROCESS_FINDINGS.md) | ln(PAH sum ratio) | Card lists elapsed, t0, ln_pah0, est_share0, d_scat_m, oil_ord, lat, lon | core 61/130; extended 85/188 (diagnostic) | Same 5 whole-station folds as ML-T2 | validation/v6_1_refinement_experiments.py --experiments C (writes results/v6_1_refinements/; no other script writes these rows) | exp_c_pah_class_bias_leaderboard.csv (aggregates); exp_c_class_offsets.csv (40 rows, offsets per model per fold); exp_c.json (n_draws 1500); summary.txt. Per-station predictions: NOT FOUND |
| E-V64-4a two-pool PAH (EXP1, RP2) | First-order decline (EXP1) vs two-pool decline (RP2); preregistered; post hoc per docs/V8_MODEL_VALIDATION_REPORT.md | ln PAH, heavy + moderate | Class, time | 130 cells / 61 stations (results/pah_decline/station_campaign.csv) | 5-fold whole-station CV | validation/v6_4_pah_residual_pool.py | results/v6_4_pah/leaderboard.csv (aggregates by class); summary.json (post_hoc true) |
| process_model_v2 (F5 v2, engine adr_shoreline_transport_v1_1) | Mechanistic transport model, not a regression; 400 prior draws; empirical first-order k: heavy 0.4302/yr, moderate 0.3780/yr; calibration with ESS 361.75 | ln(PAH / first PAH), 0-2 cm | labile_fraction_heavy, k_up_per_day, edge_export_scale, evap_heavy_per_day (Sobol total-order sensitivity) | 61 stations / 130 cells | Whole-station 5-fold | Writer: src/shoreline_remediation/process_uncertainty.py (text match; no validation/*.py writer found) | results/f5_process/calibration_cv.csv (per station, per fold MAE: prior, empirical, calibrated); posterior.csv; sobol.csv; mc_intervals.csv; summary.txt |
| process_model_v3 (F5 v3, engine adr_shoreline_transport_v1_2) | Mechanistic; 1,500 prior draws re-weighted by a station likelihood (SIGMA 0.75) for the P_v3c arm; retreat rate prior lognormal median 1.657 m/yr (sigma_ln 0.75); vertical accretion prior lognormal median 0.95 cm/yr; seasonal amplitude 8.0, peak DOY 201 | ln(PAH / first PAH) | Edge retreat, burial, seasonal temperature terms | core 61/130; extended 85/188 | Whole-station 5-fold; mass balance check (max relative error 4.4e-8) | validation/f5_process_v3.py | results/f5_process_v3/station_predictions.csv (318 rows: set, station, oil_class, fold, obs, one column per model, P_v3c p05/p95); ablation_cv.csv; posterior_v3.csv; mass_balance_check.json |
| veg_recovery_v1 (M2) | lnRR = -A*exp(-t/tau); A = 1.1477 (90% 0.43 to 3.72), tau = 1.8323 yr (90% 0.54 to 4.46); fitted by nonlinear least squares (method not confirmed in this inventory); tau grid 0.25 to 50 yr (ASSUMED in summary) | lnRR = ln((oiled cover+1)/(reference cover+1)); t = Year - 2010 + 0.5 | t only (M1, M3 are other curve families in the same script) | 37 units from 9 studies; heavy subset 22 units from 4 studies; source data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx (tracked, not parsed here) | Leave-one-study-out (9 folds); 90% bootstrap over studies | validation/veg_recovery_curve.py | results/veg_recovery/units.csv (59 rows); loso_by_study.csv (13 rows, study-level); summary.csv; summary.txt. Card holds a 37-value loso_residuals array (no unit keys). Per-unit held-out predictions: NOT FOUND |
| v6_4 vegetation curves (E-V64-5a: M4, M5, M6) | Other curve families (definitions in validation/v6_4_veg_curves.py); preregistered; post hoc per V8 report; summary.json has no post_hoc key | lnRR | Time and curve-family terms | 37 units / 9 studies; heavy 22 / 4 | LOSO | validation/v6_4_veg_curves.py | results/v6_4_veg/summary.json, loso_by_study_all.csv, loso_by_study_heavy.csv (study-level) |
| v6_4 retreat, hierarchical (E-V64-2a: MIX_RI, MIX_RI_OIL, OLS_OIL, Quantile_L1, B0, B1) | Random-intercept mixture (MIX_RI), mixed with SCAT oiling (MIX_RI_OIL), OLS with oiling term (OLS_OIL); quantile L1; deterministic seed 20261209; post hoc (summary.json post_hoc true) | Edge loss m/yr | Four exposure terms (+ oiling for OIL arms) | 12,696 cells, 573 blocks | LOBO with block structure | validation/v6_4_retreat_hierarchical.py | results/v6_4_retreat/leaderboard.csv (model-level aggregates), summary.json |
| mangrove_damage_v1 | M1: value ~ oiled * C(year since spill) + (1 | site) (mixed model; fitting method not confirmed); M0 = unoiled-group mean per year | Oiling effect per outcome: root documented-dead share (primary), leaves per shoot, root oil cover | Years 1-5 after spill (calendar 1987-1991); 23 sites for root outcome (11 oiled, 12 unoiled) | Leave-one-site-out; 90% bootstrap for difference | validation/mangrove_damage.py | results/mangrove/summary.csv; loso_by_site.csv (72 rows, site-level MAE by model and outcome); effect_by_year.csv |
| beach_sand_persistence_v1 | Piecewise-exponential proportional hazards, interval-censored ML, ridge 0.01 on standardised terms | P(visible oil still recorded at 90, 180, 365, 730 days) | first_cat_group, first_tidal_zone, first_thickness, first_sodistro_pct, first_tb_count, days_spill_to_first_oiled, exposure_open_frac | 1,007 SCAT series (FL 499, MS 269, AL 239); derived table data/external/scat_dwh_mobile/beach_series.csv (3,007 rows, tracked) | Leave-one-state-out (3 states) | validation/v5_beach_sand.py | results/v5_beach/ (card names interval_coverage_by_state.csv); ML-T3 diagnostic results/ml_benchmarks/beach_loso_diagnostic.csv (28 rows, state-level) |
| ML-T3 sand-beach learners (diagnostic) | Turnbull 4-category baseline; PE survival; PE ridge (county-tuned); XGB AFT; logistic horizon; HGBC monotone horizon; convex baseline+PE | Same as above | Same | Same | Leave-one-state-out | validation/ml_edge_loss_benchmark.py (ML-T3 section) | results/ml_benchmarks/edge_loss_summary.txt; beach_loso_diagnostic.csv |
| oil_excess_oos_v1 | Weighted mean of within-2 km-block differences (class c minus NOO), block fixed effects; for a held-out basin estimated from the other two | Extra edge-loss rate of oiled cells over NOO, m/yr | Oiling class only (no Zengel term) | 12,696 cells (data/demo/p5_sites_clean_lobo.csv, tracked) | LOBO; 2,000 block-bootstrap replicates stratified by basin | validation/v5_p0_oil_excess.py | results/v5_p0/oil_excess_estimates.csv, oil_excess_by_basin_class.csv, oil_excess_gate.csv, oil_excess_cells.csv |
| oil_excess_d32 (not in registry) | Weighted pooled estimate across studies; leave-one-study-out range | Oil-excess E (m/yr) | None | 5 eligible studies (results/scenario_composer/d32_eligibility.csv) | Leave-one-study-out (min 0.320, max 1.115) | validation/d32_oil_excess.py | results/scenario_composer/d32_pooled.csv; summary_d32.txt; d32_eligibility.csv (study level) |
| composer_natural_recovery_v1 (scenario composer) | Not a fitted learner: composes P2/clean-edge M1 baseline with an empirical residual pool and an oil-excess term | 2010-2015 mean edge loss under natural recovery; composed 90% range | Oiling class, basin, 2 km block | C1: 532 heavy cells (P2 held-out basins); C2b: 347 blocks | Residual pool from the other basin(s) (card and docstring state a small leak) | validation/scenario_composer_check.py (C1); scenario_composer_check_b.py (C1b, R3 rerun); scenario_composer_check_c.py (not characterised) | results/scenario_composer/c1_cells.csv (532 rows, cell level: observed_rate, pred_M1, median, lo90, hi90, covered); c1b_cells.csv; c2b_cell_bias.csv (6,900 rows, cell level); c1b_coverage.csv; c2b_block_coverage.csv; b1*_horizon_coverage.csv |
| hier_transfer_v1 (HT-1.0 rev. 2) | Shared-physics rate a + gamma*(b_logfetch*log(fetch+16) + b_water1km*water_1km + b_water250m*water_250m + lambda*trend), locally calibrated site terms | Edge-loss rate, m/yr | Four exposure inputs plus pre-trend | Louisiana LOBO (results/hier_transfer_v1/lobo_diagnostic.csv, 21 rows); Texas Tier 1 2012-2018: 278 eligible cells, 53 blocks (results/txy_edge_v3/cell_results.csv, 279 rows); covariates data/external/ht_rev3/cell_covariates.csv (35,079 rows, tracked) | LOBO (LA); Texas Tier 1 test (opened); Texas post-2018 Tier 2 unspent (section 5) | validation/hier_transfer_dev.py (writes model_development.json); validation/hier_transfer_rev3.py (rev. 3 candidate C3, not adopted); scripts/build_ht_card.py (card) | results/hier_transfer_v1/{lobo_diagnostic.csv, texas_calibration_diagnostic.csv, rev3_tier0.csv, rev3_tier1.csv, rev3_summary.json, model_development.json}; Texas per-cell predictions: results/txy_edge_v3/cell_results.csv (M1, M0, Zero columns) |
| TXY-3.0 Texas edge test (benchmark, not a fitted model) | Edge-loss baselines M1, M0 (no change) and Zero; scored on Tier 1 (2012-2018) | Edge loss rate | Per-cell exposure | 278 eligible cells / 53 blocks | Pre-frozen protocol | scripts/run_txy_edge_v3.py | results/txy_edge_v3/txy_results.json, cell_results.csv, final_integrity.json |
| Phase C coupling check (diagnostic) | Vegetation cover -> retreat (Zengel 2015/2022) and retreat -> PAH export (F5 v3 ablation) | MAE of held-out outcomes | Cover; retreat | 33 plots / 165 cells (a); 61/130 and 85/188 stations (b) | Leave-one-plot-out (a); cross-referenced (b) | validation/coupling_check.py | results/ml_benchmarks/coupling_check.json, coupling_summary.txt (gate FAIL, both couplings) |
| Legacy synthetic learners (not registry models) | Rule-generated suitability labels: ml_models.make_synthetic_dataset(n=250); train_models.py, training_pipeline.py, run_benchmark.py, expert_scoring.py read data/scenario_training_dataset.csv | Suitability score 0-10 (synthetic) | Scenario features | data/scenario_training_dataset.csv (100 rows, labelled "synthetic (not evidence)" in scripts/build_catalogue.py) | None (not evidence) | src/shoreline_remediation/ml_models.py, train_models.py | Historical F-series replay: results/historical/metrics.csv, historical_cases.csv (not inspected in depth) |

Not models: results/projection_baseline/*.report.json are assessment reports with no fitted regression. results/historical, results/f10_*, results/f11_* are outside this inventory's focus list.

## 3. Reported metrics (exact values from the files named)

### 3a. ML-T1 marsh-edge loss, leave-one-basin-out, 12,696 cells (results/ml_benchmarks/edge_loss_leaderboard.csv)

Reference OLS_M1 pooled MAE 1.29558 (card lobo_mae 1.2955798504); M0 1.416489. Cross-conformal 90% coverage and Winkler from the same file. Every learner fails the interval gates (c_winkler and d_group_coverage) or the point gate.

| rank | model | family | pooled MAE (m/yr) | diff vs OLS_M1 [90% CI] | cross-conf. cov | cross-conf. Winkler | heavy bias | worst-basin MAE | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Spline_GAM_L1 | spline_gam | 1.2420 | -0.0536 [-0.0657, -0.0418] | 0.8953 | 11.306 | -0.4365 | 1.3396 | point_gain_fails_gates |
| 2 | Quantile_L1 | quantile | 1.2494 | -0.0462 [-0.0568, -0.0362] | 0.8952 | 11.385 | -0.4804 | 1.3441 | point_gain_fails_gates |
| 3 | Spline_GAM_Huber | spline_gam | 1.2510 | -0.0446 [-0.0561, -0.0338] | 0.8972 | 11.335 | -0.4441 | 1.3493 | point_gain_fails_gates |
| 4 | Huber | robust_linear | 1.2522 | -0.0434 [-0.0532, -0.0342] | 0.8955 | 11.368 | -0.4639 | 1.3485 | point_gain_fails_gates |
| 5 | Convex_Stack | stack | 1.2637 | -0.0319 [-0.0423, -0.0215] | 0.8967 | 11.312 | -0.4915 | 1.3453 | point_gain_fails_gates |
| 6 | HGBR_L1_Mono | boosting | 1.2662 | -0.0294 [-0.0408, -0.0179] | 0.8966 | 11.350 | -0.4903 | 1.3469 | point_gain_fails_gates |
| 7 | HGBR_Quantile_Mono | boosting | 1.2662 | -0.0294 [-0.0408, -0.0179] | 0.8966 | 11.350 | -0.4903 | 1.3469 | point_gain_fails_gates |
| 8 | XGB_L1_Mono | boosting | 1.2684 | -0.0272 [-0.0390, -0.0155] | 0.8968 | 11.335 | -0.5032 | 1.3509 | point_gain_fails_gates |
| 9 | XGB_Quantile_Mono | boosting | 1.2685 | -0.0271 [-0.0392, -0.0152] | 0.8964 | 11.317 | -0.4966 | 1.3503 | point_gain_fails_gates |
| 10 | GP_Nystroem | gaussian_process | 1.2781 | -0.0175 [-0.0271, -0.0085] | 0.8983 | 11.355 | -0.4360 | 1.3425 | point_gain_fails_gates |
| 11 | Ridge | linear | 1.2813 | -0.0142 [-0.0176, -0.0108] | 0.8982 | 11.334 | -0.4509 | 1.3555 | point_gain_fails_gates |
| 12 | Spline_GAM_Ridge | spline_gam | 1.2848 | -0.0107 [-0.0233, 0.0012] | 0.8986 | 11.376 | -0.4572 | 1.3669 | not_better_than_OLS_M1 |
| 13 | OLS_M1 | linear | 1.2956 | 0.0000 [0.0000, 0.0000] | 0.9005 | 11.298 | -0.4459 | 1.3687 | reference |
| 14 | Hybrid_OLS_Plus_HGBR_Mono | hybrid | 1.2959 | 0.0003 [-0.0083, 0.0090] | 0.9011 | 11.297 | -0.4353 | 1.3742 | not_better_than_OLS_M1 |
| 15 | ExtraTrees | forest | 1.2961 | 0.0005 [-0.0102, 0.0111] | 0.8990 | 11.266 | -0.3549 | 1.3366 | not_better_than_OLS_M1 |
| 16 | RandomForest | forest | 1.3074 | 0.0118 [0.0005, 0.0230] | 0.8973 | 11.365 | -0.4510 | 1.3762 | not_better_than_OLS_M1 |
| 17 | M0 | null | 1.4165 | 0.1209 [0.0923, 0.1473] | 0.8955 | 11.687 | -0.4101 | 1.4993 | reference |
| 18 | Hybrid_OLS_Plus_BlockGP | hybrid | 1.4275 | 0.1319 [0.1048, 0.1599] | 0.9036 | 11.585 | -0.4324 | 1.6183 | not_better_than_OLS_M1 |
| 19 | GP_Block_Exact | gaussian_process | 1.4896 | 0.1940 [0.1644, 0.2258] | 0.8972 | 11.964 | -0.5553 | 1.6669 | not_better_than_OLS_M1 |

Per-basin MAE for OLS_M1 (same file): Terrebonne 1.2241, Barataria 1.3065, Breton 1.3687. Worst-basin MAE of Spline_GAM_L1 1.3396 (Breton).

### 3b. ML-T2 soil PAH, whole-station folds (results/ml_benchmarks/pah_hybrid_leaderboard.csv)

Reference B_emp_fold station-weighted MAE 0.7635 (core) and 0.7220 (extended). Gate (b) (bias) fails for the four learners that pass the point gate. Summary text (results/ml_benchmarks/pah_summary.txt): "Candidates for owner promotion review: none" applies to the edge-loss benchmark; for PAH the file lists verdicts per arm only.

Core (gated), 61 stations, 130 cells:

| model | MAE | bias | diff vs B_emp_fold [90% CI] | folds better | cross-conf. cov (90%) | cross-conf. Winkler | cov heavy | verdict |
|---|---|---|---|---|---|---|---|---|
| HGBR_L1_Mono | 0.6759 | -0.0144 | -0.0876 [-0.1521, -0.0206] | 5/5 | 0.9308 | 4.548 | 0.9452 | point_gain_fails_gates |
| HGBR_Quantile_Mono | 0.6759 | -0.0144 | -0.0876 [-0.1521, -0.0206] | 5/5 | 0.9308 | 4.548 | 0.9452 | point_gain_fails_gates |
| XGB_L1_Mono | 0.6802 | -0.0259 | -0.0834 [-0.1592, -0.0068] | 4/5 | 0.9308 | 4.532 | 0.9315 | point_gain_fails_gates |
| XGB_Quantile_Mono | 0.6920 | -0.0075 | -0.0716 [-0.1467, 0.0057] | 4/5 | 0.9308 | 4.532 | 0.9315 | not_better_than_B_emp_fold |
| ExtraTrees | 0.7004 | -0.0252 | -0.0631 [-0.1219, -0.0038] | 4/5 | 0.9000 | 4.680 | 0.9041 | point_gain_fails_gates |
| Quantile_L1 | 0.7039 | -0.0682 | -0.0596 [-0.1410, 0.0221] | 4/5 | 0.9077 | 4.168 | 0.8904 | not_better_than_B_emp_fold |
| Ridge | 0.7130 | -0.0267 | -0.0505 [-0.1233, 0.0235] | 4/5 | 0.9000 | 4.316 | 0.8904 | not_better_than_B_emp_fold |
| RandomForest | 0.7138 | -0.0045 | -0.0497 [-0.1228, 0.0251] | 3/5 | 0.9077 | 4.677 | 0.9315 | not_better_than_B_emp_fold |
| Hybrid_Pv3_Plus_HGBR_Mono | 0.7279 | 0.0538 | -0.0356 [-0.1030, 0.0317] | 4/5 | 0.9231 | 4.350 | 0.9452 | not_better_than_B_emp_fold |
| Spline_GAM_Ridge | 0.7355 | -0.0029 | -0.0280 [-0.1043, 0.0506] | 3/5 | 0.9462 | 4.208 | 0.9589 | not_better_than_B_emp_fold |
| Huber | 0.7409 | -0.0107 | -0.0226 [-0.1095, 0.0659] | 3/5 | 0.8846 | 4.225 | 0.8630 | not_better_than_B_emp_fold |
| Convex_Stack | 0.7457 | -0.0307 | -0.0178 [-0.0887, 0.0554] | 3/5 | 0.9154 | 4.597 | 0.9178 | not_better_than_B_emp_fold |
| Spline_GAM_L1 | 0.7510 | -0.0361 | -0.0125 [-0.0754, 0.0529] | 3/5 | 0.9000 | 4.560 | 0.9315 | not_better_than_B_emp_fold |
| B_emp_fold | 0.7635 | 0.0260 | 0.0000 [0.0000, 0.0000] | 0/5 | 0.9077 | 5.029 | 0.9315 | reference |
| GP_Exact | 0.7776 | 0.1157 | 0.0141 [-0.0667, 0.0892] | 1/5 | 0.8769 | 4.576 | 0.8904 | not_better_than_B_emp_fold |
| P_v3c_burial_calibrated | 0.7925 | -0.0342 | 0.0290 [-0.0036, 0.0624] | 1/5 | 0.9000 | 4.634 | 0.9178 | reference |
| Hybrid_Pv3_Plus_ExactGP | 0.8210 | 0.0875 | 0.0574 [-0.0179, 0.1382] | 2/5 | 0.9308 | 4.818 | 0.9452 | not_better_than_B_emp_fold |
| Hybrid_Bemp_Plus_ExactGP | 0.8487 | 0.0806 | 0.0851 [0.0110, 0.1648] | 1/5 | 0.9308 | 4.926 | 0.9726 | not_better_than_B_emp_fold |
| M0_zero | 0.8809 | 0.4994 | 0.1174 [0.0356, 0.1946] | 0/5 | 0.9154 | 4.857 | 0.9452 | reference |

Extended (diagnostic), 85 stations, 188 cells; selected rows:

| model | MAE | bias | diff vs B_emp_fold [90% CI] | folds better | cross-conf. cov (90%) | cross-conf. Winkler | cov heavy | verdict |
|---|---|---|---|---|---|---|---|---|
| XGB_L1_Mono | 0.6223 | -0.0036 | -0.0997 [-0.1658, -0.0334] | 5/5 | 0.9255 | 3.982 | 0.9315 | diagnostic:point_gain_fails_gates |
| HGBR_L1_Mono | 0.6264 | -0.0143 | -0.0956 [-0.1655, -0.0265] | 5/5 | 0.9255 | 3.957 | 0.9315 | diagnostic:point_gain_fails_gates |
| Quantile_L1 | 0.6420 | 0.0449 | -0.0800 [-0.1434, -0.0188] | 5/5 | 0.9362 | 3.925 | 0.9315 | diagnostic:point_gain_fails_gates |
| Hybrid_Pv3_Plus_HGBR_Mono | 0.6512 | -0.0068 | -0.0708 [-0.1398, -0.0053] | 5/5 | 0.9309 | 3.870 | 0.9315 | diagnostic:point_gain_fails_gates |
| Convex_Stack | 0.6527 | 0.0335 | -0.0693 [-0.1339, -0.0103] | 5/5 | 0.9255 | 4.070 | 0.9452 | diagnostic:point_gain_fails_gates |
| B_emp_fold | 0.7220 | 0.0704 | 0.0000 [0.0000, 0.0000] | 0/5 | 0.9202 | 4.671 | 0.9452 | diagnostic:reference |
| P_v3c_burial_calibrated | 0.7746 | -0.0321 | 0.0526 [0.0122, 0.0934] | 1/5 | 0.9202 | 4.518 | 0.9452 | diagnostic:reference |
| M0_zero | 0.8196 | 0.4741 | 0.0976 [0.0360, 0.1600] | 0/5 | 0.9202 | 4.616 | 0.9315 | diagnostic:reference |

### 3c. ML-T2 class-centred arm (results/v6_1_refinements/exp_c_pah_class_bias_leaderboard.csv; card models/pah_hgbr_l1_mono_v1.json)

Post hoc: designed after the Session 6 heavy-bias failure (docs/V6_ML_AND_PROCESS_FINDINGS.md). Gates: (a) point, (b) bias, (c) Winkler, (d) class coverage.

| set | arm | family | MAE | bias | bias heavy | bias moderate | diff vs B_emp_fold [90% CI] | folds better | cross-conf. Winkler | gates a/b/c/d | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| core | HGBR_L1_Mono | tree | 0.6759 | -0.0144 | -0.1001 | 0.1090 | -0.0876 [-0.1521, -0.0206] | 5/5 | 4.548 | True / False / True / True | point_gain_fails_gates |
| core | HGBR_L1_Mono_ClassMean | tree_debiased | 0.6834 | 0.0147 | 0.0251 | -0.0004 | -0.0801 [-0.1468, -0.0143] | 5/5 | 4.454 | True / True / True / True | candidate_for_owner_promotion_review |
| core | HGBR_L1_Mono_ClassMedian | tree_debiased | 0.7069 | -0.0090 | -0.0936 | 0.1128 | -0.0566 [-0.1273, 0.0145] | 3/5 | 4.542 | False / False / True / True | diagnostic_arm:not_better_than_B_emp_fold |
| core | B_emp_fold | reference | 0.7635 | 0.0260 | -0.0163 | 0.0868 | 0.0000 [0.0000, 0.0000] | 0/5 | 5.029 | False / True / True / True | reference |
| extended | HGBR_L1_Mono | tree | 0.6264 | -0.0143 | -0.1504 | -0.0160 | -0.0956 [-0.1655, -0.0265] | 5/5 | 3.957 | True / False / True / True | diagnostic:point_gain_fails_gates |
| extended | HGBR_L1_Mono_ClassMedian | tree_debiased | 0.6447 | 0.0579 | -0.0452 | 0.0880 | -0.0773 [-0.1454, -0.0105] | 5/5 | 4.025 | True / True / True / True | diagnostic_arm:candidate_for_owner_promotion_review |
| extended | HGBR_L1_Mono_ClassMean | tree_debiased | 0.6512 | 0.0105 | 0.0059 | -0.0312 | -0.0708 [-0.1420, -0.0025] | 4/5 | 3.862 | True / True / True / True | diagnostic:candidate_for_owner_promotion_review |
| extended | B_emp_fold | reference | 0.7220 | 0.0704 | -0.0029 | 0.1242 | 0.0000 [0.0000, 0.0000] | 0/5 | 4.671 | False / True / True / True | diagnostic:reference |

Card values for the candidate arm: MAE 0.6834, bias 0.0147, heavy bias 0.0251, moderate bias -0.0004, cross-conformal Winkler 4.4536, heavy coverage 0.9452, moderate coverage 0.9123; promotion-blocking gate "independent-spill-or-prospective-holdout" not passed.

### 3d. ML-T2 leave-one-state-out diagnostic (results/ml_benchmarks/pah_loso_state_diagnostic.csv; 196 stations / 482 cells)

Diagnostic only. Shows the core whole-station gain does not carry to state-level holdouts (pooled HGBR_L1_Mono 0.6277 vs B_emp_fold 0.6229). The class-centred arm was not run in this LOSO file.

| hold-out state | stations | cells | model | MAE (ln) | diff vs B_emp_fold | cross-conf. cov |
|---|---|---|---|---|---|---|
| pooled | 196 | 482 | B_emp_fold | 0.6229 | 0.0000 | 0.8755 |
| pooled | 196 | 482 | M0_zero | 0.6306 | 0.0077 | 0.8776 |
| pooled | 196 | 482 | HGBR_L1_Mono | 0.6277 | 0.0049 | 0.8755 |
| pooled | 196 | 482 | XGB_L1_Mono | 0.6283 | 0.0054 | 0.8817 |
| pooled | 196 | 482 | GP_Exact | 0.6828 | 0.0600 | 0.8237 |
| pooled | 196 | 482 | Quantile_L1 | 1.7153 | 1.0925 | 0.3880 |
| LA | 159 | 372 | B_emp_fold | 0.6463 | 0.0000 | 0.8602 |
| LA | 159 | 372 | M0_zero | 0.6523 | 0.0061 | 0.8656 |
| LA | 159 | 372 | HGBR_L1_Mono | 0.6526 | 0.0063 | 0.8495 |
| LA | 159 | 372 | XGB_L1_Mono | 0.6517 | 0.0054 | 0.8602 |
| LA | 159 | 372 | GP_Exact | 0.7195 | 0.0732 | 0.7796 |
| LA | 159 | 372 | Quantile_L1 | 1.9921 | 1.3458 | 0.2258 |
| MS | 16 | 47 | B_emp_fold | 0.5885 | 0.0000 | 0.9362 |
| MS | 16 | 47 | M0_zero | 0.6192 | 0.0307 | 0.9149 |
| MS | 16 | 47 | HGBR_L1_Mono | 0.6045 | 0.0161 | 0.9149 |
| MS | 16 | 47 | XGB_L1_Mono | 0.6019 | 0.0135 | 0.9149 |
| MS | 16 | 47 | GP_Exact | 0.5919 | 0.0034 | 0.9362 |
| MS | 16 | 47 | Quantile_L1 | 0.6017 | 0.0132 | 0.8723 |
| AL | 17 | 51 | B_emp_fold | 0.4509 | 0.0000 | 0.9216 |
| AL | 17 | 51 | M0_zero | 0.4591 | 0.0082 | 0.9216 |
| AL | 17 | 51 | HGBR_L1_Mono | 0.4474 | -0.0035 | 1.0000 |
| AL | 17 | 51 | XGB_L1_Mono | 0.4485 | -0.0024 | 0.9804 |
| AL | 17 | 51 | GP_Exact | 0.4724 | 0.0215 | 1.0000 |
| AL | 17 | 51 | Quantile_L1 | 0.4614 | 0.0105 | 0.9804 |
| FL | 5 | 12 | B_emp_fold | 0.5312 | 0.0000 | 0.9167 |
| FL | 5 | 12 | M0_zero | 0.5292 | -0.0020 | 0.9167 |
| FL | 5 | 12 | HGBR_L1_Mono | 0.5198 | -0.0114 | 1.0000 |
| FL | 5 | 12 | XGB_L1_Mono | 0.5658 | 0.0346 | 1.0000 |
| FL | 5 | 12 | GP_Exact | 0.4951 | -0.0361 | 1.0000 |
| FL | 5 | 12 | Quantile_L1 | 0.5398 | 0.0086 | 1.0000 |

### 3e. Other models (hand-written from the files named)

| Model | Set / protocol | n | Model metric | Baseline metric | Difference [90% CI] | Coverage / width / Winkler | File |
|---|---|---|---|---|---|---|---|
| edge_loss_v1 (OLS_M1) | LOBO pooled | 12,696 | MAE 1.2956 | M0 1.4165 | (ML-T1 table) | cross-conf. 0.9005 / 6.33 / 11.30 | ml_benchmarks/edge_loss_leaderboard.csv; models/p5_edge_loss_v1.json |
| edge_loss_clean_v1 | LOBO | 10,772 | MAE 1.2936 | no-predictor 1.3843 | n/a | n/a | models/p5_edge_loss_clean_v1.json |
| edge_loss_v2 per-basin | Held-out basins | 5,386 / 3,206 | Barataria cov 0.9016 (M0 0.8773); Breton cov 0.8755 (M0 0.8971) | | | breton Winkler failure | models/p5_edge_loss_v2.json (held_out_by_basin) |
| P2 M1 (basin hold-out) | Barataria + Breton | 8,592 | pooled MAE M1 1.3297 (M2 1.3500, M3 1.4118) | M0 1.4715 | skill M1 0.0964 | cov 0.892 | results/p2_basin_holdout/pooled.csv, per_basin.csv |
| pah_decline_v1 (M1) | Whole-station 5-fold, PAH sum | 482 held-out cells, 196 stations | ln-MAE 0.5916 | M0 0.6306 | -0.0390 [-0.0663, -0.0104] | 90% PI coverage 0.8903; PI -1.38 to +1.18 | results/pah_decline/summary.csv |
| pah_decline (PAH sum/hopane, not in registry) | same | 458 cells, 193 stations | 0.4293 | M0 0.4496 | -0.0203 [-0.0325, -0.0075] | 0.8912 | results/pah_decline/summary.csv |
| pah_decline half-lives (years, 90%) | by class | | pooled 4.72 (3.47-7.29); heavy 1.61 (1.25-2.38); moderate 1.83 (1.20-3.26); light 2.86 (1.63-8.72); very_light 7.91 (2.75-no decline); none no decline (45.04 to no decline); unknown 10.07 (4.48 to no decline) | | | | results/pah_decline/summary.txt |
| E-V64-4a two-pool PAH | heavy + moderate, 61 stations / 130 cells | | RP2 0.7717 (bias -0.017); EXP1 0.7656 (bias 0.024) | M0 0.8941 | RP2 - EXP1 +0.0061 [-0.0052, +0.0178] | gate_point false; gate_bias true | results/v6_4_pah/summary.json, leaderboard.csv |
| veg_recovery_v1 (M2) | LOSO, 9 studies, 37 units, lnRR | 37 | study-averaged MAE M2 0.4173; M1 0.4103 | M0 0.4495 | M2-M0 -0.0322 [-0.1441, +0.0815]; M1-M0 -0.0393 [-0.1631, +0.0828] | 4 of 9 studies worse than M0 | results/veg_recovery/summary.csv, summary.txt |
| veg_recovery_v1 heavy | LOSO, 4 studies, 22 units | 22 | M2 0.5882 | M0 0.5003 | +0.0879 [+0.0257, +0.1579] | years to 80% of reference 4.0 (1.6-7.8) | results/veg_recovery/summary.csv |
| veg_recovery_v1 time to 80% | all units | | 3.0 yr (90% 1.2-5.2) | | | | results/veg_recovery/summary.txt |
| v6_4 vegetation M4 / M5 / M6 | LOSO, all units | 37 | M4 0.4305; M5 0.4259; M6 0.3979 | M0 0.4495 | M4 -0.0191 [-0.1517, +0.1070]; M5 -0.0236 [-0.1370, +0.0907]; M6 -0.0517 [-0.1651, +0.0620] | all gate_pass false | results/v6_4_veg/summary.json |
| v6_4 vegetation heavy | LOSO, heavy | 22 | M4 0.6142; M5 0.6009; M6 0.5838 | M0 0.5003 | M4 +0.1139 [+0.0589, +0.1690]; M5 +0.1006; M6 +0.0835 [+0.0152, +0.1568] | all gate_pass false | results/v6_4_veg/summary.json |
| v6_4 retreat (E-V64-2a) | LOBO, 12,696 cells, 573 blocks | 12,696 | OLS_M1 1.2956 (cov90 0.9016, width 6.17, Winkler 11.12); Quantile_L1 1.2494; MIX_RI 1.3055 (cov 0.9304); MIX_RI_OIL 1.3079 (cov 0.9310); OLS_OIL 1.3091 (cov 0.9021) | B0 1.4888; B1 1.4958 | vs OLS_M1: Quantile_L1 -0.0462 [-0.0583, -0.0335]; MIX_RI +0.0099 [+0.0038, +0.0162]; MIX_RI_OIL +0.0123 [+0.0043, +0.0206]; OLS_OIL +0.0135 [+0.0048, +0.0223] | Heavy-cell bias: OLS_M1 -0.446; MIX_RI_OIL +0.187; OLS_OIL +0.302 | results/v6_4_retreat/summary.json, leaderboard.csv |
| Mangrove root documented-dead share | LOSO by site, 23 sites | 23 | M1 0.0438 | M0 0.0715 | -0.0278 [-0.0407, -0.0158] | coverage M0 0.893 / M1 0.893 | results/mangrove/summary.csv |
| Mangrove leaves per shoot | LOSO | | M1 0.9125 | M0 1.1561 | -0.2436 [-0.4129, -0.0793] | 0.897 / 0.897 | results/mangrove/summary.csv |
| Mangrove root oil cover | LOSO | | M1 6.0102 | M0 5.1170 | +0.8932 [-1.0470, +2.7414] | verdict "not usable" | results/mangrove/summary.csv |
| Sand-beach persistence (pooled IBS) | Leave-one-state-out, 3 states | 1,007 series | PE_Survival 0.2837; XGB_AFT 0.3174 | Turnbull baseline 0.2156 | n/a | Gate B-1: model beats baseline in 0 of 3 states; B-2 failed (card B-2 by state, e.g. MS pred 0.308 vs obs 0.541) | models/beach_sand_persistence_v1.json; ml_benchmarks/edge_loss_summary.txt |
| ML-T3 learners (diagnostic) | pooled IBS | | Convex_Baseline_PE 0.2242; HGBC_Mono_Horizon 0.2572; PE_Ridge_CountyTuned 0.2587; Logistic_Horizon_CountyTuned 0.2506 | Turnbull 0.2156 | | 365-day calibration: Turnbull abs. diff 14.06 pp; all others 15.15 pp or more | results/ml_benchmarks/pah_summary.txt (sections), edge_loss_summary.txt |
| Composer C1b (R3 clean base) | Heavy cells, P2 held-out basins | 532 | Pooled coverage 0.932 (pass); heavy bias +0.549 m/yr (fails +/-0.25); Barataria heavy bias +0.574; NOO bias gate passes | | | | results/scenario_composer/c1b_coverage.csv; summary_v4_r3.txt |
| Composer C2b (block level) | 347 blocks | 347 | Pooled coverage 0.899 (pass); heavy cell bias +0.608 (fails) | | | | results/scenario_composer/c2b_block_coverage.csv; summary_v4_r3.txt |
| D32 pooled oil excess | 5 studies | 5 | E (field-size weighted) 0.6646; E90 [-0.6894, 2.0185]; between-study SD 0.742; interval inflation 1.354 | | | DL not computed | models/oil_excess_d32.json; results/scenario_composer/d32_pooled.csv |
| hier_transfer_v1 rev. 2, Texas Tier 1 | 2012-2018, 278 cells | 278 | MAE 1.9598; median bias +0.03 | No-change MAE 1.9462 | skill -0.007 | | models/hier_transfer_v1.json (diagnostics.texas_tier1) |
| hier_transfer_v1 rev. 2, Louisiana LOBO (calibrated) | per basin | 5,386 / 3,206 / 4,104 | Barataria 1.2965; Breton 1.3094; Terrebonne 1.0984 | | | | models/hier_transfer_v1.json (diagnostics.louisiana_lobo) |
| TXY-3.0 edge test (2018 key) | Tier 1, cell level | 278 | M1 MAE 2.1294; M0 2.1970; Zero 1.9462 | | skill vs Zero -0.0941; M1 coverage 0.766 | block level: M1 1.5421 vs Zero 1.4094 | results/txy_edge_v3/txy_results.json |
| F5 process v2 | core, 61 / 130 | 61 | calibrated 0.7748; prior 0.7946 | empirical 0.7499 | beats empirical False | gate FAIL | results/f5_process/summary.txt |
| F5 process v3 | core, 61 / 130 | 61 | P_v3c_burial_calibrated 0.7925 | B_emp_fold 0.7635 | +0.0290 [-0.0036, +0.0624] | ESS 43.4 (fold min) | results/f5_process_v3/summary.txt |
| F5 process v3 | extended, 85 / 188 | 85 | P_v3c_burial_calibrated 0.7746 | B_emp_fold 0.7220 | +0.0526 [+0.0122, +0.0934] | ESS 11.2 (fold min 10.7) | results/f5_process_v3/summary.txt |
| Phase C coupling (a) | Plots, primary | 28 plots / 56 cells | M1 0.827 (bias -0.022) | M0 0.816 | +0.011 [-0.038, +0.062] | gate FAIL | results/ml_benchmarks/coupling_summary.txt |
| Phase C coupling (b) | core / extended | 61 / 85 stations | v3b 0.8039 vs v3a 0.7995 (core); 0.7749 vs 0.7744 (extended) | | v3b-v3a +0.0043 [-0.0077, +0.0171] (core) | gate FAIL ("NOT SUPPORTED") | results/ml_benchmarks/coupling_summary.txt |
| EVTHD CHEM-3.0 (descriptive) | 1 scored station, 1 follow-up date | 1 | M1 ln-MAE 0.3524 | M0 0.5363 | n/a | Caveat in file: fewer than 10 stations; not inferential | results/external_chem_v3/evthd_results.json |

## 4. Held-out prediction-level outputs

| Model / family | Per-unit held-out predictions in repo? | File | Granularity and columns |
|---|---|---|---|
| edge_loss_v1 and P2 | Yes (Barataria and Breton only) | results/p2_basin_holdout/predictions.csv | Cell: cell, basin, cell_2km, max_oiling, rate, M0, M1, M2, M3, M2_lo, M2_hi; 8,592 rows |
| Composer C1 / C1b | Yes (cell level) | results/scenario_composer/c1_cells.csv (532), c1b_cells.csv, c2b_cell_bias.csv (6,900) | basin, cell, observed_rate, pred_M1, median, lo90, hi90, covered |
| TXY-3.0 Texas edge | Yes (cell level) | results/txy_edge_v3/cell_results.csv (279 rows) | cell id, exposures, M1, M0, Zero, block, eligibility |
| Process v2 (F5) | Station level | results/f5_process/calibration_cv.csv | station, oil_class, fold, n_cells, MAE_prior, MAE_empirical, MAE_calibrated |
| Process v3 (F5 v3) | Station level | results/f5_process_v3/station_predictions.csv (318 rows) | set, station, oil_class, state, fold, depth_class, t0, t, obs, one column per model incl. P_v3c p05/p95 |
| ML-T1 edge learners | NO | aggregates only: edge_loss_leaderboard.csv, edge_loss_per_basin.csv, edge_loss_intervals.csv (group-level) | No per-cell predictions for any ML-T1 learner |
| ML-T2 PAH learners and ClassMean arm | NO (ML arms) | aggregates: pah_hybrid_leaderboard.csv, pah_intervals.csv, pah_loso_state_diagnostic.csv; exp_c_class_offsets.csv (per fold offsets only) | Station-level predictions of ML arms are not stored |
| pah_decline_v1 | NO | summary.csv, by_oiling_class.csv, sensitivity.csv | Held-out per-cell predictions not stored; station_campaign.csv holds observed data cells |
| veg_recovery_v1, v6_4 veg, v6_4 retreat, mangrove | NO for veg and retreat; study- or site-level for mangrove | loso_by_study.csv, loso_by_study_all/heavy.csv, leaderboard.csv, loso_by_site.csv (72 rows, site-level MAE) | No per-unit predictions |
| beach_sand_persistence_v1 | NO | beach_loso_diagnostic.csv (state level) | |
| hier_transfer_v1 Louisiana | NO | lobo_diagnostic.csv (basin level) | |

## 5. Reserved hold-outs and closed tracks

| Asset | Status | Defining document(s) | Notes |
|---|---|---|---|
| Texas post-2018 NAIP (Tier 2 blind test) | Unspent; needs explicit owner authorisation to spend | docs/V8_1_TEXAS_HOLDOUT_READINESS.md (candidate NAIP items 2020-11, 2022-09, 2024-11, catalogue dates only); docs/autonomous/PROTECTED_ASSETS.md; CLAUDE.md section 14-15 | No post-2018 outcome accessed (per readiness doc). Readiness doc recommends keeping unspent; if spent on edge_loss_v1 it should be a pre-registered confirmation of non-transfer. |
| Texas 2012-2018 (Tier 1) | Opened; used for calibration and readiness gate only | docs/V8_1_TEXAS_HOLDOUT_READINESS.md; results/txy_edge_v3/ | Not a clean hold-out any more |
| HT-1.0 frozen protocol and Texas site term | Frozen | scripts/freeze_hier_transfer.py; models/hier_transfer_v1.json | Not ready; development stopped at rev. 2 (owner decision 8 Dec 2026) |
| EVTHD PAH (Eastern Vermilion/GoA) | Closed for fitting and scoring; CHEM-3.0 single-station check is descriptive | docs/EVTHD_PAH_QUALIFICATION.md ("Decision: not eligible"); docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V3.md; CLAUDE.md section 4 | results/external_chem_v3 status string reads "SCORED" (flag F9) |
| Refugio PAH | Closed for fitting and scoring | docs/REFUGIO_PAH_QUALIFICATION.md ("Decision: not eligible") | |
| CWV-1.0 (Coastal Wetland Vegetation) | NO-GO until custodian answers Q1-Q7 | docs/CWV_QUALIFICATION_MATRIX.md; docs/CWV_FIELD_TRANSECT_PROTOCOL.md; reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md | Blocked before outcome access |
| TXY-2.0 post-freeze (2015 NAIP) | Stopped before outcome access; no score | results/txy_edge_v2/phase3_disposition.md | Superseded by TXY-3.0 |
| HQ-1.0 evaluation labels (results/v6_2_habitat_eval/) | Spent; may not be reused to tune HQ-1.1 | docs/autonomous/PROTECTED_ASSETS.md | |
| Frozen PAH candidates (pah_hgbr_l1_mono_v1, HGBR_L1_Mono_ClassMean) | Frozen spec; no retuning | docs/autonomous/PROTECTED_ASSETS.md | See F1 |
| Treatment feasibility protocol (digest 4b9a78cb...) | Frozen; thresholds may not be lowered | docs/autonomous/PROTECTED_ASSETS.md | |
| GRIIDC held data | Held | PROTECTED_ASSETS.md (V6.2 limitations section 4) | |
| Frozen model/output folders (f5_process_v3, ml_benchmarks, v6_1_refinements, hier_transfer_v1, models/*) | Write-protected by guard | docs/autonomous/PROTECTED_ASSETS.md; scripts/autonomous_guard.py | |

## 6. Datasets used by the models

"Tracked" is from `git ls-files`. Rows exclude the header.

| Path | Used by | Rows | Bytes | Tracked |
|---|---|---|---|---|
| data/external/p2/terrebonne/cells_10A.csv | edge_loss_v1 family, ML-T1 | 7,498 raw (model panel 4,104) | 727,754 | yes |
| data/external/p2/barataria/cells_10A.csv | same | 14,892 raw (model panel 5,386) | 1,452,624 | yes |
| data/external/p2/breton/cells_10A.csv | same | 12,339 raw (model panel 3,206) | 1,152,630 | yes |
| data/external/p2/la_cells_basins.csv | P2 panel | 45,404 | 3,962,645 | yes |
| data/demo/p5_sites.csv | v6_4 retreat, composer, hier card inputs | 45,404 | 5,242,668 | yes |
| data/demo/p5_sites_clean_lobo.csv | oil_excess_oos_v1, composer C1b | 12,696 | 618,605 | yes |
| results/pah_decline/station_campaign.csv | pah_decline_v1, ML-T2, v6_4 PAH | 684 (200 stations) | 102,020 | yes |
| cwvp_Fall2010 / Spring2011 / Fall2011 / Fall2012 / Fall2013 _samples.csv (DIVER raw) | pah_decline_v1 (source of station_campaign.csv) | NOT PRESENT; processing_log row counts: 142,461 / 127,661 / 92,833 / 73,291 / 42,218 | n/a | NOT IN REPO (.gitignore excludes data/external/diver_dwh/ and data/raw/) |
| results/f5_process_v3/station_predictions.csv | ML-T2 folds, F5 v3 | 318 | 105,429 | yes |
| data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx | veg_recovery_v1, v6_4 veg | not parsed here | n/a | yes |
| results/veg_recovery/units.csv | v6_4 veg | 59 (37 all + 22 heavy) | 4,593 | yes |
| results/galeta/galeta_site_year.csv | mangrove_damage_v1 | 750 | 80,773 | yes |
| data/external/scat_dwh_mobile/beach_series.csv | beach_sand_persistence_v1 | 3,007 (card: 1,007 series) | 414,986 | yes |
| data/external/ht_rev3/cell_covariates.csv | hier_transfer rev. 3 | 35,079 | 2,020,011 | yes |
| results/txy_edge_v3/cell_results.csv | hier_transfer Texas, TXY-3.0 | 279 (278 eligible) | 121,930 | yes |
| results/p2_basin_holdout/predictions.csv | P2 held-out predictions | 8,592 | 1,442,958 | yes |
| data/external/txy_marsh_v2/ | TXY inputs | 22 tracked files | ~924 KB dir | yes |
| data/lhs_scat_process_dataset.csv | Synthetic (LHS-coded segments); download in ui_scenario.py only | 800 | 214,861 | yes (synthetic, not evidence) |
| data/scenario_training_dataset.csv | Legacy synthetic learners (train_models.py, expert_scoring.py) | 100 | 24,193 | yes (synthetic, not evidence) |
| data/raw/ (map_points_v6_1, map_points_v6_1_habitat, map_points_v6_1_tm, v8_2_tide_cache) | Map and tide inputs, not regression training | n/a | 672 MB dir | NO (gitignored) |

## 7. Flags for the scientific audit

- F1. PAH candidate identity and documentation conflict. The card models/pah_hgbr_l1_mono_v1.json reports HGBR_L1_Mono_ClassMean (MAE 0.6834, Winkler 4.4536, all gates passed). The ML-T2 leaderboard in results/ml_benchmarks/ reports only the plain HGBR_L1_Mono (MAE 0.6759, Winkler 4.5476, heavy bias -0.100, verdict point_gain_fails_gates). The ClassMean arm exists only in results/v6_1_refinements/. The card file name does not identify the arm. docs/V8_MODEL_VALIDATION_REPORT.md and docs/V8_MODEL_CONSOLIDATION.md describe pah_hgbr_l1_mono_v1 as the plain HGBR that fails the heavy-bias gate; docs/V6_1_REFINEMENT_RESULTS.md and docs/autonomous/PROTECTED_ASSETS.md treat ClassMean as the candidate. The ClassMean arm was designed after the Session 6 heavy-bias failure (docs/V6_ML_AND_PROCESS_FINDINGS.md), so it is post hoc.
- F2. The ML-T2 gain does not survive state-level holdout (results/ml_benchmarks/pah_loso_state_diagnostic.csv): pooled HGBR_L1_Mono MAE 0.6277 vs B_emp_fold 0.6229; Louisiana holdout 0.6526 vs 0.6463. The class-centred arm was not evaluated in this LOSO file. Quantile_L1 MAE under LA holdout is 1.9921 (pooled 1.7153), which indicates extrapolation failure of that learner outside the training states.
- F3. Terminology for pah_decline_v1: the card says "Tobit decline ... with total organic carbon and campaign"; the script docstring says "mixed model (random intercept per station)"; src/shoreline_remediation/diver_soil.py uses a censored likelihood (log_ndtr). These are likely the same model described differently, but the card should name the likelihood explicitly.
- F4. PAH sum/hopane is reported "validated" in results/pah_decline/summary.csv but is not in the registry or the card. Only PAH sum is registered.
- F5. Post-hoc labelling is inconsistent. results/v6_4_retreat/summary.json and results/v6_4_pah/summary.json carry post_hoc true; results/v6_4_veg/summary.json has no post_hoc key. docs/V8_MODEL_VALIDATION_REPORT.md labels all three V6.4 experiments post hoc.
- F6. models/process_model_v3.json and models/oil_excess_d32.json are not in models/registry.json; registry cards_without_adapter omits them. process_model_v3 is therefore not catalogued, although its gate failed.
- F7. Mangrove card per-outcome verdicts read "validated" (root_documented_dead_share, leaves_per_shoot) while the registry state is experimental. The registry note explains these are one-spill test verdicts; the card wording should be checked.
- F8. Edge-loss intervals: card interval coverage 0.90 for edge_loss_v1 is calibrated in sample (card interval_calibration_note). The out-of-fold cross-conformal coverage is 0.9005 (ML-T1 table). Do not present the in-sample figure as held-out.
- F9. EVTHD CHEM-3.0 file: results/external_chem_v3/evthd_results.json status reads "SCORED: cross-spill exploratory transfer" with M1 ln-MAE 0.3524 vs M0 0.5363 on one station. CLAUDE.md section 4 and PROTECTED_ASSETS.md describe the check as descriptive. The file's own caveats say not inferential (fewer than 10 stations).
- F10. Reproducibility of pah_decline_v1 from this checkout: the raw DIVER sample CSVs named in src/shoreline_remediation/diver_soil.py are not present; only the derived station_campaign.csv is. The processing log records their row counts.
- F11. Held-out per-unit predictions are missing for ML-T1, ML-T2, pah_decline, veg, v6_4 retreat, beach and hier Louisiana. Intervals and coverage for these cannot be recomputed from the repo; only the aggregates can be audited.
- F12. Composer C1 uses held-out P2 M1 predictions as the baseline but draws its residual pool from the other basins' LOBO residuals, which were fitted with the held-out basin included in training (stated small leak in scenario_composer_check.py).
- F13. Legacy synthetic learners (ml_models.make_synthetic_dataset; data/scenario_training_dataset.csv; data/lhs_scat_process_dataset.csv) remain in the tree. Scripts/build_catalogue.py labels them "synthetic (not evidence)". CLAUDE.md section 4 forbids using rule-generated labels as field outcome evidence.
- F14. Working tree and HEAD moved during this inventory (section 0). The WP2 commit cf28d54 changes how validation metrics are computed (R2, RMSE primary). Metrics here are copied from files, not recomputed under WP2.
- F15. v6_4 retreat: hierarchical arms have heavy-cell bias that worsens MAE (MIX_RI_OIL heavy MAE 1.1361 vs OLS_M1 1.0465; results/v6_4_retreat/leaderboard.csv). Summary text in docs/V8_MODEL_VALIDATION_REPORT.md records the same finding.

## 8. Not found

- Raw DIVER sample files (cwvp_*_samples.csv): not on this machine (searched with find /).
- Held-out per-cell or per-station predictions for ML-T1 and ML-T2 learners, pah_decline_v1, veg_recovery_v1, v6_4 veg and retreat, beach: none in the repo.
- A validation/*.py writer for results/f5_process/ (v2): not found; process_uncertainty.py holds the text.
- A dedicated writer for the p5_edge_loss_clean_v1 refit: not identified; diagnostic validation/r3_oil_double_count_diagnostic.py exists.
- docs/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md: not at docs/. The index is at reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md (CLAUDE.md section 4 cites the docs path).
- results/v5_p0/interval_cells.csv (named in the edge_loss_v2 card): not opened.
- Mixed-model fitting routine for mangrove_damage_v1 and veg M2 nonlinear-fit method: not confirmed beyond the docstrings.

