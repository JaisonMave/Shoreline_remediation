# V8.2 model validation report

Status of record: **no model status changed in V8.2.** Verified on 10 December 2026: `git diff dcbcbc7 -- models/` is empty
(`dcbcbc7` is the V8.2 starting commit; `models/registry.json` and every model card are byte-identical to it). V8.2 added
software (a read-only performance explorer, applicability map filters, reports, multi-site workspace) and one descriptive
monitoring experiment; it ran no promotion test and spent no protected hold-out. A software test is not scientific
validation, and the dashboard "Model performance" tab only displays committed artifacts.

Numbers below are produced by `src/shoreline_remediation/model_performance.py` (`entries()`), which reads each metric from a committed file and
records its source path; nothing was recomputed or estimated in this report. To reprint them:
`python -c "from src.shoreline_remediation import model_performance as MP; [print(e['model_id'], e['status'], len(e['metrics'])) for e in MP.entries()]"`.
A metric the artifact does not hold is shown as "not reported". Metrics are comparable only inside one group (same quantity,
metric, unit and held-out set); values from different held-out sets are listed separately and must not be set side by side.
Gate definitions are those recorded in `models/registry.json` and the model cards; gates were not changed after results.

## 1. Registry summary

`models/registry.json` registers six models (`model_id`, declared state):

| Model | State | Habitat and geography of the claim |
| --- | --- | --- |
| `edge_loss_v1` | **validated** | Louisiana ESI 10A salt-marsh edge, Deepwater Horizon (DWH) scope, three basins |
| `pah_decline_v1` | **validated** | Oiled salt-marsh soil, northern Gulf (LA, MS, AL, FL), DWH, spring 2011 to fall 2013 |
| `composer_natural_recovery_v1` | experimental | Heavily oiled salt-marsh edge; treatment differences from one site |
| `veg_recovery_v1` | experimental | Oiled salt marsh, northern Gulf, DWH studies only |
| `mangrove_damage_v1` | experimental | Red mangrove fringe, Bahia Las Minas (Panama, 1986 spill) only |
| `beach_sand_persistence_v1` | experimental | Fine to medium sand beach (ESI 3A), AL/MS/FL DWH SCAT |

`model_performance.entries()` additionally shows models that are documented but not in the decision path: `oil_excess_oos_v1`,
`edge_loss_v2`, `process_model_v2`, `pah_hgbr_l1_mono_v1` and `hier_transfer_v1` (all experimental), and `process_model_v3`
(not in the registry; experimental; "a gate pass makes the model eligible for owner review only"). Only `edge_loss_v1` and
`pah_decline_v1` are validated, and only within the Deepwater Horizon scope; applicability outside it is
`extrapolation` or `abstain` (`src/shoreline_remediation/applicability.py`). The registry's own `evidence_grade` is the status authority. Agent
review and passing software tests do not promote a model.

## 2. Per-model results

Units: m/yr for edge retreat; "ln units" for log-ratio PAH and vegetation outcomes (lower MAE is better).

### 2.1 `edge_loss_v1` (validated within DWH scope)
- Intended use (`model_performance` purpose): natural (no oiling term) marsh-edge loss rate 2010-2015 for one 100 m ESI 10A edge cell,
  as a site reference number; not a treatment effect and not an oiling effect. Card `models/p5_edge_loss_v1.json`.
- Design: whole basins held out (leave-one-basin-out, LOBO); one spill, one period; 12,696 Louisiana NAIP cells.
- Gate `P2-M1` (beat the no-predictor baseline on whole held-out basins): passed. Gate `V5-0.2` (per-class interval coverage
  80-97% and Winkler below baseline): **not passed** (`edge_loss_v2`; `docs/FINDINGS_V5.md` section 45).
- Metrics, LOBO leaderboard (`results/ml_benchmarks/edge_loss_leaderboard.csv`): MAE 1.29558 vs baseline 1.416489 (no
  predictor, basin mean); RMSE 2.188809 vs 2.30088; bias 0.00943 vs 0.020898; 90% interval coverage 0.90052 (baseline 0.895479);
  width 6.329376 vs 6.480953; Winkler 11.29808 vs 11.687211.
- Metrics, P2 basin hold-out (`results/p2_basin_holdout/pooled.csv`, a different evaluation set): MAE 1.3297 vs 1.4715,
  skill 0.0964, coverage 0.892. Per basin (`per_basin.csv`): Barataria MAE 1.3065 vs 1.4993, skill 0.1286, coverage 0.901;
  Breton MAE 1.3687 vs 1.4247, skill 0.0393, coverage 0.877.
- Interval: 90%, 5th/95th percentiles of pooled LOBO residuals. The registry's note: calibrated in sample (pooled coverage
  holds by construction); held-out coverage by basin and class runs 0.76 to 0.99; the interval is **not** independently
  validated.
