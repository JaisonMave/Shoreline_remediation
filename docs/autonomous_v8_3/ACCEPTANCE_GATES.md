# V8.3 scientific acceptance gates (pre-registered 2026-12-10, before any V8.3 model result)

Frozen at the commit that adds this file. Gates are never lowered or redefined after results; a changed gate needs a
new dated section with its reason and does not apply to results already seen. Passing a gate makes a model a
*candidate for owner review*; agents do not promote models (CLAUDE.md §4).

## 0. General rules (all pillars)
- Primary regression metrics: held-out predictive R² (1 − SSE/SST on the held-out set, negative values kept) and RMSE.
  For one fixed target and cohort R² and RMSE are linked; they count as one piece of evidence, not two.
- Comparisons use the fixed common cohort and folds of each pillar benchmark (below). A candidate evaluated on a
  different target, transformation, resolution or sample is reported separately and cannot pass a gate.
- Uncertainty on differences: paired cluster bootstrap (2,000 resamples, seed 0, 90% interval) over the pillar's
  independent group unit.
- All preprocessing, feature selection, tuning, physical calibration and residual learners fit inside training folds;
  nested selection when a model is chosen among candidates. Training and random-CV metrics are diagnostics only.
- Protected hold-outs (Texas post-2018, EVTHD, Refugio, CWV) are not used.

## 1. Physical pillar: marsh-edge erosion (benchmark P-BENCH)
Cohort: the 12,696 Louisiana NAIP cells of `results/ml_benchmarks` (`edge_loss` task), leave-one-basin-out over
Terrebonne, Barataria and Breton (ML-T1). Reference: OLS_M1. Bootstrap unit: `cell_2km` block.
- GP1 R²: pooled held-out R² higher than OLS_M1, paired-difference 90% interval above 0.
- GP2 Basin robustness: held-out RMSE not worse than OLS_M1 by more than 2% in any basin.
- GP3 MAE and bias: pooled MAE not worse than OLS_M1; |bias| ≤ |bias(OLS_M1)| + 0.05 (target units).
- GP4 Heavy oiling: MAE on heavy-oiling cells not worse than OLS_M1 by more than 0.05.
- GP5 Intervals (if offered): pooled 90% coverage in [0.85, 0.95] and each basin in [0.80, 0.97].
- GP6 Plausibility: no prediction outside the observed training range widened by 50% of its span.
- Research milestones for held-out R² (aspirational, not deployment thresholds): 0.25, 0.40, 0.60.

## 2. Chemical pillar: PAH decline (benchmark C-BENCH)
Cohort: the DWH PAH station series used by `pah_decline_v1` and `results/ml_benchmarks/pah_*` with their existing
station-held-out protocol (ML-T2), station weighting and censoring rules as recorded. Reference: C1 (existing
first-order). Bootstrap unit: station.
- GC1 Change-scale R² (prediction minus measured initial log concentration) higher than C1, 90% interval above 0.
  Absolute log-scale R² is reported but cannot by itself pass (the measured anchor inflates it).
- GC2 Skill over C0 (no change) on change-scale RMSE > 0.
- GC3 No oiling class with RMSE worse than C1 by more than 10%.
- GC4 Extra pools / parameters only if identifiable: bounded fits converge in ≥ 90% of folds and parameter 90%
  bootstrap intervals exclude the bounds.
- GC5 Intervals (if offered): station-level 90% coverage in [0.85, 0.95].

## 3. Biological pillar: vegetation recovery (benchmark B-BENCH)
Cohort: the 37 units in 9 study groups of `results/veg_recovery` / `results/v6_4_veg`, leave-one-study-out (LOSO).
Reference: M0 (baseline). Bootstrap unit: study.
- GB1 Study-weighted held-out RMSE lower than M0 (equivalently higher study-weighted R² on the same target), paired
  90% interval of the difference below 0.
- GB2 Heavy oiling (critical): heavy-oiling study-weighted RMSE not worse than M0 (point difference ≤ 0 and 90% upper
  bound < +0.05).
- GB3 No more than 3 of 9 studies worse than M0.
- GB4 Predictions within physical bounds (cover fraction in [0, 1]; response ratio finite).
- Models with more parameters than about one per five units, or hierarchical models whose variance components are not
  identifiable, are reported as NO-GO for sample size rather than fitted to pass.

## 4. Integration and interventions
- A coupling is implemented only with a cited mechanism and observations for both sides; it passes only if it improves
  the held-out primary metric of the receiving pillar under that pillar's gate, with the source pillar's prediction
  produced out-of-fold. Otherwise it is documented as conceptual.
- Treatment effects: no causal claim without a design (BACI, matched controls, DiD) with stated identification
  assumptions and at least 3 independent treated and 3 control units; otherwise "insufficient evidence".
