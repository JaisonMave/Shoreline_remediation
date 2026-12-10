# Changelog

## 2026-12-10: V8.3 scientific model enhancement (branch `model_v8.1`)

- Release report: `docs/V8_3_RELEASE_REPORT.md`. Research use only. No model was promoted and no gate was changed;
  gates were pre-registered in `docs/autonomous_v8_3/ACCEPTANCE_GATES.md`.
- Bug fixes B1–B12 from the V8.2 review:
  - B1 explicit salt-marsh habitat mapping;
  - B2 UTM 2 km block id;
  - B3 report request spec;
  - B4 batch fingerprint;
  - B5 3,000 draws;
  - B6 stated habitat;
  - B7 missing review labels;
  - B8 CSV writer;
  - B9 attempt counts;
  - B10 ZIP compression;
  - B11/B12 documentation errata (`docs/V8_3_ERRATA.md`).
  Tests: `tests/test_v8_3_bugfixes.py`.
- Validation engine: `v8_3_metrics.py`, with R², RMSE and safeguards, cluster bootstraps and prediction exports.
  Held-out predictions were reconstructed for erosion, PAH and vegetation (`results/v8_3_validation/`).
- Physical (X-P0): new hydrodynamic and geomorphic predictors (`data/external/v8_3_physical/`) and CRMS features
  (`data/external/v8_3_crms_features/`). E2 OLS reaches R² 0.132 vs 0.084 but fails GP3 (bias). Diagnostics X-D0 cover
  the semivariogram, Moran's I, the learning curve and VIF.
- Chemical (X-C0): models C0–C6. C3/C6 pass GC1–GC3 as written, but a post hoc check attributes the gain to
  regression to the mean, so they are not put forward. C2 is not identifiable.
- Biological (X-B0): models B2–B6. GB1 and GB2 fail.
- Documents: `docs/V8_3_*.md`, covering the audit, the physical, chemical and biological models, the integrated
  framework (couplings and interventions), data inventory, validation report, model comparison, limitations, release
  report and errata.
- Dashboard: *Model validation (V8.3)* view (`ui_v8_3_validation.py`, `v8_3_validation_data.py`).

## 2026-12-10: V8.2 usability, workflows and verification readiness (branch `model_v8.1`)

- Release report: `docs/V8_2_RELEASE_REPORT.md`. Research use only; no model promoted, no gate changed.
- UX: guided assessment steps (`guided_assessment.py`), sectioned Research layers tab (3,893 → 1,348 px), map status and
  basin filters, coordinate lookup without proximity inference, contrast tests.
- Workflows: multi-site workspace and site profile (`multisite.py`, `site_profile.py`, `ui_multisite.py`); advisor
  option profile; research monitoring checklist (`monitoring_checklist.py`); assessment record export
  (`assessment_report.py`); Model performance tab (`model_performance.py`).
- Observation updating (`assimilation.py`): optional spatial support, period, matrix and depth checks; experimental label.
- Recovery view: the PAH-decline panel labels extrapolation outside the station or oiling-class box (values unchanged).
- Science: E-V82-11a tide-controlled monitoring (C0 reproduced exactly; C1 shown next to C0; C4 tide criterion met in
  2 of 6 blocks); environmental feature audit (E1/E2 drafted, not run); targeted data acquisition (M3/M4/M5 still 0/0/0).
- Governance: reviewer packages and agreement module (no labels created), public distribution audit, snapshot manifest,
  deployment guide with licence options only, performance before/after (no regression, no speed-up claimed).

## 2026-12-10: V8.1 scientific validation and research deployment (branch `model_v8.1`)

- Release report: `docs/V8_1_RELEASE_REPORT.md`. Research use only; no model promoted.
- Scope labels, with values unchanged:
  - The PAH validated scope now needs the station box of the site's own SCAT class (7,452 cells moved to
    extrapolation).
  - Grand Bay PAH: the class-specific half-lives are now extrapolations; with an unknown oiling class the pooled
    `pah_decline_v1` decline remains `validated_in_scope` (erratum recorded in V8.3, `docs/V8_3_ERRATA.md`).
  - Assumed oiling is outside the PAH scope.
  - Edge-loss validated scope needs a confirmed mapped cell.
- New:
  - HQ-1.1 frozen sample and blind annotation app.
  - Treatment-evidence review app.
  - *Research layers* dashboard tab, including a tide-stage check of the Landsat indicators.
- Reports: Texas hold-out and PAH validation readiness, treatment data search, collaboration drafts (not sent),
  deployment audit, manuscript outline.

## 2026-12-09: V6.3 to V8 autonomous programme (branch `model_v6.3`)

- **Verdict:** see `docs/V8_FINAL_RELEASE_REPORT.md`. This is a research release; no operational approval.
- **Scope labels (values unchanged):**
  - The PAH half-life (F1), vegetation curve (F1b), mangrove damage (F1c) and sand-beach persistence (F1d) rows are
    labelled extrapolations outside the places their models describe.
  - Those rows now carry extrapolation notes for the decision-board warning.
  - Missing SCAT oiling is stated as an assumption.
- **New pure modules:**
  - `applicability.py`: four statuses, with `site_profile()`.
  - `trajectory_categories.py`.
  - `multi_endpoint.py` (Pareto set and user-weighted score; not wired).
  - `assimilation.py` (same-quantity updating; not wired).
- **Research:**
  - Three preregistered experiments, all NO-GO: hierarchical/oiling retreat, vegetation curve families, two-pool PAH.
  - Treatment-evidence independence audit.
  - HQ-1.1 protocol frozen; it awaits human labels.
  - Batch applicability over 45,404 Louisiana cells, with data-gap priorities.
  - Descriptive Landsat 2014–2024 monitoring pilot.
  - Model consolidation: no replacement. Coupling NO-GO.
- **Registry unchanged:** 2 validated, 9 experimental. No protected asset changed.
- **Tests:** the single-process full suite passes; the V6.2 exit 137 did not reproduce (peak 850 MB).
- **Docs:**
  - Milestone reports: `docs/V6_3_*`, `docs/V6_4_*`, `docs/V6_5_TREATMENT_RESPONSE_REPORT.md`, `docs/V7_0_*` and
    `docs/V7_5_*`.
  - Final reports: `docs/V8_*.md`.
  - Programme state: `docs/autonomous/`.

## 2026-12-09: V6.2 release review, research release candidate (branch `model_v6.2`, uncommitted)

- **Verdict:** GO for a research release candidate, not operational. Conditions: the full suite runs green before
  tagging, and the owner acknowledges F1/D3. See `docs/V6_2_RELEASE_REPORT.md`.
- **Checks:**
  - Frozen protocol and rule hashes match.
  - Protected paths and `models/` are clean.
  - The regional benchmark, regional diagnostic, treatment table, feasibility and evidence matrix regenerate
    byte-for-byte.
  - Recorded metrics match `summary.csv`.
  - Registry unchanged (2 validated, 9 experimental).
- **New docs:** `docs/V6_2_RELEASE_REPORT.md`, `V6_2_SCIENTIFIC_LIMITATIONS.md`, `V6_2_FUTURE_WORK.md`.
- **Updated docs:** README and `docs/ROADMAP_STATUS.md` now lead with V6.2; the V5.5 status is marked historical.
- **No feature changes.** No model, registry, model-card or `run_decision()` change.

## 2026-12-09: V6.2 Session 5, stakeholder dashboard refinement (branch `model_v6.2`, uncommitted)

- **Four areas:** Overview, Explore Shorelines, Remediation Advisor, Evidence & Confidence. Models and the research
  page sit under Evidence & Confidence. Every old `?page=` route and `ui_nav.go()` id still works, and the map stays
  the default page.
- **Map:** points are coloured by HQ-1.0 habitat qualification; study locations have a distinct marker. Only
  in-scope Louisiana marsh-edge cells show a validated number. Elsewhere the card says "No validated forecast" with
  the reason, shows the D4 references (no change, regional mean) and keeps model estimates in a research section.
- **One status vocabulary** (`ui_status.py`): observed, satellite-derived, validated within scope, experimental or
  extrapolated, hypothetical, insufficient evidence. Habitat quality is a separate scale.
- **Remediation Advisor:** site conditions, eligible and excluded options, treatment-effect evidence (Session 4
  matrix), missing information and monitoring. No ranking; `run_decision()` unchanged.
- **Charts and exports:** line style carries status in the quick view. HT-1.0 rev. 2 is labelled the experimental
  default (D9). The HTML exports state status, source, model version, assumptions and uncertainty.
- **Review:** `docs/V6_2_UX_REVIEW.md`; screenshots in `results/v6_2_ux/screenshots/`. No model status, protected
  dataset or recommendation logic changed.

## 2026-12-09: V6.2 Session 4, treatment-response evidence (branch `model_v6.2`, uncommitted)

- **Outcome:** no treatment-effect estimate is supported. The best cell holds one independent study (the Bay Jimmy
  plots), and no cell meets the pre-specified meta-analysis, hierarchical or BACI requirements. No analysis was run;
  a data-gap report is delivered instead.
- **New schema and table:** `treatment-response/1` in `src/shoreline_remediation/treatment_response.py`, built on
  `treatment_records`, which is unchanged. The table `results/v6_2_treatment/treatment_response_v1.csv` has 1,404
  rows, keeps original values, and separates primary, derived, literature-summary and AI-extracted rows.
- **Source inventory and duplicate check, acquisition scan (metadata only), feasibility protocol, feasibility report,
  and a habitat x technique evidence matrix.** See `docs/V6_2_TREATMENT_EVIDENCE.md`.
- **No ranking, no model.** No `run_decision()`, registry or knowledge-table change. No download or external request.
- **Tests:** `tests/test_v6_2_treatment*.py`. These are software tests, not validation.

## 2026-12-09: V6.2 Session 3, regional retreat diagnostics and validation readiness (branch `model_v6.2`, uncommitted)

- **No model fitted. No registry, model-card or `run_decision()` change. Texas Tier 2 untouched.**
- **Diagnostic** `docs/V6_2_REGIONAL_DIAGNOSTIC.md` covers Louisiana basin errors, Texas transfer, Grand Bay, spatial
  autocorrelation, bias and coverage.
- **Benchmark interface** `src/shoreline_remediation/benchmark_compare.py`, run by `validation/v6_2_benchmark_run.py`
  into `results/v6_2_regional/benchmarks/`:
  - baselines and models scored on identical eligible units, with a spatial-group bootstrap;
  - post-hoc on already-opened outcomes only.
- **Findings:**
  - `edge_loss_v1` beats no change on the Louisiana P2 held-out basins (skill +0.11).
  - It is worse than no change in Texas (skill −0.09, 95% −0.165 to −0.049).
  - Grand Bay rests on 11 units.
- **Research plan** `docs/V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md`: robust regression, spline GAM and hierarchical
  candidates are pre-specified and not justified by available data.
- **Readiness report** `docs/V6_2_VALIDATION_READINESS.md`: no candidate meets a gate, so there is no frozen-test
  proposal.
- **PAH model audit** `docs/V6_2_PAH_MODEL_AUDIT.md` and **model applicability matrix**
  `docs/V6_2_MODEL_APPLICABILITY_MATRIX.md`.
- **Tests:** `tests/test_v6_2_benchmark.py`. These are software tests, not validation.

## 2026-12-09: V6.2 Session 2, habitat qualification and input quality (branch `model_v6.2`, uncommitted)

- **New habitat-qualification gate** `src/shoreline_remediation/habitat_qualification.py`.
  - Each point gets one of four categories: qualified marsh edge, probable, non-marsh shoreline, or insufficient data.
  - Each point carries reason codes and sources, plus an input-quality grade. No probability score is produced.
  - It is not wired into the dashboard or any model path.
- **New per-point evidence and versioned inventory** in `data/external/map_points_v6_2/`.
  - The evidence covers WorldCover classes, tidal-marsh share, JRC water connectivity and seasonality, Sentinel-2
    2020–2022 NDVI and water frequency, and marsh-water contact.
  - The V6.1 inventory is unchanged.
- **HQ-1.0 evaluation**, frozen protocol and rules (`docs/V6_2_HABITAT_QUALITY_REPORT.md`). On 63 US evaluation points
  against NWI:
  - The base rate is 0.78.
  - V6.1 flag precision is 0.93; P1 qualified precision is 0.95 (n = 20).
  - There is no demonstrated difference between them.
  - The blind NAIP visual check scores 0.61 and 0.40 respectively.
  - **The 80% target is not demonstrated.** Non-US precision is not assessed.
- **Reports:**
  - `docs/V6_2_GEOSPATIAL_DATA_AUDIT.md`
  - `docs/V6_2_INPUT_UNCERTAINTY_REPORT.md`
  - `docs/V6_2_DATASET_PROVENANCE.md`
  - the input-quality comparison in `results/v6_2_input_quality/`
- **Tests:** `tests/test_habitat_qualification.py`. These are software tests, not validation.

## 2026-12-08: Models page: "Models at a glance" tab (branch `model_v6.1`, owner request)

- **New first tab on the Models page** (`?page=models`). It is built from the frozen result files and model cards; no
  metric is recomputed except the improvement percentage and its interval.
  - Reading guide: held-out test, baseline, error, improvement and 90% range coverage, each in plain words.
  - Headline: 12 models; 2 validated within scope (registry state); 7 of 14 held-out results beat their own baseline;
    the gain is proven (90% interval wholly above zero) for 5 of the 11 results that report an interval.
  - Improvement chart: each model's held-out error against its simplest baseline, as % lower error, with the 90%
    interval where one exists. Grouped by registry state; `process_model_v3` (not registered) and the MPX-1.0 Grand
    Bay check (external, not a validation) are kept in their own groups.
  - Models table: what each model predicts and how, the data used to train it, how it was tested, the held-out result
    (error, gain, interval, coverage), the verdict and the source file. A sortable full table and a CSV download are
    included.
  - Model by model: one card per model or outcome, with the error metrics and a breakdown chart by held-out basin,
    station set, outcome, horizon or oiling class.
  - The V6 ML/GP benchmark leaderboards as one improvement chart per task: 33 candidate models and 3 reference
    rows, against the existing model's form refitted inside each training fold.
- **Wording checked against the sources by an independent review.** Corrections applied before release:
  - `edge_loss_v1`: its deployed 0.90 coverage is in-sample by construction, so it is not shown as a held-out score.
    The gain interval (+6.5% to +10.4%) comes from the paired interval in `results/ml_benchmarks/edge_loss_leaderboard.csv`.
  - MPX-1.0 coverage of 1.00 reflects wide ranges, not good calibration, and "no change" is a weak baseline at Grand Bay.
  - `edge_loss_v2` pooled coverage is not a validation; its per-class range is 0.76–0.99.
  - Vegetation recovery is worse than its baseline under heavy oiling.
  - Mangrove leaves per shoot cover years 3–5 only, and root oil cover is rated "not usable" in its card.
- **Files:**
  - New: `src/shoreline_remediation/model_scorecard.py` (data layer), `src/shoreline_remediation/ui_model_overview.py`
    (view), `tests/test_model_scorecard.py` (18 tests).
  - Changed: `src/shoreline_remediation/ui_models.py` (new tab), `tests/test_ui_stage3.py` (5 Models tabs).
