# V6.2 Handoff Ledger

Plan: [V6_2_MASTER_PLAN.md](./V6_2_MASTER_PLAN.md). Baseline: [V6_2_BASELINE_AUDIT.md](./V6_2_BASELINE_AUDIT.md).
Inventory: [V6_2_DATA_AND_MODEL_INVENTORY.md](./V6_2_DATA_AND_MODEL_INVENTORY.md). Governance: [CLAUDE.md](../CLAUDE.md).
Previous ledger: [V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md) (V6 Sessions 1–7 and V6.1).

## Start-of-session checklist

1. `git status`, `git branch --show-current`, `git log --oneline -5`. Work on `model_v6.2`. Stop if there are
   uncommitted changes you did not make.
2. Read this ledger and the master plan section for your session. Read the baseline audit sections it cites.
3. Re-read the hard stops below.
4. Run the targeted tests for the modules you will touch before changing them.

## Hard stops (every session)

- Do not request, download or open Texas NAIP of the TXY footprint after 2018 (HT-1.0 Tier 2). Do not run
  `scripts/freeze_hier_transfer.py`. Keep every Texas imagery command bounded to years ≤ 2018.
- Do not open `data/external/dwh_treatment/CWV_Feb2011_FieldObservations.tar` or any CWV site-level archive
  (CWV-1.0 NO-GO).
- Do not fit or score on EVTHD or Refugio concentrations. Do not present GRIIDC aggregate PAH as blind.
- Do not write to protected paths (baseline audit, section 5.2). Write V6.2 outputs to `results/v6_2_*/`.
- Do not change `decision_pipeline.run_decision()` without a recorded owner authorisation naming the change.
- Do not change registry states. Do not add ML models.
- Do not commit or push without explicit owner authorisation in that session.
- Freeze a protocol before reading any outcome it scores, and read outcomes only through a script that verifies the
  freeze first.

## Session register

| Session | Scope | Status | Record |
| --- | --- | --- | --- |
| 1 | Baseline audit | **Complete, 9 Dec 2026; uncommitted** | Below |
| 2 | Geospatial data quality (habitat qualification, HQ-1.0) | **Complete, 9 Dec 2026; uncommitted** | Below |
| 3 | Regional modelling and validation | **Complete, 9 Dec 2026; no model fitted; uncommitted** | Below |
| 4 | Treatment-response evidence | **Complete, 9 Dec 2026; no analysis justified; uncommitted** | Below |
| 5 | Dashboard refinement | **Complete, 9 Dec 2026; presentation only; uncommitted** | Below |
| 6 | Integration and release (independent release review) | **Review complete, 9 Dec 2026: research RC, GO with conditions; uncommitted** | Below |

## Owner decisions

| Id | Decision | State |
| --- | --- | --- |
| D1 | External map-point inventory (tidal-marsh rebuild or first build) | Open |
| D2 | Restrict external map to habitat-confirmed locations, or keep all six with warnings | Open |
| D3 | Authorise labelling the PAH reference row as an extrapolation outside DWH context (changes `run_decision()` output) | Open |
| D4 | Show local baselines beside model forecasts outside DWH scope | **Decided 9 Dec 2026: yes. Show no change and the regional mean** (Session 5) |
| D5 | Obtain NOAA OR&R 42 PDF and zone layer | **PDF obtained 9 Dec 2026** (owner-approved download; `data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf`). Not georeferenced; there is no zone layer |
| D6 | Send CWV-1.0 Q1–Q7 and Massachusetts metadata requests | Open |
| D7 | Remove unused UI functions | Open |
| D8 | Release target, PR, tag | Open |
| D9 | Studio default reference retreat rate (HT-1.0 rev. 2 today) | **Decided 9 Dec 2026: keep HT-1.0 rev. 2 as the default**, labelled experimental |
| D10 | Downloads in the Session 4 acquisition list | **Approved 9 Dec 2026 for Zengel (C01) and OR&R 42 (C03).** Both downloaded: `data/external/zengel2021/` and the PDF above. Other candidates are not approved |
| D11 | Review of the AI-extracted literature rows | **Owner statement, 9 Dec 2026: "I have reviewed the AI extracted literature review and approve everything."** Recorded as a blanket owner verification in `results/v6_2_treatment/literature_verification.csv`. It is not a row-level source check and not an expert review |

## Session 1 record: Baseline audit (complete, 9 December 2026; uncommitted)

**Repository state.** The session started on `ccr-654e8995-mrwh92` at `d8d4ccc`, with a clean tree and no stash.
`model_v6.1` and `origin/model_v6.1` were both `d8d4ccc`, and no `origin/model_v6.2` existed. The tree was safe, so
`model_v6.2` was created locally from `model_v6.1`. It was not pushed.

