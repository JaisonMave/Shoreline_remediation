# V6 Implementation Plan: Unified Map Workspace, Process Model v3, and Multi-Model ML & Hybrid Residual Benchmarks

Status: **authorized execution plan for Claude Opus** | Base branch: `model_v5_5` (Scenario Studio S1–S8.2 and V5.5 delivered at `f4a65dc`) | Handoff ledger: [V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md)

---

## 1. Mission and Architectural Boundaries

Scenario Studio Stages S1–S8.2 (`de44ea1`..`f4a65dc`) and the V5.5 upgrade (`1a4c2a1`..`5dc500e`) are **delivered software** on `model_v5_5`. Platform V6 advances five connected workstreams plus systematic multi-model machine-learning and Gaussian-process hybrid residual experimentation without weakening scientific governance:

1. **Unified map-led workspace & unmistakable assumption provenance:** Merge the separate `Map` (`landing`) and `Scenario Studio` (`studio`) entry points into one cohesive map-led experience with backward-compatible `?page=studio` URL aliasing, provenance badges on every input and trajectory, a curve-shape selector in the multi-point workspace editor, and Evidence Assessment exclusion/harm warning annotations.
2. **Treatment & repeated-observation data infrastructure:** Add the deferred Bay Jimmy observation adapter (`Zengel 2015/2022` plots) and a reproducible ingestion, schema-validation, and georeferenced crosswalk pipeline for `NOAA OR&R 42` northern Barataria treatment/set-aside zones (`untreated` ≠ `treatment_unknown`), while keeping `CWV-1.0` (`NO-GO` before metadata answers Q1–Q7) and `EVTHD`/`Refugio` (`closed`) strictly enforced.
3. **Process model v3 (`adr_shoreline_transport_v1_2` / `process_model_v3`):** Address the diagnosed F5 structural and observation-operator mismatches one mechanism at a time, refit the empirical first-order PAH baseline inside each station training fold (eliminating full-sample `k_emp` leakage), and write results to new versioned artifacts without touching frozen `results/f5_process/` or `models/process_model_v2.json`.
4. **Multi-model ML & Gaussian-process hybrid residual benchmark:** Systematically benchmark loss-aligned linear/quantile/GAM models, physics-constrained monotone gradient boosting (`HistGradientBoostingRegressor`, `XGBoost`), bagged ensembles (`RandomForest`, `ExtraTrees`), environmental-space Gaussian processes, hybrid residual GP (`baseline/process + GP_residual`), and convex stacked hybrids wrapped in group-aware conformal intervals—using zero-leakage nested spatial-basin and station hold-outs.
5. **Integrated three-outcome scenario experience & gated coupling:** Present shoreline retreat (`m`), total vegetation cover (`%`), and soil contaminant concentration (stated analyte/matrix/depth/basis/unit) side by side under shared site and intervention timing controls while preserving per-endpoint model identity, domain checks, and validation status (Phase A/B). Test mechanistic cross-endpoint coupling only in an explicitly gated research track where paired observations exist (Phase C).

### Non-negotiable invariants

- **Assessment authority stays separate:** `dashboard.py -> site_view.py -> ui_pipeline.py -> decision_pipeline.run_decision()` remains the sole authoritative screening and recommendation pathway. Scenario Studio and experimental ML/process models must never silently assign or alter recommendation categories.
- **Frozen artifacts are read-only:** Never overwrite or alter `results/projection_baseline/`, `results/f5_process/`, `results/p2_basin_holdout/`, `results/pah_decline/`, `results/v5_p0/`, `results/v5_beach/`, `results/intl_validation*/`, `results/grand_bay_gps/`, `results/guadalete_gv/`, `models/p5_edge_loss_v1.json`, `models/pah_decline_v1.json`, `models/process_model_v2.json`, or frozen protocol files (`docs/CWV_FIELD_TRANSECT_PROTOCOL.md`, `results/*/protocol_*_frozen.md`). All V6 experiments write to new versioned directories (`results/f5_process_v3/`, `results/ml_benchmarks/`, `models/process_model_v3.json`, etc.).
- **Hashing & catalogue integrity:** Preserve `src/shoreline_remediation/integrity.py` (`raw-bytes` vs `portable-text-v1`) and `.gitattributes`. If any new catalogued `data/` artifact is added, register its explicit hashing policy in `scripts/build_catalogue.py` and verify `tests/test_data_catalogue.py` and `tests/test_hash_policy.py`.
- **No extra mandatory dependencies:** Use existing packages in `requirements.txt` and `requirements-analysis.txt` (`numpy`, `pandas`, `scipy`, `scikit-learn`, `xgboost`, `statsmodels`, `streamlit`, `altair`, `pydeck`). Do not add heavy deep-learning or GP frameworks to dashboard startup dependencies.

---

## 2. Workstream Specifications and Codebase Findings to Address

### 2.1 Workstream 1 — Unified Map Workspace, URL Aliasing, Provenance Badges & Safety Annotations