- **Not changed by the tab:** the registry, every model status and scope, `run_decision()`, frozen artifacts, the map points.
- **Registry wording (owner request, same day):** the HT-1.0 habitat scope now names the tidal-marsh map that defines
  the external marsh points ("ESI 10A in Louisiana; elsewhere a WorldCover edge cell at least half of whose land the
  Global tidal marshes 2020 map (v2.6) classes as tidal marsh"). The text changed in `models/registry.json` and
  `scripts/build_ht_card.py`. `models/hier_transfer_v1.json` was rebuilt: only the builder's hash changed. No
  state, gate or number changed.

## 2026-12-08: V6.1 map points rebuilt from the global tidal-marsh map (branch `model_v6.1`, owner request)

- **Rebuilt inventory** (`data/external/map_points_v6_1_tm/`; `scripts/build_map_points.py --habitat tidal_marsh`):
  - A point is marsh when the Global tidal marshes 2020 v2.6 map (Worthington et al., doi:10.5281/zenodo.8420753,
    CC BY 4.0) covers at least half of its cell's WorldCover land pixels. The rule was declared before values were seen.
  - 259 points (was 288), 146 of them marsh edge: Grand Bay 60, Guadalete 39, Ram Island 16, Wild Harbor 11,
    Ile Grande 13, Taean 7. Non-marsh points keep their WorldCover class and get no number.
  - Land/water inputs still come from WorldCover 2021 and the trend from Landsat 8. Every forecast outside Louisiana
    stays an extrapolation.
  - The map, point panel, legend credits and CSV download use the new inventory. The first (WorldCover-only) build
    and its checks stay in `data/external/map_points_v6_1*/` as the record.
- **Checks of the rebuilt inventory** (data-quality only; no point, input, forecast or grade changed by them):
  - NOAA C-CAP 2016 (`data/external/map_points_v6_1_tm_habitat/`): Grand Bay 59/60, Ram Island 8/16, Wild Harbor
    5/11. The first build had 59/60, 6/11 and 4/6.
  - Blind visual check of 60 new sample points (`data/external/map_points_v6_1_tm_imagecheck/`). The labels are AI
    visual interpretation by a fresh subagent that saw only the images, not expert review.
    - Marsh-edge points confirmed: 14/39 (first build 15/38).
    - By location: Grand Bay 7/7, Wild Harbor 3/7, Ram Island 2/7, Guadalete 2/6, Ile Grande 0/5, Taean 0/7.
    - Overall agreement: 25/54 = 0.46 (Wilson 95% 0.34–0.59).
  - Second NAIP trend for the rebuilt US points (`data/external/map_points_v6_1_tm_naip/`): 139 of 140 points;
    Spearman −0.07, median absolute difference 0.94 m/yr, same sign at 39%.
- **Habitat warnings:** the tidal-marsh map now defines the marsh points, so it no longer counts as a check. The
  warnings use the visual check and C-CAP:
  - "Habitat largely confirmed": Grand Bay.
  - "Habitat unreliable here": Guadalete, Ile Grande, Ram Island, Wild Harbor and Taean.
- **Reading:** the rebuild did not make the points look more like marsh edges. Outside Grand Bay the habitat stays
  unreliable, and at the two Massachusetts sites the checks are lower than for the first build. The samples are
  small, so these differences are within sampling noise.
- **Not changed:** MPX-1.0 (it uses its own units), registry states, scope tiers, `run_decision()` and frozen artifacts.
- **Code and tests:**
  - Scripts: `--inventory tidal_marsh` in `check_map_point_habitat.py`, `build_map_points_naip.py` and
    `build_map_point_image_check.py`.
  - Loaders: `atlas_points`, `atlas_naip` and `atlas_habitat` read the new folders.
  - Audit: the `display_inputs` audit role covers the new folders.
  - Catalogue: four new entries.
  - Tests: new `tests/test_map_points_tm.py`; updated map tests.

## 2026-12-08: V6.1 follow-up: map-point quality checks, habitat warnings and the MPX-1.0 external check (branch `model_v6.1`)

- **UI fixes** (`ui_atlas.py`, `atlas_points.py`):
  - The WorldCover (CC BY 4.0), Landsat and NAIP credits are defined once (`atlas_points.attribution`). They appear
    under the legend, in each point panel and in a `source_attribution` column of the CSV download.
  - Points with no number open Scenario Studio as a plain hypothetical, with no model reference.
  - Study labels no longer overlap, the forecast metrics fit the side panel, and the panel buttons are stacked.
  - These issues were found in a real headless-Chromium check of the running app.
- **Texas no-number cells** (`results/map_points_v6_1_qc/`): all 71 fail the predeclared NAIP-versus-Landsat
  land-share agreement check (median disagreement 0.52). This is not a bug, and the check is unchanged.
- **Habitat checks** (data-quality only; no point, input, forecast or grade changed):
  - NOAA C-CAP 2016 and JRC surface water (`data/external/map_points_v6_1_habitat/`): C-CAP confirms 69 of 77
    WorldCover marsh points at the US locations.
  - The global tidal-marsh map 2020 v2.6 (Worthington et al., Zenodo 8420753, CC BY 4.0; `zenodo.org` allowed by the
    owner) covers all six locations. It confirms the WorldCover marsh points at Grand Bay 46/60, Ram Island 9/11 and
    Wild Harbor 4/6. Outside the US the counts are Guadalete 12/60, Ile Grande 12/29 and Taean 1/11. The rule is a
    tidal-marsh majority of the cell's land pixels, declared before the values were seen.
  - A blind visual check of 59 sampled points (`data/external/map_points_v6_1_imagecheck/`), labelled by AI visual
    interpretation, not expert review:
    - WorldCover marsh edge confirmed at 14 of 20 US sample points, but 1 of 18 outside the US.
    - Overall agreement 31/55 (0.56; Wilson 95% 0.43–0.69).
  - A second 1 m NAIP trend at the US locations (`data/external/map_points_v6_1_naip/`) disagrees with the Landsat trend.
    Median absolute difference 0.99 m/yr; same sign at 48% of points. The trend input is therefore uncertain by about
    ±1 m/yr.
- **Habitat warnings** (`atlas_habitat.location_warning`). This is a declared display convention, applied to the lowest
  confirmation share among the visual check, C-CAP and the tidal-marsh map:
  - below 50%: "Habitat unreliable here" (Guadalete, Ile Grande, Taean);
  - below 80%: "Habitat partly confirmed" (Ram Island, Wild Harbor, and Grand Bay, whose tidal-marsh confirmation is
    46/60, so the tidal-marsh map moved it from "largely confirmed");
  - otherwise: "largely confirmed".

  Warnings appear in the point panel, the location table and the CSV download. Forecasts are still computed, and every one outside Louisiana stays an extrapolation.
- **MPX-1.0 external check:**
  - Protocol `docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md` was committed in `5f0cf58` before scoring. Results are in
    `docs/MAP_POINT_EXTERNAL_CHECK_RESULTS.md` and `results/map_point_external_check_v1/`.
  - Grand Bay (11 units, inputs from pre-window Landsat 5 only): `edge_loss_v1` MAE 0.751 and HT-1.0 rev. 2 0.843
    against no change 2.009 m/yr. Both pass the pre-registered rule, but both under-predict retreat, and the evidence is
    weak: one reserve, one window, correlated units.
  - Guadalete, Wild Harbor and Ram Island were not assessed: inputs failed the validity check, or there were too few
    units.
  - It is descriptive, not a promotion test. No registry, scope tier or decision path changed.
- **Independence audit:** new roles `display_inputs` (all map-point folders) and `external_check_inputs` (the MPX-1.0
  raw cache).
- **Environment:** the Sentinel-2 host `sentinel2l2a01.blob.core.windows.net` was added for the visual check.

## 2026-12-08: V6.1 comprehensive map, both retreat models at every marsh point, HT-1.0 in Scenario Studio (branch `model_v6.1`)

- **One comprehensive map** (`ui_atlas.py`, `ui_landing.render_comprehensive`). It merges the *Mapped Louisiana marsh*
  and *Study & benchmark locations* modes. The page now has two modes: *Comprehensive map* and *Any shoreline point
  (Scenario Studio)*.
  - Every location is drawn in its own colour, with a legend.
  - Study markers open their evidence panels, which keep the `intl_case` key.
  - A Louisiana cell keeps the place panel and the Run button into the Evidence Assessment.
  - A stored `world` mode value opens the comprehensive map.
  - `?page=studio` links are unchanged.
- **Points** (`atlas_points.py`):
  - Louisiana: 12,696 in-scope cells.
  - Texas: 350 TXY cells; 71 failed their input gate and get no number.
  - External: 288 derived points around Grand Bay, Guadalete, Ram Island, Wild Harbor, Ile Grande and Taean, built by
    `scripts/build_map_points.py` from ESA WorldCover 2021 (CC BY 4.0) and Landsat 8 (2013-2022). Only the 177
    herbaceous-wetland edge points count as salt marsh. Data and provenance: `data/external/map_points_v6_1/`, catalogue
    `DER-MAP-POINTS-V61`.
- **Forecasts** (`point_forecasts.py`): `edge_loss_v1` and HT-1.0 rev. 2 are shown side by side with no change (0 m/yr),
  each with a 90% interval, grade and reasons. A downloadable forecast table is provided per location.
  - Outside Louisiana, `edge_loss_v1` is graded as an extrapolation. New `STATUS_TEXT` keys: `texas_cell`,
    `external_point`.
  - HT-1.0 uses the Louisiana basin or Texas site term where one exists, else an uncalibrated prior.
  - Non-marsh points and invalid inputs get no number.
- **HT-1.0 model card** (`models/hier_transfer_v1.json`, `scripts/build_ht_card.py`). It is registered as **card only,
  experimental**. Gates HT-R6 (readiness) and HT-T2 (blind test) are not passed. It is not used by `run_decision()`, and
  the protocol is not frozen. The registry now has 2 validated and 9 experimental entries.
- **Independence audit** (`validation/intl_independence_audit.py`): a new `display_inputs` role covers
  `data/external/map_points_v6_1/` (and its Git-ignored raw cache). Those files tag satellite-derived points with a study
  location id. They hold no case outcome and feed no model fit. The test now asserts that they never take a training
  role.
- **Scenario Studio:** a new "Reference retreat rate" choice: HT-1.0 (the default when inputs exist), `edge_loss_v1`, or
  the starter/own value.
  - Inputs come from the nearest map point within 200 m (*Derived*), or the user types them (*User assumption*).
  - The chosen forecast becomes the reference input, with origin `derived` and a `citation` evidence reference
    (`QuickRequest.model_reference`). A user value wins.
- **Tests:** new `tests/test_comprehensive_map.py`. UI tests are updated for the two-mode page, and the HT-1.0
  registration test is updated for the card-only entry.

## 2026-12-08: HT-1.0 development stopped at revision 2 (owner decision; branch `model_v6`)

- HT-1.0 is recorded as **not ready**: revision 2 ties with no change on Texas Tier 1 (skill -0.007) and the readiness
  gate is not met. Not frozen, not registered, not wired into `run_decision()` or the dashboard. The Tier 2 test data
  (Texas NAIP after 2018) stay unspent. Recorded at the top of the protocol and in section 10.

## 2026-12-08: HT-1.0 revision 3 (wind-weighted fetch and lidar elevation) tested and not adopted (branch `model_v6`)

- **New source data (owner request).** `scripts/ht_rev3_covariates.py` downloads and derives, for every in-scope edge cell,
  a wind-weighted 16-direction fetch and a within-site relative lidar elevation. All inputs predate each cutoff:
  - NAIP land maps from 2010 (Louisiana) and 2012 (Texas).
  - NOAA CO-OPS hourly wind, Grand Isle 2005-2009 and Eagle Point 2006-2011.
  - Louisiana Statewide Lidar (about 2000, LSU Atlas).
  - USGS 3DEP Galveston 2006 lidar.

  Derived files are in `data/external/ht_rev3/` (`SOURCE.md`, catalogue `DER-HT-REV3`); raw files are in the Git-ignored
  `data/raw/ht_rev3/`. The rebuilt land maps reproduce the stored mean fetch exactly. Elevation covers 77% of Barataria,
  16% of Breton, 9% of Terrebonne and 95% of Texas cells.
- **Pre-registered evaluation** (`validation/hier_transfer_rev3.py`; protocol section 10, written before fitting).
  - Not adopted: candidate `C3` beat revision 2 in 1 of 3 Louisiana basins, where the rule needed 2. All differences
    were under 0.01 m/yr.
  - Tier 1 (diagnostic): `C3` MAE 1.907 vs no change 1.893 (skill -0.008).
  - Revision 2 stays the specification. The readiness gate is still not met, and the Tier 2 data stay unspent.
- **Tests.** 5 new tests in `tests/test_hier_transfer.py` (27): the compass convention of the fetch rays, the
  hydro-flattening filter, the covariate merge, file checksums with fetch reproduction, and the recorded outcome against
  the rule.

## 2026-12-08: HT-1.0 owner decisions: median-bias pass rule, Tier 2 data kept unspent (branch `model_v6`)

- **Pass rule.** Section 5 rule 3 of the protocol is now |median signed error| <= 0.25 m/yr; the mean signed error is
  still reported. The outcome is skewed (Texas Tier 1: median 0, mean -0.94 m/yr), so under the mean-error rule even no
  change failed (+0.94). `hier_transfer.metrics` gains `median_bias`. In Tier 1, revision 2 has a median bias of +0.03
  and a mean bias of +0.93.
- **Tier 2 data stay unspent.** The readiness gate is not met (skill against no change -0.007), and the owner gives no
  override. No Texas imagery after 2018 is requested or opened. Recorded in protocol section 9.
- **Next revision checked.** The only further pre-cutoff input present for both regions, the cell's starting land
  share, was not adopted. Its rank correlation with the rate is -0.09 in Louisiana and +0.29 in Texas, so a slope shared
  from Louisiana cannot carry it, and the Texas pattern is also what classification noise would produce. This is
  recorded in protocol section 10. Elevation and directional wave exposure need new source data for both regions and an
  owner rights ruling.
- **Tests.** `tests/test_hier_transfer.py` now has 22 tests.

## 2026-12-08: Typed-site oiling fix; HT-1.0 model revision 2 and a freeze readiness gate (branch `model_v6`)

- **Fix: typed-site oiling.** A typed site on the Assessment page showed two oiling controls: the place form's and a
  second one in the scenario form. The run used only the first, so changing the second did nothing.
  - The scenario form now shows the class entered under Place, read-only, so there is one control.
  - `site_view.scenario_form` gains `oiling_from_place`.
  - `site_view.marsh_run_request` uses the scenario's oiling class for a typed place if a caller passes a different one,
    and recomputes the flags.
  - Two regression tests are in `tests/test_outside_scope_forecast.py`.
- **HT-1.0 revision 2** (`hier_transfer.py`, development only):
  - A local structure weight `gamma` in [0, 1] is chosen on the target site's own calibration cells, so a site where the
    Louisiana physics has no skill falls back towards its own median rate.
  - The shrinkage target is now prior-implied.
  - `trend` is the Landsat pre-period rate in every tier; Tier 2 previously planned a NAIP trend, which would have changed
    the feature between calibration and test.
  - Tier 0 is unchanged in effect (gamma 0.8 to 1.0 in the Louisiana basins).
  - Tier 1, Texas 2012-2018, block cross-fitted (diagnostic), against no change at 1.946:
    - revision 1: MAE 2.039, skill -0.048;
    - revision 2: MAE 1.960, skill -0.007 (90% block interval -0.011 to -0.004), with gamma 0 to 0.2 by fold.
  - Still not better than no change.
- **Freeze readiness gate** (protocol section 6, rule 6): the freeze requires Tier 1 point skill above 0 against no change
  and against the local trend, or a recorded owner override.
  - `scripts/freeze_hier_transfer.py` enforces it, together with the code and input digests and the owner decisions. It
    refuses a second freeze and reads no test-period file.
  - `hier_transfer.verify_freeze()` is the first call of any Tier 2 scorer.
  - Revision 2 does **not** meet the gate, so HT-1.0 is not frozen and the Texas 2020/2022 test data stay unspent.
- **Protocol:**
  - section 3 updated for revision 2;
  - section 9 gains a recommended bias-criterion change (the mean signed error fails even no change on this skewed
    outcome) and the conditions for a further revision;
  - new section 10 revision log of the Tier 1 results seen before each change.
- **Tests.** `tests/test_hier_transfer.py` now has 21 tests:
  - structure weight;
  - shrinkage target;
  - readiness;
  - the freeze script refusing, freezing with an override, and detecting change.

## 2026-12-08: HT-1.0 shared-physics model built for development; protocol test hierarchy tiered (branch `model_v6`)

- **New model code, development only.** `src/shoreline_remediation/hier_transfer.py` (`hier_transfer_v1`):
  `rate = a_site + b1*log(fetch + c) + b2*water_1km + b3*water_250m + lambda*trend`.
  - Shared slopes and `lambda` (bounded to [0, 1]) are fitted once on the 12,696 Louisiana in-scope cells by median (L1)
    regression with one intercept per basin.
  - The site term is calibrated only from the target site's own past cells and shrunk towards the Louisiana mean.
  - 90% split-conformal interval from block cross-fitted calibration residuals.
  - `assert_no_test_outcomes` refuses any 2019-or-later outcome column.
  - Not registered, not in `models/`, not used by `run_decision()`, Scenario Studio or the dashboard.
- **Development run.** `python validation/hier_transfer_dev.py` writes `results/hier_transfer_v1/`
  (`model_development.json`, `lobo_diagnostic.csv`, `texas_calibration_diagnostic.csv`, `summary.txt`), with code and
  input digests. Diagnostics, not tests:
  - Tier 0, Louisiana leave-one-basin-out, calibrated cell MAE (m/yr), against `edge_loss_v1` held-out:
    - Barataria 1.295 against 1.307;
    - Breton 1.315 against 1.369;
    - Terrebonne 1.098 against 1.224.
  - Tier 1, Texas 2012-2018 (already opened in TXY-3.0), block cross-fitted MAE (m/yr):
    - HT-1.0: 2.039;
    - `edge_loss_v1`: 2.129;
    - no change: 1.946.
    HT-1.0 is still **worse than no change** (skill -0.048, 90% block interval -0.088 to -0.016) and has a bias of
    +0.75 m/yr. Interval coverage is 0.90.
- **Protocol.** `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` now separates three tiers:
  - Tier 0, development;
  - Tier 1, calibration on opened data;
  - Tier 2, a frozen blind test on 2018 to 2020/2022, still not authorised.
  The freeze records the code digest. Tier 1 results may not choose the scored variant. Neither Tier 0 nor Tier 1 can
  promote the model. The fit method is revised to match the code: L1 QuantReg with a shrunk site term, replacing REML
  MixedLM. The Tier 2 data definitions (2018 inputs, 2012-2018 trend) are spelled out.
- **Tests.** New `tests/test_hier_transfer.py` (12 tests). On synthetic data:
  - slopes and `lambda` are recovered, and `lambda` is clipped to its bounds;
  - the site term shrinks towards the Louisiana mean;
  - the finite-sample conformal ranks are correct;
  - intervals cover about 90%;
  - the leakage guard works.
  On the real data:
  - the real frames are checked;
  - the result files match the current code;
  - the model is not wired into the decision path.
- **Fix found by the tests.** The conformal rank used `floor((n+1)*0.05)`. In floating point, `(1-0.9)/2` is just under
  0.05, which could pick one rank too low; a small tolerance now guards the floor and the ceiling.

## 2026-12-08: Forecasts outside the training range are shown, labelled, instead of declined (owner decision; branch `model_v6`)

- **Behaviour change.** The edge-loss forecast (`edge_loss_v1`), the composer natural-recovery reference, the recovery view
  and the Bay Jimmy trajectories are now computed for every salt-marsh site whose four inputs are present and valid,
  whatever its scope status:
  - Previously they were declined for cells outside the training set. About 11,000 mapped cells are affected:
    `not_edge_2010` (8,575), `image_quality` (about 2,070) and `measurement_disagreement` (406).
  - Typed places get the same treatment when the user enters the four inputs.
  - Cells without inputs (river delta, no pre-spill trend, not salt marsh) and habitats no model represents still get no
    number.
  - Missing or physically impossible inputs (shares outside 0 to 1, negative fetch, non-finite) block the calculation.
- **Labelling.** Every such value carries `scope` (`outside training range` or `new region`), its reasons,
  `outside_validated_scope`, `evidence_state: experimental (extrapolation outside the validated scope)` and
  `site_evidence.OUTSIDE_SCOPE_FORECAST_NOTE`. The report lists them under the new abstention kind
  `extrapolated_forecast`. The site view, comparison detail, recovery view and trajectories show a warning instead of a
  refusal.
- **Grade fix.** `ui_evidence.reference_grade` no longer shows a value from a validated model as "validated" when its
  scope is not `in range`; it is capped at experimental. This was also wrong before for in-scope cells whose inputs fell
  outside the training range or region.
- **Unchanged:**
  - scope tiers and recommendation categories (an out-of-scope site stays `experimental` and cannot reach
    "recommended" through its forecast);
  - the model arithmetic (`models/p5_edge_loss_v1.json`);
  - `run_decision()` outputs for validated-scope cells;
  - the registry and frozen artifacts.
- **API.** `site_evidence.Flags` gains `forecastable` and `validated_scope`; `site_evidence.input_problems`;
  `STATUS_TEXT["user_entered"]`; `recovery_view.forecast_flags`. The typed-site form has an optional "Enter the four
  edge-loss model inputs" toggle; nothing is pre-filled.
- **Tests.** New `tests/test_outside_scope_forecast.py`. `tests/test_recovery_view.py` and
  `tests/test_recovery_trajectories.py` were updated deliberately: they asserted the refusal the owner removed.
- **Draft protocol.** [`docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md`](docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md)
  (HT-1.0) is a draft, not frozen, for a shared-physics model calibrated on each site's past and tested on its future.

## 2026-12-08: Reproducibility fixes, external-run tests and documentation reconciliation (branch `model_v6`)

No model status, gate, registry entry or frozen artifact changed. Validated set still `edge_loss_v1` and `pah_decline_v1`
(DWH scope); 2 validated and 8 experimental registry entries.

- **Fold assignment pinned (`ml_benchmark.grouped_folds`).** scikit-learn 1.9 changed the tie order of unshuffled
  `GroupKFold` (groups of equal size are now taken in a different order), which moved stations between folds and changed
  ML-T2 scores (`Quantile_L1` MAE 0.6942 against the committed 0.7039; `B_emp_fold` cross-conformal coverage 0.892 against
  0.908). `grouped_folds` now implements the earlier greedy rule itself, and reproduces every committed V6/V6.1 number
  under any scikit-learn version. Inner-CV and `ConvexStack` selection compare scores rounded to 12 decimals so that
  floating-point noise cannot flip a tie (`TIE_DECIMALS`). New test pins the fold assignment.
- **Phase C coupling check (`validation/coupling_check.py`).** Plots whose held-out errors differ by less than `1e-9`
  m/yr are now counted as tied (`plots_tied`) instead of better or worse. In `results/ml_benchmarks/coupling_check.json`
  only these counts changed (primary `M1g` vs `M0g`: 7 better, 11 worse, 10 tied; no MAE, bias or verdict changed);
  the test compares floats at relative tolerance `1e-9`. The gate is still **FAIL**.
- **Data catalogue.** `scripts/build_catalogue.py` now covers the files added in `4c13d75` (`DER-TXY-MARSH`,
  `QUAL-PHASE1-NOTES`); 226 files catalogued, none uncatalogued.
- **Line endings.** `.gitattributes` checks out `data/external/txy_marsh_v2/` with CRLF on every platform, because its
  `SHA256SUMS.txt` and the TXY-3.0 cohort digest were taken from CRLF bytes; all 11 checksums and the cohort digest now
  verify on Linux.
- **External open-data runs V1-V3 (`4c13d75`).** New `tests/test_external_open_data.py` checks every freeze record and
  independently recomputes the TXY-3.0 scores. New index
  [`reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md`](reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md) maps runs to report
  files (the file names are one behind the run numbers), states the results and lists the disclosed process incidents.
  TXY-3.0: `edge_loss_v1` is worse than no change on Texas marsh (2012-2018 MAE 2.129 against 1.946 m/yr; skill -0.094,
  90% interval -0.149 to -0.057); scope stays DWH. CHEM-3.0: one scoreable EVTHD station, not evidence of transfer;
  EVTHD stays closed for validation and fitting.
- **Docs.** `CLAUDE.md`/`AGENTS.md`, `docs/ROADMAP_STATUS.md`, `docs/V6_IMPLEMENTATION_HANDOFF.md`,
  `docs/V6_ML_AND_PROCESS_FINDINGS.md` and the Scenario Studio docs now record that the multi-point editor UI was removed
  in `80e09ac` (the package and CLI replay remain) and the external-run results.

## 2026-12-04: Scenario Studio workspace editor UI removed (branch `model_v6`)

- The multi-point "Workspace editor (multi-point, advanced)" view is removed from the dashboard. Scenario Studio now
  renders only the click-anywhere quick view (`ui_scenario_quick.render_quick`), with its screening, up to three treatment
  options against the reference, assumption bands and drivers, editable starter assumptions, three-outcome view and
  HTML/JSON/CSV downloads unchanged.
- `ui_scenario_studio.py`: mode switch, editor panels, callbacks and session state removed; keeps `render_studio`, the
  header, hypothetical-scenario banner, the "Open Evidence Assessment" button and the shared `STATUS_LABELS`,
  `PARAM_TEXT` and `_axis_title`.
- `ui_scenario_quick.py`: "Open in the workspace editor" button and `on_mode` parameter removed.
- `ui_scenario_bundle.py`: editor-only builder and `editor_panel` removed. `ui_intl_cases.py`: `studio_action` and the
  "Open in Scenario Studio workspace" buttons removed; Bay Jimmy and screening actions kept. `dashboard.py`: `STUDIO_MODE`
  keep-alive removed. `?page=studio` and `qlat`/`qlon`/`qshore` links still open the quick view.
- Unchanged: the `scenario_studio/` package and its CLI replay, `decision_pipeline.py`, the Evidence Assessment flow,
  `results/` and `models/registry.json`.
- Tests: editor UI tests removed from `tests/test_scenario_studio_ui.py`, `tests/test_scenario_bundle.py` and
  `tests/test_v54_shell.py`; new checks that the studio has no editor switch or hand-off, that `?page=studio` opens the
  quick view, and that no study location offers the removed hand-off (`tests/test_intl_explorer.py`).

## 2026-12-04: V6.1 refinement study (diagnostic; one experimental card registered; branch `model_v6`)

- Pre-specified in `docs/V6_1_REFINEMENT_PROTOCOL.md` before any score. Run by `validation/v6_1_refinement_experiments.py`,
  which writes only to `results/v6_1_refinements/`. Results are in `docs/V6_1_REFINEMENT_RESULTS.md`; 30/30 reproduction
  checks passed.
- **A `P_v4_class_geometry`:** H_A passes (moderate MAE 0.8986 -> 0.8472, bias -0.160 -> -0.027) but gate (a) fails
  (0.7708 vs `B_emp_fold` 0.7635), giving `bottleneck_reduced_fails_gates`. The bottleneck is band width, not retreat.
- **B `Stack_LOTBO_9`:** H_B supported (linear L1 chosen in 3/3 folds; MAE 1.2455 vs block-CV 1.2556), but the Session 5
  verdict is unchanged (`point_gain_fails_gates`).
- **C `HGBR_L1_Mono_ClassMean`:** passes gates (a)-(d) (MAE 0.6834, 5/5 folds, heavy bias -0.100 -> +0.025), giving
  `candidate_for_owner_promotion_review`. The study run itself did not modify `models/registry.json`.
- **Owner decisions after review:**
  - C is registered as the **experimental** card `models/pah_hgbr_l1_mono_v1.json`, listed under `cards_without_adapter` in the registry.
    - Complete governance.
    - Gates (a)–(d) passed. A promotion-blocking `independent-spill-or-prospective-holdout` gate is not passed.
    - Counts: 2 validated, 8 experimental.
    - Not validated, and not wired into `run_decision()` or Scenario Studio.
    - The count tests were updated deliberately.
  - Models page, "V6 process & ML benchmark" tab: new "V6.1 Refinements" section.
  - The shared wider `coverage -> band` process follow-up is deferred to the backlog.
- Tests: `tests/test_v6_1_refinements.py` (anti-leakage, exact reduction, LOTBO folds and output guards).

## 2026-12-04: Platform V6 Session 7 three-outcome view and coupling check (branch `model_v6`)

- **Three outcomes side by side** (`scenario_studio/bundle.py`, `shoreline-scenario-bundle/1`; export record
  `shoreline-scenario-outcomes/1`). This is a derived view of an ordinary `shoreline-scenario-workspace/1` workspace, with
  no schema, input or identity change.
  - Shoreline retreat (m), total vegetation cover (%) and soil contaminant concentration (stated analyte, matrix, depth,
    basis and unit) are shown for each point and intervention arm in a status table, three panels on one time axis and a
    checkpoint table.
  - A consolidated ledger lists every input's provenance and each arm's screening annotation.
  - The quick view and the workspace editor both show it. The editor adds an "Add one schedule for all three outcomes"
    builder that writes ordinary, editable scenarios.
- **Strict independence.** Each (point, arm, outcome) cell has its own status. A missing, non-applicable (for example,
  cover on a sand beach), out-of-domain or invalid outcome never blocks or fills in another, and nothing is interpolated or
  extrapolated.
- **Exports and replay.** The view exports `outcomes.json`, `outcomes.csv` and `outcomes.html`.
  - `python -m src.shoreline_remediation.scenario_studio run` writes them, and `verify` checks them, only for workspaces
    with at least two of the three outcomes.
  - Single-outcome run folders and every existing workspace and calculation hash are unchanged.
- **Phase C coupling check** (`validation/coupling_check.py`, `results/ml_benchmarks/coupling_*`).
  - Pre-period vegetation cover did not improve held-out Bay Jimmy marsh-edge retreat prediction: leave-one-plot-out MAE
    0.827 vs 0.816 m/yr for exposure and baseline only, on 28 plots.
  - Retreat export did not improve soil PAH prediction: `P_v3b_erosion` 0.8039 vs `P_v3a_obs` 0.7995.
  - Gate **FAIL**, so the outcomes stay uncoupled.
- **Unchanged.** `run_decision()` and `models/registry.json` are unchanged, and no V6 ML/GP or `process_model_v3` model is
  wired into Scenario Studio.
- **Tests:** `tests/test_scenario_bundle.py` (21) and `tests/test_coupling_check.py` (6).

## 2026-12-03 to 2026-12-04: Platform V6 Sessions 1–6 (branch `model_v6`)

- **Sessions 1–2** (`f5d2a6a`, `77641f5`): one **Map & Studio** page with `?page=studio` compatibility, provenance badges,
  an identical-starter banner, a workspace curve-shape selector and Evidence Assessment screening (exclusion/harm)
  annotations.
- **Session 3** (`7353a5d`): Bay Jimmy (Zengel 2015/2022) plot-group observation adapter, `OR&R 42` paired
  treatment-record schema and data-readiness matrix.
- **Session 4** (`3ff8f41`): `process_model_v3` erosion, burial and depth-operator ablations with a leak-free F5 retest.
  Gate **FAIL**; the model stays experimental.
- **Session 5** (`bdfefcf`): marsh-edge loss ML/GP benchmark (`ML-T1`) and sand-beach diagnostic (`ML-T3`). No promotion.
- **Session 6** (`a4614d0`): soil-PAH exact-GP and process-hybrid benchmark (`ML-T2`) and the `Models` page V6 tab. No
  promotion.
- **Fix** (`32f0bb8`): the frozen IV-2.0 protocol keeps its LF bytes on Windows checkouts (`.gitattributes` `-text`).
- See [docs/V6_ML_AND_PROCESS_FINDINGS.md](docs/V6_ML_AND_PROCESS_FINDINGS.md).

## 2026-11-28: Scenario Studio S8.2 recovery-shaped curves

- New equation versions:
  - `retreat_decaying_excess/1`: fast early retreat that slows to a long-run rate;
  - `cover_logistic_recovery/1`: cover recovers along a logistic curve towards a target, and an intervention changes the
    recovery rate.

  Both are added after the existing versions, so existing workspaces and identities are unchanged.
- The quick view defaults to these shapes, with a per-process **Curve shape** selector and starter set `quick-starter/2`.
  They are assumed shapes, not fitted or validated recovery models.
- Tests: 15 new builder tests (hand calculations, zero-excess equivalence, bounds, the domain error, cadence independence,
  CLI replay) and 1 AppTest. Browser-checked at 1440×900 and 390×844.

## 2026-11-28: Scenario Studio S8.1 quick-view improvements

- **Assumption-range bands and a "what drives this" table.** Inputs are moved one at a time; perturbations that fail are
  listed. They are labelled as ranges, not prediction intervals.
- **Treatment comparison.** Choose up to three techniques from the screening's option list. Each is drawn as a line with
  its own assumed effect and the same reference, with its screening status shown as an annotation. Excluded techniques
  show their exclusion.
- **Editable intervention timing, a one-page HTML summary and a shareable link** (point and shoreline type).
- Tests: 15 more builder tests and 3 more AppTests. Browser-checked at 1440×900 and 390×844, 14 of 14 checks each. The
  browser check found that the range bands were not drawn (a shared colour encoding on the band layer); they are now
  drawn as one coloured layer per line.

## 2026-11-28: Scenario Studio S8 quick view (click any point)

- The new default view of Scenario Studio is **Quick scenario: click the map**. Click anywhere on Earth (or type a
  coordinate), choose the shoreline type, and see two outputs at that point:
  - the Evidence Assessment's **habitat-level screening** (the same `run_decision` result and results view as the
    Assessment page, labelled not location-specific);
  - **three hypothetical trajectories**: shoreline retreat, vegetation cover (vegetated shores only) and soil
    contaminant concentration.