**Environment.** Python 3.13.18. `pip install -r requirements-analysis.txt` was needed: Streamlit, scikit-learn,
XGBoost, geopandas and rasterio were missing in the fresh container.

**Done.**

- Full test baseline (audit, section 2).
- Inventory of models, datasets, protocols, geospatial pipelines, source layers and pages (inventory document).
- Traced seven execution pathways (audit, section 3).
- 16 documented-vs-actual findings, each checked by the coordinating session (audit, section 4). F1 was reproduced by
  running `run_decision()`.
- Protected-asset register and integrity checks (audit, section 5). Every freeze record and committed checksum
  matches. No frozen file changed after its freeze. No Texas post-2018 data is in the repository.
- Reusable-function register (audit, section 6).
- Six-session master plan, with inputs, reuse, outputs, acceptance, dependencies, risks and blockers per task.

**Helper agents.** Four read-only agents were used: pathway trace and governance on Sonnet; inventory and
documentation consistency on Haiku. Their findings were reviewed. Three helper claims were wrong and were corrected
(audit, end of section 4).

**Files created (all new, uncommitted):**

- `docs/V6_2_MASTER_PLAN.md`
- `docs/V6_2_HANDOFF.md`
- `docs/V6_2_BASELINE_AUDIT.md`
- `docs/V6_2_DATA_AND_MODEL_INVENTORY.md`

**Files modified:** none. **Model, registry, frozen artifacts, `run_decision()`:** unchanged.

**Tests.** `python -m pytest -q -p no:cacheprovider --tb=short -rfEs`: **2000 passed, 3 skipped, 0 failed** (1,016.87 s).
The three skips need Git-ignored raw archives. This equals the last recorded V6.1 run.

**Unresolved issues** (see audit section 4):

- F1: PAH row graded validated outside DWH context. Needs D3.
- F2–F7: label and governance-text inconsistencies, the HT-1.0 Studio default and interval labelling.
- F9, F10: stale current-status documents and registry counts.
- F11: weak external habitat confirmation.

### Next precise task: Session 2, in this order (superseded by the owner's Session 2 brief; see the Session 2 record)

1. Ask the owner for D1 and D2. Tasks 2.1 and 2.2 do not need them.
2. Task 2.1, provenance completion:
   - write `SOURCE.md` for `landsat_barataria`, `naip_edge`, `p1`, `p2`, `scat_dwh` and `zengel2015`, each from its
     producing script;
   - add the missing `SHA256SUMS.txt` files under `docs/HASH_POLICY.md`;
   - regenerate the catalogue with `scripts/build_catalogue.py`;
   - add a digest-verification test.
3. Task 2.2, raw-data manifest `docs/V6_2_RAW_DATA_MANIFEST.md`. Every Texas NAIP entry is bounded at 2018, and Tier 2
   is listed as prohibited.
4. Task 2.3, `validation/v6_2_geoqc.py` → `results/v6_2_geoqc/point_flags.csv`. Write the flag rules in
   `docs/V6_2_GEOQC.md` before running. Reproduce 111/279 TXY cells outside the edge band as a check. Print counts only.
5. Tasks 2.4 and 2.5 once D1 and D2 are given; 2.6 tests and this ledger.

## Session 2 record: Geospatial data quality and habitat qualification (complete, 9 December 2026; uncommitted)

**Scope.** The owner's Session 2 brief (Tasks A–E) replaced the master-plan Session 2 list above. The brief asked for
habitat qualification of the six external map-point locations, input-quality differences, and an independent evaluation.
The master-plan items still open are 2.1 (provenance completion for older datasets), 2.2 (raw-data manifest) and
2.3 (Louisiana/Texas geo-QC flags). D1 and D2 are still open.

**Results (honest summary).**
- **HQ-1.0 protocol:** frozen before any reference label was fetched. Rules were tuned on development blocks only and
  frozen by digest (`fd133efb…`); the evaluation labels were built once, afterwards.
- **US evaluation (n = 63, NWI R1):**
  - Base rate 0.78.
  - P0 (V6.1 flag): precision 0.93 (Wilson 0.81–0.97).
  - P1 qualified: 0.95 (0.76–0.99; n = 20), recall 0.39.
  - P1 − P0: +0.02 (block bootstrap −0.07 to +0.12): **no demonstrated difference**.
  - Strict R1: P1 0.60 vs P0 0.73.
- **Blind NAIP visual check (R4, AI interpretation):**
  - P0: 0.61.
  - P1 qualified: 0.40. R4 contradicts the NWI result.
- **Verdicts:** both "consistent with the target, not demonstrated". **The ≥ 80% target is not met; P1 is not shown
  to improve precision.**
