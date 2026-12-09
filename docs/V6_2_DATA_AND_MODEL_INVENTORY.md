# V6.2 Data and Model Inventory

Baseline: branch `model_v6.2`, created from `model_v6.1` at `d8d4ccc` (9 December 2026). Nothing was committed.
Companion documents: [V6_2_MASTER_PLAN.md](./V6_2_MASTER_PLAN.md), [V6_2_BASELINE_AUDIT.md](./V6_2_BASELINE_AUDIT.md),
[V6_2_HANDOFF.md](./V6_2_HANDOFF.md).

Method: a read-only inventory of `models/`, `data/`, `results/`, `scripts/`, `validation/`, `src/` and `tests/`. The
file sweep was done by helper agents and cross-checked by the coordinating session; where the two disagreed, the value
here is the checked one. Data files were read only for headers, row counts, sizes and their `SOURCE.md` files. No
outcome values were printed, and nothing touching the Texas Tier 2 test (NAIP of the TXY footprint after 2018) was
requested, downloaded or opened.

Status words used below:

- **Registry state**: the `declared_state` in `models/registry.json`. This is the only authoritative status.
- **Runtime use**: where the code actually calls the model, traced from code (see the baseline audit, section 3).

## 1. Models

### 1.1 Registered models with adapters (`models/registry.json` → `models`)

| Registry id | Card | Registry state | What it predicts | Runtime use (verified in code) |
| --- | --- | --- | --- | --- |
| `edge_loss_v1` | `models/p5_edge_loss_v1.json` | validated (DWH Louisiana basins, P2 held-out basins) | Natural marsh-edge loss rate 2010-2015, m/yr, per 100 m ESI 10A edge cell | `run_decision()` reference row (`decision_pipeline._reference_rows` → `registry.EdgeLossV1Adapter`); map forecast card (`point_forecasts.edge_loss_forecast`); site panel (`site_evidence.predict_edge_loss`) |
| `pah_decline_v1` | `models/pah_decline_v1.json` | validated (DWH scope only) | Soil PAH-sum half-life by SCAT oiling class | `run_decision()` reference row (`registry.PahDeclineAdapter`). Not used by the Studio concentration endpoint, which takes a user half-life |
| `composer_natural_recovery_v1` | `models/p5_edge_loss_clean_v1.json` | experimental (D32/R3 bias gate failed) | Natural-recovery baseline for the scenario composer | `scenario_composer` inside `run_decision()` |
| `veg_recovery_v1` | `models/veg_recovery_v1.json` | experimental (card verdict "suggestive") | Vegetation cover lnRR recovery curve | `run_decision()` reference row |
| `mangrove_damage_v1` | `models/mangrove_damage_v1.json` | experimental (one spill, Bahia Las Minas 1986) | Oiled-minus-unoiled prop-root mortality, years 1-5 | `run_decision()` mangrove rows |
| `beach_sand_persistence_v1` | `models/beach_sand_persistence_v1.json` | experimental (gates B-1, B-2 failed) | Time to SCAT endpoint, ESI 3A/4 | `run_decision()` reference only for ESI 3A/4 |

### 1.2 Cards without adapters (`models/registry.json` → `cards_without_adapter`)

| Registry id | Card | Registry state | Runtime use (verified in code) |
| --- | --- | --- | --- |
| `oil_excess_oos_v1` | `models/oil_excess_oos_v1.json` | experimental (gate failed; D37 proposed) | None at runtime |
| `edge_loss_v2` | `models/p5_edge_loss_v2.json` | experimental (gate failed; D38 proposed) | None at runtime |
| `process_model_v2` | `models/process_model_v2.json` | experimental (evidence grade "illustrative: F5 gate failed") | Research page only (legacy, labelled) |
| `pah_hgbr_l1_mono_v1` | `models/pah_hgbr_l1_mono_v1.json` | experimental (V6.1-C gates a-d passed; independent-spill gate not passed) | Models page display only |
| `hier_transfer_v1` (HT-1.0 rev. 2) | `models/hier_transfer_v1.json` | experimental; readiness "not ready" (Tier 1 skill −0.007) | Map forecast card beside `edge_loss_v1`; **default reference retreat rate in the Scenario Studio quick view** (`ui_scenario_quick.model_reference`). Not reachable from `run_decision()` |