- `scenario_studio/quick.py` builds an ordinary workspace from labelled illustrative starter assumptions
  (`quick-starter/1`, origin `user_assumption`, never measurements or site values). There are no retreat-rate starters
  on rocky shores. Every value can be edited; open the result in the workspace editor or replay it with the CLI.
- `ui_click_map.py`: a Components v2 click-anywhere map (OpenStreetMap tiles, darkened). pydeck cannot report empty-map
  clicks, and Carto raster tiles now require a key. It has keyboard support, and typed coordinates are an alternative.
- `ui_scenario_studio._chart` gained `markers=False` for monthly lines. The workspace editor is unchanged.
- Tests: `tests/test_scenario_quick.py` (41 tests) and 5 quick-view AppTests. The existing page tests now select the
  workspace view first. Browser-checked at 1440×900 and 390×844 (29 of 29 checks each).

## 2026-11-27: Scenario Studio S7 command-line replay, run folders and verification

- `python -m src.shoreline_remediation.scenario_studio` with `validate`, `run` and `verify` (`scenario_studio/__main__.py`).
  Documented exit codes: 0, 1 failed, 2 invalid or over limits, 3 incomplete, 4 output exists, 5 verification mismatch.
  The CLI imports no Streamlit, dashboard or assessment module and needs no network.