- **Non-US precision:** not assessed (no authoritative reference; OSM presence-only).
- **Full report:** `docs/V6_2_HABITAT_QUALITY_REPORT.md`.
- **What did improve:** every point now has a category, reason codes, sources and an input grade, from evidence V6.1
  lacked (built/crop share, pond connectivity, seasonal water, Sentinel-2 NDVI, marsh-water contact). The V6.1
  inventory is unchanged.

**Deviations (recorded before the affected labels).**
- DV-1: NWI from the state geodatabases (MS, AL, MA, LA), because the map service failed every geometry query.
- DV-2: Overpass mirror fallback (`maps.mail.ru`), because `overpass.private.coffee` returned a database error.
- DV-3: the section 9 Louisiana sample is read by region (`validation/v6_2_louisiana_nwi_sample.py`), because
  coast-scale NWI polygons made per-cell reads take 15–45 s each.

**Louisiana section 9 (descriptive).** Of 200 in-scope 10A cells, 161 (0.81) are NWI edges and 35 are not marsh;
112 (0.56) are edges under the strict variant. Nothing was tuned.

**Files created.**
- Code:
  - `src/shoreline_remediation/habitat_qualification.py` (gate: `qualify_external/louisiana/texas`,
    `qualify_frame`, `input_quality`, `applicability`, `Rules`);
  - `validation/v6_2_habitat_reference.py`;
  - `validation/v6_2_habitat_evaluation.py`;
  - `validation/v6_2_louisiana_nwi_sample.py`;
  - `scripts/build_habitat_evidence_v6_2.py`;
  - `scripts/build_qualified_inventory_v6_2.py`;
  - `scripts/build_r4_visual_check_v6_2.py`;
  - `scripts/input_quality_v6_2.py`.
- Data:
  - `data/external/map_points_v6_2/` (`habitat_evidence.csv`, `qualified_inventory.csv`, `s2_scene_inventory.csv`,
    `source_items.csv`, `SOURCE.md`, `SHA256SUMS.txt`);
  - `data/external/map_points_v6_2_reference/` (`reference_dev.csv`, `reference_eval.csv`, `louisiana_nwi_sample.csv`,
    `osm_location_coverage.csv`, `visual_check_r4.csv`, `VISUAL_CHECK_R4.md`, `SHA256SUMS.txt`).
- Results:
  - `results/v6_2_habitat_eval/` (`protocol_freeze.txt`, `split.csv`, `rules_freeze.txt`,
    `reference_eval_digest.txt`, `metrics_{development,evaluation}.json`, `per_point_{development,evaluation}.csv`);
  - `results/v6_2_input_quality/`.
- Docs:
  - `docs/V6_2_HABITAT_EVALUATION_PROTOCOL.md` (frozen);
  - `docs/V6_2_HABITAT_QUALITY_REPORT.md`;
  - `docs/V6_2_GEOSPATIAL_DATA_AUDIT.md`;
  - `docs/V6_2_INPUT_UNCERTAINTY_REPORT.md`;
  - `docs/V6_2_DATASET_PROVENANCE.md`.
- Tests: `tests/test_habitat_qualification.py`.

**Files modified.**
- `scripts/build_catalogue.py`: two dataset entries, DER-MAP-POINTS-V62-HABITAT and -REFERENCE.
- `data/meta/catalogue.csv`, `docs/DATA_CATALOGUE.md`, `docs/VARIABLE_DICTIONARY.md`: regenerated by that script.
- `CHANGELOG.md` (Session 2 entry).
- `validation/intl_independence_audit.py`: a `quality_check_inputs` role for `map_points_v6_2*`,
  `v6_2_habitat_reference` and `v6_2_input_quality`. Without it the catch-all rule counted these location-tagged
  QC files as training data.
- This ledger.

**Raw caches (Git-ignored).**
- `data/raw/map_points_v6_2/` (about 527 MB).
- `data/raw/v6_2_habitat_reference/`: NWI state zips, about 2.3 GB, plus about 2.8 GB unzipped. These can be deleted
  and re-downloaded; the zip SHA-256 values are in `nwi_state/ZIP_SHA256SUMS.txt`.

**Tests.**
- Targeted: `python -m pytest -q -p no:cacheprovider tests/test_habitat_qualification.py` → 41 passed.
- Full suite, first run (`python -m pytest -q -p no:cacheprovider --tb=short -rfEs`): 2040 passed, 1 failed,
  3 skipped (raw archives absent). The failure was the independence audit's catch-all rule, fixed as above. After
  the fix, `tests/test_intl_cases.py` → 31 passed; the catalogue and habitat tests pass.
- Full suite, second run (same command): **2041 passed, 0 failed, 3 skipped** (raw archives absent), 1,016.8 s.
- These are software tests, not validation.