### 1.3 Model files not in the registry

| File | What it is | Runtime use |
| --- | --- | --- |
| `models/process_model_v3.json` | V6 Session 4 process model (gate failed); `status: experimental`, `label: illustrative` | Models page ("Research model (not registered)") |
| `models/oil_excess_d32.json` | D32 oil-excess scale (E / E90), five field studies; no status field | Read by the scenario composer inside `run_decision()` as an input scale |

Counts: 13 model JSON files plus `registry.json`; 11 registry entries. `registry.governance_table()` gives 2 validated
and 9 experimental (`process_model_v2` is `experimental`; "illustrative" is only its evidence-grade text). CHANGELOG
says 2/9; `docs/ROADMAP_STATUS.md`, the V6 handoff and `docs/V6_ML_AND_PROCESS_FINDINGS.md` still say 2/8, written
before the HT-1.0 card was registered. The status is written under different field names in the cards (`status`, `state`, `declared_state`, `readiness`,
`verdict`, `label`); only the registry is authoritative.

## 2. Datasets

Totals: `data/` holds 293 files (about 121 MB); `data/external/` holds 39 source folders. `data/raw/` is Git-ignored
and **absent from this checkout**: every pipeline that starts from imagery, DIVER campaign CSVs, lidar or wind records
can be read but not replayed from a fresh clone. `data/meta/catalogue.csv` records a SHA-256 for catalogued files.

### 2.1 By scientific role

| Role | Location | Observed / derived / literature / synthetic | Protection |
| --- | --- | --- | --- |
| Louisiana NAIP edge cells (training and held-out basins for `edge_loss_v1`) | `data/demo/p5_sites.csv`, `p5_sites_clean_lobo.csv` (12,696 cells); `data/external/p2/`, `naip_edge/`, `p1/` | Derived from observed imagery. The folder name "demo" is misleading: these are real NAIP-derived cells (`scripts/build_p5_demo.py`) | `results/p2_basin_holdout/` frozen |
| DWH marsh-soil PAH (`pah_decline_v1`, ML-T2) | Raw DIVER campaign CSVs in `data/raw/` (absent); derived station tables in `results/pah_decline/` | Observed | `results/pah_decline/` frozen |
| Texas Upper Coast TXY cells (Tier 1, opened) | `data/external/txy_marsh_v2/` (CRLF `SHA256SUMS.txt`), `results/txy_edge_v3/cell_results.csv` | Derived from observed imagery; 2012-2016 and 2012-2018 outcomes already opened | TXY-3.0 freeze; protected-baseline digests |
| **Texas Tier 2 (NAIP after 2018 on the TXY footprint)** | **Not in the repository** | Unopened blind test | Must not be requested, downloaded or opened (section 4) |
| External map points (V6.1) | `data/external/map_points_v6_1_tm/` (current), `map_points_v6_1/` (first build, kept), plus `_habitat`, `_naip`, `_imagecheck` siblings | Derived from WorldCover, Landsat, the Global tidal marshes 2020 map, C-CAP, JRC GSW and NAIP | Each has `SOURCE.md` and `SHA256SUMS.txt` |
| HT-1.0 revision 3 covariates | `data/external/ht_rev3/` (raw in `data/raw/ht_rev3/`, absent) | Derived | `SHA256SUMS.txt` |
| International benchmarks | `data/external/grand_bay_gps/`, `ma_shoreline_change/`, `intl_cases/`, Guadalete inputs | Observed | `results/grand_bay_gps/`, `results/guadalete_gv/`, `results/intl_validation*/` frozen |
| Treatment evidence | `data/external/zengel2015/`, `zengel2022/`, `zengel2022_meta/`, `dwh_treatment/`, `results/p3_treatment/` | Literature and observed plot data | NOAA OR&R 42 files expected in `dwh_treatment/` are **absent** |
| Closed chemistry tracks | `data/external/evthd_goa/`; Refugio inputs | Observed | Closed for fitting and validation (EVTHD, Refugio) |
| CWV field data | Not ingested | — | CWV-1.0 NO-GO until custodian answers Q1-Q7 |
| Knowledge base | `data/knowledge/` (screening rules, NOAA ratings, literature effects, evidence verdicts, technologies) | Literature and expert-transcribed | NOAA ESI crosswalks need source verification and human review |
| D14 common schema | `data/schema/` (site, event, observation, intervention, source) | Derived | — |
| Legacy and synthetic | `data/scenario_training_dataset.csv`, `ml_models.make_synthetic_dataset()` | **Synthetic** (rule-generated) | Research page only, labelled "Method test (synthetic data)"; must never be field evidence |
| Expert scoring | `data/expert_scoring_sheet.csv`, `_template.csv` | Template; no expert responses recorded | Expert review must not be claimed |