- `scenario_studio/replay.py`:
  - one evaluation and artifact builder shared by the page and the CLI;
  - the run-folder contract `shoreline-scenario-run/1` (running → completed/failed manifest, digests, versions, code
    and dependency identity, requested versus completed work, artifact checksums);
  - verification against downloaded files with no tolerance. Only listed runtime fields and the delimited report
    runtime block may differ, and the source recheck is reported separately.
- **Integration fixes:**
  - unevaluated ranges no longer drop out of the sensitivity table;
  - explicit event-state checks in comparison alignment;
  - keyed weighted means;
  - the report bundle is evaluated from the snapshot, fixing a stale sensitivity identity found in the browser;
  - expanders no longer collapse while in use (start/import, add a point, evidence, result check);
  - a text status summary for scenarios that are not calculated;
  - scrollable report tables at 390 px;
  - explicit "not screened" wording for assumed interventions.
- The consolidated S3-S6 browser journey was run at 1440×900 and 390×844. The actual browser downloads were replayed by
  the CLI and verified as matching. Evidence Assessment's journey and report download are unchanged.

## 2026-11-27: Scenario Studio S6 sensitivity, comparisons, weighted summaries and report

- New optional analysis document `shoreline-scenario-analysis/1` (`scenario_studio/analysis.py`), separate from the
  workspace. It holds sensitivity ranges, comparisons and weighted summaries, with its own identity
  (`scenario-analysis-identity/1`) and export (`shoreline-scenario-analysis-export/1`). The workspace schema, input
  identities and calculation IDs are unchanged, and S1-S5 files import with an empty analysis.
- `scenario_studio/sensitivity.py`: "One-input-at-a-time scenario sensitivity."
  - Explicit user bounds only; nothing is defaulted.
  - Each bound is evaluated through the unchanged runner and domain checks.
  - Every perturbation gets a status and nothing is clipped or dropped; failures mark the analysis INCOMPLETE.
  - Bounds equal to the central value reuse the central result.
  - Records the exact changed field, signed changes and evaluated min/max.
  - Unranked incomplete inputs, envelopes labelled as spanning the evaluated perturbations, and workload limits shown
    before running.
  - JSON/CSV exports and a replay check.
- `scenario_studio/compare.py`:
  - **Comparisons:** same endpoint, equation and unit only; chemistry also needs the same analyte, matrix, depth and
    basis. Shared dates only, with event pre/post order kept. Cross-point absolute retreat is refused.
  - **Weighted summaries:** explicit weights, basis and normalisation. A missing positive-weight point withholds the
    summary unless the available case is chosen and disclosed. Summary sensitivity is computed per evaluated run.
- `scenario_studio/report.py`: standalone, escaped HTML report of the calculated snapshot, with identities, inputs and
  origins, central results, sensitivity runs, comparisons, weights, source recheck, runtime provenance and limitations.
- Page: an optional "Sensitivity, comparisons and summaries" section with keyed expanders.
  - Stale-result invalidation by sensitivity identity, and a frozen report snapshot.
  - Analysis import and export.
  - Numbers-first tables for 390 px.
- No probability, confidence or prediction interval, treatment ranking or validation claim is introduced.

## 2026-11-27: Scenario Studio S5 vegetation cover and soil concentration

- Added two hypothetical equations:
  - `cover_temporary_change/1` (`scenario_studio/cover.py`, reusing `projections.cover.difference`): a constant
    reference plus a temporary percentage-point change. It keeps cover within 0-100 % at every event boundary, never
    clips, and reports violations with the new status `domain_error`.
  - `concentration_first_order/1` (`scenario_studio/concentration.py`, new because `projections.pah` uses a different
    reduction convention): first-order decline of the excess above an explicit background, or explicit no decay, with an
    instantaneous reduction of the excess on an event date. The event date gets pre- and post-event rows.
- Chemistry scenarios require analyte, matrix, depth interval and unit, mass basis, concentration unit and decay choice.
  No unit, basis or analyte conversion is done; changing the unit clears the values.
- Contract additions are backward compatible and written only when present: `endpoint_metadata`,
  `intervention.peak_date`, and an empty `end_date` for instantaneous events. Parameter domains are enforced. S1-S4
  documents, identities and retreat calculation IDs are unchanged (a pre-S5 calculation ID is reproduced in a test).
- The runner dispatches by equation, with a runner version per equation. Each scenario gets one status, and endpoints
  never read each other.
- Page:
  - endpoint chooser and endpoint switch, which carries no values across;
  - endpoint-specific inputs, chemistry metadata form and intervention dates;
  - results tables grouped by endpoint and unit, endpoint-specific chart axes and a vertical concentration step;
  - Grand Bay rate evidence offered only for retreat;
  - scenario-level widget revisions.
- Docs: the Grand Bay 100 m on-site threshold is documented as an operational matching convention, not a validated
  transfer threshold. The Bay Jimmy observation adapter and the Evidence Assessment annotations remain deferred.
- Tests: 37 endpoint tests and 7 AppTest page tests. Three tests that used vegetation as the example of a planned
  endpoint now use `soil_tpah`. Real-browser journeys ran at 1440×900 and 390×844, plus the S3 regression. No model
  status, result or frozen artifact changed.

## 2026-11-27: Scenario Studio S4 optional evidence and adoption

- Added `scenario_studio/evidence.py`, read-only adapters with no Streamlit:
  - **Grand Bay:** 996 GB-1.0 rule-C local-rate records, one per site, cutoff and target, never flattened or
    preselected. Also 155 transect anchors converted from UTM 16N, matching `pyproj` to under 1 mm. Integrity is
    checked through `benchmark_evidence` and the record's counts.
  - **Context only:** Guadalete (GV-1.0 map-edition stability is never a rate) and the international cases.
  - **Custom locations:** no adapter.
- Compatibility checks hard-block endpoint, unit, sign and metadata mismatches. Temporal, spatial, habitat and location
  mismatches need an explicit transfer assumption, recorded with the value.
- Added editor operations: preview, `adopt_rate`, `adopt_coordinates`, re-verification and study-location workspaces.
  An adopted value stays an assumption. Editing it makes it `user_assumption`, with the record kept as context. A moved
  point becomes user-placed again. Nothing updates automatically when a source changes.
- Additive contract extension: an optional `adoption` record on inputs and coordinate provenance, written only when
  present. S1-S3 identities are unchanged.
- The page gained a "Study location" start option and an "Evidence (optional)" section.
- Browser-found defect fixed: widget keys now carry a revision, so programmatic changes cannot be overwritten by stale
  browser values. Map-click selection was verified in a real browser.
- Tests: 32 evidence tests and 5 AppTest page tests added. S4 journeys plus S3 regression journeys were run in headless
  Chromium at 1440×900 and 390×844. Frozen artifacts, protocols, registry states and projection behaviour are
  unchanged. No model status changed.

## 2026-11-27: Scenario Studio S3 page

- Added the **Scenario Studio** page (navigation "Scenario Studio", page id `studio`, `ui_scenario_studio.py`). It
  offers:
  - a labelled Grand Bay demonstration, a custom location or a workspace import;
  - points added by coordinates and selected in the list or on the map, which can be renamed, moved and removed
    (removal also drops their scenario inputs);
  - per-point assumptions with origins and "not entered" reasons;
  - scenario variants and one assumed intervention per scenario;
  - per-scenario statuses, a point-level end-of-horizon table with no totals, and a trajectory chart;
  - workspace, results CSV, manifest and snapshot downloads, plus an in-app replay check.
- Added `scenario_studio/editor.py`, which keeps all edits pure with no Streamlit, and the additive
  `retreat.run_csv_text` and `retreat.compare_record`.
- Added 14 editor tests and 14 AppTest page tests. `tests/test_ui_stage3.py` and `tests/test_v54_shell.py` now expect
  the added page; no existing page id or label changed. Full suite: 1,402 passed, 0 failed, 2 skipped.
- Browser-checked in headless Chromium at 1440×900 and 390×844: a 13-step journey including download, import,
  recalculation, identical CSV and a matching replay check.
- The calculation never calls the Evidence Assessment pathway. Evidence Assessment recommendations are unchanged against
  the frozen decision baseline. No model status or result changed.

## 2026-11-27: Scenario Studio S2 multi-point retreat calculation

- Added `scenario_studio/retreat.py`. It calculates the user-defined no-intervention reference and one assumed
  intervention for every point of a scenario under `retreat_piecewise_rate/1`.
  - It reuses the unchanged `projections.projection` kernels and calendar decimal-year time.
  - It runs per scenario and gives each scenario one status: `calculated`, `missing_inputs`,
    `endpoint_not_implemented`, `unknown_scenario` or `calculation_error`.
  - A scenario that is not calculated returns no rows.
  - Row ordering is deterministic, rows carry the hypothetical label, and the calculation identity is
    kept separate from runtime provenance.
- Added additive `workspace.scenario_input_sha256()`, 30 hand-calculated tests and the S2 section of
  `docs/SCENARIO_STUDIO_WORKSPACE.md`.
- Python API only: no Scenario Studio screen, CLI or saved run (S3+). Projections, v1/v2 identities and Evidence
  Assessment are unchanged. No model status or result changed.

## 2026-11-27: Scenario Studio S1 workspace contract

- Added `src/shoreline_remediation/scenario_studio/` with the versioned workspace contract
  `shoreline-scenario-workspace/1`: locations, stable point IDs, explicit input origins,
  scenarios with a user-defined no-intervention reference and one assumed intervention,
  optional evidence references, validation, deterministic serialisation, safe import with
  limits, input identity separate from runtime provenance, and per-scenario readiness.
- Added labelled demonstration fixtures (`examples/scenario_studio/`), 64 focused tests and
  `docs/SCENARIO_STUDIO_WORKSPACE.md`.
- Contract only: no hypothetical calculation, runner or UI (S2-S3). The research projection
  package, its v1/v2 specs, run IDs and code hash are unchanged. No model status or result changed.

## 2026-11-27: Scenario-first product direction and implementation roadmap

- Updated AGENTS.md and CLAUDE.md to make planned Scenario Studio the primary workflow,
  retaining Evidence Assessment and its scientific boundaries.
- Added a staged multi-location, multi-point roadmap and implementation handoff, including
  versioned contracts, reusable equations, optional evidence, replay and acceptance gates.
- Linked current summaries and the historical architecture/roadmap to the new direction.
- Documentation only: no application behavior, model status, source data, frozen protocol
  or benchmark result changed. Application stages S1-S7 are not started.


Current platform work is on `model_v5_5`; V5.1 dashboard entries below describe historical state. Earlier historical entries were made on `model_v4` or `process-model-audit` relative to `main` (commit 4b0c118). Newest first.
Each entry gives what changed, why, where it lives, the result, and its status. Statuses follow
`docs/ROADMAP.md`: Completed means validated and documented, not just coded. Decisions are numbered as in
the decision register in `docs/ROADMAP.md`.

How to reproduce the analyses: `pip install -r requirements-analysis.txt`, then the commands listed per entry.
Raw SCAT shapefiles come from `scripts/download_scat.sh`; imagery is read on demand from Microsoft Planetary
Computer (no account needed).

---

## 2026-11-27: Stakeholder-journey verification and fixes (V5.5 upgrade Stage 5)

- **Browser:** the full journey was run in Chromium (Playwright, headless) at 1440×900 and 390×844, with every screenshot inspected.
  - Covers: Bay Jimmy assessment and report; retreat, cover and tPAH what-ifs, downloaded and replayed through the CLI with 0 differing cells; both benchmark panels and their downloads; mangrove abstention; page round trips; keyboard selection.
  - Final runs had 0 page errors and no page overflow; the final server log had 0 tracebacks.
- **Fixes:**
  - The marsh report's scope limits wrongly said there was no soil-chemistry model, though the report uses `pah_decline_v1`. This was pre-existing.
  - Overlapping and clipped world-map labels.
  - "None" shown for undefined rules, now "not defined".
  - A hidden 11th table row, and the counts table on mobile.
  - An Arrow serialisation fallback.
  - A pre-existing Streamlit policy warning on `site_habitat`.
- **Wording:**
  - Grand Bay independence ("metrics weight each site equally …").
  - Benchmark map points are "approximate study-area location, not a sampling station"; the ±4 km is removed.
  - CWV R11 now separates owner authorisation from source permission.
- **Unchanged:** `run_decision()` reports, byte-identical to `results/projection_baseline` (only the documented future-scenarios expander differs in the controls summary); the registry, `results/`, protocols and data.
- **Tests:** 1,251 passed, 0 failed, 2 skipped (PowerShell). Remaining UI limitations are listed in [the upgrade handoff](docs/V5_5_UPGRADE_HANDOFF.md).

## 2026-11-27: CWV-1.0 qualification matrix (V5.5 upgrade Stage 4)

- **What:** one current matrix, [docs/CWV_QUALIFICATION_MATRIX.md](docs/CWV_QUALIFICATION_MATRIX.md). It contains:
  - an evidence inventory;
  - 13 requirements, each with required evidence, available evidence, status, consequence and next action;
  - the minimum metadata needed to unblock each one;
  - a refined metadata-only custodian request. It supersedes the 25 Nov draft and was **not sent**.
- **Findings:**
  - Nine CWV-1.0 data prerequisites are unresolved; none failed.
  - The owner's local-use authorisation is documented, but it is not a source licence; source-use permission and
    redistribution are unresolved.
  - The Git-ignored local CWV store is absent from this checkout, so recorded findings cannot be re-verified.
  - The committed `data/external/dwh_treatment/CWV_*` manifests belong to the Louisiana `CWV-MarshResponseCleanupAreas` workplan, not the MS/AL target packages.
- **Decision:** no-go for outcome access is retained. The CWV-1.0 protocol and checksum are unchanged.
- **Status:** documentation and qualification only. Nothing was downloaded, opened, fitted, scored or sent.

## 2026-11-27: Grand Bay and Guadalete benchmark evidence in the study-location explorer (V5.5 upgrade Stage 3)

- **What:** GB-1.0 and GV-1.0 appear as research benchmark locations in Map → Explore study locations: a distinct marker, the same location list, and an evidence panel.
  - Each panel shows the main finding, comparator MAE with units and aggregation, and supported and unsupported claims.
  - Expanders hold the endpoint and methods, counts and independence, per-site or per-interval tables, uncertainty, and protocol/result/source references.
  - Downloads are derived-summary JSON and CSV only.
- **Data access:** `src/shoreline_remediation/benchmark_evidence.py` (no Streamlit import) reads only the committed `results/grand_bay_gps/` and `results/guadalete_gv/` records.
  - Before display it checks each record against its freeze SHA-256 and recomputes its site-balanced or pooled aggregation.
  - A missing or malformed artifact gives an explicit unavailable state. Missing uncertainty shows as "not published", never zero.
- **Not changed:** `run_decision()`, the registry, protocols, scores, `data/external/intl_cases/` (pinned by the IV-1 record) and the existing case panels.
  - The four reference decision reports recaptured with `scripts/capture_projection_baseline.py` are byte-identical to `results/projection_baseline`.
- **Status:** implemented and tested with automated UI tests and an agent-API run of the live app. No real-browser check yet (Stage 5). Details: [V5.5 upgrade handoff](docs/V5_5_UPGRADE_HANDOFF.md).

## 2026-11-27: Hashing policy and Windows reproducibility (V5.5 upgrade Stage 1)

