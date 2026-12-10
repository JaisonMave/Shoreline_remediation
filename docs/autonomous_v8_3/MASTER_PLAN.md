# V8.3 — Scientific Model Enhancement and Integrated Shoreline Recovery Framework

## 1. Mission and repository
Act as a multidisciplinary team of coastal geomorphologists, hydrodynamics specialists, environmental and soil chemists, restoration ecologists, ML scientists, geospatial scientists, statisticians and scientific software engineers. Execute the programme, not merely propose a plan.

Repository: `JaisonMave/Shoreline_remediation`.
Existing development and push branch: `model_v8.1`.
Release designation: **V8.3**. Do not create a V9 release or a new branch. Inspect the latest remote and local state before starting; preserve existing work, evidence provenance, historical results and validated functionality. The user authorises incremental commits and pushes to `origin/model_v8.1` only.

Prioritise three scientific pillars: physical shoreline processes, chemical contaminant fate and biological/ecological recovery. Improve genuine out-of-sample prediction, not dashboard cosmetics or apparent accuracy. Make predictive R² and RMSE the principal regression validation metrics, retaining MAE, bias, baseline skill and uncertainty as safeguards. Distinguish prediction, scientific plausibility, transferability, causal treatment effectiveness, uncertainty and evidence strength.

## 2. Agent orchestration
Use the primary Claude model as scientific architect, orchestrator and independent reviewer. Where available delegate substantive physical, chemical, biological, ML, statistical and integration implementation to Sonnet agents; delegate repository inventory, dataset discovery, literature inventory, metadata, quality audits, tests and documentation checks to Haiku agents. Avoid conflicting concurrent edits; define file ownership and interfaces. Independently verify agent outputs and tests. Maintain a persistent V8.3 progress tracker and handoff with completed/pending work, decisions, datasets, failed experiments, metrics, blockers and next actions.

## 3. WP1 — Scientific audit
Inventory deployed, experimental, legacy and rejected models; previous algorithms and hyperparameters; training/validation datasets; targets, units, predictors, assumptions, leakage risks, missing metrics, failed approaches, evaluated independent datasets and reserved holdouts. Verify the previously reconstructed erosion R² (deployed OLS ~0.0842; best Spline GAM L1 ~0.1037) against the latest branch. Diagnose insufficient predictors, measurement noise, spatial/temporal heterogeneity, structural inadequacy, overfitting, sample size, transferability and missing processes. Record baseline test results before edits. Produce `docs/V8_3_SCIENTIFIC_AUDIT.md`.

## 4. WP2 — Standardised validation engine
Implement reusable metrics for all applicable regression models:
- Primary: predictive R² = 1 − SSE/SST and RMSE = sqrt(mean squared error). Preserve negative R²; do not substitute squared correlation. Flag constant-target R² as undefined explicitly.
- Secondary: MAE, median absolute error, mean bias (define sign), normalised RMSE (define denominator), Pearson correlation, Lin concordance, baseline skill, interval coverage/width, Winkler score and uncertainty intervals for performance.
- Report observation-weighted and scientifically justified group-weighted metrics; define weights and weighted target mean consistently. Report units and transformations. For survival/classification/ranking use appropriate task-specific metrics rather than forcing R².
- Evaluate training and random CV for diagnostics only; use spatial blocks, leave-one-basin/station/study-out, temporal holdouts and independent spill validation as appropriate. Fit preprocessing, feature selection, tuning, physical calibration and residual correction inside training folds. Use nested validation for selection. Preserve untouched external test sets; do not repeatedly tune against them.
- Export observation ID, model/version, observed/predicted/baseline values, residual, target/units/transformation, coordinates where available, fold, study/station/basin/spill, oiling severity, uncertainty bounds, provenance and validation protocol. Use CSV/Parquet under `results/v8_3_validation/`. Record exact sample membership and run configuration.