### 2.2 Provenance gaps

- No `SOURCE.md`: `data/external/landsat_barataria/`, `naip_edge/`, `p1/`, `p2/`, `scat_dwh/`, `zengel2015/`;
  `crms/` has a copied third-party README only; `brazil_2019_beaches/` has phase-1 metadata only.
- `SHA256SUMS.txt` exists only in `ht_rev3/`, `txy_marsh_v2/` and the eight `map_points_v6_1*` folders.
- Ten `results/` folders have no writer found in `scripts/`, `validation/` or `src/` (among them `f2_f3`, `f4_schema`,
  `f6_f7`, `v4_r1r2`, `v5_literature`, `map_points_v6_1_qc`, `external_chem_v1`, `external_chem_v2`,
  `external_beach_mangrove_v1`, `txy_edge_v1`). They are documented only in `docs/`.

## 3. Results directories

59 folders under `results/`. Freeze records (`protocol_freeze.txt`, or `addendum_B_freeze.txt`) exist in 12 of them.
No `results/` folder has a `SHA256SUMS.txt` or manifest; protection relies on the freeze records, the TXY-3.0
`protected_baseline_sha256.json`, `tests/test_external_open_data.py` and the CLAUDE.md hard-stop list.

| Group | Folders |
| --- | --- |
| Frozen (CLAUDE.md and V6 handoff) | `projection_baseline/`, `f5_process/`, `p2_basin_holdout/`, `pah_decline/`, `v5_p0/`, `v5_beach/`, `intl_validation/`, `intl_validation_iv2/`, `intl_validation_iv2_1/`, `grand_bay_gps/`, `guadalete_gv/`, `evthd_qualification/`, `refugio_qualification/` |
| Frozen protocol runs (freeze record) | `txy_edge_v1/`, `txy_edge_v2/`, `txy_edge_v3/`, `external_chem_v1/`-`v3/`, `external_beach_mangrove_v1/`, `external_beach_v2_exploratory/`, `intl_validation_iv2*/`, `grand_bay_gps/`, `guadalete_gv/` |
| V6 and V6.1 outputs (versioned, not frozen by rule) | `f5_process_v3/`, `ml_benchmarks/`, `v6_1_refinements/`, `hier_transfer_v1/`, `map_point_external_check_v1/`, `map_points_v6_1_qc/`, `map_points_v6_1_imagecheck/`, `map_points_v6_1_tm_imagecheck/` |
| Earlier studies | `f2_f3/` to `f11_validation_v5/`, `p1_prespill/`, `p3_treatment/`, `naip_edge_loss/`, `veg_recovery/`, `mangrove/`, `galeta/`, `scenario_composer/`, `historical*/`, `satellite/`, `reproduction/`, `v4_*/`, `v5_1/`, `v5_literature/` and others |

Write guards checked by hand: `validation/f5_process_v3.py` writes only `results/f5_process_v3/` and refuses to rerun
once `summary.txt` exists; `scripts/capture_projection_baseline.py` refuses a non-empty `--out` and documents
`results/projection_baseline/` as read-only.

## 4. Validation protocols and test sets