- **Problem:** two integrity tests failed on Windows `core.autocrlf=true` checkouts: 102 catalogue paths and 12 `p5_edge_loss_v1` training-file digests.
- **Diagnosis:** CRLF conversion only, checked against the Git blobs. Every blob matched its recorded digest; no content change and no stale record.
- **Change:** named hashing policies in `src/shoreline_remediation/integrity.py` (`raw-bytes`, `portable-text-v1`), explicit per-file designation in `scripts/build_catalogue.py`, and `-text` for 27 verbatim acquisition extracts. The policy is documented in [docs/HASH_POLICY.md](docs/HASH_POLICY.md).
- **Unchanged:** no recorded digest, observation, benchmark score, frozen protocol, model card or registry status. Frozen protocols keep their own conventions.
- **Status:** implemented and tested (software integrity, not scientific validation). Details: [V5.5 upgrade handoff](docs/V5_5_UPGRADE_HANDOFF.md).

## 2026-11-26: Guadalete qualification and GV-1.0 mapped marsh-edge transfer test (commit `1607f23`)

- **Question:** does the frozen Bay Jimmy retreat rate describe 2-3-year change of a mapped marsh edge at an unoiled European estuary?
- **Data:** Guadalete (Cadiz Bay) habitat polygons, Zenodo 10.5281/zenodo.24279815 (CC BY 4.0). The outer edge of combined low and medium marsh was used. The publisher's DSAS package had no eligible 1-4-year pair.
- **Result** (`results/guadalete_gv/summary.txt`), over five year pairs from 2008 to 2022:
  - pooled MAE: persistence 0.26 m, Bay Jimmy rate 6.30 m;
  - across 64 combined date assignments, the rate was never closer than persistence.
- **Limits:**
  - map dates are year-only;
  - positional uncertainty is unpublished for 1990-2019;
  - edges reused between editions limit physical interpretation;
  - one estuary, with no independent geographic replicates.
- **Status:** descriptive; no tolerance; no model status changed. The GV-1.0 protocol and freeze record are in `results/guadalete_gv/`.

## 2026-11-25: Chemistry-transfer track closed: EVTHD and Refugio qualification (commit `5f235e4`)

- **Question:** can external chemistry test `pah_decline_v1` (DWH soil PAH-sum decline)?
- **Exxon Valdez EVTHD:** not eligible.
  - 16 of 58 compounds are absent.
  - There is no persistent station, oiling class, detection limits, TOC or depth interval, and no salt-marsh support.
- **Refugio DIVER:** not eligible.
  - Of 504 PAH samples, 25 are sediment.
  - None is salt-marsh soil inside the DWH time support.
- **Status:** closed. Metadata only; no concentration read, fitted or scored; no registry change. See `docs/EVTHD_PAH_QUALIFICATION.md` and `docs/REFUGIO_PAH_QUALIFICATION.md`.

## 2026-11-25: Grand Bay GB-1.0 mapped marsh-edge benchmark and catalogue registration (commit `f25a242`)

- **Question:** at a Mississippi reserve, how does the frozen Bay Jimmy rate compare with persistence and a local cutoff rate for RTK-GPS vegetation-water boundary lines?
- **Coverage:** 11 sites, 155 transects and 26 survey dates; 1,096 pairs, 996 in the identical A/B/C set.
- **Result** (`results/grand_bay_gps/summary.txt`): site-balanced MAE, persistence 4.45 m, Bay Jimmy rate 2.42 m, local rate 3.90 m.
  - On the 7 scarp-only sites, the local rate was lowest (1.52 m).
  - The ranking is sensitive to survey offsets and the uncertainty convention.
- **Not shown:** this is not validation of the Bay Jimmy rule, `edge_loss_v1`, an oiling effect, a treatment effect or operational performance. Oiling is not established by the source, and no tolerance is agreed.
- **Catalogue:** 4 Grand Bay files registered (`EXT-GB-GPS`, `EXT-GB-NWI`); no existing row changed.
- **Status:** descriptive; no model status changed.

## 2026-11-25: Regional expansion metadata qualification

- **Question:** is there a sufficiently open and independent oil-affected salt-marsh dataset for a new location-specific model?
- **Finding:** Mississippi/Alabama CWV is a within-DWH geographic-transfer candidate, not independent-spill validation. Published aggregate results were seen, so later use is not blind or preregistered confirmation.
- **Protocol and data:** [CWV-1.0](docs/CWV_FIELD_TRANSECT_PROTOCOL.md) was frozen before site-level outcome access. Seasonal field-observation and related-file archives and manifests are retained locally in a Git-ignored directory; redistribution terms remain unresolved. The user authorized local exploratory use, not redistribution.
- **Gate:** blocked before outcome access: the CWV edge-field mapping, stable cross-season joins, exact dates, reference continuity and disturbance histories remain unverified. The owner approved a metadata-only request to NCEI; it remains unsent.
- **Alternatives:** five sources were assessed against CWV-1.0; none qualified. Grand Bay is a lead for a separately specified mapped-shoreline study, not the CWV field endpoint or the `edge_loss_v1` 100 m-cell target.
- **Status:** no new model fitted, scored, validated or promoted; no registry or production-pathway change. Operational error and bias thresholds remain unagreed.
- **Verification:** documentation and frozen-checksum checks only; no software tests rerun. The earlier full-suite baseline was 1,093 passed, 3 failed and 2 skipped, with the three failures consistent with CRLF-sensitive hashes.
- **Details:** [regional expansion handoff](docs/REGIONAL_EXPANSION_HANDOFF.md).


## 2026-11-25: Matched 1-4-year external retreat check IV-2.1, and IV-2 wording corrections

- **Question:** over a 1-4-year interval at a Massachusetts salt marsh, is the Bay Jimmy rate closer to the mapped change than
  "no further retreat"?
- **Protocol:** Addendum B (IV-2.1) in `docs/EXTERNAL_RETREAT_PROTOCOL.md`. Its SHA-256 (`1d9a5da6…`) was recorded before any
  new shoreline position was extracted.
  - Eligibility rules: a whole possible lead of 1-4 years from survey dates, the same feature, coverage, and the same
    transects.
  - It records the matching, sign, aggregation, local-fit window and uncertainty method. Operational tolerance is pending.
- **Survey dates verified** from USGS FGDC metadata and the MassCZM Shoreline Change service:
  - The "2018 update" shoreline is USGS CMGP Post-Sandy lidar flown 16 Nov 2013 to 27 Dec 2014. It is an MHW 0.6 m elevation
    contour in sheltered Buzzards Bay.
  - The "2021 update" shoreline is USACE lidar flown 9 May to 5 Sep 2018. In Buzzards Bay it reaches only Westport and
    Dartmouth.
- **Result:** 13 candidate intervals, 0 eligible.
  - 2009 to 2013/14: leads of at least 4.67 years and a change of feature, at all four marshes.
  - 2018: absent at all four.
  - Long Island 1978 to 1982: year-only dates and no shared transects.
  - Nothing new was extracted or scored, and no model status changed.
- **Corrections** (README, protocol section 9, handoff, dashboard):
  - Wild Harbor had two mapped marsh transects, and its interval begins about 25 years after the spill.
  - +33 to +39 m applies to the three spill-spanning B-120 intervals only.
  - The local fit at Wild Harbor reduced absolute error by 0.23 m, using 5 surveys over 149 years.
  - "Within measurement precision" is a reporting convention, not a detectability test.
- **New outputs:**
  - `results/intl_validation_iv2/interval_table.csv`: one row per interval, with each rule's change in absolute error against
    persistence and the shift that would reverse that ranking. The IV-2.0 scores are unchanged.
  - `results/intl_validation_iv2_1/`.
- **Dashboard:** the IV-2 outcome table gains an "absolute error vs persistence" column and per-interval comparison captions,
  and records the IV-2.1 finding.
- **Data requests:** send-ready drafts with verified contact routes are in `docs/EXTERNAL_RETREAT_DATA_REQUESTS.md`. They have
  not been sent.
- **Details:** `docs/INTERNATIONAL_VALIDATION_HANDOFF.md`, session IV-2.1.

## 2026-11-25: External marsh-edge retreat benchmark IV-2

- **Question:** does the frozen Bay Jimmy retreat rate (2.193 m/yr) predict marsh-shore retreat at an independent site outside
  Louisiana? It is compared with persistence (no further retreat) and with a locally calibrated rate.
- **Protocol:** `docs/EXTERNAL_RETREAT_PROTOCOL.md`, IV-2.0. It was checksummed before any candidate dataset was searched for.
  Addendum A fixes site delineation before any distance value was read.
- **Data:**
  - No public field stake data were found for a different-spill marsh.
  - The public-domain Massachusetts Shoreline Change Project (USGS OFR 2012-1183, Buzzards Bay) qualified as a
    **feature-proxy** dataset: high-water line, about ±5 m.
  - Salt-marsh transects were selected with USFWS NWI E2EM polygons.
  - Sites: Wild Harbor (barge *Florida* 1969, a different spill); Leisure Shores and Long Island (B-120, new sites); Ram Island
    (B-120, known site).
- **Sign convention:** checked against the publisher's net shoreline movement for all 145 transects.
- **Results** (5 intervals, all identical A/B/C comparisons, all longer than the 4.05-year leads tested at Bay Jimmy):
  - At Wild Harbor, 1994-2009 (post-spill, 2 transects), the Bay Jimmy rate's error was +24.2 m, against −7.5 m for
    persistence and −7.3 m for the local rate.
  - On the three B-120 intervals that span the spill (1994-2009) it overpredicted by 33-39 m.
  - It never beat persistence. The local rate's differences from persistence were below twice the published survey
    uncertainty everywhere. That is a reporting convention, not a detectability test (corrected in IV-2.1).
  - Operational tolerance is pending. No model status changed.
- **Dashboard:**
  - Wild Harbor appears as a fifth study location, with an IV-2 outcome table and a field-data request.
  - The Ram Island case gains a B-120 proxy-retreat outcome.
  - IV-1 scores are unchanged.
- **Secondary tasks:**
  - Île Grande: a 1982 NOAA-CNEXO report holds quadrat biomass and planting trials, not total cover. It is recorded as a lead.
  - Taean: no station-level data; the regional series stays descriptive.
- **Details:** `docs/INTERNATIONAL_VALIDATION_HANDOFF.md`, session IV-2.

## 2026-11-25: Platform V5.5 — international study locations and external benchmark IV-1

- **Version:** platform V5.5, on branch `model_v5_5` (renamed from `codex/scenario-prediction-plan`). V5.5 is a platform and
  dashboard version, not a model promotion. Every scientific model keeps its recorded registry state.
- **What:** the Map page gains **Explore study locations**, a world view of Bay Jimmy and three external spill cases:
  - Bouchard B-120 at Ram Island, 2003.
  - Amoco Cadiz at Île Grande, 1978.
  - Hebei Spirit on the Taean coast, 2007.
- **Case panel:** a marker or an accessible list opens it. For each outcome it shows the evidence status, reason, missing
  record and data request, plus sources and a JSON/CSV export. Habitat screening for the two marsh cases runs through
  `run_decision()` with no site record.
- **Why:** to show where the Louisiana models can and cannot be tested elsewhere, without implying transfer.
- **Data:** in `data/external/intl_cases/`:
  - The B-120 stake survey: Table H-3 transcribed by script and checked against Table H-1. One printed median contradicts the
    report's raw data, and this is recorded.
  - Hebei Spirit regional PAH summaries (Table S1).
  - Amoco Cadiz published recovery windows.
  - The source manifest, case registry and admission table.
- **Independence audit:** Amoco Cadiz recovery windows are already training rows B03/B04 of `marsh_recovery_model` and
  literature evidence A014. B-120 and Hebei Spirit are unused.
- **Result (protocol IV-1, written before scoring):** two exploratory Ram Island retreat comparisons on one pair.
  - B1 refitted: error −0.061 m against −0.078 m for persistence, which is within recording precision.
  - The Bay Jimmy rate applied unchanged overpredicted Ram Island retreat by 1.027 m over the evaluated interval (April to
    October 2006), about 14-fold. The local refit is a separate exploratory comparison.
  - No acceptance criterion was agreed, so nothing passes.
  - Eight endpoints abstain with documented gaps. No registry state changed, and the frozen decision reports are
    byte-identical.
- **Status:** implemented and tested; exploratory, not validated.
- **Verification:**
  - 44 new tests.
  - Full suite: 1,074 collected, 1,070 passed and 4 known environment failures (CRLF and NOAA `pdftotext`).
  - Browser checks at 1440 and 390 px and with tiles blocked.
- **Reproduce:**
  - `python scripts/transcribe_b120_stakes.py --download` (needs `pdftotext`). The B-120 PDF is not committed because its
    redistribution terms are unclear. The script fetches it from NOAA DIVER and verifies its SHA-256.
  - `python -m validation.intl_independence_audit`.
  - `python -m validation.intl_benchmark`.
- **Details:** `docs/INTERNATIONAL_VALIDATION_HANDOFF.md`.

## 2026-11-17: Retain only continuous trajectories in Assessment

- Removed the older recovery-view and synthetic-demonstration sections from the rendered Assessment; retained the continuous trajectory section, its three outcome tabs, observed points, uncertainty, parameter table and diagnostics. Existing theme unchanged.
- Kept historical source/data/chart helpers for reproducibility. No model estimates, supported dates, screening decisions, comparisons or reports changed.
- Documented why a 2030+ extension is mathematically possible but would be an explicitly assumed extrapolation, not a supported forecast; no extrapolation was added.
- Verification: 107 focused/dependent tests passed. Replaced legacy-section visibility assertions with absence checks; removed the obsolete control-interaction test. Full suite not rerun.
- Updated README and recovery handoff; historical layout descriptions are labelled as historical.

## 2026-11-17: Continuous recovery fits and conditional scenarios

- **New research layer:** `recovery_trajectories.py`, displayed separately under **Continuous trajectories: experimental fits and conditional scenarios**, with observed group means, uncertainty, source/parameter tables and diagnostics. Implemented using Claude Opus. Existing dark theme retained.
- **Shoreline retreat:** fits cumulative GPS-measured retreat, not period means treated as instantaneous rates. Constant-rate or fading-excess form `R = b*t + A*(1-exp(-t/tau))`, selected by leave-one-plot-out error. Untreated and manual use the fading-excess form; reference uses a constant rate. No mechanical or planted retreat curve where field positions do not support it.
- **Vegetation:** bounded logistic total cover fitted to longitudinal plot data, with reference cover estimated from reference plots. Manual cover is explicitly conditional on the untreated recovery rate, not an independently identified manual-treatment rate. The monotone fit misses the observed 2016 decline, including on reference plots.
- **PAH:** explicitly conditional exponential scenarios anchored at observed group means, borrowing the existing heavy-oiling class rate (0.430 per year). The class rate has no treatment variable and differs in analytes and sampling depth; it is not evidence of biodegradation. Scenarios stop at its campaign support end.
- **Traceability and uncertainty:** repository GRIIDC shoreline-position and vegetation data, Zengel 2015 group summaries and the existing PAH coefficient; no invented literature constants. Ninety-percent plot-bootstrap bands for retreat/cover and Monte Carlo ranges for PAH. Model-form uncertainty, weather, measurement error, individual-plot prediction spread and borrowed-rate mismatch are excluded and disclosed. Survey months corrected in the evidence view without changing outcome values.
- **Scope unchanged:** one-site experimental fits/conditional scenarios, not validated forecasts or causal treatment effects. No change to decision pipeline, comparison, screening, report, registry, raw data or preserved results.
- **Verification:** 108 focused/dependent tests passed, including continuity/support/bounds, source reproduction, conditional roles, chart scaling, AppTest rendering and explicit nonconvergence handling. Chromium at 1440x1000 and 390x844: all three continuous charts fit their containers, no horizontal page overflow or Streamlit exceptions; parameter/diagnostic tables also checked on mobile. Full repository suite not rerun; these are software checks, not scientific validation.
- **Documentation:** equations, fitted parameters, provenance, diagnostics and limitations in `docs/V5_4_RECOVERY_VIEW.md`; README and historical handoff continuation notices updated. Branch `model_v5_1`, base `ae0af30`.

## 2026-11-17: Recovery plot rendering and evidence-preserving layout corrections