## 5. WP3 — Reconstruct existing model metrics
Recover or rerun original held-out predictions for erosion, PAH decline, PAH/hopane, vegetation, mangrove, natural recovery composer, applicable remediation recovery models and all previous regression algorithms, including process and hybrid models. Do not call full-data fitted predictions validation. Never infer R² from MAE alone. Reconstruct from pooled RMSE only if identical target membership and variance are verified; prefer prediction-level calculation.

PAH: report absolute log concentration R²/RMSE AND change from the measured initial log concentration R²/RMSE, since the anchor can inflate absolute concentration skill. Report original-scale metrics where meaningful, with explicit back-transformation. Preserve station weighting, censoring rules and no-change baseline. Export internal held-out predictions currently aggregated by the validation scripts.

Vegetation: report log response ratio and relative cover recovery R²/RMSE, study-weighted and observation-weighted metrics, oiling severity and recovery-year breakdowns. Reproduce M0–M3 LOSO predictions. Investigate the previously reported 37 units/nine study groups, M0 MAE 0.4495, M1 0.4103, M2 0.4173, M3 0.4257 and heavy-oiling M2 MAE 0.5882 vs baseline 0.5003. Verify all against current files. Preserve failed gates and historical findings. Mark unavailable metrics with reasons, not fabricated numbers.

## 6. WP4 — Physical shoreline processes
Represent hydrodynamics (wave height/power/direction, wind, fetch, tidal range/inundation, currents, surge, hurricanes/extremes); geomorphology (orientation, curvature, elevation, slope, scarp height, fragmentation, sedimentation, historical retreat, relative sea-level rise); sediment properties (bulk density, texture, organic matter/SOC, cohesion, shear strength, erodibility); vegetation cover, root reinforcement and mortality.

Investigate NOAA, USGS, USACE, ERA5, WAVEWATCH III, HURDAT2/IBTrACS, NAIP, Landsat, Sentinel, NOAA Digital Coast, 3DEP, Louisiana CRMS, NRCS and field studies. Verify actual availability, licence, resolution, temporal coverage and suitability. Do not invent predictors or silently substitute synthetic observations.

Compare existing OLS, enhanced regression, GAM, physical process-informed regression, boosting, physics-informed residual ML and hierarchical/regional models. Evaluate wave power–erosion relationships, critical shear stress, erodibility, vegetation stabilisation, background versus excess erosion. Candidate: E_pred = E_physical + ML(X), with physical calibration and residual learning inside training folds. Do not call a model mechanistic merely because it includes environmental predictors.

Improve targets: annual versus multiyear erosion, extraction uncertainty, satellite/field agreement, tidal correction, classification uncertainty and aggregation at 100/250/500/1000 m. Keep a fixed common benchmark; do not equate R² across changed targets or spatial resolutions. Clearly report forecasting resolution and retrospective versus operational predictors.

## 7. WP5 — Chemical contaminant fate
Represent biodegradation, dissolution, volatilisation, photochemistry, sorption/desorption, bioavailability, burial, resuspension, tidal flushing, physical removal and redistribution where observations support them. Investigate initial PAH, molecular composition/weight, oil type, temperature, moisture, redox, oxygen, salinity, SOC, clay, nutrients, sediment depth, weathering, inundation and microbial activity. Distinguish disappearance from confirmed biodegradation; retain PAH/hopane diagnostics.

Compare C0 no-change, C1 existing first-order, C2 two-pool, C3 environment-dependent decay, C4 process-informed fate, C5 hierarchical station/regional decay and C6 process + ML residual correction. Candidate two-pool: C(t)=C0[f exp(−k_fast t)+(1−f) exp(−k_slow t)]. Use defensible parameter bounds and assess identifiability. Do not force extra pools when temporal observations cannot support them. Handle detection limits, censoring and analytical uncertainty. Review prior failed PAH process experiments before repeating them; justify new data or methodology. Evaluate absolute and change-scale R²/RMSE plus baseline skill and uncertainty gates.

## 8. WP6 — Biological and ecological recovery
Make vegetation recovery a core model, not a dashboard add-on. Diagnose poor heavy-oiling performance. Represent initial damage, mortality, regrowth, recolonisation, root biomass, species sensitivity, toxicity, residual exposure, sediment stability, hydrological/salinity stress, nutrients, seasonality and incomplete recovery.