| Protocol / test | Document | State | Outcome access rule |
| --- | --- | --- | --- |
| P2 basin hold-out (`edge_loss_v1`) | `docs/P2_BASIN_HOLDOUT_PLAN.md` | Scored; validated | Frozen results |
| PAH decline (`pah_decline_v1`) | `docs/PAH_DECLINE_PLAN.md` | Scored; validated (DWH) | Frozen results |
| TXY-1.0 / 2.0 / 3.0 | `docs/GALVESTON_TXY_EDGE_PROTOCOL.md`, `EXTERNAL_RETREAT_PROTOCOL_V2.md`, `_V3.md` | Frozen; TXY-3.0 scored (`edge_loss_v1` worse than no change) | 2012-2018 opened; edge-cell-only retest needs a new frozen protocol |
| HT-1.0 | `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` | Draft, **not frozen**, development stopped at rev. 2 | Tier 2 (Texas NAIP after 2018) unspent; no request, download or opening without a new owner decision and a freeze record |
| IV-2 / IV-2.1 (Massachusetts) | `docs/EXTERNAL_RETREAT_PROTOCOL.md`, addendum | Frozen; scored | Frozen results |
| GB-1.0, GV-1.0 | `docs/GRAND_BAY_GPS_PROTOCOL.md`, `docs/GUADALETE_GV_1_0_PROTOCOL.md` | Frozen; scored (benchmarks, not validation) | Frozen results |
| MPX-1.0 | `docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md` | Committed before scoring; scored once (Grand Bay; three locations not assessed) | A new version (MPX-1.1) is needed for any change |
| CHEM-1.1 / 2.0 / 3.0 | `docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL*.md` | Frozen; CHEM-3.0 descriptive single station | EVTHD and Refugio closed |
| BEACH-MANGROVE-1.0 / 2.0 | `docs/EXTERNAL_BEACH_MANGROVE_PROTOCOL*.md` | NO-GO (protocol contamination) / exploratory | Not confirmatory |
| CWV-1.0 | `docs/CWV_FIELD_TRANSECT_PROTOCOL.md` (+ `.sha256`), `docs/CWV_QUALIFICATION_MATRIX.md` | NO-GO | Do not read CWV site-level archives |
| V6.1 refinements A/B/C | `docs/V6_1_REFINEMENT_PROTOCOL.md` | Scored; C registered as experimental | Re-testing on the same 61 stations needs a correction or an independent hold-out |
| GRIIDC aggregate PAH | — | Held (blinding lapsed through a web search) | Cannot be presented as blind |

Hash verification results for the frozen protocol files are in the baseline audit, section 5.

## 5. Geospatial pipelines

Scripts that import `rasterio`, `geopandas`, `shapely`, `pyproj`, `pystac_client`, `planetary_computer` or Earth Engine:

| Pipeline | Scripts | Inputs | Outputs |
| --- | --- | --- | --- |
| Louisiana NAIP edge cells | `scripts/build_edge_cells.py`, `naip_edge_extract.py`, `assign_basins.py`, `exposure_metrics.py` | NAIP (raw, absent) | `data/external/naip_edge/`, `p2/` |
| Landsat edge fraction and NDVI | `scripts/landsat_edge_fraction.py`, `landsat_ndvi.py`, `gee_export_ndvi.py` | Landsat (raw, absent) | `data/external/p1/`, `landsat_barataria/` |
| Texas TXY | `scripts/run_txy_edge_v2.py`, `run_txy_edge_v3.py` (+ `naip_edge_extract.py`) | NAIP 2012/2016/2018 | `data/external/txy_marsh_v2/`, `results/txy_edge_v*/` |
| V6.1 map points | `scripts/build_map_points.py`, `check_map_point_habitat.py`, `build_map_points_naip.py`, `build_map_point_image_check.py` | WorldCover, Landsat, tidal-marsh map, C-CAP, JRC GSW, NAIP 2014/2021 (MA, MS only) | `data/external/map_points_v6_1*/`, `results/map_points_v6_1*/` |
| MPX-1.0 | `validation/map_point_external_check.py` | Landsat epochs, GB-1.0, MA transects | `results/map_point_external_check_v1/` |
| HT-1.0 rev. 3 covariates | `scripts/ht_rev3_covariates.py` | Lidar DEMs, 3DEP, CO-OPS wind | `data/external/ht_rev3/` |
| Other | `scripts/build_beach_series.py`, `fetch_ma_shoreline_change.py`, `fetch_soil_layers.py`, `validation/p3_treatment_erosion.py`, `scripts/walkthrough_deck/naip_pair2.py` | Various | Various |

Code paths that could reach Texas imagery after 2018 (not executed): `scripts/naip_edge_extract.py --years`,
`scripts/freeze_hier_transfer.py --test-years`. `hier_transfer.assert_no_test_outcomes` is the leakage guard.