- **Fixed disappearing synthetic curves:** all time-bearing layers now share an explicit 2010-2030 scale with `zero=False`. The projection overlays previously admitted year zero, compressing twenty years into about 1% of the plot width.
- **Fixed clipping:** replaced the synthetic vertical concatenation with three independently responsive layered charts using fit-with-padding sizing. Short unit axes and wrapping-safe one-column legends retain the existing dark theme and series colours.
- **Changed recovery layout:** erosion has separate Field observations, Experimental scenarios and This cell tabs. The experimental selector shows one treatment at a time without reducing its uncertainty. Treatment-minus-untreated contrasts remain in the existing comparison above.
- **Changed time and mark encoding:** evidence-specific year ranges by default, optional common 2010-2018 axis; no cosmetic date shifts; field erosion retains its full averaging periods. Period segments and midpoint markers, capped full intervals, distinct evidence shapes, panel-specific legends, larger charts and source/time/interval tooltips replace the crowded overlay.
- **Unchanged:** all outcome estimates, interval limits, synthetic formulas, models, registry states, screening decisions, recommendations, report download, data and results. No smoothing, extrapolation or new treatment-response model was introduced. Failed composer gates and sparse-data limits remain visible.
- **Verification:** 97 passed, 0 failed in `tests/test_recovery_view.py tests/test_comparison.py tests/test_v54_results.py tests/test_decision_board.py`; 20 recovery tests include five new regressions/control checks. Python syntax checks clean. Chromium at 1440x1000 and 390x844: correct synthetic year domains, visible curves, no chart or page horizontal overflow; erosion tabs, manual-scenario selection and common-axis toggle checked. Full suite not rerun; these are software checks, not scientific validation.
- **Documentation:** updated `docs/V5_4_RECOVERY_VIEW.md` (current handoff, root causes, verification and evidence requirements), pointers in the historical handoffs, and README start-here guidance. Branch `model_v5_1`, base `7f46f38`.

## 2026-11-17: V5.4 plot-first assessment and treatment comparison (implemented, tested, seen running)

- **New:** `comparison.py` (comparison contract, eligibility and provisional ordering; reads the decision report, cannot change it), `ui_plots.py` (dot-and-interval plot, visible-oil curve), Assessment reading order scenario, finding, primary visual, response options, methods and sources (`ui_results.py`). Report download gains the field-comparison section.
- **Result:** Bay Jimmy, year 2: total vegetation cover +34.0 percentage points for manual removal against untreated oiled plots (90% interval +19.0 to +49.0; derived from published group means, observational). One eligible method per outcome, so no ranking is shown. No theory-based estimate qualified; nearest candidate `composer_natural_recovery_v1`, not admitted.
- **Changed:** Map page reduced to map, panel, one coverage line and one collapsed coverage section.
- **User-visible change, typed marsh site ("New site (enter values)"):** five inputs were removed: open water within 1 km, open water within 250 m, mean fetch, pre-spill edge-loss trend, and the shoreline (ESI) choice "10A / other". A typed site keeps latitude, longitude and oiling class, is assessed as a generic salt-marsh scenario and is never treated as an in-scope model cell. It no longer shows a site edge-loss estimate, composer baseline or extrapolation warning; the form says what is and is not available. Site numbers need a mapped cell.
- **Unchanged:** decision pipeline, registry, models, data, results, evidence verdicts; no screening status or recommendation changed.
- **Tests and browser check:** `docs/V5_4_PLOT_FIRST_HANDOFF.md`.

## 2026-11-17: V5.4 unified shell, map-first Home and single Assessment results view (implemented, tested, seen running; uncommitted)

- **New:** brand shell and short navigation (Stages 1-2: `ui_site_panel.py`, `ui_nav.py`, `ui_map.py`, `map_sites.py`, `ui_landing.py`); Assessment results view (`ui_results.py`): title row with breadcrumb and report download, primary outcome card (the report's `decision_outcome_label` and top category), key-flags card, alternatives grouped by category, expected-outcome card with a labelled "this site" block, embedded edge_loss_v1 hold-out scatter, supporting-evidence links. Older detail views, provenance, assumptions, scope warnings and the decision trace moved into one collapsed "Technical details and evidence" area. Models page caption separates overall validation metrics from one site's error.
- **Labelling:** three different edge-loss numbers are always labelled by source (deployed edge_loss_v1 all-cell fit, scenario-composer baseline (experimental), leave-one-basin-out prediction). The composer baseline no longer carries the Validated chip.
- **Unchanged:** decision pipeline, registry, models, data, results; no class, category or registry state was changed or recomputed.
- **Tests:** see `docs/V5_4_HANDOFF.md` (new `tests/test_v54_results.py`; 4 pre-existing `core.autocrlf` failures). Seen running in Chromium at 1440 and 390 px.

## 2026-11-16: V5.3 map-first decision dashboard (implemented, tested, uncommitted)

- **New:** Gulf site map and coordinate check (`map_sites.py`, `ui_map.py`), decision board (`ui_decision_board.py`) with "How good is the number?" and "Why?" deep links to Model validation and the Evidence explorer, literature-priors provenance panel (`literature_priors.py`), edge-loss leave-one-basin-out predicted-vs-observed scatter (`model_validation_data.edge_loss_scatter`, `ui_models.py`).
- **Unchanged:** decision pipeline, registry, models, data, results; no recommendation or registry state changed. The map does not validate any model. The scatter uses `lobo_pred` only (the deployed model is an all-cells refit and is not plotted); no PAH scatter (no unambiguous hold-out prediction file).
- **Tests:** 631 collected, 627 passed, 4 failed (pre-existing `core.autocrlf` failures), 0 skipped. No browser check (Playwright not installed). Details: `docs/V5_3_HANDOFF.md`.

## 2026-11-15: V5.2 Evidence explorer and Model validation pages (implemented, tested, seen running; commit "Implement V5.2 evidence explorer and model validation")

- **New:** `evidence_catalog.py` (389 repository evidence and screening rows in one traceable table; kinds never merged; "Source not available in repository" where no DOI/URL), `ui_evidence_explorer.py` (search, filters, record detail, gap view per habitat class, read-only
  `run_decision()` context), `model_validation_data.py` (registry-backed inventory; readers for the P2, PAH and F5 result files and the R3/D32 bias gates, each with an "unavailable" fallback), `ui_models.py` (inventory, per-model detail with all gates, held-out charts, uncertainty and appropriate use).
- **Changed:** `dashboard.py` routes `?page=evidence` and `?page=models` and keeps their widget state; `tests/test_ui_stage3.py` replaces the placeholder test for these two pages.
- **Unchanged:** `decision_pipeline.py`, `registry.py`, models, data and results. 37-case pipeline comparison against the previous commit: identical byte for byte.
- **Scientific statements kept:** F5 held-out error 0.775 vs 0.750 (gate failed); D32 heavy-cell bias +0.330 vs +/-0.25 (gate failed); only two narrow models validated, one spill each; confidence scores are heuristic, not calibrated; NOAA 1A/8A ratings AI-transcribed and unverified; no expert review.
- **Tests:** 583 passed, 0 failed, 0 skipped (`/tmp/claude-0/venv/bin/python -m pytest -q`; 537 before). Browser checks at 1440 and 390 px, no horizontal overflow; keyboard navigation not checked. Details, reviews and limitations: `docs/V5_2_HANDOFF.md`. Status: implemented and tested; a presentation of existing repository material, not new validation.

## 2026-11-15: V5.1 Session 3 Stage 5: ESI 1A/8A headline wording, five-part answer card, option-card wording (implemented, tested, seen running; uncommitted)

Why: the ESI 1A/8A answer showed "Best allowed options (class B)" next to "Insufficient evidence to compare". Class B means
screening-eligible, not effective, so the headline read as a contradiction. Investigation (read-only) found no defect in
classification or aggregation: the problem was wording. Owner approved Option 1 (reword the pipeline headline).

Changed files and purpose:
- `src/shoreline_remediation/decision_pipeline.py` (authoritative; `_headline` only). Insufficient-evidence state: names all class B
  options and says "Eligible under screening rules, but effectiveness relative to natural recovery has not been established: ...
  Eligibility reflects habitat-impact screening, not demonstrated remediation effectiveness. The order shown is not a performance
  ranking." No-clear-difference state: appends only the eligibility/non-ranking caveat (no second option list; options are already
  named by evidence status earlier in the headline). Class A headline and the natural-recovery wording are unchanged. No rule, class,
  evidence state, order, abstention or number changed.
- `src/shoreline_remediation/ui_evidence.py`: `answer_sections()` (presentation only; reads `recommendation_summary`,
  `decision_outcome_label`, per-option `evidence_state`, category and reason), `_lower_first`, and `_verdict_text` for class B.
- `src/shoreline_remediation/ui_components.py`: `answer_card` rebuilt as five sections: 1 decision outcome, 2 screening eligibility,
  3 demonstrated benefit vs natural recovery, 4 conditions and restrictions, 5 confidence and uncertainty. The pipeline headline
  moved into an expander, "Pipeline's full text statement (technical wording)".
- `src/shoreline_remediation/ui_theme.py`: class B group heading reworded ("Allowed by screening, benefit not established").
- `tests/test_dashboard_v5.py`: one label, "Evidence behind this recommendation" -> "Evidence behind this answer" (same strength).
- `tests/test_session3_answer_card.py` (new, 27 tests).
- `CHANGELOG.md`, `docs/V5_1_HANDOFF.md`.

Answer-card content rules: eligibility is never described as effectiveness; insufficient evidence is never described as no effect;
unavailable information reads "Not assessed" or "unavailable", never zero; confidence is stated to be a heuristic evidence grade with no
calibrated probability; for rocky shores the card says the NOAA habitat-impact ratings were transcribed by AI, are Proposed and not
human-verified, and that remediation effectiveness is not numerically validated.

