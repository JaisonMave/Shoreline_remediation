# V8.3 release report: scientific model enhancement and integrated framework

- **Branch:** `model_v8.1`. V8.3 is a release designation; no new branch was created.
- **Baseline:** `22be480` / `d3e0757`.
- **Status:** research release, not operational. No model was promoted, no registry status changed, and no gate was
  altered after results.
- **Plan and tracker:** `docs/autonomous_v8_3/`.

Answers to the master prompt §18 follow. Every number is labelled as one of:
- **[measured]** computed in V8.3 from held-out predictions;
- **[reconstructed]** recomputed from earlier predictions;
- **[target]** a proposed research milestone;
- **[scenario]** unvalidated.

## 1. Original and final R² / RMSE per applicable model
| Pillar / benchmark | Original (deployed or reference) | Best V8.3 candidate | Gate |
|---|---|---|---|
| Erosion P-BENCH (12,696 cells, leave-one-basin-out, m/yr) | OLS_M1 R² 0.0842 [0.061, 0.107], RMSE 2.189 [reconstructed] | E2 OLS R² 0.132, RMSE 2.131; Δ R² +0.048 [0.029, 0.065] [measured] | fail (GP3 bias +0.144 > 0.059) |
| Erosion, best earlier learner | Spline_GAM_L1 R² 0.1037, RMSE 2.165 [reconstructed] | — | — |
| PAH C-BENCH (61 stations, change scale) | B_emp_fold R² 0.038 [−0.062, 0.119], RMSE 1.055 [reconstructed] | C3 R² 0.336 [0.184, 0.428], RMSE 0.876; C6 0.348 [measured] | GC1–GC3 pass; not put forward (regression to the mean: later-interval R² 0.007) |
| PAH `pah_decline_v1` (196 stations) | change-scale R² 0.078 [0.015, 0.136], RMSE 0.817; absolute 0.676 [reconstructed] | — | — |
| Vegetation B-BENCH (9 studies, study-weighted lnRR) | M2 `veg_recovery_v1` R² −0.017, RMSE 0.616; M1 0.028, RMSE 0.603 [reconstructed] | B3 R² 0.076, RMSE 0.587 [measured] | fail (GB1 Δ RMSE −0.060 [−0.186, +0.053]) |

All models and blocks are listed in `docs/V8_3_MODEL_COMPARISON.md`.

## 2. Processes added
**Physical**
- Fetch-limited wave power (Young & Verhagen form) and directional fetch exposure.
- Pre-2010 wind climatology and pre-2010 storm proximity (forecast-time only).
- Shoreline orientation relative to the dominant wave direction.
- Land fraction, edge density and fragmentation.
- A physics-constrained wave-power erosion term with a residual learner (E6).

**Chemical**
- Two-pool kinetics (C2).
- Environment-dependent first-order rate (C3).
- Class shrinkage (C5).
- Process plus residual learner (C6).
- Burial dilution (C4, re-scored).

**Biological**
- Asymptotic incomplete recovery (B2), with study-equal pooling (B3).
- Spline in log time (B5).
- Anchoring on a first survey (B6).

**Integration**
- Five couplings were specified (K1–K5), and those testable with current data were evaluated. None improves held-out
  skill, so none is implemented.

## 3. Datasets acquired and unavailable
**Acquired** (see `docs/V8_3_DATA_INVENTORY.md`):
- 16 m NAIP 2010 mosaics for directional fetch;
- NOAA CO-OPS wind for 2005–2009 (2 stations);
- HURDAT2 tracks;
- CRMS soil, hydrology and NDVI;
- SSURGO and SoilGrids.

**Unavailable or not acquired:**
- per-cell wave hindcasts and bathymetry;
- repeat post-2015 shoreline positions;
- raw DIVER sample files;
- co-located PAH–vegetation plot data;
- treatment designs meeting M3, M4 or M5.

## 4. Most valuable features
- Erosion: hydrodynamic exposure (log wave power, onshore wave power, directional fetch) gives most of the gain,
  Δ R² +0.037 [0.021, 0.053] over E0. Geomorphic terms add little (+0.001).
- These exposure terms are strongly collinear (VIF up to 97), so individual importances are not interpretable.
- CRMS soil, vegetation and hydrology, and the oiling class, reduce transfer.
- PAH: initial concentration carries most of the change-scale skill, and that skill is mostly regression to the mean.

## 5. Comparable performance changes and uncertainty
- Erosion, same 12,696 cells and folds: R² +0.048 [0.029, 0.065] (block bootstrap). RMSE 2.189 → 2.131.
- PAH, same 130 observations: change R² +0.298 [0.129, 0.421] for C3. On later intervals (69 intervals, 40 stations)
  every model's R² lies between −0.033 and 0.027.