## 6. Source code

`src/shoreline_remediation/`: 113 Python files, 37,171 lines.

| Layer | Modules |
| --- | --- |
| Entry and navigation | `dashboard.py`, `ui_nav.py`, `ui_landing.py` |
| Comprehensive map | `ui_atlas.py`, `atlas_points.py`, `atlas_habitat.py`, `atlas_naip.py`, `point_forecasts.py`, `ui_site_panel.py`, `ui_click_map.py`; unused: `ui_map.render_map`, `ui_intl_cases.render_world_map` / `render_explorer` |
| Scenario Studio | `ui_scenario_studio.py`, `ui_scenario_quick.py`, `ui_scenario_bundle.py`; package `scenario_studio/` (workspace, editor, equations, retreat/cover/concentration, analysis, sensitivity, compare, bundle, report, replay, badges, screening, evidence, quick, CLI) |
| Evidence Assessment | `site_view.py` → `ui_pipeline.py` → `decision_pipeline.py` (`run_decision`); `site_evidence.py`, `registry.py`, `assessment_screening.py`, `scenario_composer.py`, `treatment_effects.py`, `knowledge.py`, `habitat.py`, `literature_priors.py`; UI `ui_results.py`, `ui_evidence.py`, `ui_decision_board.py`, `ui_compare.py`, `ui_report.py`, `recovery_view.py`, `recovery_trajectories.py` |
| Projections | `projections/` (projection, cover, pah, exposure, runner, slice, inventory, catalogue, evaluation, whatif) |
| Models and benchmarks (offline) | `hier_transfer.py`, `ml_benchmark.py`, `process_model.py`, `shoreline_transport.py`, `model_validation_data.py`, `model_scorecard.py`, `diver_soil.py`, `beach_model.py`, `mangrove_model.py`, `marsh_recovery_model.py` |
| Treatment data | `treatment_records.py` (schema, georeferencing, cell join; **no importer in `src/`**, used by `validation/treatment_data_readiness.py`) |
| Provenance | `integrity.py`, `provenance.py`, `evidence_catalog.py`, `benchmark_evidence.py` |
| Legacy (Research page only, labelled) | `decision_framework.py`, `fast_engine.py`, `ml_models.py`, `scenario_runner.py`, `noaa_crosswalk.py`, `comparison.py`, `ui_scenario.py`, `ui_future_scenarios.py` |
| Offline only (tests or scripts) | `train_models.py`, `run_benchmark.py`, `expert_scoring.py`, `adaptive.py`, `process_uncertainty.py`, `training_pipeline.py` |

`src/shoreline_remediation/__init__.py` imports the legacy GPR and fast-engine stack eagerly, including for the
`scenario_studio` CLI.

## 7. Dashboard pages

`ui_nav.PAGES` defines five pages; `dashboard.main` routes them.

| Page (`ui_nav` key) | Module | Notes |
| --- | --- | --- |
| Map & Studio (`landing`) | `ui_landing.render_landing` → `render_comprehensive` (map, `ui_atlas`) or `ui_scenario_studio.render_studio` (any shoreline point); `ui_intl_cases` supplies the view constants | `?page=studio` alias in `ui_nav.PAGE_ALIASES`; `qlat`, `qlon`, `qshore` read by `ui_scenario_quick._apply_link` |
| Assessment (`site`) | `site_view.render_site_evidence` | Authoritative Evidence Assessment |
| Evidence (`evidence`) | `ui_evidence_explorer.render_evidence` | Evidence and benchmarks; benchmarks are not validation |
| Models (`models`) | `ui_models.render_models`, `ui_model_overview.py` | "Models at a glance", V6 benchmark tabs, V6.1 refinements |
| Research (`legacy`) | `ui_scenario.py` (`render_scenario_view`), `ui_future_scenarios.py` | `LEGACY_WARNING`; synthetic method test |

## 8. Tests

105 `tests/test_*.py` files plus `tests/_nav.py`; about 1,424 test functions before parametrisation. There is no
`pytest.ini`, `pyproject.toml` or `conftest.py`; the suite runs with `python -m pytest -q -p no:cacheprovider`.
The baseline run of this session is in the baseline audit, section 2.