**Codebase state to preserve and unify:**
- Currently `ui_nav.py` defines six pages: `landing` ("Map"), `studio` ("Scenario Studio"), `site` ("Assessment"), `evidence` ("Evidence"), `models` ("Models"), and `legacy` ("Research").
- Three distinct spatial modes exist across two tabs:
  1. *Louisiana mapped marsh cells* (`ui_landing.py` + `ui_map.py` + `ui_site_panel.py`, `pydeck` over 12,696 NAIP cells + Bay Jimmy worked example `8018_32612`).
  2. *Global study & benchmark explorer* (`ui_intl_cases.py`: Ram Island, Île Grande, Taean, plus `GB-1.0` Grand Bay and `GV-1.0` Guadalete evidence panels via `benchmark_evidence.py`).
  3. *Scenario Studio* (`ui_scenario_quick.py` + `ui_click_map.py` click-anywhere quick view, and `ui_scenario_studio.py` multi-point workspace editor).

**Required design:**
1. **Navigation & URL compatibility (`ui_nav.py`, `dashboard.py`):**
   - Consolidate `Map` and `Scenario Studio` into one primary map-led workspace (`landing`, short label `"Map & Studio"` or `"Map"`, tooltip explaining unified site, study-location, and scenario workspace).
   - Keep `?page=studio` (including S8.1 shareable query parameters `?page=studio&qlat=...&qlon=...&qshore=...`) as a **first-class inbound alias** that resolves cleanly to `landing` in quick/scenario mode without losing query parameters or raising errors. Keep `ui_nav.go("studio")` working as an alias to `landing` in studio mode.
   - Update navigation AppTests (`tests/test_v54_shell.py`, `tests/test_ui_stage3.py`, `tests/test_scenario_studio_ui.py`, `tests/test_stage5_journey.py`) deliberately to match the unified navigation contract while keeping every functional assertion intact.
2. **Explicit spatial-mode switcher on the unified page:**
   - Offer three clear, non-overlapping map modes sharing clear point-designation banners:
     - **Mapped Louisiana marsh (DWH 2010):** existing NAIP cell map, Bay Jimmy worked example, and direct handoff to Evidence Assessment (`site`).
     - **Study & benchmark locations:** existing global study cases and `GB-1.0` / `GV-1.0` benchmark evidence panels, plus one-click *"Open in Scenario Studio workspace"* where supported (Grand Bay adoptable records; Guadalete/international context only).
     - **Any shoreline point / Multi-point Scenario Studio:** click-anywhere quick scenario view (`ui_scenario_quick.py`) and multi-point workspace editor (`ui_scenario_studio.py`).
   - Never conflate a user-clicked coordinate or study-area centroid with an `observed_station`.
3. **Impossible-to-miss provenance badges & identical-starter disclosure:**
   - Render explicit origin pills/badges (`Observed`, `Derived`, `Adopted from cited evidence`, `Illustrative starter`, `User assumption`, `Unavailable`) next to inputs, end-of-horizon metrics, chart legends/captions, and HTML exports.
   - In quick view and workspace comparisons, when two or more selected techniques still carry identical untouched starter assumptions, render a prominent callout above the chart and effects table stating: *"Selected techniques currently share the same illustrative starter assumption; curves coincide until you enter technique-specific assumed effects. The platform does not infer numerical efficacy from a technique name."*
4. **Deferred S7/S8 completions inside the multi-point workspace editor (`ui_scenario_studio.py`, `scenario_studio/editor.py`, `report.py`, `replay.py`):**
   - **Curve-shape selector in the workspace editor:** Expose equation selection (`retreat_piecewise_rate/1` vs `retreat_decaying_excess/1`; `cover_temporary_change/1` vs `cover_logistic_recovery/1`) directly in the workspace scenario editor (using existing `editor.set_equation`), clearing or migrating only compatible inputs explicitly without silent parameter coercion.
   - **Evidence Assessment exclusion & harm annotations:** Allow a user in the workspace editor to optionally map an intervention to an explicit catalogued `technique_code` (never inferred from free text). Look up habitat-level screening status and `do_no_harm` / hard-constraint reasons via a read-only helper backed by `decision_pipeline` / knowledge tables. Display exclusions and harm warnings prominently in the UI, HTML report, and run-folder manifest **outside** canonical `input_sha256` and `calculation_id` digests. Retain explicit *"not screened"* wording when no `technique_code` is mapped.

---

### 2.2 Workstream 2 — Treatment & Repeated-Observation Data Infrastructure

**Strict governance boundaries:**
- **CWV-1.0 (`docs/CWV_QUALIFICATION_MATRIX.md`):** Remains **NO-GO before outcome access** until custodian metadata questions Q1–Q7 are answered and any local archive store is verified. Do not open CWV observation tables.
- **EVTHD & Refugio (`docs/EVTHD_PAH_QUALIFICATION.md`, `docs/REFUGIO_PAH_QUALIFICATION.md`):** Remain **closed** for `pah_decline_v1`. Do not fit or score concentrations from those files.
- **Grand Bay (`GB-1.0`) & Guadalete (`GV-1.0`):** Mapped-edge displacement series have different spatial support from 100 m NAIP land-loss cells (`edge_loss_v1`); never pool them as identical targets.