**Hard stops kept.**
- No Texas imagery or NWI was read; the Texas gate uses only 2012 columns already opened.
- No frozen path was written; no registry state, `run_decision()` or dashboard code changed.
- No commit or push.

**Integration (Task E).** `habitat_qualification.applicability()` is a reusable gate: forecast allowed only for
qualified or probable edges with inputs present; caution flag for probable or uncertain inputs. It is **not wired into
the dashboard or any model path**. Given the evaluation, wiring it in should show the category and reasons as
information, not filter forecasts, until HQ-1.1 shows the split adds precision.

**Unresolved.**
- NWI and the visual check disagree on 14 of 38 NWI-edge P0 positives.
- The NWI edge rule is lenient for 100 m cells (base rate 0.78).
- `SEASONAL_WATER` appears on most visually confirmed edges that P1 withheld. This is a post-hoc reading; do not
  re-tune HQ-1.0.
- Licence texts for JRC GSW, Copernicus/Planetary Computer, NWI downloads and OSM mirrors are named but not recorded
  (`docs/V6_2_DATASET_PROVENANCE.md`).
- C-CAP (R3) was not retrieved.
- The winter NDVI feature was not computed.

### Next precise task: Session 3, or HQ-1.1 if the owner prefers to continue habitat work

1. Owner decisions D1/D2, informed by `docs/V6_2_HABITAT_QUALITY_REPORT.md`.
2. If continuing habitat work, write and freeze HQ-1.1 before any new label:
   - a shoreline-length or marsh-share-band edge reference;
   - fresh evaluation points (new seed or new locations);
   - expert or field labels for a non-US sample;
   - a pre-registered treatment of seasonal water.
3. Otherwise start master-plan Session 3, after closing the open Session 2 plan items 2.1–2.3.

## Session 3 record: Regional retreat diagnostics and validation readiness (complete, 9 December 2026; uncommitted)

Scope: the owner's Session 3 brief, Tasks A–F. The session was interrupted once by the API usage limit and resumed. The
draft outputs from the interruption were reviewed and corrected before use, so the earlier "treat as drafts" warning no
longer applies.

**Outcome: new shoreline-retreat model development is not justified by the available authorised data. No model was
fitted, no registry state or model card changed, `run_decision()` is unchanged, and Texas Tier 2 stays unspent.**

### Completed tasks

| Task | Deliverable | Result |
| --- | --- | --- |
| A Diagnostic | `docs/V6_2_REGIONAL_DIAGNOSTIC.md`; `scripts/v6_2_regional_diagnostic.py`; `results/v6_2_regional/diagnostic/` | The Louisiana basins differ in bias sign, not size. The Texas failure is mainly a target with little reproducible signal in the inputs (Spearman 0.05 vs 0.43 in Louisiana; 2016 vs 2018 rates r = 0.49). Grand Bay is a modest under-prediction on 11 units. No cause is established as purely an input or purely a structural error |
| B Benchmark interface | `src/shoreline_remediation/benchmark_compare.py`; `validation/v6_2_benchmark_run.py`; `results/v6_2_regional/benchmarks/` | No change, local trend, regional mean and median, `edge_loss_v1` and HT-1.0 rev. 2 scored on identical eligible units, with a spatial-group bootstrap (2,000 resamples, seed 20261209) |
| C Research plan | `docs/V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md` | C1 robust regression, C2 spline GAM and C3 hierarchical are all pre-specified and **not justified**; conditions for future justification are listed |
| D Validation readiness | `docs/V6_2_VALIDATION_READINESS.md` | No candidate meets a readiness gate, so no frozen-test proposal was prepared |
| E PAH audit | `docs/V6_2_PAH_MODEL_AUDIT.md` | Frozen spec preserved; no retuning; no EVTHD or Refugio data; metadata-only scan |
| F Applicability matrix | `docs/V6_2_MODEL_APPLICABILITY_MATRIX.md`; `results/v6_2_regional/applicability_matrix.csv` | 13 rows; three display inconsistencies flagged (below) |

### Key numbers (post-hoc, on already-opened outcomes; MAE in m/yr; skill against no change, 95% group bootstrap)

| Dataset | No change | `edge_loss_v1` | Skill |
| --- | --- | --- | --- |
| Louisiana P2 held-out basins (8,592 cells, 412 blocks) | 1.501 | 1.330 | +0.114 (+0.084 to +0.145) |
| Texas TXY-3.0 2012–2018 (278 cells, 53 blocks) | 1.946 | 2.129 | −0.094 (−0.165 to −0.049) |
| Texas TXY-3.0 2012–2016 (279 cells) | 2.130 | 2.242 | −0.053 (−0.105 to −0.013) |
| Grand Bay MPX units (11 units, 10 groups) | 2.009 | 0.751 | +0.626 (+0.561 to +0.724) |