- Vegetation: study-weighted RMSE −0.060 [−0.186, +0.053] for B3.
- R² and RMSE on a fixed cohort are linked and are not independent evidence.

## 6. Heavy-oiling performance
- Erosion, 552 heavy cells:
  - OLS_M1: R² 0.103, MAE 1.047, bias −0.446 (under-prediction).
  - E2 OLS: heavy MAE 1.039, within GP4.
- PAH, heavy class: C1 RMSE 0.918; C3 0.862; HGBR 0.833. GC3 is met by C3.
- Vegetation, 22 heavy units / 4 studies: every model has negative R². The best is B5 (−0.055), versus M0 −0.048.

## 7. Spatial and temporal transfer
- Leave-one-basin-out is the only spatial transfer test for erosion.
  - OLS_M1 R² by basin: Barataria 0.120, Breton 0.005, Terrebonne 0.060.
  - E2 OLS improves Breton and Terrebonne, but basin biases remain.
- Held-out residuals remain spatially autocorrelated (Moran's I 0.36–0.48).
- No temporal hold-out exists for erosion: there is only one interval, and the Texas post-2018 hold-out is unspent.
- PAH transfer across states was not re-tested. V6 reported no gain under state hold-out (flag F2).

## 8. Deployment versus experimental status
| Status | Models |
|---|---|
| Deployed, validated (DWH scope) | `edge_loss_v1`, `pah_decline_v1` (unchanged) |
| Experimental | `veg_recovery_v1` and earlier experimental models (unchanged) |
| Research, not promoted | all V8.3 candidates |

The model cards and `models/` are protected and were not edited; this report and the model comparison record the
V8.3 results.

## 9. Coupling benefit
- K1 oiling → erosion: none (E5 worse than E2).
- K2 erosion or burial → PAH: none (C4 −0.009 versus reference; Phase C fail).
- K3 PAH → vegetation: not testable.
- K4 vegetation → erosion: none (Phase C fail).
- K5 hydrology: none (E4 worse).

The pillars remain uncoupled.

## 10. Remaining scientific limitations
See `docs/V8_3_LIMITATIONS_AND_RESEARCH_GAPS.md`. The main ones:
- a single retreat interval and three basins;
- cell-scale noise (γ(100 m) is 0.29–0.42 of variance);
- t0 measurement error in PAH;
- 9 vegetation studies (4 heavy);
- no identifiable treatment effect.

## 11. Highest-value additional data
1. Repeat shoreline positions after 2015.
2. Per-cell wave hindcast, water level and bathymetry.
3. Accretion and erodibility measurements.
4. Replicate t0 PAH cores and longer follow-up.
5. Co-located PAH–vegetation plots.
6. Plot-level treatment designs with untreated oiled controls.

**[target]** The erosion R² milestones of 0.25, 0.40 and 0.60 were not reached. With the present single-interval
target they are unlikely to be reached without items 1–3.

## 11b. Owner-requested R² programme (WP16–WP19; pre-registered D6, X-T1)
The owner set a target of R² 0.7. Every route was pre-registered and run; none raises transfer R² above the deployed
model, and the data show why 0.7 is not attainable for this target.

| Experiment | What it tested | Result |
|---|---|---|
| X-P1 | Spatial-context predictors (300 m–2 km), four learners, bias control | Best R² 0.074 vs OLS_M1 0.084; gates fail |
| X-S1 | Block support 500 m–2 km (separate targets) | R² 0.06–0.08; unexplained variance is spatially coherent |
| X-I1 | Within-basin interpolation (quarantined) | R² ≈ 0.20 |
| X-T1 | Temporal repeatability and transfer (Barataria 2010/2015/2017) | Cell rates not repeatable between periods (Pearson ≈ 0); 2010–2015 models predict 2015–2017 with R² 0.03 |
| X-C1 | PAH errors in variables | Later-interval R² ≈ 0 for every model |
| X-LT1 | New target: 2010–2023 retreat at cell, SCAT-segment and 1 km scale (NAIP 2023 extracted) | Repeatability still low (Pearson 0.09 cell / 0.13 segment / 0.22 1 km); best leave-one-basin-out R² 0.161 (LT-cell, E2 HGBR) vs E0 OLS 0.101; segment 0.074, 1 km 0.087; gates fail; no milestone ≥ 0.25 |
| X-LT2 | Wave-power erosion laws (linear, power law, law + residual learner) | R² −0.18 to 0.16; laws alone worse than E0 OLS; gains only from the residual learner |
| X-LT3 | 8-epoch NAIP trend target (2010–2025), reliability ceiling, process domains, new elevation / tide / river / hindcast-storm predictors | Target reliability rho ≈ 0.67 (cell), the approximate R² ceiling; best transfer R² 0.147 (cell), 0.095 (segment), 0.085 (1 km); interpolation 0.33; hindcast storms and process-domain laws add nothing under transfer |
| X-LT4 | SCAT oiling inputs and weight 3 on heavy-oiled cells | Removes the heavy-oiling error (GP4): heavy MAE 1.009 → 0.792 under transfer, R² 0.161 → 0.181; GP3 bias still fails narrowly on the primary cohort; E6-cohort and T3 variants pass all gate analogues (post-selection, not promoted) |
| X-LT5 | All erosion routes combined, plus pre-2010 USGS land-loss history (1985–2009) | Best transfer R² 0.187 (T3-cell), 0.133 (segment), 0.151 (1 km), 0.196 (LT-cell); about 29% of the measurement ceiling |
| X-LT6 | Extra Louisiana training basins (Pontchartrain, Teche-Vermilion, Mermentau; training only, scored on the original three) | HGBR gains +0.05 (CI excludes 0); best T3-cell transfer R² 0.203 (E2 + F1–F3 + history, HGBR), about 31% of the ceiling; no gain for ExtraTrees or the stack; post-selection, not promoted |
| X-LT7 | WIS offshore wave climate (1980–2009 forecast-time; 2010–2025 hindcast) | No gain: ΔR² within ±0.005 on T3-cell, negative at 1 km; interval panel R² ≈ 0 |
| X-PM1–3 | Coupled mechanistic simulation of erosion, vegetation and PAH, literature-fixed parameters, no fitting (docs/V8_3_PROCESS_SIMULATION.md) | Erosion R² −0.25 to 0.07 across seven datasets (Spearman 0.29–0.51, under-predicts); CRMS vegetation R² −8.3; C-BENCH PAH R² −1.41; frozen process_model_v3 −0.033; below every trained comparator |
| X-PM4 | Simulator with land-only elevation, tide-gated waves and local Louisiana parameters (no fitting) | Registered PM-L2 regresses (T3-cell −1.95); Valentine erosion law alternative 0.155 (post-selection); vegetation −9.7; PAH −2.3 |
| X-PM5 | Simulator calibrated on independent periods (≤4 parameters, literature bounds) | Erosion best ≈ E0 OLS level (Valentine LT 0.13–0.18), below trained models; vegetation −2.7 to −6.6; PAH −0.003 vs C1 0.016 with parameters at bounds |
| X-C2 | Station process features for PAH decline | Later-interval R² ≤ 0.016 for all models; no gain |
| X-C3 | Hierarchical measurement-error PAH decay | Later-interval R² 0.040 (H0r) vs C1 0.016; skill is noise correction only; features hurt; GC1 fails |
| X-B1 | Vegetation site features | BLOCKED: 2 of 9 studies have documented coordinates |
| X-B2 | New CRMS vegetation cover-change benchmark (341 sites, 10 basins) | Leave-one-basin-out R² 0.189 vs mean reversion 0.143 (+0.04, CI excludes 0); plot reliability ceiling 0.855; not oiled-marsh recovery |
| WP18 | Data availability | NAIP 2015–2025 reachable; WIS blocked; CoNED windowed only |

**Conclusion:** the best transfer (leave-one-basin-out) erosion R² reached in V8.3 is 0.203. It is on the 8-epoch T3 cell target, with X-LT6 extra training basins and pre-2010 land-loss history. It is selected after scoring, so it is optimistic. That is about 31% of the target's measurement ceiling (split-half ρ ≈ 0.65). On the original 2010–2015 target the best transfer R² remains 0.13 (E2 OLS, gate fail). No erosion arm is promoted.

Chemistry has no skill on later-interval PAH change: R² ≤ 0.04, and a hierarchical model (X-C3) only corrects measurement noise. Oiled-marsh vegetation recovery (B-BENCH) is blocked pending human-verified site coordinates. The new CRMS cover-change benchmark (X-B2) reaches a leave-one-basin-out R² of 0.19, of which process variables add +0.04. WIS wave climate adds nothing to erosion (X-LT7).

The owner's target of R² 0.7 is not reached for any model. For erosion it is about equal to the measurement ceiling of the best available target. The remaining limits are in the target and the data, not the learners; see `docs/V8_3_PHYSICAL_MODEL.md` §9–§14 and the limitations document.

## 12. Dashboard (WP11, secondary)
*Model validation (V8.3)* view: `?page=validation_v8_3`, or the button under Evidence & Confidence. Code:
`src/shoreline_remediation/ui_v8_3_validation.py` and `v8_3_validation_data.py`.
- **Tabs:** Physical, Chemical, Biological, Integrated, Interventions.
- **Model table:** held-out R², RMSE, n (observations / groups), protocol and status for each model.
- **Plots:** observed vs predicted (1:1 line), residual vs predicted, residual histogram and per-group RMSE, with
  basin, oil-class and study filters.
- **Chemical tab:** change / absolute scale toggle, with a warning that absolute R² is inflated, plus the later-interval
  regression-to-the-mean table.
- **Biological tab:** study-weighted and observation-weighted metrics side by side.
- **Data source:** every number is read from committed `results/v8_3_*` files; nothing is refitted.
- **Browser check:** the app was launched with `streamlit run` on 10 December 2026 and the Physical, Chemical and
  Biological tabs were rendered in headless Chromium (Playwright). There were no Streamlit exceptions or page errors.
- **Not provided:** spatial error maps and temporal plots. The erosion target has a single interval and the view does
  not load cell geometry.

## 13. Tests
**Full suite at `1b9af23`**
- Command: `bash scripts/run_suite_per_file.sh OUTDIR` (per file, never one process). Summary in
  `results/v8_3_verification/suite_summary_1b9af23.tsv`.
- Result: 149 files, **2,499 passed, 1 failed, 3 skipped**. The V8.2 baseline was 145 files, 2,426 passed, 0 failed,
  3 skipped.

**The one failure was a V8.3 regression, and it is fixed**
- `tests/test_data_catalogue.py::test_every_data_file_is_catalogued_and_unchanged` failed because the new
  `data/external/v8_3_*` files were not catalogued.
- Fix: catalogue entries DER-V83-PHYSICAL and DER-V83-CRMS were added to `scripts/build_catalogue.py`, then
  `data/meta/catalogue.csv` and `docs/DATA_CATALOGUE.md` were rebuilt.
- That file has been re-run on its own: 58 passed.
- The full suite was re-run after the fix, at `54fde9a`: 149 files, **2,500 passed, 0 failed, 3 skipped**
  (`results/v8_3_verification/suite_summary_54fde9a.tsv`).
- Files added later are verified on their own when committed, for example `tests/test_v8_3_chemical_eiv.py`: 5 passed.
- Full suite re-run after X-LT1–X-LT4, at `84a252b`: 156 files, **2,547 passed, 0 failed, 3 skipped**
  (`results/v8_3_verification/suite_summary_84a252b.tsv`).
- Full suite re-run after WP23 (X-LT5, X-LT6, X-C2, X-B1), at `a8af2b6`: 162 files, **2,616 passed, 0 failed, 3 skipped**
  (`results/v8_3_verification/suite_summary_a8af2b6.tsv`).
- Full suite re-run after WP24 (X-C3, X-B2, X-LT7), at `03587fe`: 165 files, **2,649 passed, 0 failed, 3 skipped**
  (`results/v8_3_verification/suite_summary_03587fe.tsv`).
- Full suite re-run after WP25 (coupled simulation), at `b593262`: 167 files, **2,678 passed, 0 failed, 3 skipped**
  (`results/v8_3_verification/suite_summary_b593262.tsv`).
- Full suite re-run after WP26 (X-PM4, X-PM5), at `1bb4161`: 169 files, **2,704 passed, 0 failed, 3 skipped**
  (`results/v8_3_verification/suite_summary_1bb4161.tsv`).

**Independent checks**
- Headline R² and RMSE values were recomputed with scikit-learn from the saved predictions (see
  `docs/V8_3_VALIDATION_REPORT.md` §4).
- The dashboard was checked in a browser (§12).
- No test was weakened.

## 14. Commits and remote state
- Commits are incremental and pushed to `origin/model_v8.1` only. The remote head was verified with `git ls-remote`
  after each push.
- Commits: b82d25e (bug fixes) through a17c1ad (reconstructions), bc776fa (chemical), 03d2d87 (diagnostics), f4bd620
  (audit, integration), c0197fc (reports), a56359b and fc591fa (dashboard), 1b9af23 (release report), plus the final
  catalogue and handoff commit. Use `git log` for the complete list.
- **Release status: not yet closed.** WP14 needs a clean full-suite re-run after the catalogue fix; WP15 then closes
  the release. See `docs/autonomous_v8_3/HANDOFF.md`.