**Concrete deliverables:**
1. **Bay Jimmy observation adapter (`src/shoreline_remediation/scenario_studio/evidence.py`):**
   - Audit and expose read-only Bay Jimmy plot-group records from committed `Zengel 2015` (`data/external/zengel2015/`) and `Zengel 2022` (`data/external/zengel2022/`, `data/external/zengel2022_meta/`) loaders:
     - Plot-group retreat positions and fitted historical rates (`untreated` n=9, `manual_removal` n=5, `reference` n=5; Dec 2010–Oct 2016),
     - Plot-year total vegetation cover (`%`),
     - Group-mean `0–10 cm` soil `tPAH` (`mg/kg`, 43–45 analytes, noting unspecified dry/wet basis in S1 Table and mismatch with DIVER `0–2 cm` 58-analyte PAH sum).
   - Enforce compatibility gates on endpoint, unit, depth/analyte metadata, and spatial support (plot transects ≠ `8018_32612` 100 m NAIP cell). Deliberately adopted values retain `origin: "evidence_adopted"` with full citation provenance.
2. **Paired treatment/observation schema & NOAA OR&R 42 digitisation contract (`src/shoreline_remediation/treatment_records.py` + `docs/`):**
   - Define a strict, validated schema for segment- and plot-level treatment histories that explicitly distinguishes `untreated` (documented set-aside / control), `treated` (with `technique_code`, start/end dates, intensity, equipment, repeat visits, trampling/boards), and `treatment_unknown` (missing treatment record — **never** coded as `untreated`).
   - Build an offline validator and crosswalk script (`scripts/validate_orr42_records.py` or `validation/orr42_qualification.py`) ready to ingest georeferenced `STR S3-045` treatment zones and Figure 39 set-aside polygons from NOAA Tech Memo NOS OR&R 42 (`docs/F6_TREATMENT_RECORDS.md`) and audit overlap against SCAT segments, NAIP 100 m cells, and DIVER stations before any causal or statistical treatment model is attempted.
   - Produce a machine-readable **treatment-evidence readiness matrix** (`results/ml_benchmarks/treatment_data_readiness.json` + `.csv`) quantifying sample sizes, repeat visits, and comparator availability per `(habitat, endpoint, technique)`.

---

### 2.3 Workstream 3 — Process Model v3 (`adr_shoreline_transport_v1_2` / `process_model_v3`)

**Why `process_model_v2` failed F5 (`MAE 0.7748` vs empirical `0.7499` across 61 held-out stations, 130 cells):**
1. `process_uncertainty.run_calibration()` simulated only **two generic curves** (`heavy` and `moderate`) for all 61 stations, ignoring station `depth_class`, timing, and site exposure.
2. `shoreline_transport.simulate_transect()` only exports oil at seaward boundary cell `0` (`outflux_l[0]`, `outflux_r[0]`), whereas marsh oil resides on platform cells `3..18` with zero marsh-edge erosion or burial loss—forcing importance sampling to inflate `labile_fraction_heavy` (`0.418 -> 0.678`) to mimic physical loss.
3. `total_fraction_grid()` summed surface + subsurface bulk oil across all 40 m (including conservative residue), whereas DIVER marsh chemistry measures the **58-PAH sum** primarily in `0–2 cm` surface grabs (where PAH/hopane did not fall, proving physical loss dominates over biodegradation).
4. `k_emp` in F5 was read from full-sample `results/pah_decline/by_oiling_class.csv` rather than refit per training fold.

**Required design (`src/shoreline_remediation/shoreline_transport.py`, `validation/f5_process_v3.py`):**
1. **Backward-compatible physical extensions (`adr_shoreline_transport_v1_2` opt-in):**
   - Keep default `simulate_transect()` behavior (`MODEL_VERSION = "adr_shoreline_transport_v1_1"` when new v3 switches are unset) **100% byte-identical** so `tests/test_f5_process.py` (`[100.00, 95.79, 84.79, 67.19, 53.73, 41.46, 31.75]`) passes unchanged.
   - Add opt-in, mass-accounted physical terms tracked in explicit diagnostic columns (`eroded_oil_kg`, `buried_oil_kg`) so total mass balance (`surface + subsurface + evaporated + biodegraded + exported + eroded + buried == initial_mass`) holds to `< 1e-6`:
     - **Marsh-edge retreat export (`retreat_rate_m_per_yr`):** progressive loss/export of oiled marsh-edge cells scaled by local or class retreat rate.
     - **Vertical burial / accretion dilution (`burial_rate_cm_per_yr`):** transfer of oil out of the sampled `0–2 cm` active surface layer into deeper un-sampled horizon.
     - **Sampled-horizon observation operator:** relate observed log-relative PAH sum to the active PAH-bearing fraction within the station's recorded `depth_class` rather than full-transect conservative bulk oil.