- Effective sizes:
  - Louisiana: about 1,600 cells (Moran's I 0.45), but only 3 basins for transfer.
  - Texas: about 126 effective cells.
  - Grand Bay: 10 site groups.
- Texas 90% interval coverage is 0.766.
- The HT-1.0 rev. 2 Louisiana figures and its Texas site-term figures are in-sample and labelled so.
- PAH `HGBR_L1_Mono_ClassMean` 10.5%:
  - It is computed for display in `model_scorecard.py` from 5-fold whole-station CV on 61 DWH stations (90% interval
    1.9–19.2%).
  - It is post-hoc and uses latitude and longitude.
  - No fitted artefact exists.
  - No independent compatible dataset was verified.

### Flags for the owner (from Task F; nothing changed)

- The PAH reference row is shown as "in range" for any salt marsh (relates to D3).
- The `edge_loss_v1` card does not mention the TXY-3.0 result.
- HT-1.0 is "display only", yet it is the Studio default reference retreat rate (D9).

### Files (Session 3, all new and uncommitted)

- `docs/V6_2_REGIONAL_DIAGNOSTIC.md`
- `docs/V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md`
- `docs/V6_2_VALIDATION_READINESS.md`
- `docs/V6_2_PAH_MODEL_AUDIT.md`
- `docs/V6_2_MODEL_APPLICABILITY_MATRIX.md`
- `scripts/v6_2_regional_diagnostic.py`
- `src/shoreline_remediation/benchmark_compare.py`
- `validation/v6_2_benchmark_run.py`
- `tests/test_v6_2_benchmark.py`
- `results/v6_2_regional/` (diagnostic/, benchmarks/, applicability_matrix.csv)
- Modified: `docs/V6_2_HANDOFF.md` (this record) and `CHANGELOG.md` (Session 3 entry)

### Tests

- `python -m pytest -q -p no:cacheprovider tests/test_v6_2_benchmark.py`: 8 passed.
- `python -m pytest -q -p no:cacheprovider --tb=short -rfEs -x`: **2049 passed, 0 failed, 3 skipped** (20 min, 9 Dec
  2026). The skips are the raw Grand Bay, Guadalete and Refugio archives, which are gitignored.
- The HQ-1.0 rules digest still matches `results/v6_2_habitat_eval/rules_freeze.txt` (`fd133efb…`).
- `git status` shows no change under protected paths, `models/`, `decision_pipeline.py` or `registry.py`.

### Unresolved

- The owner decisions D1–D9 are all open. D4 (show local baselines beside forecasts outside DWH scope) is the
  recommended next step from this session.
- The commit and push of Sessions 1–3 to `model_v6.2` await explicit owner authorisation. An earlier commit request
  was superseded before any commit was made.

### Next precise task

1. Owner: authorise the commit and push of Sessions 1–3, and decide D4 and D9.
2. If D4 is approved, Session 5 (dashboard refinement):
   - show the no-change, local-trend and regional-mean references beside every retreat forecast outside the
     Louisiana basins;
   - take the held-out record from `results/v6_2_regional/benchmarks/summary.csv`.
3. Otherwise start Session 4 (treatment-response evidence). Do not start new retreat fitting unless one of the
   conditions in `docs/V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md` section 5 is met.

Texas Tier 2 stays unspent.

## Session 4 record: Treatment-response evidence (complete, 9 December 2026; uncommitted)

Scope: the owner's Session 4 brief, Tasks A–E. Summary: [V6_2_TREATMENT_EVIDENCE.md](./V6_2_TREATMENT_EVIDENCE.md).

**Outcome: the existing observations do not support estimating treatment effects relative to natural recovery.**
- The best cell holds one independent study (the Bay Jimmy plots, one site).
- No cell meets M3, M4 or M5 of the pre-specified rules, so no exploratory inferential analysis was run.
- A quantified data-gap report and an acquisition priority list were delivered instead.

**What did not change:**
- No model.
- No ranking.
- No `run_decision()`, registry, model-card or knowledge-table change.
- No download and no external request.
- CWV, EVTHD and Refugio were not touched.

### Completed tasks

| Task | Deliverable | Result |
| --- | --- | --- |
| A Existing evidence | `docs/V6_2_TREATMENT_SOURCE_INVENTORY.md`; `results/v6_2_treatment/source_inventory.csv` (50 sources); `duplicate_overlap.csv` (28 groups) | Zengel 2015 and 2022 are one plot network. Of 144 rows in `literature_effects.csv`, 122 are AI-extracted. Pooling-label duplicates found (DG-09, DG-11, DG-21). The lead session corrected two statements (`run_benchmark.py` exists; the screening-catalogue checksums are the CRLF form of unchanged files) |
| B Data acquisition | `docs/V6_2_TREATMENT_DATA_ACQUISITION.md`; `results/v6_2_treatment/acquisition_candidates.csv` (29 candidates) | Metadata only. Top priorities: C01 (Zengel 2021 GRIIDC xlsx, probably the same plots), C22 Arthur Kill, C21 Chalk Point, C20 Delaware Bay, C03 OR&R 42. EVOS items need a new protocol |
| C Harmonisation | `src/shoreline_remediation/treatment_response.py` (`treatment-response/1`, built on `treatment_records`, which is unedited); `scripts/build_treatment_response_v6_2.py`; `results/v6_2_treatment/treatment_response_v1.csv` (1,404 rows), dictionary and manifest; `docs/V6_2_TREATMENT_RESPONSE_DATASET.md` | 627 primary, 594 derived, 83 literature summary (S1) and 100 AI-extracted rows. Original values are kept. PAH is not harmonised. `untreated` is used only for documented controls |
| D Feasibility | `docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md` (frozen before the table, digest `4b9a78cb…`); `scripts/v6_2_treatment_feasibility.py`; `results/v6_2_treatment/feasibility_matrix.csv`, `feasibility_summary.json`, `bay_jimmy_descriptive.csv`; `docs/V6_2_TREATMENT_FEASIBILITY_REPORT.md` | 121 cells. M1: 1 (descriptive). M2: 4. M3, M4 and M5: 0. Shortfalls: 4–5 more independent studies (M3); 2–3 more sites (M4); pre-treatment surveys (M5). Five conservative-reading deviation notes; the protocol was not edited |
| E Decision support | `scripts/build_treatment_evidence_matrix_v6_2.py`; `results/v6_2_treatment/evidence_matrix.csv` (127 rows) and manifest | Per habitat and technique: feasibility, harm, observed evidence, uncertainty, limitations and missing information. Not ranked. Only salt marsh manual and mechanical removal (and planting, on other endpoints) have counted observations. Mechanical removal is observed but excluded by screening |

### Files (Session 4, all new and uncommitted)

- `docs/`:
  - `V6_2_TREATMENT_EVIDENCE.md`
  - `V6_2_TREATMENT_SOURCE_INVENTORY.md`
  - `V6_2_TREATMENT_DATA_ACQUISITION.md`
  - `V6_2_TREATMENT_RESPONSE_DATASET.md`
  - `V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md`
  - `V6_2_TREATMENT_FEASIBILITY_REPORT.md`
- `src/shoreline_remediation/treatment_response.py`
- `scripts/`:
  - `build_treatment_response_v6_2.py`
  - `v6_2_treatment_feasibility.py`
  - `build_treatment_evidence_matrix_v6_2.py`
- `tests/`:
  - `test_v6_2_treatment.py`
  - `test_v6_2_treatment_feasibility.py`
  - `test_v6_2_treatment_matrix.py`
- `results/v6_2_treatment/` (all outputs above, plus `feasibility_protocol_freeze.txt`)
- Modified: `docs/V6_2_HANDOFF.md` (this record) and `CHANGELOG.md` (Session 4 entry)

### Tests

- Session 4 tests: `python -m pytest -q -p no:cacheprovider tests/test_v6_2_treatment_matrix.py tests/test_v6_2_treatment_feasibility.py tests/test_v6_2_treatment.py tests/test_treatment_records.py` gave 74 passed.
- Full suite: `python -m pytest -q -p no:cacheprovider --tb=short -rfEs` gave **2101 passed, 0 failed, 3 skipped** (22 min). The skips are the gitignored raw Grand Bay, Guadalete and Refugio archives. The matrix tests were re-run after its last rebuild: 7 passed.

These are software tests, not validation.

### Master-plan Session 4 items

| Item | State |
| --- | --- |
| 4.1 OR&R 42 ingestion | Still blocked on D5 (manual download of the CC0 PDF) |
| 4.2 Bay Jimmy descriptive view | Delivered as `bay_jimmy_descriptive.csv`, ready for Session 5 display |
| 4.3 Status semantics | The schema and tests enforce the rule. A full audit file of every place a status is stored was not produced as a separate CSV; the inventory's `treatment_status_semantics` column covers the sources |
| 4.4 Literature verification sidecar | Not done. The rows stay `ai_extracted` until a human reviewer verifies them |
| 4.5 Custodian request texts | Not drafted (D6 is open). No request was sent |

### Unresolved and owner decisions

- D5: the OR&R 42 PDF.
- Approval for the downloads in the acquisition list: C01 after the GRIIDC Terms; C21, C22, C20 literature.
- A new EVOS protocol, if Exxon Valdez treatment studies are wanted.
- A human reviewer to verify the AI-extracted literature rows (this would raise a few non-protocol cells to 2 studies,
  and none to 5).
- Hash portability of `technique_screening.json` `knowledge_checksums` (CRLF).
- Pooling-label duplicates in `literature_pooling._study_id` (DG-09). These affect existing pooled priors; not changed.
- The commit and push of Sessions 1–4 await explicit owner authorisation.

### Next precise task

1. Owner:
   - authorise the commit;
   - decide D4, D5 and D9;
   - approve or decline the Task B downloads.
2. Session 5 (dashboard refinement):
   - show `bay_jimmy_descriptive.csv` as the labelled descriptive view;
   - show the evidence matrix rows read-only, beside the existing screening annotations;
   - show the regional baseline references (if D4 is approved).
3. Do not start treatment-effect modelling unless new multi-site data meet M3 or M4 of the frozen protocol.


## Session 5 record: Stakeholder dashboard refinement (complete, 9 December 2026; uncommitted)

Presentation only. `run_decision()`, `site_view.py` logic, `ui_pipeline.py`, the registry, model cards, knowledge
tables, protected results and frozen protocols are unchanged (`git diff --stat` on those paths is empty). Review:
[V6_2_UX_REVIEW.md](./V6_2_UX_REVIEW.md).

### Completed tasks

- **A. Four areas:** Overview, Explore Shorelines, Remediation Advisor, Evidence & Confidence.
  - Models and the research page are sub-pages of Evidence & Confidence, held in `sr_subpage`. Read the current page
    with `ui_nav.current_page()`, not `session_state["page"]`.
  - All old routes and `?page=` ids still work. `DEFAULT_PAGE` stays `landing`. On mobile the navigation is a 2×2
    grid.
- **B. Map:**
  - Points are coloured by HQ-1.0 habitat qualification, a separate scale from model status.
  - Study locations have a distinct marker.
  - Deep link: `?page=landing&focus=<id>`.
- **C. Forecast card:**
  - A validated number is shown only inside the `edge_loss_v1` scope. Elsewhere the card says "No validated forecast"
    with the reason and shows the D4 references (no change, regional mean).
  - Model estimates, HT-1.0 rev. 2 included, are in a research section.
- **D. Remediation Advisor:**
  - Six sections; options are grouped by the pipeline category and sorted alphabetically, as a display convention.
  - No ranking in the primary view.
  - The Bay Jimmy descriptive table reads `bay_jimmy_descriptive_v2.csv`.
- **E. Charts:**
  - One chart per outcome; line style carries status. The D9 default is labelled experimental.
  - Bands are scenario ranges, not prediction intervals.
- **F. Evidence & Confidence:** plain findings first. "Models at a glance" and the evidence explorer are reused in
  tabs. No composite score.
- **G. Browser check:**
  - Six cases plus Overview, Advisor, Evidence, Models and Research; desktop and mobile; 24 captures, 0 exceptions.
  - The HTML exports carry status, source, model version, assumptions and uncertainty.

### Files

- **New:** `src/shoreline_remediation/ui_status.py`, `ui_overview.py`, `ui_confidence.py`, `advisor_view.py`,
  `regional_baselines.py`.
- **New tests:** `tests/test_v6_2_ui_status.py`, `test_v6_2_ui_map.py`, `test_v6_2_ui_nav.py`,
  `test_v6_2_ui_advisor.py`.
- **Modified (presentation):** `dashboard.py`, `ui_nav.py`, `ui_atlas.py`, `ui_landing.py`, `ui_models.py`,
  `ui_evidence_explorer.py`, `ui_results.py`, `ui_report.py`, `ui_scenario_quick.py`, `ui_theme.py` (additive CSS),
  `atlas_habitat.py` (additive helpers).
- **Existing tests edited for the navigation change only, no assertion weakened:** `test_v54_shell`, `test_ui_stage3`,
  `test_v52_pages`, `test_dashboard_v5`, `test_ml_pah_hybrid`, `test_model_scorecard`, `test_map_sites`,
  `test_stage3_links`.
- **Docs:** `docs/V6_2_UX_REVIEW.md` (new), `CHANGELOG.md`, this ledger.
- **Screenshots:** `results/v6_2_ux/screenshots/before/` (14), `after/` (24 plus `flags.txt`), and the per-agent
  `after_ui_b/` and `after_ui_c/`.
- **Also carried in this session (from the Session 4 follow-up):**
  - `validation/treatment_data_readiness.py` and `tests/test_treatment_records.py`: a v2 readiness record in
    `results/v6_2_treatment/`; the frozen V6 record is not rewritten.
  - The Zengel 2021 and OR&R 42 downloads.
  - `scripts/build_catalogue.py`, plus a catalogue rebuild.

### Tests

- 24 UI and treatment files (command in the UX review, section 4): **556 passed, 0 failed, 0 skipped**.
- `tests/test_v6_2_ui_advisor.py tests/test_data_catalogue.py tests/test_f9_pipeline.py`: **104 passed**.
- **Full suite not run this session**, at the owner's request (the last full run, Session 4, was 2101 passed and 3
  skipped).