Expand observations from DWH NRDA, CRMS, NOAA restoration monitoring, published studies, independent spills, Landsat, Sentinel-2, NAIP and field cover/biomass. Calibrate remote sensing proxies against field observations; NDVI is not interchangeable with cover or biomass. Detect overlapping publications and preserve study independence.

Compare B0 baseline, B1 existing empirical, B2 nonlinear asymptotic, B3 nonlinear mixed effects, B4 Bayesian hierarchical, B5 GAM, B6 environmental/contaminant-dependent and B7 process-informed ML only if sample size supports it. Candidate V(t)=V∞−(V∞−V0) exp(−kt). Allow incomplete recovery and scientifically justified variation in V∞ and k by oiling, initial damage, PAH, species, sediment, hydrology and intervention. Use partial pooling and justified priors. Avoid deep learning on the current small dataset. Evaluate heavy-oiling performance as a critical criterion.

## 9. WP7 — Integrated physical–chemical–biological architecture
Design modular interfaces for erosion affecting contaminant removal/redistribution; burial affecting persistence; chemical exposure affecting vegetation; vegetation/root recovery affecting sediment stability; hydrology affecting both chemistry and biology. For each coupling document mechanism, verified literature, required observations, equations, parameter sources, calibration, uncertainty and external validation. Implement only evidence-supported couplings; validate pillars independently first, then test incremental held-out improvement. Avoid circular dependencies, double counting and propagation of unsupported assumptions. Preserve separate outputs and uncertainties. Do not present speculative integrated forecasts as validated.

## 10. WP8 — Remediation intervention representation
Classify technology effects on physical removal, chemical persistence, biological recovery, sediment stability and secondary damage. Distinguish natural recovery, scenario simulations, empirically validated treatment effects, literature assumptions and insufficient evidence. Do not infer causal effectiveness from associations. Where suitable data exist evaluate BACI, matched controls, hierarchical treatment effects, difference-in-differences or causal ML; verify identification assumptions and sample size. Preserve the existing evidence-based recommendation system until replacements demonstrate scientific improvement.

## 11. WP9 — Structured performance experiments
Run residual analysis, learning curves, feature ablation, correlation/multicollinearity, spatial residual autocorrelation, temporal residuals, measurement uncertainty, feature importance/SHAP where appropriate, sensitivity, out-of-distribution checks, geographical transfer and habitat/oiling breakdowns.

Compare fixed common cohorts and folds: E0 existing predictors; E1 + hydrodynamics; E2 + geomorphology; E3 + soil/sediment; E4 + vegetation; E5 + contamination; E6 + justified process-informed features. Record incremental R²/RMSE, sample attrition and uncertainty. Distinguish retrospective features from inputs available at forecast issue time. Never use future observations to forecast earlier outcomes. Report failed experiments and avoid cherry-picking.

## 12. WP10 — Scientific acceptance gates
Predefine acceptance criteria before final model selection. Require improved held-out R² and reduced RMSE on comparable targets/cohorts, acceptable MAE/bias, plausible predictions, uncertainty calibration, robust group performance, no unacceptable heavy-oiling deterioration, no leakage and clear applicability limits. Use paired group-aware uncertainty analysis. For a fixed target/cohort, R² and RMSE are mathematically linked; do not treat them as independent evidence.

Erosion research milestones: R² ≥ 0.25 initially, ≥ 0.40 intermediate, ≥ 0.60 long term. These are aspirational, not guaranteed or automatic deployment thresholds. Do not alter folds, target transformations, resolution or sample selection solely to inflate R². Preserve negative values and failed gates. If available data cannot improve performance, document why and what additional observations are needed. Retain deployed models unless replacements satisfy scientific and operational gates; preserve independent holdouts and existing registry status rules.