2. **One-at-a-time ablation & leak-free 5-fold station hold-out (`validation/f5_process_v3.py`):**
   - Evaluate on the exact 61 heavy/moderate DIVER stations (`130` cells) using the same seeded 5-fold whole-station split (`seed=20261114`), plus an extended check across all eligible oiled classes (`light`, `moderate`, `heavy`):
     - `B_emp_fold`: Empirical first-order decline `k` **refit strictly inside each station training fold** (fixing the F5 full-sample baseline shortcut; also report fixed full-sample `0.7499` alongside for historical continuity).
     - `P_v2_repro`: Exact reproduction of `process_model_v2` (`0.7748`).
     - `P_v3a_obs`: Observation-operator alignment (`depth_class` + PAH-active pool) alone.
     - `P_v3b_erosion`: `+` marsh-edge physical erosion export (using training-fold/out-of-basin retreat priors or station exposure, zero target leakage).
     - `P_v3c_burial`: `+` burial/accretion dilution + seasonal temperature forcing over actual calendar dates.
   - Write all artifacts to `results/f5_process_v3/` (`ablation_cv.csv`, `station_predictions.csv`, `posterior_v3.csv`, `mass_balance_check.json`, `summary.txt`) and `models/process_model_v3.json`.
   - **Pre-specified v3 gate:** Beat **both** uncalibrated v3 prior **and** leak-free fold-refit `B_emp_fold` on station-mean MAE, with non-worse signed bias (`|bias| <= |bias_emp| + 0.05` ln units) and verified mass conservation. Until and unless passed and owner-promoted, keep `decision_path: false` and status `experimental`.

---

### 2.4 Workstream 4 — Multi-Model ML & Gaussian-Process Hybrid Residual Benchmark

**Lessons from existing repo failures that govern this benchmark:**
- In `validation/p2_basin_holdout.py`, unconstrained L2 `HistGradientBoostingRegressor` (`M3`) scored worse than 4-term OLS (`M1`) (`pooled MAE 1.4118 vs 1.3297 m/yr`; negative skill `-0.0173` in Breton).
- In `validation/v5_beach_sand.py`, `XGBoost` (`survival:aft`) scored worse than the 4-category baseline (`IBS 0.3174 vs 0.2156`).
- Causes: L2/MSE sensitivity to heavy-tailed single-cell erosion outliers when evaluated on MAE, unconstrained step-function splits extrapolating across only 3 geographic clusters, and high measurement noise at single 100 m cells.

**Two mandatory technical safeguards for Gaussian Processes:**
1. **No naive $O(N^3)$ dense GP on 12,696 cells:** Dense `GaussianProcessRegressor` on `N=12,696` cells allocates $>1.2\text{ GB}$ kernel matrices per optimizer evaluation. For NAIP marsh-edge loss (`DER-P5`), evaluate GP via:
   - **Block-level exact GP:** Train exact `GaussianProcessRegressor` on **`cell_2km` block-aggregated out-of-fold residuals** (~450–600 blocks, weighted or filtered by `n >= 5`), mapping predicted block residual adjustments back to constituent cells, and
   - **Inducing / Nyström sparse GP approximation:** `Nystroem` / `RBFSampler` + regularized L1/Huber/Ridge or stratified landmark subset (`n <= 1,500` cells) fit strictly inside each training fold.
   - By contrast, on **DIVER soil PAH (`station_campaign.csv`, 61–200 stations)**, **exact `GaussianProcessRegressor` is fast and exact** and must be run directly on out-of-fold empirical and `process_model_v3` station residuals.
2. **Environmental feature-space kernels for cross-basin transfer:** Under Leave-One-Basin-Out (LOBO), a spatial `(lat, lon)` kernel decays to zero in a held-out basin tens of km away, collapsing `baseline + GP` to `baseline`. Cross-basin transfer models must use **standardized physical/environmental features** (`log_fetch`, `water_250m_2010`, `water_1km_2010`, `pre_rate`, oiling indicators; and for PAH: `t - t0`, `oil_class`, `depth_class`, `d_scat_m`, `est_share_median` / TOC proxy where leak-free). Any spatial `(lat, lon)` kernel experiment must be quarantined in a clearly labelled *within-basin spatial block CV* table and never claimed as cross-basin transfer skill.

**Benchmark tasks & zero-leakage CV protocols (`validation/ml_model_benchmark.py` -> `results/ml_benchmarks/`):**