### Unresolved

- **Texas habitat pill:** Texas cells read "Habitat: qualified" from the TXY-3.0 record, which was not rescored by
  HQ-1.0. Add an "as recorded" qualifier, or rescore under HQ-1.1.
- **Advisor evidence table:** dense on mobile.
- **Copy and accessibility:** no separate pass was run, and contrast was not measured.
- **Owner decisions:** D1–D3 and D6–D8 remain open. The commit is not yet authorised.

### Next precise task

1. Owner: authorise the commit of Sessions 1–5. Everything on `model_v6.2` is uncommitted.
2. Session 6 (integration and release):
   - run the full suite first;
   - fix any regression;
   - address the three UX items above;
   - reconcile README, `ROADMAP_STATUS.md` and `ARCHITECTURE_FOUNDATION.md` with the four-area navigation;
   - prepare D8 (release target, PR, tag) for the owner.

## Session 6 record: Independent release review (9 December 2026; uncommitted)

Reports: [V6_2_RELEASE_REPORT.md](./V6_2_RELEASE_REPORT.md), [V6_2_SCIENTIFIC_LIMITATIONS.md](./V6_2_SCIENTIFIC_LIMITATIONS.md),
[V6_2_FUTURE_WORK.md](./V6_2_FUTURE_WORK.md). No features were added.

