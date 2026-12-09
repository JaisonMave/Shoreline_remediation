# V6.2 Baseline Audit (Session 1)

Date: 9 December 2026. Branch `model_v6.2`, created from `model_v6.1` at `d8d4ccc` ("Registry: word the HT-1.0
habitat scope with the tidal-marsh map"). Plan: [V6_2_MASTER_PLAN.md](./V6_2_MASTER_PLAN.md). Inventory:
[V6_2_DATA_AND_MODEL_INVENTORY.md](./V6_2_DATA_AND_MODEL_INVENTORY.md). Ledger: [V6_2_HANDOFF.md](./V6_2_HANDOFF.md).

Scope: a read-only audit. Apart from the four new `docs/V6_2_*.md` files, no repository file was changed, nothing was
committed or pushed, no model or registry state changed, `run_decision()` was not modified, and no frozen artifact
was written. No Texas NAIP after 2018 was requested, downloaded or opened; no CWV, EVTHD or Refugio outcome was read.

Method: the coordinating session inspected the repository state, ran the test suite, read the governing documents and
reviewed the results of four read-only helper audits (pathway trace and scientific governance on Sonnet; file
inventory and documentation consistency on Haiku). Every high- and medium-severity finding below was checked again by
the coordinating session in code or by running the pipeline; where a helper was wrong, the correction is stated.
Tags: **[V]** verified by reading code or recomputing; **[D]** taken from documents.

## 1. Repository state

| Item | Value |
| --- | --- |
| Session start branch | `ccr-654e8995-mrwh92`, at `d8d4ccc`, working tree clean, no stash |
| `model_v6.1` / `origin/model_v6.1` | Both `d8d4ccc` (fetched 9 Dec 2026) |
| `origin/model_v6.2` | Does not exist |
| Branch created | `model_v6.2` from `model_v6.1` (local only; not pushed) |
| Uncommitted user changes | None |
| Python / key packages | Python 3.13.18; numpy 2.5.3, pandas 3.0.5, scikit-learn 1.9.1, scipy 1.18.1, streamlit 1.68.0, xgboost 3.4.1, geopandas 1.2.1, rasterio 1.5.2, statsmodels 0.15.0, pytest 9.1.1 (installed from `requirements-analysis.txt`) |
| Git-ignored local stores | `data/raw/` absent in this checkout |

## 2. Test baseline

| Item | Value |
| --- | --- |
| Command | `python -m pytest -q -p no:cacheprovider --tb=short -rfEs` (repository root) |
| Started / finished (UTC) | 2026-12-09 03:09:53 / 03:26:51 (1,016.87 s) |
| Result | **2000 passed, 3 skipped, 0 failed**, exit code 0; 3,255 warnings (mostly statsmodels and numerical runtime warnings from analysis tests) |
| Skipped | `tests/test_grand_bay_gps.py:231`, `tests/test_guadalete_qualification.py:46` and `tests/test_refugio_qualification.py:88`; each needs a Git-ignored raw archive that is absent from this checkout |
| Side effects | `git status` afterwards showed only the four new V6.2 documents; the run changed no tracked file |

This equals the last recorded V6.1 run (2000 passed, 3 skipped, 0 failed), so V6.2 starts from a green, reproduced
baseline on Linux.

Earlier recorded full-suite runs, for comparison: 2000 passed, 3 skipped, 0 failed (8 Dec 2026, Models-at-a-glance
record, V6 handoff); 1982 passed, 3 skipped (8 Dec, tidal-marsh rebuild). README and `docs/ROADMAP_STATUS.md` still
quote 1,278 passed (27 Nov).

Targeted runs by the helper audits during this session: `tests/test_current_status_docs.py` 27 passed;
`tests/test_hash_policy.py`, `test_external_open_data.py`, `test_data_catalogue.py`, `test_hier_transfer.py` 128 passed.

## 3. Execution pathways (traced in code) [V]

Paths are relative to `src/shoreline_remediation/`.

### 3.1 Comprehensive map

`dashboard.main` → `ui_nav.render_nav` → `ui_landing.render_landing` → `render_comprehensive` → `ui_atlas.render_map`
→ `atlas_points.layer_points` over `load_points`.

- Louisiana: `data/demo/p5_sites.csv`, in-scope ESI 10A cells, sampled to 1,500 per basin.
- Texas: `data/external/txy_marsh_v2/prefeatures.csv`, joined with `cell_id` and the opened `rate_2018` from
  `results/txy_edge_v3/cell_results.csv`.
- External: `data/external/map_points_v6_1_tm/points_inputs.csv` (tidal-marsh rebuild).
- Clicks: `ui_atlas.picked` → `handle_pick` → `select_point`. A Louisiana cell routes to `ui_site_panel`. Forecasts go
  through `point_forecasts.forecast_point`.
- URL: `?page=studio` through `ui_nav.PAGE_ALIASES`, `go` and `url_page`. `qlat`, `qlon`, `qshore` are read once per
  session by `ui_scenario_quick._apply_link` and written back by `_write_link`.

### 3.2 `edge_loss_v1`

- Coefficients: `models/p5_edge_loss_v1.json` through `site_evidence.load_model`.
- Computation: `site_evidence.predict_edge_loss`. Scope flags come from `site_evidence.site_flags`. `forecastable` is
  true for any salt-marsh point with valid inputs; `validated_scope` is true only for an in-scope cell with no
  extrapolation reason.
- Map label: `point_forecasts.edge_loss_forecast` gives "Validated (within scope)" or "Extrapolation".
- Pipeline: `decision_pipeline._reference_rows` → `registry.EdgeLossV1Adapter`. Outside the validated scope it applies
  `_outside_fields`, which caps the displayed grade.

### 3.3 HT-1.0 revision 2

- `point_forecasts.ht_forecast` re-implements the card formula from `models/hier_transfer_v1.json`. A second
  implementation is in `hier_transfer.Structure`.
- Called from `point_forecasts.forecast_point`, `ui_atlas` (forecast card) and `ui_scenario_quick` (model reference
  and default reference rate).
- Not imported by `decision_pipeline`, `registry`, `ui_pipeline` or `site_view`, so it cannot reach `run_decision()`.
- `calibration=None` (the prior) is used only at the external locations and for typed inputs. Louisiana cells use
  calibrated site terms that include the cell's own training data, and Texas uses a term calibrated on the opened
  2012-2018 rates.
- "Not ready" is shown as `point_forecasts.HT_GRADE`, an experimental pill on the map, and a "development, not ready"
  source label in Studio.

### 3.4 Scenario Studio

- Page: `ui_scenario_studio.render_studio` → `ui_scenario_quick.render_quick` → `scenario_studio/quick.py`
  (`build`, `run`, `ranges`).
- Equations (`scenario_studio/equations.py`): `retreat_piecewise_rate/1`, `retreat_decaying_excess/1`,
  `cover_temporary_change/1`, `cover_logistic_recovery/1`, `concentration_first_order/1`. Shared kernels are in
  `projections/projection.py` and `projections/cover.py`.
- Provenance badges: `scenario_studio/badges.py`. Curve shape: `ui_scenario_quick._shape_picker`.
- Exclusion and harm annotations come from `scenario_studio/technique_screening.json` through `screening.py`, only
  for an explicit `technique_code`.
- CLI replay: `python -m src.shoreline_remediation.scenario_studio` → `replay.write_run`.
- The `scenario_studio` package never calls `run_decision()`. The quick-view **page** does: see finding F2.

### 3.5 Evidence Assessment

`dashboard.main` → `site_view.render_site_evidence` → `run_request` / `_run_spec` → `ui_pipeline.decision_for_site`
or `decision_for_scenario` (both `st.cache_data`) → `decision_pipeline.run_decision`.

- Knowledge tables: `habitat.csv`, `screening_rule.csv`, the NOAA response ratings and their mapping,
  `noaa_oil_category.csv`, `mangrove_screening.csv`, `evidence_verdicts.csv`, `treatment_conditions.csv`,
  `literature_effects.csv`, `technology.csv`.
- Registry models: `edge_loss_v1`, `pah_decline_v1`, `veg_recovery_v1`, `composer_natural_recovery_v1`,
  `mangrove_damage_v1`, and `beach_sand_persistence_v1` (ESI 3A/4 only).
- Composer inputs: `p5_edge_loss_clean_v1.json`, `oil_excess_d32.json`, Zengel 2015 through `treatment_effects.py`,
  and `results/p3_treatment/A_prespill_adjusted.csv`.
- Legacy pathways reachable from the dashboard, only through the Research page with `LEGACY_WARNING`:
  `ui_scenario` → `decision_framework.HybridDecisionModel`, `fast_engine`, `ml_models` (GPR on
  `make_synthetic_dataset`, labelled "Method test (synthetic data)"), `scenario_runner`, `noaa_crosswalk`,
  `process_model`.
- Reached only from tests or scripts: `train_models`, `run_benchmark`, `expert_scoring`, `adaptive`,
  `process_uncertainty`. `comparison.py` raises if a synthetic estimate reaches runtime.

### 3.6 PAH prediction

- `pah_decline_v1` (`registry.PahDeclineAdapter`) feeds `run_decision()` as a natural-recovery reference row.
- `pah_hgbr_l1_mono_v1`, `process_model_v3` and `process_model_v2` are outside the decision path. They are shown on
  the Models page; `process_model_v2` is also on the Research page.
- The Studio concentration endpoint uses a user-entered half-life (`concentration_first_order/1`), not a PAH model.

### 3.7 Remediation recommendation

- Categories are assigned only by `decision_pipeline._category`, a pure function of the evidence class letter,
  evidence state, scope tier and prerequisite exclusion.
- "Recommended" requires class A and scope tier "validated". The assumed ecological score is used only for ordering.
- No ML score or synthetic dataset can reach a category: grep of `decision_pipeline`, `site_view`, `ui_results` and
  `scenario_composer` is clean.
- The code has six categories, including `CAT_NO_BENEFIT`; CLAUDE.md lists five.

## 4. Findings: documented vs actual behaviour

Severity: **H** high, **M** medium, **L** low. "Fix path" names the master-plan task.

| # | Sev. | Finding | Evidence | Fix path |
| --- | --- | --- | --- | --- |
| F1 | **H** | The `pah_decline_v1` half-life row is returned as `state: validated`, `scope: in range` for any salt-marsh run, including a generic scenario with no location whose scope tier is `experimental`. `PahDeclineAdapter` ignores geography and `_reference_rows` does not apply `_outside_fields` to the PAH row. This conflicts with the 8 Dec owner decision (out-of-scope numbers are labelled extrapolations) and with "validated within DWH only". | [V] reproduced: `run_decision(Scenario(shoreline_type="salt_marsh", wave_exposure="moderate", oil_category="medium"), habitat="salt_marsh", oiling_class="heavy")` gives `scope_tier="experimental"` and PAH row `state="validated"`, `scope="in range"`, no `outside_validated_scope`. Code: `registry.py` `PahDeclineAdapter.predict`; `decision_pipeline._reference_rows` | 3.3(b); **needs owner authorisation (D3)** because it changes `run_decision()` output |
| F2 | M | The Studio quick-view page runs the Evidence Assessment pipeline on every render (`ui_scenario_quick._recommendation` → private `site_view._run_spec` → `ui_pipeline.decision_for_*` → `run_decision`). `ui_scenario_studio.py` says the Assessment is reached "only through its own page button". The scenario arithmetic does not depend on the result: a pipeline error is caught and the trajectories still render, so the CLAUDE.md rule "must not require `run_decision()`" holds in substance. | [V] `ui_scenario_quick.py` (`_recommendation`, called from `render_quick`); docstring `ui_scenario_studio.py` lines 1-9 | 5.3 |
| F3 | M | HT-1.0 governance text disagrees with its owner-approved use. The card's intended use reads "Display only … Not used by run_decision()", the protocol header says "not registered and not used by `run_decision()` or the dashboard", and the `hier_transfer.py` docstring says it is not wired into the dashboard. In fact it is a registered experimental card, shown on the map, and is the **default reference retreat rate** in the Studio quick view (V6.1 owner decision). | [V] `models/registry.json` (`cards_without_adapter`); `ui_scenario_quick.model_reference`; `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` line 6; [D] V6 handoff "V6.1 comprehensive map" | 3.2 |
| F4 | M | The Studio default reference rate is HT-1.0 rev. 2, a development model that ties no change in Texas (Tier 1 skill −0.007; Texas structure weight 0). It is saved as a "Derived" input, and external points use the uncalibrated prior. | [V] `ui_scenario_quick.py` model reference block; card diagnostics | 3.4b; owner decision D9 |
| F5 | M | The same Louisiana cell is "Validated (within scope)" on the map card but "Extrapolation" in Studio, because the quick view passes status `external_point` without coordinates. The map card also labels in-sample training cells "Validated". HT-1.0 values in Louisiana use in-sample site terms. | Pathway audit [V]; code in `ui_scenario_quick.py` (model inputs / reference) and `point_forecasts.edge_loss_forecast` | 3.3(a) |
| F6 | M | The `edge_loss_v1` scorecard (`model_scorecard.py`) and registry evidence list only the Louisiana held-out basins. TXY-3.0 (MAE 2.129 against no change 1.946), IV-2 and GV-1.0 (never beat persistence) are absent from the card, so the Models page shows the favourable evidence only. | [V] `model_scorecard.py` edge-loss block cites P2 basins only; [V] TXY-3.0 numbers recomputed by the governance audit | 3.1, 3.4a |
| F7 | M | The Studio quick-view model metrics give their 90% intervals only in a help tooltip, with level and status ("Development model, not ready", or the `edge_loss_v1` grade) but no interval method. CLAUDE.md requires method, level, validation status and scope for every displayed interval. The same block always calls `edge_loss_forecast(values, "external_point", …)`, which is the cause of F5. | [V] `ui_scenario_quick.py`, model reference metrics (`c1.metric` / `c2.metric`) | 5.4 |
| F8 | M | `pah_hgbr_l1_mono_v1` uses `lat` and `lon` as features. CLAUDE.md treats coordinate features as within-region interpolation, and the card's limits do not say so. The model is experimental and not in any decision path. | [V] `models/pah_hgbr_l1_mono_v1.json` `features` | 3.4a |
| F9 | M | Registry count statements disagree. `registry.governance_table()` gives 2 validated and 9 experimental (CHANGELOG agrees). `docs/ROADMAP_STATUS.md`, the V6 handoff and `docs/V6_ML_AND_PROCESS_FINDINGS.md` say 2/8, written before the HT-1.0 card was registered. Cards record status under six different field names; `process_model_v2`'s card says "illustrative", the registry says experimental. | [V] `registry.governance_table()` | 6.3 |
| F10 | M | Current-status documents are stale. README presents V5.5 / `model_v5_5` as current and quotes 1,278 tests; `docs/ROADMAP_STATUS.md` is titled "current V5.5 summary"; CLAUDE.md and AGENTS.md call V6 the "active next upgrade"; AGENTS.md lacks the V6.1 Comprehensive map paragraph; `docs/ARCHITECTURE_FOUNDATION.md` has no V6 content; the V6 handoff's "Next Precise Task" asks for a PR against `model_v5_5`. | Doc-consistency audit, checked against the files [V] | 6.3 (CLAUDE.md/AGENTS.md edits need owner approval) |
| F11 | M | External map-point habitat is weak. The repository's own blind visual check (AI-labelled, one labeller) agrees with the marsh flag at 25 of 54 sampled points, and only Grand Bay is "largely confirmed". NAIP and Landsat trends at the same points disagree by about 1 m/yr. Yet the map offers a forecast at every one of the 146 marsh points, with per-location warnings. | [D] V6 handoff and CHANGELOG; governance audit counts from `results/map_points_v6_1_tm_imagecheck/` | 2.3, 2.4, 2.5; D1, D2 |
| F12 | L | The `edge_loss_v1` reference-row note in `decision_pipeline` reads "held out by basin; the interval is for one cell" beside the all-cell-fit deployed model's interval. This describes the validation design, not how the interval was obtained. | [V] `decision_pipeline.py` edge-loss reference row | 5.4 (wording change needs authorisation) |
| F13 | L | `models/oil_excess_d32.json` has no status field and no registry entry, yet the composer inside `run_decision()` reads it as an input scale. `models/process_model_v3.json` is unregistered, as the docs intend. | [V] | 6.3 (document) |
| F14 | L | Duplicates: the HT formula exists in `point_forecasts.ht_forecast` and `hier_transfer.Structure`; `conformal_offsets` exists in `hier_transfer.py` and `ml_benchmark.py`. The registry text for `pah_hgbr` says "not shown elsewhere", but the Models page shows it. `PahDeclineAdapter` substitutes 50.0 years when a half-life is `None` (the pipeline handles that case before display). | [V] | 3.2, 5.6 |
| F15 | L | Unused UI code: `ui_map.render_map`, `ui_map.coordinate_check`, `ui_intl_cases.render_world_map` and `render_explorer`, `atlas_points.EXT_PATH_WORLDCOVER`. `treatment_records.py` has no importer in `src/` (only `validation/treatment_data_readiness.py`). The `dashboard.py` and `ui_landing.py` docstrings describe three map modes; there are two. `__init__.py` imports the legacy GPR stack eagerly. | Pathway audit [V] | 5.3, 5.6; D7 |
| F16 | L | `data/demo/` holds real NAIP-derived training cells; the name "demo" invites them to be read as synthetic. | [V] `scripts/build_p5_demo.py`, model cards | 2.1 (`SOURCE.md` states it) |

Helper findings that were **not** confirmed:

- "CHANGELOG's 2/9 registry count is wrong". It is right; the other documents are stale (F9).
- "`validation/f5_process_v3.py` writes `results/f5_process/`". It only reads it and writes `results/f5_process_v3/`,
  refusing to rerun once `summary.txt` exists.
- "Registry has one card without an adapter". It has five.

## 5. Protected assets, frozen protocols, hold-outs and prohibited access

### 5.1 Integrity check results [V]

Recomputed by the governance audit with `integrity.file_sha256` under `docs/HASH_POLICY.md` (LF-normalised or raw,
as each record declares):

- Every protocol freeze record matches: TXY-1.0 to 3.0, CHEM-1.1 to 3.0, BEACH-MANGROVE-1.0 and 2.0, GB-1.0, GV-1.0,
  MPX-1.0, the V6.1 refinement protocol, IV-2.0 (frozen copy and `evaluation.py`), IV-2.1 Addendum B, and CWV-1.0
  (raw CRLF bytes).
- `results/txy_edge_v3/protected_baseline_sha256.json`: 138 of 138 present files match (35 raw, 103 after LF→CRLF).
  Its 12 `data/raw/` entries cannot be checked here.
- `final_integrity.json`: 13 of 13 match. Every committed `SHA256SUMS.txt` matches.
- Git history: every frozen protocol, frozen results folder and `models/process_model_v2.json` has a single commit,
  so none changed after its freeze. The live IV-2 protocol files gained appended sections outside the checksum, by
  design.

### 5.2 Protected paths

Read-only for V6.2: `results/projection_baseline/`, `results/f5_process/`, `models/process_model_v2.json`,
`results/p2_basin_holdout/`, `results/pah_decline/`, `results/v5_p0/`, `results/v5_beach/`, `results/intl_validation/`,
`results/intl_validation_iv2/`, `results/intl_validation_iv2_1/`, `results/grand_bay_gps/`, `results/guadalete_gv/`,
`results/evthd_qualification/`, `results/refugio_qualification/`, `results/txy_edge_v1/`–`v3/`, `results/external_*/`,
every `protocol_freeze.txt`, `docs/CWV_FIELD_TRANSECT_PROTOCOL.md` and its `.sha256`, and every frozen protocol
document listed in the inventory, section 4.

Gaps: `results/guadalete_gv/` is not in the protected-baseline manifest; the V6 and V6.1 output folders
(`f5_process_v3`, `ml_benchmarks`, `v6_1_refinements`, `hier_transfer_v1`, `map_point_external_check_v1`,
`map_points_v6_1_*`) are in no manifest. Plan task 6.2 adds a V6.2 manifest at a new path.

### 5.3 Independent hold-outs and closed tracks

| Set | State | Rule |
| --- | --- | --- |
| **HT-1.0 Tier 2: Texas NAIP of the TXY footprint after 2018 (2020, 2022, 2024 if published)** | **Unspent; the only unopened blind test** | Not requested, downloaded or opened without a new owner decision, a frozen protocol and a freeze record. No Tier 2 scorer exists. |
| Texas 2012-2016 and 2012-2018 | Opened (TXY-3.0) | Calibration and diagnostics only; no test or skill claim |
| CWV-1.0 field transects | NO-GO | Do not read CWV site-level archives until custodian answers Q1–Q7 |
| EVTHD, Refugio PAH | Closed | No fitting, scoring, promotion or validation claim |
| GRIIDC aggregate PAH | Held | Blinding lapsed through a web search; cannot be presented as blind |
| BEACH-MANGROVE sources | Quarantined | Protocol contamination; not confirmatory |
| `pah_hgbr_l1_mono_v1` same 61 stations | Spent for V6.1-C | Re-testing needs a correction or an independent hold-out |

Metadata check that no Tier 2 data are present [V]:

- `data/external/map_points_v6_1_tm_naip/naip_trend.csv` and the first-build `naip_trend.csv` contain only
  Massachusetts and Mississippi, NAIP 2014→2021. They were checked from the state and year columns only.
- The TXY scene inventory holds only 2012, 2016 and 2018 acquisitions.
- No file under `data/` or `results/` carries a Texas 2019-2024 name.
- `data/external/ht_rev3/` uses pre-2013 inputs only.

Code paths that could reach Tier 2 if misused (not executed): `scripts/naip_edge_extract.py --years`,
`scripts/freeze_hier_transfer.py --test-years`. `hier_transfer.assert_no_test_outcomes` guards by column name only.

Other hazards:

- `data/external/dwh_treatment/CWV_Feb2011_FieldObservations.tar` is a committed CWV site-level archive. No code reads
  it. It must not be opened while CWV-1.0 is NO-GO.
- Freeze timing is self-attested. The 7 Dec freezes and their results were committed together (`4c13d75`), so Git
  cannot prove freeze-before-outcome.
- The CRLF-byte digests (`txy_marsh_v2`, the protected-baseline manifest) verify on Linux only after re-expansion or
  with `.gitattributes`.

### 5.4 Prohibited outcome access in V6.2

No V6.2 task may read:

- Texas NAIP after 2018;
- CWV site-level observations;
- EVTHD or Refugio concentrations for fitting or scoring;
- any outcome column of a dataset whose protocol is not frozen.

QA scripts print counts, not outcome values. The map's display of the opened TXY `rate_2018` is pre-existing and is
not a new access.

## 6. Reusable functions for V6.2 [V]

| Purpose | Function (module) |
| --- | --- |
| Map points | `load_points`, `point_by_id`, `nearest_point` (`atlas_points`); `habitat_check`, `location_warning` (`atlas_habitat`); `naip_trend` (`atlas_naip`) |
| Forecast and scope | `input_problems`, `why_no_number`, `forecast_point`, `edge_loss_forecast`, `ht_forecast` (`point_forecasts`); `site_flags`, `input_problems`, `predict_edge_loss`, `treatment_evidence` (`site_evidence`); `_outside_fields` (`decision_pipeline`, private) |
| Integrity | `file_sha256`, `sha256_bytes` (`integrity`); `scripts/build_catalogue.py`; freeze verification in `tests/test_external_open_data.py`; `hier_transfer.assert_no_test_outcomes` |
| Regional validation | `grouped_folds`, `run_outer_cv`, `nested_residuals`, `conformal_offsets`, `class_offsets`, `point_metrics`, `group_coverage`, `block_bootstrap_mae_diff` (`ml_benchmark`); `calibrate_site`, `cross_fit` (`hier_transfer`); `records`, `table` (`model_scorecard`) |
| Treatment evidence | `TreatmentRecord`, `validate_record`, `status_from_label`, `validate_georef`, `join_cells`, `overlap_audit` (`treatment_records`); `validation/treatment_data_readiness.py`; `_verdict_rows`, `_aggregate_verdicts` (`decision_pipeline`, read-only); `knowledge.noaa_rating`; `technique_codes`, `habitat_annotation` (`scenario_studio.screening`); Bay Jimmy adapter (`scenario_studio/evidence.py`) |
| Dashboard | `model_inputs`, `model_reference` (`ui_scenario_quick`); `scenario_studio.badges`; `ui_atlas.forecast_card`; `ui_nav.go`, `url_page`; `ui_pipeline.decision_for_site` / `decision_for_scenario` (prefer these to `site_view._run_spec`) |

## 7. Readiness for V6.2 objectives

| Objective | Baseline | Main gaps | Blocked on |
| --- | --- | --- | --- |
| Geospatial data quality | Map shows three layers; habitat checks and warnings exist; external points derived from other sensors | Weak external habitat confirmation (F11); six data folders without `SOURCE.md`; raw data not replayable; no per-point QC flag table; trend-input disagreement of about 1 m/yr | D1, D2; a second labeller |
| Regional model reliability | Two validated models, DWH Louisiana only; no external marsh test beat persistence except Grand Bay MPX-1.0 (11 correlated units) | No region × model matrix; one-sided scorecards (F6); label inconsistencies (F1, F5, F7) | D3, D4, D9 |
| Treatment-response evidence | Schema and Bay Jimmy adapter exist; 0 of 16 readiness rows beyond description | OR&R 42 not ingested; CWV NO-GO; no descriptive treatment view in the UI | D5, D6 |
| Stakeholder usability | Five pages; Studio quick view; Models-at-a-glance | Contradictory labels; stale docs; unbrowsed changes since the last browser check | D7 |