| Task ID | Endpoint & Dataset | Outer Evaluation Split (Zero Leakage) | Inner Tuning / OOF Residual Split | Primary Reference to Beat |
| --- | --- | --- | --- | --- |
| **ML-T1** | Marsh-edge loss (`m/yr`, 12,696 NAIP cells, Terrebonne / Barataria / Breton) | **Leave-One-Basin-Out (LOBO)** across all 3 basins (and gated Barataria + Breton subset matching P2/V5) | Grouped `GroupKFold` by `cell_2km` (and inner LOBO across the 2 training basins) | `edge_loss_v1` OLS (`M1`: 3-basin LOBO MAE `1.296 m/yr`; P2 2-basin MAE `1.330 m/yr`) and `M0` (`1.416` / `1.472 m/yr`) |
| **ML-T2** | Soil PAH decline (`ln(PAH_t / PAH_t0)`, DIVER stations: 61 heavy/mod stations & full 196 multi-visit stations) | **5-fold whole-station CV** (`seed=20261114` matching F5, plus leave-one-state-out diagnostic across `LA, MS, AL, FL`) | Inner 4-fold whole-station `GroupKFold` | Fold-refit empirical decline (`B_emp_fold`) and `process_model_v3` (`P_v3`) |
| **ML-T3** (secondary diagnostic) | Sand-beach visible-oil persistence (`1,007` SCAT segment series, `AL, MS, FL`) | **Leave-One-State-Out (LOSO)** | Inner county-grouped folds (`GroupKFold` by county) | Category Kaplan–Meier/Turnbull baseline (`pooled IBS 0.2156`) |

**Required candidate model families across ML-T1 and ML-T2:**
1. **Linear & Robust Loss-Aligned Baselines:**
   - `M0` (training-fold mean / zero-change),
   - `OLS_M1` / `B_emp_fold` (current linear/first-order reference),
   - `Quantile_L1` (`sklearn.linear_model.QuantileRegressor(quantile=0.5, alpha=...)` — directly minimizes MAE; paired with `q=0.05` and `q=0.95` for direct quantile intervals),
   - `Huber_Ridge` (`HuberRegressor` and `RidgeCV` / `ElasticNetCV` with standardized predictors).
2. **Smooth Nonlinear Additive (GAM-style):**
   - `Spline_L1` / `Spline_Ridge` (`SplineTransformer(n_knots=4..5, degree=2..3)` + `QuantileRegressor` / `HuberRegressor` / `Ridge`) capturing smooth diminishing/saturating fetch and water-fraction effects without jagged tree steps.
3. **Physics-Constrained Tree Ensembles:**
   - `HGBR_L1_Mono`: `HistGradientBoostingRegressor(loss="absolute_error", monotonic_cst=..., max_depth=3, min_samples_leaf=50, l2_regularization=...)` with monotonic constraints (`+log_fetch`, `+pre_rate` on ML-T1; `-elapsed_years` on ML-T2), plus `loss="quantile"` (`0.05, 0.5, 0.95`).
   - `XGB_L1_Mono`: `xgboost.XGBRegressor(objective="reg:absoluteerror", monotone_constraints=..., max_depth=3, min_child_weight=50, reg_lambda=..., subsample=0.8)` (and `reg:quantileerror`).
   - `RF_Reg` / `ExtraTrees_Reg`: Regularized `RandomForestRegressor` / `ExtraTreesRegressor` (`min_samples_leaf=30..50`, `max_depth=6`) on raw targets and OOF residuals.
4. **Gaussian Process Direct & Hybrid Residual Models:**
   - `GP_Env_Direct`: `GaussianProcessRegressor` with `ConstantKernel * Matern(length_scale=..., nu=1.5) + WhiteKernel` in standardized physical feature space (block-aggregated / Nyström on ML-T1; exact station-level on ML-T2).
   - `Hybrid_Base_Plus_GP`: `base_pred + gp_oof_residual_pred`, where `base_pred` is out-of-fold `OLS_M1` (ML-T1) or out-of-fold `process_model_v3` / `B_emp_fold` (ML-T2), and GP is fit **exclusively on inner-fold out-of-fold residuals** (never in-sample residuals).
5. **Hybrid Residual Boosting & Convex Ensemble:**
   - `Hybrid_Base_Plus_HGBR_Mono`: Out-of-fold physical/linear baseline + monotone L1 boosted-tree residual learner.
   - `Convex_Stack`: `y_hat = (1 - w) * base_pred + w * candidate_pred`, with shrinkage weight `w in [0, 1]` chosen strictly by inner grouped-CV MAE (so if residual ML adds noise, `w -> 0` automatically protects out-of-sample skill).

**Uncertainty calibration & mandatory evaluation metrics (every candidate, identical splits):**
- Point metrics: **MAE** (primary), **RMSE**, **median AE**, **mean signed bias** (overall, per held-out basin/state, and on heavily oiled subsets).
- Interval metrics (90% level): Wrap top point predictors in **nested group-aware split/cross-conformal calibration** (and compare against native GP `±1.645 sigma` and quantile `q05/q95` intervals). Score **pooled coverage**, **worst group/basin-by-class coverage** (target band `80%–97%` on groups with `n >= 100`, matching V5 Gate 0.2), **mean interval width**, and **Winkler score** (lower is better).
- **Pre-specified benchmark verdict rules (no silent promotion):**
  - Record every model—including failures—in `results/ml_benchmarks/{edge_loss_leaderboard.csv, pah_hybrid_leaderboard.csv, interval_diagnostics.csv, summary.md, benchmark_manifest.json}`.
  - A challenger is marked `candidate_for_owner_promotion_review` **only** if it beats the current reference in every gated outer fold (or pooled + at least 2 of 3 basins with non-worse worst-basin MAE), keeps heavy-cell/station signed bias within tolerance, and improves or matches conformal Winkler score without violating the `80%–97%` group coverage band. Even then, keep `models/registry.json` unchanged until the owner explicitly authorizes promotion.