- **Verdict:** GO for a **research release candidate**, not operational.
- **Conditions:**
  - the full suite runs green before tagging;
  - the owner acknowledges F1 (PAH row graded "validated" outside DWH context; D3 open).
- **Verified:**
  - Frozen HQ-1.0 protocol and rules hashes, and the treatment feasibility protocol hash, all match.
  - Protected paths and `models/` are clean.
  - `decision_pipeline.py`, `site_view.py`, `ui_pipeline.py` and `registry.py` have no diff.
  - Five generators regenerate byte-for-byte.
  - The metrics in the docs match `results/v6_2_regional/benchmarks/summary.csv`.
  - Registry: 2 validated, 9 experimental.
  - Palette contrast is at least 5.3:1 everywhere.
- **Findings:**
  - Intermediate screenshot folders `after_ui_b/` and `after_ui_c/` are proposed for exclusion from the commit.
  - `scripts/build_habitat_evidence_v6_2.py` uses Unix-only `fcntl` (analysis only; future work).
  - No new duplicates.
- **Docs updated:** README (V6.2 section; the V5.5 status is marked historical), `docs/ROADMAP_STATUS.md`, CHANGELOG
  and this ledger. Model cards and registry docs are unchanged: no status changed.
- **Tests:**
  - Priority set (29 files): **685 passed, 1 failed**. The failure: `zengel2021/SHA256SUMS.txt` was not marked `-text`.
    Fixed in `.gitattributes`; hash-policy and catalogue re-run: **82 passed**.
  - Documentation tests: **27 passed**.
  - The full suite was not run, at the owner's request; it is a condition before tagging.