## 13. WP11 — Validation dashboard (secondary to science)
Display held-out R², RMSE, sample size, validation protocol and model status prominently. Secondary: MAE, bias, baseline skill, coverage, interval width and uncertainty. Provide observed-vs-predicted scatter with 1:1 line, residual-vs-predicted, residual distribution, comparable leaderboard, spatial error map, temporal plots, severity/region breakdowns, calibration plots and feature/sensitivity views where supported. Filters by model, habitat, basin, station, study, spill and severity where data permit. Separate physical, chemical, biological, integrated and intervention validation views. Clearly label training, internal CV, geographical, temporal and independent validation. No fabricated charts or claims of high accuracy merely from baseline improvement.

## 14. WP12 — Data governance
Record organisation, title, DOI/official URL, acquisition date, licence, spatial/temporal resolution, CRS, units, missingness, quality controls, processing, limitations, version/checksum. Create reproducible acquisition/preprocessing scripts; separate raw and processed data. Handle unavailable datasets gracefully. Never commit credentials, restricted data or unnecessary large binaries. Synthetic data only for explicitly labelled software tests, never scientific validation. Verify references; do not invent citations or DOIs.

## 15. WP13 — Documentation and deliverables
Produce:
- `docs/V8_3_SCIENTIFIC_AUDIT.md`
- `docs/V8_3_PHYSICAL_MODEL.md`
- `docs/V8_3_CHEMICAL_MODEL.md`
- `docs/V8_3_BIOLOGICAL_MODEL.md`
- `docs/V8_3_INTEGRATED_FRAMEWORK.md`
- `docs/V8_3_DATA_INVENTORY.md`
- `docs/V8_3_VALIDATION_REPORT.md`
- `docs/V8_3_MODEL_COMPARISON.md`
- `docs/V8_3_LIMITATIONS_AND_RESEARCH_GAPS.md`
- `docs/V8_3_RELEASE_REPORT.md`

Update README, ROADMAP, CHANGELOG, registry, model cards, provenance and dashboard documentation. Cite verified peer-reviewed evidence for process relationships. Consolidated comparison tables must include pillar, model, algorithm, target/units, observation/group counts, protocol, training R², held-out R²/RMSE, MAE, bias, baseline skill, interval coverage, external validation status, applicability and deployment recommendation. Separate different targets/protocols; rank comparable regression models primarily by held-out R²/RMSE subject to safety and uncertainty gates.

## 16. Testing and verification
Record baseline full suite; add tests for R²/RMSE, negative R², constant targets, missing observations, weighting, log transformations, prediction exports, leakage, spatial/temporal splits, physical/chemical/biological bounds, uncertainty, coupling consistency, dashboard and backward compatibility. Run full suite after implementation; independently verify representative calculations using trusted libraries and manual checks. Do not weaken tests to pass. Document pre-existing failures separately from regressions.

## 17. Execution, commits and push
Execute in dependency order, starting with audit and metric reconstruction, then data acquisition and pillar experiments, then integration and dashboard. Keep a persistent progress tracker and resumable handoff. Use incremental logical commits and push verified work to **`origin/model_v8.1`**. V8.3 is the release designation, not a new branch. Before each push verify branch, inspect remote changes and staged diff, run relevant tests, check secrets/licences and documentation. Do not force-push, overwrite unrelated work or merge other branches. If remote divergence or permissions block a safe push, preserve work and report the blocker. If session limits arise, save verified work and handoff; do not mark unfinished work complete. Verify remote HEAD after push.

## 18. Final report
Answer: original and final R²/RMSE for each applicable model; physical/chemical/biological processes added; acquired and unavailable datasets; most valuable features; comparable performance changes and uncertainty; heavy-oiling performance; spatial/temporal transfer; deployment versus experimental status; coupling benefit; remaining scientific limitations; highest-value additional data; tests passed/failed; commits pushed and verified remote branch state. Clearly distinguish measured results, reconstructed metrics, proposed targets and unvalidated scenarios.

The final deliverable must prioritise scientific credibility over apparent performance. A transparent negative result is preferable to artificially inflated R². Begin now with the latest repository audit, missing validation metrics and scientific/data limitations, then proceed with implementation.