---

### 2.5 Workstream 5 — Integrated Three-Outcome Interface & Gated Mechanistic Coupling

- **Phase A/B — Unified three-outcome orchestration (`src/shoreline_remediation/scenario_studio/` + UI):**
  - Provide a clean `MultiEndpointScenarioBundle` view/helper on top of `shoreline-scenario-workspace/1` (or backward-compatible additive fields) so a user configuring one point or multi-point workspace sets shared location, shoreline habitat, horizon, and named intervention schedule once, and inspects **Shoreline retreat (`m`)**, **Total vegetation cover (`%`)**, and **Soil contaminant concentration (`mg/kg` or stated unit)** side by side in:
    1. One synchronized multi-panel comparison view,
    2. One consolidated assumption & screening-annotation ledger, and
    3. One unified HTML/CSV/JSON export and CLI replay check (`python -m src.shoreline_remediation.scenario_studio`).
  - **Strict independence rule in Phase A/B:** Missing or out-of-domain inputs on one endpoint (e.g., vegetation cover not applicable on sand beach; missing retreat rate on rocky shore; `domain_error` on logistic cover) never block or fabricate the other endpoints. Each panel displays its own equation version, input origins, and hypothetical/evidence badge.
- **Phase C — Scientific coupling (gated research module, off by default in hypothetical UI):**
  - Test mechanistic coupling only where physical mechanisms and data exist:
    1. *Retreat -> Soil PAH physical export* (tested directly in Workstream 3's `P_v3b_erosion` ablation on DIVER marsh stations), and
    2. *Vegetation cover -> Marsh-edge retreat damping* (exploratory check on paired `CRMS` / `Zengel` marsh records where cover and edge loss are observed without post-outcome leakage).
  - Coupled equations may be exposed as an **explicitly labelled optional research equation** in Scenario Studio **only** if documented with exact parameter units, domain checks, and clear disclosure of whether held-out data supported the coupling term. Never couple endpoints silently behind existing `/1` equation identifiers.

---

## 3. Bounded Claude Opus Execution Sessions (Sessions 1–7)

Execute **one session at a time**. At the start of each session, inspect `git status`, `HEAD`, and `docs/V6_IMPLEMENTATION_HANDOFF.md`. At the end of each session, run the session's verification suite, record exact pass/fail/skip counts and changed files in `docs/V6_IMPLEMENTATION_HANDOFF.md`, and leave commits/pushes to explicit owner authorization unless instructed otherwise.

### Session 1 — Unified Map & Scenario Studio Shell + `?page=studio` Compatibility
- **Scope:** Merge `Map` (`ui_landing.py`) and `Scenario Studio` (`ui_scenario_studio.py`, `ui_scenario_quick.py`) into one primary map-led workspace (`landing`) with an explicit spatial-mode switcher (*Mapped Louisiana marsh*, *Global study & benchmark locations*, *Any shoreline point / Multi-point Scenario Studio*). Keep `?page=studio` (including `qlat`, `qlon`, `qshore` share links) and `ui_nav.go("studio")` as lossless aliases.
- **Files:** `src/shoreline_remediation/ui_nav.py`, `dashboard.py`, `ui_landing.py`, `ui_scenario_studio.py`, `ui_scenario_quick.py`, plus deliberate updates to `tests/test_v54_shell.py`, `tests/test_ui_stage3.py`, `tests/test_scenario_studio_ui.py`, `tests/test_stage5_journey.py`.
- **Exit gate:** All three spatial modes work from one page; Bay Jimmy `Run assessment` still lands on `site` with byte-identical recommendation/evidence payloads; `?page=studio&qlat=...&qlon=...&qshore=...` restores the exact quick scenario; AppTests and headless Chromium checks at `1440×900` and `390×844` pass with 0 page errors and 0 horizontal overflow.

### Session 2 — Provenance Badges, Workspace Curve-Shape Selector & Screening Safety Annotations
- **Scope:** Add unmistakable input/trajectory origin badges (`Observed`, `Derived`, `Evidence adopted`, `Illustrative starter`, `User assumption`, `Unavailable`), add the identical-starter coincidence banner when multiple techniques share unedited effects, add the curve-shape selector (`retreat_decaying_excess/1`, `cover_logistic_recovery/1`) to the multi-point workspace editor, and implement optional explicit `technique_code` mapping with read-only Evidence Assessment exclusion & harm warnings in the workspace UI, HTML report, and run manifest (outside `input_sha256` / `calculation_id`).
- **Files:** `src/shoreline_remediation/scenario_studio/{editor.py, report.py, replay.py, workspace.py}`, `ui_scenario_quick.py`, `ui_scenario_studio.py`, `ui_components.py`, focused unit + AppTests.
- **Exit gate:** Existing S1–S8 workspace/calculation hashes are unchanged when `technique_code` is absent; mapped excluded techniques display clear non-permissive exclusion/harm warnings in UI, HTML report, and manifest; CLI `run` and `verify` pass on exported bundles.

### Session 3 — Bay Jimmy Observation Adapter & Treatment-Data Readiness / OR&R 42 Contract
- **Scope:** Add the read-only Bay Jimmy plot-group observation adapter (`Zengel 2015/2022` retreat, cover, and `0–10 cm` tPAH with support/depth compatibility checks) to `scenario_studio/evidence.py`, implement `src/shoreline_remediation/treatment_records.py` (`untreated` vs `treated` vs `treatment_unknown` schema + `OR&R 42` georeferenced crosswalk validator), and generate `results/ml_benchmarks/treatment_data_readiness.{json,csv}`. Keep `CWV-1.0` (`NO-GO`) and `EVTHD`/`Refugio` (`closed`) untouched.
- **Files:** `src/shoreline_remediation/scenario_studio/evidence.py`, `src/shoreline_remediation/treatment_records.py`, `validation/treatment_data_readiness.py`, `tests/test_scenario_evidence.py`, `tests/test_treatment_records.py`.
- **Exit gate:** Bay Jimmy plot observations/rates can be inspected and deliberately adopted into compatible scenarios (tagged `evidence_adopted`, blocked when trying to equate plot transects with the 100 m NAIP cell or incompatible analyte/depth metadata); `CWV-1.0` and frozen `results/` checksums remain untouched.

### Session 4 — Process Model v3 (`adr_shoreline_transport_v1_2` & Leak-Free F5 Retest)
- **Scope:** Add opt-in, mass-conserving marsh-edge erosion export, burial/accretion dilution, seasonal temperature forcing, and depth-aware PAH observation operators to `shoreline_transport.py` while keeping default `v1_1` trajectories byte-identical. Build `validation/f5_process_v3.py` with one-at-a-time ablations (`P_v2_repro`, `P_v3a_obs`, `P_v3b_erosion`, `P_v3c_burial`) against **per-fold refit** `B_emp_fold` on the 61 held-out stations (and extended oiled-station set), writing to `results/f5_process_v3/` and `models/process_model_v3.json`.
- **Files:** `src/shoreline_remediation/shoreline_transport.py`, `validation/f5_process_v3.py`, `tests/test_f5_process.py`, `tests/test_f5_process_v3.py`, `results/f5_process_v3/`, `models/process_model_v3.json`.
- **Exit gate:** Mass balance holds to `< 1e-6` across all v3 modes; `tests/test_f5_process.py` passes unchanged; `results/f5_process/` and `models/process_model_v2.json` have zero diff; `results/f5_process_v3/summary.txt` records honest ablation MAE, bias, ESS, and gate verdict.

### Session 5 — Multi-Model ML & GP Benchmark Part A: Marsh-Edge Loss (`ML-T1`) & Sand-Beach Diagnostic (`ML-T3`)
- **Scope:** Implement reusable zero-leakage nested grouped-CV and split/cross-conformal evaluation utilities (`src/shoreline_remediation/ml_benchmark.py`) and run `ML-T1` (12,696 NAIP cells, LOBO across all 3 basins + gated 2-basin subset, plus quarantined within-basin `cell_2km` block-CV diagnostic) and `ML-T3` (LOSO sand-beach diagnostic). Compare `M0`, `OLS_M1`, `Quantile_L1`, `Huber`/`Ridge`, `Spline_GAM`, monotone L1/quantile `HistGradientBoosting` & `XGBoost`, regularized `RandomForest`/`ExtraTrees`, environmental-space **block-level exact GP** & Nyström GP, `OLS + GP_residual`, `OLS + HGBR_Mono_residual`, and inner-CV `Convex_Stack`.
- **Files:** `src/shoreline_remediation/ml_benchmark.py`, `validation/ml_edge_loss_benchmark.py`, `tests/test_ml_benchmark.py`, `results/ml_benchmarks/edge_loss_*`.
- **Exit gate:** Zero data leakage verified by unit tests (inner scalers, kernels, quantiles, and conformal offsets see zero test-basin rows); runtime bounded cleanly without dense $12{,}696 \times 12{,}696$ kernel blowups; full leaderboard with MAE, RMSE, heavy-cell bias, per-group 90% coverage, and Winkler score written to `results/ml_benchmarks/`.

### Session 6 — Multi-Model ML & Hybrid Process+GP Benchmark Part B: Soil PAH (`ML-T2`) & Synthesis Report
- **Scope:** Run `ML-T2` on DIVER marsh-soil PAH stations (5-fold whole-station CV + leave-one-state-out diagnostic) comparing `B_emp_fold`, `process_model_v3`, direct regularized ML (`Quantile_L1`, `Ridge`, monotone `HGBR`/`XGB`, `RF`, **exact station-level GP**), and **true hybrid physics-informed residual models** (`process_model_v3 + Exact_GP_residual`, `process_model_v3 + HGBR_Mono_residual`, `B_emp_fold + Exact_GP_residual`, and inner-CV `Convex_Stack`). Write a comprehensive synthesis report `docs/V6_ML_AND_PROCESS_FINDINGS.md` and surface read-only benchmark findings on the dashboard's `Models` page (`ui_models.py`) without altering `models/registry.json` validated set prematurely.
- **Files:** `validation/ml_pah_hybrid_benchmark.py`, `src/shoreline_remediation/ui_models.py` (or `model_validation_data.py`), `docs/V6_ML_AND_PROCESS_FINDINGS.md`, `tests/test_ml_pah_hybrid.py`, `results/ml_benchmarks/pah_*`.
- **Exit gate:** Out-of-fold process predictions are used strictly inside training folds before GP/ML residual fitting; exact station-level GP posterior intervals and conformal intervals are compared fairly on coverage and Winkler score; `Models` tab displays V6 benchmark results with honest `experimental` / gate badges.

### Session 7 — Three-Outcome Unified Experience, Gated Coupling Check & Full V6 Acceptance
- **Scope:** Unify the three endpoints (shoreline retreat, vegetation cover, soil contaminant concentration) into a synchronized multi-outcome scenario card, comparison summary, and HTML/CLI replay check (Phase A/B); run the gated Phase C cross-endpoint coupling check (evaluating whether empirical cover-to-retreat or retreat-to-PAH coupling earns an optional labelled research equation); run the full regression suite, decision-baseline comparison, and real headless Chromium journeys at `1440×900` and `390×844`; update `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md`, and `docs/V6_IMPLEMENTATION_HANDOFF.md` for owner release review.
- **Files:** `src/shoreline_remediation/scenario_studio/`, `ui_scenario_quick.py`, `ui_scenario_studio.py`, `validation/coupling_check.py` (if data-supported), `tests/`, `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md`, `docs/V6_IMPLEMENTATION_HANDOFF.md`.
- **Exit gate:**
  - `python -m pytest -q tests --tb=line -p no:cacheprovider -rs` passes with 0 failures;
  - `python -W ignore scripts/capture_projection_baseline.py --out <temp_dir>` confirms Evidence Assessment recommendation and evidence payloads are identical to `results/projection_baseline/`;
  - Real Chromium journey at `1440×900` and `390×844` verifies unified map modes, `?page=studio` links, provenance badges, exclusion warnings, three-outcome comparison, CLI replay verification, and `Models` benchmark display with 0 exceptions and 0 horizontal overflow.

---

## 4. Copy-Paste Prompts for Claude Opus

### Starter prompt for Session 1 (new Claude Opus session)

> Read `CLAUDE.md`, `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md`, and `docs/V6_IMPLEMENTATION_HANDOFF.md`. Inspect `git status --short --branch` and `git log -1 --oneline` first, and preserve any untracked user files. Execute **Session 1 only** (Unified Map & Scenario Studio Shell + `?page=studio` URL/navigation compatibility). Reuse existing `ui_landing.py`, `ui_intl_cases.py`, `ui_scenario_quick.py`, and `ui_scenario_studio.py` modules cleanly without touching `decision_pipeline.py`, `models/registry.json`, or any frozen `results/` artifact. Verify with targeted `pytest` AppTests, `scripts/capture_projection_baseline.py` against a temporary folder, and headless Chromium checks at `1440x900` and `390x844`. At the end, update `docs/V6_IMPLEMENTATION_HANDOFF.md` with exact modified files, test commands/counts, browser findings, and Session 2's starting state. Leave changes uncommitted unless I explicitly ask you to commit.

### Continuation prompt for Sessions 2–7 (new Claude Opus session per stage)

> Read `CLAUDE.md`, `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md`, and `docs/V6_IMPLEMENTATION_HANDOFF.md`. Inspect `git status --short --branch` and verify what was completed in prior sessions. Execute the **next incomplete session only** through its exit gate, following all anti-leakage, hashing-policy, and frozen-artifact rules. Keep `decision_pipeline.run_decision()`, `models/registry.json` validated promotions, `CWV-1.0` (`NO-GO`), and frozen `results/` directories untouched, writing new experimental outputs only to their versioned V6 paths. Run the targeted and regression `pytest` checks (and Chromium verification when UI changes), update `docs/V6_IMPLEMENTATION_HANDOFF.md` with exact metrics, commands, pass/fail/skip counts, and limitations, and leave changes uncommitted unless I explicitly authorize a commit.