- Failed alternatives (17, same LOBO design, `results/ml_benchmarks/edge_loss_leaderboard.csv`): none substituted. Gate results:
  `not_better_than_OLS_M1` (6) and `point_gain_fails_gates` (11, all failing the Winkler and group-coverage gates). Examples (MAE m/yr):
  Spline_GAM_L1 1.24203, Quantile_L1 1.249421, Huber 1.252215, HGBR_L1_Mono 1.266228, GP_Nystroem 1.278079, Ridge 1.28134,
  ExtraTrees 1.296128, GP_Block_Exact 1.489553. Summary: `results/ml_benchmarks/edge_loss_summary.txt`.
- Limitations: single 100 m cells are noisy (interval about 6 m/yr wide); NAIP reads about 1.2 m/yr below field erosion
  measurements; one spill; adding an oiling term did not improve single-cell accuracy (gate 0.1).

### 2.2 `pah_decline_v1` (validated within DWH scope)
- Intended use: soil PAH-sum decline with time by SCAT oiling class. Card `models/pah_decline_v1.json`; 200 DIVER stations
  (local, git-ignored data; results in `results/pah_decline/`).
- Design: whole stations held out (196 of 200); one spill. Gate `PAH-M1` (beat the no-change baseline): passed.
- Metrics (`results/pah_decline/summary.csv`): ln-MAE 0.5915620 vs no-change baseline 0.6305640; difference -0.0390020
  (90% interval -0.0662559 to -0.0103591); 90% interval coverage 0.8903061. RMSE, bias, width and Winkler are not reported.
- V8.1 audit (cited in `src/shoreline_remediation/applicability.py`): class-specific half-lives were fitted only on stations of their SCAT
  class, so a site must lie in the box of its own class for the validated label; 31 stations east of -88.82 have no
  SCAT class and inform only the pooled fit.
- Limitations: one spill; PAH/hopane ratio does not decline, so loss is physical rather than shown degradation; no
  treatment variable; 56 stations have no SCAT class within 100 m.

### 2.3 `composer_natural_recovery_v1` (experimental)
- Purpose: natural-recovery edge loss with an oil excess for heavily oiled cells, plus paired treatment differences from
  Bay Jimmy field plots (5 to 9 plots per group; one site).
- Gates: `R3-coverage` passed; `R3-heavy-bias` **failed** (observed pooled +0.549 m/yr); `D32-heavy-bias` **failed**;
  `V5-0.1` **failed**. Not promoted. Metrics MAE, RMSE, bias, coverage: not reported in the performance explorer.
- Limitation: composed medians over-predict observed NAIP loss at heavily oiled cells; treatment differences are
  observational and applied unchanged to every heavily oiled cell.

### 2.4 `veg_recovery_v1` (experimental)
- Design: leave-one-study-out on 37 study-year units from nine study groups. Card `models/veg_recovery_v1.json`.
- Metrics: MAE 0.4173204 vs no-trend baseline 0.4495490; difference -0.0322286, 90% interval -0.1441214 to +0.0815487
  (includes zero). Gate `A1-validated` **failed** (interval of the difference does not exclude zero). Verdict "suggestive";
  worse than the baseline for heavy oiling.

### 2.5 `mangrove_damage_v1` (experimental)
One spill, one species, one coast, years 1 to 5 (Bahia Las Minas). Gate `independent-spill` not met (no second spill
attempted). Not generalisable to other mangrove shorelines. No MAE/RMSE/coverage in the committed artifacts.

### 2.6 `beach_sand_persistence_v1` (experimental)
Leave-one-state-out on 1,007 SCAT segment series. Gates `B-1` (integrated Brier score below baseline in at least 2 of 3
held-out states) and `B-2` (365-day calibration within 10 points) **failed**; pooled integrated Brier 0.284 (model)
against 0.216 (Kaplan-Meier-type baseline). Persistence under cleanup, not natural recovery; cannot rank treatments.

### 2.7 Models outside the decision path (all experimental)
- `oil_excess_oos_v1`: gate `V5-0.1` failed (the gate was set after the baseline error was seen; disclosed in the card).
- `edge_loss_v2` (per-class conformal intervals): gate `V5-0.2` failed (coverage outside 80-97% in 3 of 12 groups: 0.756, 0.795, 0.990).
- `process_model_v2`: gate `F5` failed (calibrated process model did not beat the empirical decline curve; 61 held-out
  stations). Illustrative only.
- `process_model_v3` (`models/process_model_v3.json`, not registered): components `beats_own_prior`, `bias_within_margin`,
  `mass_balance` passed; **`beats_B_emp_fold` failed**. Fold-refitted ablation CV (`results/f5_process_v3/ablation_cv.csv`): MAE 0.7925 vs
  `B_emp_fold` 0.7635; difference +0.0290 (90% interval -0.0036 to +0.0624). Not promoted.