### Next precise task

1. Owner:
   - authorise the release commit (contents in the release report, section 7);
   - decide on F1/D3;
   - decide D8 (tag `v6.2.0-rc1`, PR target).
2. Before tagging, run the full suite. Tag only if it shows 0 failures.
3. After the release: the first future-work items are the Texas Tier 2 blind test (needs owner approval) and HQ-1.1.

### Commit preparation (9 December 2026)

- **Full-suite attempt:** `python -m pytest -q -p no:cacheprovider --tb=short -rfEs` was started but stopped (exit 137)
  before it reported, so there is **no full-suite result for this commit**. Run it first in the next session.
- **Final targeted re-run** after the last edits: `tests/test_hash_policy.py tests/test_data_catalogue.py
  tests/test_current_status_docs.py tests/test_habitat_qualification.py tests/test_v6_2_ui_advisor.py
  tests/test_v6_2_ui_status.py` gave **172 passed**.
- **`.gitattributes`:**
  - Added `-text` for `data/external/map_points_v6_2/habitat_evidence.csv`, which the HQ-1.0 rule freeze hashes as raw
    bytes.
  - Added `-text whitespace=cr-at-eol` for three V6.2 CSVs written with CRLF line ends. Their bytes are unchanged.
  - `git diff --cached --check` is clean.
- **Excluded from the commit:** `results/v6_2_ux/screenshots/after_ui_b/` and `after_ui_c/` (intermediate captures,
  left untracked).