Option-card wording (from the pipeline's `evidence_state`, not inferred): no eligible evidence -> "Allowed by screening, but no eligible
evidence is available to compare it with natural recovery. This is not a finding that it does not work."; evidence exists with no clear
difference -> "Evidence exists but shows no clear difference from natural recovery ... not a demonstrated benefit, and not proof that it
does not work." Benefit, harm and exclusion text unchanged. The authoritative `CLASS_LABELS["B"]` string is untouched.

Corrections found by rendered QA (four): (1) ESI 1A at medium oil showed "No clear difference (evidence exists)" beside "Not established" for every
option, because the one option with evidence is conditional; the card now groups options by their own `evidence_state`. (2) "nOAA" from
lower-casing a sentence beginning "NOAA" (card and existing option-card text). (3) "(see harm_flags)" leaked an internal field name; the card now
uses the pipeline's explanation or the NOAA rating detail. (4) The marsh planting condition quoted the internal code 'mechanical_removal'; condition text now passes through `humanise`.

Verification: full suite `/tmp/claude-0/venv/bin/python -m pytest -q` = 537 passed, 0 failed, 0 skipped (510 before this stage + 27 new). 37-case comparison against
HEAD `29aba8d` (ESI 1A, 8A, 3A, 5 x 3 oiling levels x 3 oil settings, plus the marsh worked cell): classes, categories, evidence states, order and
rank, abstentions, recommendation summary, decision outcome, natural-recovery block, plots and numbers identical; only the appended headline
sentence differs (36 of 37 cases; the class A marsh headline is unchanged). Browser (Playwright Chromium against `streamlit run`, 1440 and 390 px
wide, tall viewport so the whole card is captured): marsh, ESI 1A, ESI 8A, four beach types and mangrove, no horizontal overflow. Not checked in a
browser: report downloads, keyboard navigation, the legacy page. Environment: virtual environment outside the repository with
`requirements.txt` plus `pytest`, `seaborn`, `statsmodels` and `pyproj` (analysis-only imports used by some test files); no project dependency file changed.
Independent Haiku review: no eligibility/effectiveness conflation, no verification or validation claims; it noted that the headline's no-difference sentence would mislabel a class D option with harm or mixed evidence as "no clear difference". A scan of every habitat code at 3 oiling levels and 5 oil settings found no class B or D option with a harm or mixed evidence state, so this cannot occur with current data; it is recorded as a latent issue, not changed. Release: canonical branch `model_v5_1`; the three redundant temporary branches could not be deleted from the sandbox (see handoff section 1a).
Status: implemented and tested; this is a wording and presentation change, not a scientific validation. NOAA 1A/8A ratings remain unverified by a person.

## 2026-11-15: V5.1 Session 2 Stage 4: rocky-shoreline screening pages, Stage 3 integrated (implemented, tested, seen running; commit `710aefe`)

- **Integrated** Stage 3 (`2008c19`, `cf659e9`) into the local design branch by fast-forward from `origin/ccr-ed209fd7-hn5mdk`
  (the design branch was at `ccc0d35`, equal to origin). Nothing pushed.
- **Added** ESI 1A and ESI 8A pages (`site_view._screening_renderer`, generalised from the beach renderer; entries `esi_1A`,
  `esi_8A`, labels read from the habitat table). The landing cards are now openable. The pages show the pipeline's abstentions
  (`no_site_forecast`, `no_model`, `insufficient_evidence`, `no_recommendation`), "No outcome model: rules and literature only",
  and a rocky scope panel. No rocky site record, model or numerical forecast exists and none was added. Screening eligibility is
  not demonstrated benefit. `decision_pipeline.py` and the registry were not changed.
- **Fixed** interval-chart row collision (total chart height left no plot area; `ui_components._INTERVAL_CHROME`); AI-proposed
  table text contrast (`#8A7F99` to `#B4AAC4`, at least 7:1 on the dark surfaces); landing tier lookup now uses a structured
  `SiteCard.tier` instead of the display label; fine-sand-beach chips and a page caption now separate the experimental
  persistence reference from the cleanup options (rules and literature only, no experimental evidence).
- **Tests**: `tests/test_ui_stage4.py` (20 tests); two Stage 3 tests updated because rocky cards are now openable.
  `python -m pytest tests -q`: 510 passed, 0 failed, 0 skipped. These are software tests, not scientific validation.
- Status: implemented and tested; screening only, nothing validated.

---

## 2026-11-15 (V5.1 Session 2, Stage 3): landing page, navigation and site discovery
- **Why:** handoff section 10 step 3: a stakeholder should enter on a page that shows the sites and habitats, and see
  what kind of evidence exists for each, before reaching the assessment.
- **What:** new `ui_nav.py` (one page state in `st.session_state["page"]`, mirrored to `?page=`, with a "Back to home"
  button) and `ui_landing.py` (hero, featured locations, habitat coverage cards, method steps, placeholders for the
  Evidence explorer and Model validation pages). The landing page reuses the Stage 2 components. Habitat coverage tiers
  are derived from the model registry states (`site_view.habitat_coverage()`), not hard-coded. The "Legacy and research"
  page shows a warning that it does not drive production recommendations. The sidebar starts collapsed on a phone.
  `site_card` gained optional `key` and `button_key` arguments. No decision-engine, registry, model or report change.
  No new dependency or image.
- **Where:** created `src/shoreline_remediation/ui_nav.py`, `src/shoreline_remediation/ui_landing.py`,
  `tests/test_ui_stage3.py`; modified `src/shoreline_remediation/{dashboard,site_view,ui_components,ui_theme}.py`,
  `tests/test_dashboard_v5.py`, `tests/test_p5_demo.py`, `tests/test_ui_stage2.py`, `tests/test_v5_1_governance.py`
  (navigation changes only), `docs/V5_1_HANDOFF.md` section 2d.
- **Result:** `python -m pytest tests/test_ui_stage3.py -q`: 65 passed, 0 failed, 0 skipped. `python -m pytest tests -q`
  on Python 3.11: 488 passed, 0 failed, 0 skipped (423 existing + 65 new). Launched with `streamlit run` and inspected in
  headless Chromium at 1440 x 900 and 390 x 844: every page opens, card buttons navigate, the reload keeps the page, no
  Streamlit exception and no horizontal page overflow. Not checked in a browser: the browser Back button, keyboard-only
  navigation, a real phone, the beach and remaining habitat card buttons, legacy results after Run, the HTML report.
- **Status:** Implemented, tested and seen running (software tests and a headless browser check). **Not committed or
  pushed.** Not scientific validation. The Evidence explorer and Model validation pages are placeholders. No rocky-shoreline
  site or forecast yet (the rocky entries are shown but cannot be opened).

## 2026-11-15 (V5.1 Session 2, Stage 2): reusable dashboard components and hero
- **Why:** handoff section 10 step 2: one small component set on the Stage 1 theme, so later pages do not each invent
  their own cards and headers.
- **What:** `section_header`, `status_label`, `site_card`, `card_row`, `hero_feature` in `ui_components.py`; `hero()` is
  now a call to `hero_feature` ("Shoreline Remediation Intelligence", three capability points, neutral scope tags, two
  working buttons). The dashboard shows a "Featured locations" row of three cards built by `site_view.featured_sites()`
  from `data/demo/p5_sites.csv`, `results/mangrove/effect_by_year.csv` and the model registry; missing values read "not
  available". Card buttons drive the existing view, habitat and site controls. Option cards show the pipeline's
  recommendation category through `status_label`; an unknown or missing category is shown as such. No decision-engine,
  registry, model or report change. No new dependency or image.
- **Where:** `src/shoreline_remediation/{ui_components,ui_theme,site_view,dashboard}.py`, `tests/test_ui_stage2.py`
  (new), `tests/test_dashboard_v5.py` and `tests/test_p5_demo.py` (the legacy "Run" click now names the sidebar button),
  `docs/V5_1_HANDOFF.md` section 2b.
- **Result:** `python -m pytest tests` on Python 3.11: 423 passed, 0 failed, 0 skipped (379 existing + 44 new).
  Launched and inspected in headless Chromium at 1440 x 900 and 390 x 844: hero, headers, cards, status labels, card
  navigation and the evidence dialog work; no exception and no horizontal page overflow. Beach card button, keyboard
  navigation and the downloaded report were not checked in a browser.
- **Status:** Implemented and tested (software). Not scientific validation. Visual acceptance by the owner is open. No
  rocky-shoreline card yet (no rocky entry in the dashboard).

## 2026-11-15 (V5.1 Session 2, Stage 1): dashboard design foundation
- **Why:** `CLAUDE.md` section 6 and handoff section 10 step 1: a dark, premium theme built on one palette.
- **What:** `ui_theme.PALETTE` (eight colours) and a rewritten `CSS` (dark shell, hero banner, cards, buttons, focus
  rings, reduced motion, small screens). Chip CSS split out as `COMPONENT_CSS` so the HTML report stays light.
  `.streamlit/config.toml` is now one dark theme. Evidence grades and classes keep their meaning, order and fill
  styles; only chip contrast changed. No decision-engine, registry or model change. No new dependency or image.
- **Where:** `src/shoreline_remediation/{ui_theme,ui_components,ui_report}.py`, `.streamlit/config.toml`,
  `tests/test_ui_theme.py`, `docs/V5_1_HANDOFF.md`.
- **Result:** `python -m pytest tests` on Python 3.11.15: 379 passed, 0 failed, 0 skipped (371 existing + 8 new).
  Launched and inspected in headless Chromium at 1440 x 900 and 390 x 844 (salt marsh, mangrove, legacy view before
  Run): no exceptions. Beach tabs, map, downloaded report and keyboard navigation not checked.
- **Status:** Implemented and tested (software). Visual acceptance by the owner is open. Layout, navigation, landing
  page and rocky-shoreline entry are still to do (handoff section 10, steps 2 to 7).

## 2026-11-15 (V5.1 Session 1): architecture and scientific stabilisation
- **Why:** V5.1 stabilisation brief and `CLAUDE.md`: one decision pathway, honest validation reporting, transparent model
  status, safe abstention. No analysis was re-run and no validation result was changed.
- **What:**
  - Pathway: `site_view._rule_table` no longer calls the legacy `HybridDecisionModel`; it reads the pipeline report.
  - D41 (Proposed): rule-based recommendation categories, `decision_outcome`, `abstentions`, and an honest `rank_basis`
    on every option. Class letters A-E unchanged. Planting becomes Conditional while mechanical removal is excluded.
  - Unsupported habitats now return an explicit abstention instead of generic rule screening.
  - Registry: `governance` block on every entry, stricter promotion (`registry.promotion_report`), `governance_table`,
    failed F5 process model listed as a card, `Prediction.interval_status`.
  - NOAA ratings compared by software with the PDF text layer (126 of 126 match); status stays Proposed.
  - Validation figures reconciled in `docs/V5_1_VALIDATION.md`: the legacy 5/6 replay equals the always-active baseline.
- **Where:** `src/shoreline_remediation/{decision_pipeline,registry,model_interface,site_view,ui_evidence,ui_components,ui_report,ui_theme}.py`,
  `models/registry.json`, `validation/noaa_rating_source_check.py`, `results/v5_1/`, `tests/test_v5_1_governance.py`,
  `docs/V5_1_{IMPLEMENTATION,VALIDATION,HANDOFF}.md`.
- **Result:** `python -m pytest tests` on Python 3.11.15: 371 passed, 0 failed, 0 skipped (327 existing + 44 new). Dashboard
  launched and inspected in headless Chromium: no exceptions on the salt-marsh worked example.
- **Status:** Implemented and tested. Not a scientific validation. D41 awaits owner decision. F11 was not re-run.

## 2026-11-14 (V5): review response, four gated tests, beach screening, dashboard re-base
- **Why:** the v4 review of branch `model_v4` found that the oil term was never tested against a no-excess baseline, the deployed
  interval was calibrated in sample, F8b changed a rule after its run, AI-proposed numbers reached outputs, beaches had no habitat
  table, and the dashboard showed a made-up band and constant "confidence". Jaison made decisions D33-D40 the same day.
- **What:**
  - D33: owner attestation recorded for all 144 literature rows (his statement, not an independent check).
  - D34/D35: original F8 two-study rule restored (F8b Superseded); B023 direction defect fixed (no verdict changes); "insufficient
    evidence" kept apart from "no clear difference".
  - D36: ESI habitat table, NOAA 2017 response ratings transcribed, rule 160 fixed, beach scope tiers.
  - D37/D38: out-of-sample oil excess and per-class intervals as non-default options.
  - D39: sand-beach persistence model from DWH SCAT (baseline packaged).
  - D40: dashboard re-based on the decision pipeline; fabricated band and constant confidence removed.
  - Literature and data: Michel 2013 and 2017, Lindeberg 2018, Geng papers, sunken oil mat guide, Exxon Valdez lingering-oil and EVTHD data.
- **Files:** `docs/FINDINGS_V5.md` (43-51); `docs/V5_P0_PLAN.md`, `docs/V5_BEACH_SAND_PLAN.md`; `validation/v5_p0_*.py`,
  `validation/v5_beach_sand.py`; `results/v5_p0/`, `results/v5_beach/`, `results/f8_pooling/v3_original_rule/`,
  `results/f11_validation_v5/`, `results/v5_literature/`; `src/shoreline_remediation/{habitat,beach_model,ui_*}.py` and edits to
  `decision_pipeline`, `knowledge`, `noaa_crosswalk`, `scenario_composer`, `site_evidence`, `registry`, `site_view`, `dashboard`;
  `models/{oil_excess_oos_v1,p5_edge_loss_v2,beach_sand_persistence_v1}.json`; `data/knowledge/tables/`;
  `data/external/{scat_dwh_mobile,evos_lingering_oil,evthd_goa,evos_bioremediation_pilot}/`; docs and tests.
- **Run:** `python -m validation.v5_p0_oil_excess`; `python -m validation.v5_p0_intervals`; `python -m validation.v5_p0_cards`;
  `python -m validation.v5_beach_sand`; `python -m validation.literature_pooling`;
  `python -m validation.f11_integrated_validation --out-dir results/f11_validation_v5`; `python -m pytest tests` (327 tests, all passing on 14 Nov 2026 with Python 3.13).
- **Result:**
  - Gate 0.1 FAILED (MAE not below no excess in Barataria 1.036 vs 1.011, or Breton 1.743 vs 1.570).
  - Gate 0.2 FAILED (3 of 12 coverage groups outside 80-97%; Breton Winkler 11.28 vs 11.20).
  - Beach gates B-1 and B-2 FAILED (pooled integrated Brier 0.284 vs 0.216 baseline); baseline curve packaged.
  - F11 rerun: agreement 2 of 6 (v4: 2 of 6), always-active 5 of 6, method allowed 320 of 400 (v4: 264 of 400), allow-everything 400 of 400.
  - F8 restored rule: 0 benefit, 0 harm, 9 no clear difference, 24 no evidence.
- **Status:** Implemented; gated models Experimental (gates failed); dashboard Under validation (script-tested only, no browser check);
  not validated, not released. Commits are local; nothing was pushed.

---

## 2026-11-14: literature collection, D32, DIVER
- **Literature:** five AI agents (GPT, Gemini, Grok) collected 144 effect rows from 90 sources into
  `data/knowledge/literature_effects.csv` and `literature_sources.csv`; 31 open or US-government PDFs committed under
  `docs/reference/`, 11 all-rights-reserved PDFs kept locally in git-ignored `docs/reference/restricted/`; index
  `docs/reference/REFERENCE_INDEX.csv`. FINDINGS_V4 31.
- **D32:** oil excess scaled to a field-size-weighted literature estimate; checks C1c, B1c; heavy bias reduced, gate still
  fails. `validation/d32_oil_excess.py`, `models/oil_excess_d32.json`. FINDINGS_V4 32.
- **DIVER and SCAT** downloaded locally (git-ignored); PAH replicate sensitivity run, no change. FINDINGS_V4 33.
- **Status:** Under validation (literature rows AI-extracted, unchecked).

## 2026-11-14: V4 Track R (review fixes R1-R8)
- **R1** ranking tiers (D25); **R2** synthetic suitability out of the decision path (D26), literature guide and
  extraction template; **R3** clean-edge composer baseline (D27), checks C1b, C2b, B1b; **R4** one edge-loss number
  per site; **R5** wording; **R6** AI-PROPOSED provenance; **R7** covariance sensitivity, vegetation decay and
  heavy-oiling flag (D28), held-out headline, reports regenerated; **R8** repository hygiene, stays public (D29).
- **Files:** see commits 24a620f..HEAD; findings in `docs/FINDINGS_V4.md` sections 25-30.
- **Result:** decision-path ranking passes 3 of 5 SCAT checks and matches the documented method in 1 of 5
  historical cases (v3 3 of 5 came from the synthetic labels); composer coverage holds but heavy cells stay
  over-predicted by about 0.5 m/yr (D32 proposed); edge-loss headlines unchanged.
- **Rerun:** `python -m pytest tests` (176 pass); `python -m validation.historical_validation`;
  `python -m validation.scenario_composer_check_b`, `scenario_block_check_b`, `forecast_horizon_check_b`.
- **Status:** Under validation (awaiting Jaison's dashboard test and D32).

## 2026-11-14: v3 review and V4 programme plan
- **Why:** critical review of the branch found two output-changing defects (ranking order, oil double count)
  and several overstatements; Jaison asked for a plan to fix them and reach a final decision support system.
- **What:** `docs/V4_PROGRAMME_PLAN.md` (Track R: R1-R8 fixes; Track F: F0-F12 final system);
  review findings in `docs/REVIEW_NOTES.md` section R; V4 table and decisions D25-D31 (Proposed) in
  `docs/ROADMAP.md`; HANDOFF updated. Branch pushed to `origin/model_v3` (f2986f6) before this change.
- **Checked:** 167 tests pass on Python 3.11 (pytest and requirements-analysis installed).
- **Status:** Not started (plan only; awaiting Jaison's decisions D26, D27 choice, D29).

## 2026-11-12 (session 3): literature reconciliation and data inventory

### Scenario programme (Phase A1, A2; Phase C step 1)
- **Plan:** `docs/SCENARIO_PROGRAMME_PLAN.md`, committed before any analysis.
- **A1:** `validation/veg_recovery_curve.py`, tests, `results/veg_recovery/`, `models/veg_recovery_v1.json`.
  Result: suggestive only (held-out error 0.417 vs 0.450 baseline, interval of the difference includes zero;
  worse than baseline for heavily oiled sites). FINDINGS 14. Rerun: `python -m validation.veg_recovery_curve`.
- **A2:** `src/shoreline_remediation/scenario_composer.py`, `validation/scenario_composer_check.py`, tests,
  `results/scenario_composer/`. Check C1 passes (94% and 81% coverage); single-cell option ranges all overlap.
  FINDINGS 15. Not in the dashboard.
- **Phase C:** `docs/MANGROVE_INVENTORY.md`. FINDINGS 16.
- **A3:** `data/knowledge/` (evidence table, notes, elicited ranges; catalogued). No untested treatment is
  distinguishable from natural recovery; conditions for use recorded. FINDINGS 17.
- **Status:** Under validation.

## 2026-11-13: full walkthrough slide deck
- 92-slide deck (https://claude.ai/artifact/MeLp9tsyde7PwAHsnVCd8S) with 13 charts from results files and 11
  dashboard screenshots; number sources in `docs/deck/NUMBER_SOURCES.md`. Five dashboard views lack screenshots.

## 2026-11-13: PAH decline, mangrove model and mode, expert review

- **PAH decline:** `diver_soil.py`, `validation/pah_decline.py`, tests, `results/pah_decline/`. Sum validated
  (half-life 1.6 y heavy, 1.8 y moderate); hopane ratio does not decline, so loss is mostly physical.
  FINDINGS 22. Rerun: `python -m validation.pah_decline` (needs the DIVER files: `scripts/download_diver.sh`).
- **Mangrove:** `mangrove_model.py`, `validation/mangrove_damage.py`, `models/mangrove_damage_v1.json`,
  Habitat selector and mangrove mode in `site_view.py`. Dead roots and leaves per shoot validated within
  Galeta. FINDINGS 23. Rerun: `python -m validation.mangrove_damage`.
- **Expert review:** `data/knowledge/EXPERT_REVIEW.md`, revised `elicited_priors.csv`, approved
  `treatment_conditions.csv`, new `mangrove_screening.csv`. FINDINGS 24. Decisions D22-D24.
- 167 tests pass. **Status:** Under validation.

### Phase B1, Phase C1, DIVER structure
- **B1:** `forecast()` in `scenario_composer.py`, `validation/forecast_horizon_check.py`, tests (152 pass).
  7-year check in Barataria passes (92% of cells, 94% of blocks); heavy cells over-predicted by 0.53 m/yr.
  FINDINGS 19. Rerun: `python -m validation.forecast_horizon_check`.
- **C1:** `docs/GALETA_MANGROVE_DESCRIPTION.md`, `scripts/galeta_description.py`, `scripts/download_galeta.sh`
  (not run), `results/galeta/`; catalogue entry EXT-GALETA (raw data not committed). FINDINGS 20.
- **DIVER:** `docs/DIVER_SOIL_STRUCTURE.md`; `docs/PAH_DECLINE_PLAN_DRAFT.md` (Proposed, not run). FINDINGS 21.
- **Status:** Under validation; PAH analysis awaiting Jaison's choices.

### Phase A4: option differences, block-level composer, conditions, dashboard section
- **Plan:** A4 section of `docs/SCENARIO_PROGRAMME_PLAN.md` (committed first; amends the A2 labelling rule).
- **What:** paired-difference flags and `compose_block()` in `scenario_composer.py`;
  `validation/scenario_block_check.py`; "Compare options" in `site_view.py`;
  `data/knowledge/treatment_conditions.csv`; tests (149 pass).
- **Result:** check C2 passes (88% and 93% block coverage) but block ranges are only 17% narrower than cell
  ranges. Planting after mechanical cleanup is distinguished from natural recovery (-2.5 ha, -4.3 to -0.8, in
  the worked block by year 8); manual and mechanical are not; untested options cannot be ranked. FINDINGS 18.
- **Rerun:** `python -m validation.scenario_block_check`; `streamlit run src/shoreline_remediation/dashboard.py`.
- **Status:** Under validation (awaiting Jaison's test as a user).

### Stage 3b: foundation architecture (design only)
- **What:** `docs/ARCHITECTURE_FOUNDATION.md`: common data schema, model interface, knowledge tables,
  orchestration, process-informed layer in gated steps, offshore models as an upstream provider, model
  registry. Decisions D14 to D20, all **Proposed**; nothing built.
- **Status:** Not started (design awaiting Jaison's decisions).

### Stage 3a: soil layer check (SSURGO and SoilGrids against CRMS cores)
- **Why:** can soil maps stand in for measurements at sites without cores?
- **What:** plan committed first (`docs/SOIL_LAYER_CHECK_PLAN.md`); `scripts/fetch_soil_layers.py`,
  `validation/soil_layer_check.py`, tests; CRMS soil cores in `data/external/crms_soil/`, retrieved map values
  cached in `data/external/soil_layers/`.
- **Result:** null. Neither map beats the regional median for bulk density, organic matter or pH at 392
  sites; SoilGrids bulk density is 1.06 g/cm3 too high. SSURGO salinity ranks sites moderately (0.42).
  FINDINGS section 13.
- **Rerun:** `python -m validation.soil_layer_check` (uses the cache; `scripts/fetch_soil_layers.py` refetches).
- **Status:** Under validation (awaiting Jaison's review).

### Period-split check (did the heavy-oiling excess fade?)
- **What:** `validation/period_split_check.py`, tests, `results/period_split/`; plan committed first.
- **Result:** inconclusive. Heavy minus clean 0.42 (0.07 to 0.76) in 2010-2015 and 0.28 (-0.27 to 0.84) in
  2015-2017; Light shore shows an unexpected +0.78 in 2015-2017. Adjusted range for the headline is now 0.42
  to 0.85. Part B (Landsat split) not run and not recommended (sensor gap in 2012). FINDINGS section 12.
- **Rerun:** `python -m validation.period_split_check`.
- **Status:** Under validation.

### Stage 3 downloads
- GRIIDC Landsat marsh cover fetched (1.11 GB, one 2009-09-02 scene, not committed; catalogue entry updated).
  Huettel 2018: buried-oil n-alkane series found (GRIIDC R5.x278.000:0015) and committed; records 0003-0005
  return 404.

### Stage 2: dataset inventory (no modelling)
- **Why:** find chemistry, vegetation and erosion data beyond the proof of concept, and say what is reachable.
- **What:** ten sources checked (`docs/STAGE2_INVENTORY.md`). Five small datasets committed under
  `data/external/` with `SOURCE.md` (Turner 2016 islands, Zengel 2022 meta-analysis, Chandeleur shoreline and
  fingerprinting, Huettel 2018); ten catalogue entries added (`scripts/build_catalogue.py`);
  `scripts/download_diver.sh` (not run) for the 630 MB NOAA DIVER files, which are git-ignored;
  DIVER pointers added to 7 rows of `data/meta/planned_variables.csv`.
- **Result:** DIVER wetland files hold 14,926 soil sample IDs at 202 stations, 2010-2013, with censoring
  flags (counts verified from the files); nearshore files 1,870 sediment sample IDs. These do not match the
  counts in the brief (1,894; 1,731). Not obtained: plant-oiling layers, Michel 2017 data (none found),
  Landsat marsh cover (1.11 GB, reachable, not downloaded), six of nine Huettel records.
- **Also:** `docs/LITERATURE_TO_DOWNLOAD.md` (papers not reachable); `docs/PERIOD_SPLIT_CHECK_PLAN.md`
  (proposed, not run); dashboard uplift caption now says "average over 2010-2015"; correction note for the P6
  artifacts in `docs/P6_POC_REPORT.md` (artifacts themselves not edited).
- **Rerun:** `python scripts/build_catalogue.py`; `python -m pytest tests` (108 pass).
- **Status:** Under validation (awaiting Jaison's review of the inventory).

### Stage 1: P1 headline against Challenger et al. 2021 and Turner et al. 2016
- **Why:** Challenger et al. report extra loss on heavily oiled shore only in the first year; P1 reports
  0.85 m/yr averaged over 2010-2015.
- **What:** comparison of periods, sites, oiling definitions and methods (`docs/FINDINGS_2026-11-11.md`
  section 11; extraction in `docs/STAGE1_PAPER_EXTRACTION.md`; `docs/REVIEW_NOTES.md` C0). No analysis rerun.
- **Result:** not contradictory; P1 gets a note, not a revision. 0.85 m/yr is a period average, compatible with
  a 1 to 2.5 year effect; "for at least seven years" (section 6) withdrawn. Our NAIP data show no fade
  (implied 2015-2017 excess about 1.04 m/yr), so residual exposure confounding remains possible.
- **Not done:** full texts not reachable (abstracts, Turner's data file and Zengel 2022 Table 1 only).
  Period-split check proposed, not run. Dashboard and P6 wording not changed (needs Jaison).
- **Status:** Under validation (awaiting Jaison's review).

## 2026-11-11 (session 2): proof-of-concept track

### P6: walkthrough deck for non-specialists
- 69 slides in six parts, with aerial photos of the worked-example edge (2010 vs 2015, true colour and
  near-infrared), a study-area map, step charts and 13 dashboard screenshots. Link in `docs/P6_POC_REPORT.md`;
  generators in `scripts/walkthrough_deck/`. Dashboard caption updated: D13 approved.

### P6: proof-of-concept report and slides
- **Why:** the deliverable for project leads (roadmap P6).
- **What:** an editable report (claim, what the tool does, evidence with two charts, failures, limits, a phased
  path to scale with gates, method, sources) and a 12-slide deck with speaker notes. Links and the source of
  every number: `docs/P6_POC_REPORT.md`.
- **Checked:** numbers against results files; citations against publishers' records (one wrong title corrected).
- **Status:** Under validation (awaiting Jaison's review). D13 approved by Jaison.

### Corrected: rounding of P3 results
- Several P3 values had been rounded up in the docs (e.g. 1.8849 reported as 1.89, -0.6347 as -0.64). Corrected in
  FINDINGS section 9, HANDOFF and here from `results/p3_treatment/A_prespill_adjusted.csv`. No analysis changed.

### P5: demo dashboard ("Site evidence (real data)" view)
- **Why:** leads need to see the tool working on a real site, with intervals and scope flags (roadmap P5; D9, D11).
- **What:** a new first tab: map of Louisiana salt-marsh edge cells; site picker (worked example, any edge cell,
  or a new site typed in); expected edge loss with a 90% interval and the heavy-oiling uplift as a separate range;
  out-of-scope and extrapolation flags with reasons; rule screening for the site beside field evidence per option
  (Zengel 2022 erosion, years 0-2 and 2-8; Zengel 2015 vegetation cover). The old view is now the second tab,
  labelled as rules and synthetic data; its model tab is relabelled "Method test (synthetic data)". The oil search
  offers spill oils only by default.
- **Files:** `docs/P5_DEMO_PLAN.md` (committed before the build), `scripts/build_p5_demo.py`,
  `models/p5_edge_loss_v1.json` (model card with coefficients, interval, training ranges and checksums),
  `data/demo/p5_sites.csv`, `docs/P5_WORKED_EXAMPLE.md`, `src/shoreline_remediation/site_evidence.py` (logic),
  `src/shoreline_remediation/site_view.py` (layout), `dashboard.py`, `oil_library.py` (`SPILL_OIL_TYPES`),
  `tests/test_p5_demo.py` (12 checks incl. Streamlit AppTest), `tests/test_oil_library.py`.
- **Run:** `python scripts/build_p5_demo.py` after any change to `data/external/p2`; then
  `streamlit run src/shoreline_remediation/dashboard.py`.
- **Result:** held-out error 1.30 vs 1.42 m/yr for the no-predictor baseline; worked example 1.42 m/yr (-1.74 to
  4.30), observed 1.54. See FINDINGS section 10.
- **Fixed on the way:** `openpyxl` added to `requirements.txt` (clean-install check failed without it);
  `streamlit>=1.67` (map colours and the `width` argument; `use_container_width` is deprecated); hero title was
  invisible (dark text on the dark banner).
- **Status:** Under validation (awaiting Jaison's test as a user). D13 (treatment mapping) proposed.

### Flagged: soil and sediment chemistry not in the PoC
- **Why:** Jaison asked for the missing soil and sediment chemistry to be flagged with comments.
- **What:** `data/meta/planned_variables.csv` (15 variables: why each matters, status absent/partial, open-source
  candidates, comments), rendered at the end of `docs/VARIABLE_DICTIONARY.md`; soil shear strength (`SHST_KPA`,
  Zengel 2022) added to the dictionary; REVIEW_NOTES E0 gives the reasoning and priorities.
- **Status:** Completed as documentation; the variables themselves are future work.

### P4: data catalogue and variable dictionary
- **Why:** every input to the demo must be traceable to source, date and method (roadmap P4).
- **What:** 18 datasets and 49 files catalogued with role (external, derived, synthetic, reference,
  instrument), source, licence, date, how obtained and read, and SHA-256; 40 variables defined with unit,
  type, valid range or allowed values, missing-value rule, derivation and module.
- **Files:** `scripts/build_catalogue.py`, `data/meta/catalogue.csv`, `data/meta/variable_dictionary.csv`,
  `docs/DATA_CATALOGUE.md`, `docs/VARIABLE_DICTIONARY.md`, `tests/test_data_catalogue.py` (42 checks).
  Also `scripts/run_p2_measurements.sh` and `scripts/landsat_split.sh`, which record how the P2 tables were
  built (previously only in a scratch folder), and `docs/REVIEW_NOTES.md` (open scientific concerns).
- **Run:** `python scripts/build_catalogue.py` after any data change; `pytest tests/test_data_catalogue.py`.
- **Found:** the oil table includes non-oils (an anti-knock additive at API -37.2); noted for P5.
- **Status:** Under validation (awaiting Jaison's check of definitions). D11 approved; D12 implemented.

### P3: cleanup treatment and marsh-edge erosion
- **Why:** the tool needs data-based treatment effects, not only rules (roadmap P3).
- **What:** searched SCAT, the NCEI DIVER archive, NOAA TM OR&R 42 and the DWH administrative record for
  segment-level cleanup records (none public in usable form); obtained Zengel et al. 2022 plot data from GRIIDC
  (CC0); pre-specified contrasts of erosion change by treatment; checked NAIP edge loss against field erosion.
- **Files:** `docs/P3_TREATMENT_PLAN.md`, `data/external/zengel2022/` (with `SOURCE.md`),
  `validation/p3_treatment_erosion.py`, `tests/test_p3_treatment_erosion.py`, `results/p3_treatment/`;
  `treatment_effects.erosion_effects()` and `erosion_prior()` added with tests.
- **Run:** `python -m validation.p3_treatment_erosion`
- **Result:** 2010-2012 vs untreated: manual -0.63 m/yr (-1.25 to -0.02), mechanical +0.28 (-0.17 to 0.73),
  mechanical + planting -1.47 (-2.06 to -0.88); oiling +1.88 vs reference, fading to +0.21 by 2012-2018.
  NAIP ranks plots like field data (Spearman 0.68) but reads 1.2 m/yr low.
- **Status:** Under validation (awaiting Jaison's review). D11 proposed.

### Changed: documentation and tracking
- `CHANGELOG.md` (this file) and `requirements-analysis.txt` added. `README.md` gains a section on the
  real-data evidence. D9 approved by Jaison.

### P2: leave-one-basin-out test of edge-loss prediction
- **Why:** leads will ask whether the model works on marsh it was not fitted to (D6).
- **What:** 39,320 salt-marsh edge cells along the oiled Louisiana coast, split into four basins by fixed
  geographic lines (D8). Models fitted on other basins predict the held-out basin: no-predictor baseline (M0),
  exposure + pre-spill trend (M1), M1 + oiling class (M2, primary), boosted trees (M3). 90% intervals from
  inner leave-one-basin-out residuals.
- **Files:** `docs/P2_BASIN_HOLDOUT_PLAN.md` (plan and 5 amendments, committed before the run),
  `scripts/build_edge_cells.py --louisiana`, `scripts/assign_basins.py`, `validation/p2_basin_holdout.py`,
  `tests/test_p2_basin_holdout.py`, `data/external/p2/`, `results/p2_basin_holdout/`.
- **Run:** `python -m validation.p2_basin_holdout data/external/p2`
- **Result:** "partly transfers". Beats the baseline in both tested basins (pooled error 1.35 vs 1.47 m/yr),
  90% intervals cover 89%; oiling class adds no cell-level accuracy over exposure; heavy-oiling uplift 0.34 to
  0.83 m/yr depending on training basins. Boosted trees worse than linear.
- **Found:** the 2010 land/water rule fails on tiles dominated by open water or river plume. Birdfoot delta,
  eastern Breton Sound and south-west Barataria excluded by a class-blind rule; backlog D10.
- **Status:** Under validation (awaiting Jaison's review).

### P1: pre-spill erosion check and finer exposure
- **Why:** the NAIP result had no pre-spill image; heavy oil landed on exposed shore, which erodes anyway.
- **What:** Landsat short-wave infrared unmixed per scene, three epochs (1998-2000, 2007-2009, 2014-2016);
  open water within 250 m and fetch from 2010 NAIP; four pre-specified checks.
- **Files:** `docs/P1_PRESPILL_CHECK_PLAN.md`, `scripts/exposure_metrics.py`, `scripts/landsat_edge_fraction.py`,
  `validation/p1_prespill_check.py`, `tests/test_p1_prespill_check.py`, `data/external/p1/`,
  `results/p1_prespill/`.
- **Run:** `python -m validation.p1_prespill_check data/external/p1`
- **Result:** "revised". Landsat confirms the post-spill gap (1.15 m/yr) but heavy-oil shore was already
  eroding 0.30 m/yr faster before the spill; headline 0.85 m/yr (0.49 to 1.22); 0.62 to 0.85 across exposure
  adjustments (exploratory). Robust to the P2 measurement problem (0.80 m/yr after filtering).
- **Status:** Under validation. Jaison: Landsat land-fraction maps not very clean; revisit (D10).

### Roadmap and decision register
- `docs/ROADMAP.md` (mirrored to the claude.ai project as `claude/roadmap.md`): module status, the six
  proof-of-concept milestones P1-P6, the full programme M1-M10, and decisions D1-D10.

## 2026-11-11 (session 1, continued): marsh-edge loss from NAIP

### NAIP marsh-edge loss, Barataria Bay
- **Why:** CRMS plots and 30 m Landsat pixels were too coarse for the 10-20 m oiled marsh band.
- **What:** 100 m edge cells from SCAT; NAIP 1 m imagery 2010-2017; land/water per tile (2010 Otsu rule;
  later years a classifier trained on 2010 interior pixels); edge loss vs oiling class within 2 km blocks.
- **Files:** `docs/NAIP_EDGE_LOSS_PLAN.md` (plan, then amendments), `scripts/build_edge_cells.py`,
  `scripts/naip_edge_extract.py`, `validation/naip_edge_loss.py`, `tests/test_naip_edge_loss.py`,
  `data/external/naip_edge/`, `results/naip_edge_loss/`.
- **Run:** `python -m validation.naip_edge_loss data/external/naip_edge`
- **Result:** heavy-oiled edge lost 1.00 m/yr more than clean edge (0.58 to 1.43), rising with oiling class
  (later revised by P1). NAIP 2013 dropped as too hazy (D2).
- **Status:** superseded as headline by P1.

## 2026-11-11 (session 1): first real Deepwater Horizon data

### SCAT shoreline oiling
- NCEI Accession 0163818 Louisiana layers (maximum oiling; all surveys including No Oil Observed).
  `scripts/download_scat.sh`. The NCEI download service failed; the HTTPS archive path works.

### 2010 event study at CRMS marsh stations
- `scripts/match_crms_scat.py`, `validation/oil_event_study.py`, `data/external/scat_dwh/`.
- Result: no detectable effect (20 oiled vs 24 unoiled sites); most stations sit hundreds of metres from the
  oiled edge, so they cannot see it. Status: Completed (null, documented).

### Landsat NDVI recovery, northern Barataria Bay
- `scripts/select_barataria_sites.py`, `scripts/landsat_ndvi.py`, `scripts/pool_ndvi_for_runner.py`,
  `data/external/landsat_barataria/`, `results/satellite/`.
- Result: no detectable drop; placebo check failed; does not reproduce Mo et al. (2017). Status: Completed
  (null, documented).

### Treatment effects from Zengel et al. (2015)
- `src/shoreline_remediation/treatment_effects.py`, `data/external/zengel2015/` (authors' Excel supplement),
  `tests/test_treatment_effects.py`.
- Result: manual cleanup +34 points vegetation cover at year 2 vs untreated (19 to 49); mechanical +5
  (-12 to 22); planting (randomized) +69 points Spartina. Priors only (D3). Status: Completed.

### Dashboard: oil chosen by name
- `src/shoreline_remediation/dashboard.py`, `oil_library.search_options()`, `tests/test_oil_library.py`.
- 1,460 NOAA ADIOS oils; category set from measured API gravity and pour point at the scenario temperature.
  Status: Completed (checked with Streamlit's app tester).

## Earlier (previous chat, restored from zip as commit 6647423)
- Process-model mass-balance fix; ranking fixes (no placeholder scores); marsh recovery model fitted to 63
  published cases (fails baseline, D4); expert scoring protocol; event-study and satellite-recovery code;
  NOAA ADIOS oil library; CRMS marsh data. Details: `docs/PROCESS_MODEL_AUDIT.md`, `docs/RANKING_FIXES.md`,
  `docs/HANDOFF.md`.

## Known open issues
- See `docs/REVIEW_NOTES.md` for the full list of open scientific and technical concerns.
- No soil or sediment chemistry in any model (REVIEW_NOTES E0; `data/meta/planned_variables.csv`).
- D10: land/water classification fails on water-dominated and plume tiles; Landsat maps not clean (Jaison).
- One spill only; transfer shown within Louisiana, not to a new spill (D6).
- Cleanup method per shoreline segment: no public machine-readable records (P3); treated stretches exist only
  as map figures in NOAA TM OR&R 42.
- NAIP absolute edge-loss rates read about 1.2 m/yr below field measurements (P3, analysis C).
- `seaborn` was imported by existing code but missing from `requirements.txt` (now in requirements-analysis.txt).
- `openpyxl` was missing from `requirements.txt` (fixed in P5).