- `pah_hgbr_l1_mono_v1`: V6.1 gates (a)-(d) passed on 61 core DWH stations: core MAE 0.6834 vs `B_emp_fold` 0.7635 (difference
  -0.0801; 90% interval -0.1468 to -0.0143; better in 5 of 5 folds), cross-conformal coverage heavy 0.945 and moderate 0.912,
  Winkler 4.4536 vs 5.0285. The independent-spill-or-prospective-hold-out gate is **not** passed, the class-bias centring
  was a post-hoc hypothesis tested on the same stations, and the model stays experimental, outside the decision path
  (16 alternatives benchmarked; none substituted: `results/ml_benchmarks/pah_hybrid_leaderboard.csv`).
- `hier_transfer_v1` (HT-1.0, development): Texas Tier 1 MAE 1.9598 vs no change 1.9462 (skill -0.007; model worse); Louisiana
  held-out basins MAE 1.2965 (Barataria), 1.3094 (Breton), 1.0984 (Terrebonne) vs reference 1.2928, 1.3405, 1.1241. Gates
  `HT-R6` (freeze readiness) and `HT-T2` (Tier 2 blind test) not passed; Tier 2 data unspent; development stopped at
  revision 2 by owner decision (8 December 2026). Shown beside `edge_loss_v1` on the map as a card, not ready.

## 3. Interval statements
Every displayed interval must name its method, level, validation status and scope. For the two validated models the
interval is a 90% model interval that is not independently validated (edge) or covered 0.89 of held-out cells in one spill
(PAH). Heuristic scores are not calibrated probabilities. Scenario Studio sensitivity ranges are scenario ranges, not
prediction intervals.

## 4. V8.2 experiment WP11: E-V82-11a (descriptive, not a model)
Pre-registered in `docs/V8_2_TIDE_CONTROLLED_MONITORING_PROTOCOL.md` (commit `83e14e7`, before any controlled
indicator). Outcome (`docs/V8_2_TIDE_CONTROLLED_MONITORING.md`, `results/v8_2_tide/summary.json`): status DESCRIPTIVE.
- C0 reproduces the V7.5 indicators exactly (5,725 cell-years compared, maximum absolute difference 0).
- 534 cells, 6 blocks, 954 scenes. Retention: C1 (fixed tide band +-0.15 m) 532 cells (99.6%), 679 scenes; C3 season 399 cells
  (74.7%); C5 not usable under the frozen rule (one block under 6 years).
- C4 tide coefficient positive and significant in a majority of cells in 2 of 6 blocks; the rule needs at least 4 of 6, so
  C4 is not shown. Decision by the fixed rule: **C1 shown next to C0** in Research layers. Neither feeds a forecast or an update.
- Sign of the trend changed in a median 9.9% of cells per block (range 1.9 to 17.6%) between C0 and C1. Rank correlations
  with 2010-2015 observed edge loss are descriptive only (C0 0.27, C1 0.25, C4 0.34; not a validation).
- Limits: gauges 19-49 km away, MLLW datums, unvalidated MNDWI > 0 threshold, spatially dependent cells (bootstrap
  intervals under-cover), Landsat 8 and 9 pooled. Water fraction is not marsh loss; acquisition-time water levels are not sea-level rise.

## 5. V8.2 experiment WP12: environmental features (E1, E2 not run)
`docs/V8_2_ENVIRONMENTAL_FEATURES.md` is a desk audit of 14 candidates (`results/v8_2_features/candidate_register.csv`); no data
were downloaded and nothing was fitted. Draft protocol **E1** (channel proximity for edge loss, NHDPlus HR) and conditional
**E2** (climatological wind-wave exposure for PAH decline) are marked "draft, not run"; pre-registration must be
committed before any feature is computed. No result exists for either, and no claim is made about them.

## 6. Protected tracks and governance (unchanged)
Texas post-2018 hold-out unspent; CWV-1.0 stays NO-GO; EVTHD and Refugio PAH tracks closed; frozen directories listed in
`CLAUDE.md` section 4 and `docs/autonomous_v8_2/PROTECTED_ASSETS.md` were not written. Human verification (HQ-1.1 and
treatment review) is pending: packages exist (`docs/V8_2_HUMAN_VERIFICATION_PACKAGES.md`), no human label exists, and no
expert review is claimed.

## 7. Known limitations of this report
The Model performance explorer reads committed artifacts only; where an artifact lacks a number (for example coverage for
`composer_natural_recovery_v1`) it is "not reported" rather than estimated. The values for `process_model_v2` shown from
`results/f5_process_v3/ablation_cv.csv` (MAE 0.7748 vs 0.7635) come from the V6 fold-refitted ablation on the same
stations as `process_model_v3`; the registry text quotes an earlier F5 comparison (0.775 calibrated, 0.795 prior, 0.750
baseline). The two comparisons use different baselines and must not be merged.
