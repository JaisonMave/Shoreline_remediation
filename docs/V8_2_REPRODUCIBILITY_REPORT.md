# V8.2 reproducibility report

How to reproduce every V8.2 result from the repository. All commands run from the repository root. Reproducing a
result shows that the software gives the same output; it is not scientific validation. Nothing here changes a model, a
frozen artifact or a protected track (`git diff dcbcbc7 -- models/` is empty; `dcbcbc7` is the V8.2 starting commit).
Checksum files are the integrity record: re-run, then compare with `sha256sum -c` (section 4).

## 1. Environment

Recorded on 10 December 2026 in the cloud container used for V8.2:

| Item | Value |
| --- | --- |
| Python | 3.13.18 (`python --version`) |
| Streamlit | 1.68.0 (`streamlit version`) |
| numpy / pandas / scikit-learn | 2.5.3 / 3.0.5 / 1.9.1 (imported in that interpreter) |
| Node.js (browser scripts) | v22.23.5; the Node `playwright` package and a Chromium build are needed for `scripts/v8_2_screens.js` and `scripts/v8_2_perf.js`; the Python `playwright` module is not installed |

Dashboard dependencies: `pip install -r requirements.txt`. Re-run analyses in `scripts/` and `validation/` also need
`pip install -r requirements-analysis.txt` (statsmodels, rasterio, `pystac-client`, `planetary-computer`; the file records the
versions the programme ran with). Timings and memory depend on the machine. The assessment pipeline records the exact
git commit, Python, numpy and pandas versions inside every record (`assessment_report.build_bundle`, section "versions").
Committed example records were generated at commit `99876fc79c65091eb199fb1a61836d8f07266213` (`versions.git_commit` in
`results/v8_2_reports/*.json`); re-running on a different commit changes `versions` but not the request digest.

## 2. Tests

Never run the whole suite in one process (the V6.2 run was killed, exit 137). Per file, with an output folder:

```
bash scripts/run_suite_per_file.sh <outdir>                      # all tests/test_*.py, one pytest process per file
bash scripts/run_suite_per_file.sh <outdir> "tests/test_v8_2_*.py"  # the V8.2 files only
python -m pytest -q -p no:cacheprovider tests/test_v8_2_assessment_report.py   # one file
```

`<outdir>/summary.tsv` has one row per file: exit code, peak memory, duration and the last pytest line; `DONE` ends it. V8.2
test files are `tests/test_v8_2_*.py` (advisor/recovery/studio, assessment report, contrast, dashboard wiring, guided
assessment, model performance, monitoring/updating, multisite, public snapshot, research map, reviewer packages, site
profile, tide control). Before a commit the programme also runs `python scripts/autonomous_guard.py protected` and
`... state` with `AUTONOMOUS_DIR=docs/autonomous_v8_2`. Test counts for the release are in `docs/V8_2_RELEASE_REPORT.md`, not here.

## 3. Reproducing each V8.2 result

### 3.1 Tide-controlled monitoring (WP11, E-V82-11a)
Protocol (committed before any comparison, `83e14e7`): `docs/V8_2_TIDE_CONTROLLED_MONITORING_PROTOCOL.md`. Results:
`docs/V8_2_TIDE_CONTROLLED_MONITORING.md`, `results/v8_2_tide/`.

```
python validation/v8_2_tide_controlled_monitoring.py extract    # needs network
python validation/v8_2_tide_controlled_monitoring.py analyse    # offline, from the cache
```

- Inputs: `results/v7_5_monitoring/scenes_used.csv` (the exact 954 Landsat 8/9 Collection 2 Level-2 scene ids of the V7.5
  pilot), `results/v7_5_monitoring/cell_year_indicators.csv` (C0 software check), `results/v8_1_dashboard/scene_tide_stage.csv`
  (scene tide levels, NOAA CO-OPS verified 6-minute water level, MLLW, already computed in V8.1; the V8.2 analysis does not call CO-OPS).
- External access: `extract` reads the scenes by id from Microsoft Planetary Computer through the STAC API
  (`pystac-client`, `planetary-computer`; no account; signs URLs) using the V7.5 reader, QA mask and grid, and caches
  per-scene MNDWI in `data/raw/v8_2_tide_cache/`. `data/raw/` is git-ignored, so the cache is not in the repository.
- Seed and settings: bootstrap seed 20261210, 2,000 resamples, tide band +-0.15 m, season July-September
  (constants `SEED`, `N_BOOT`, `BAND`, `SEASON` in the script).
- Expected result: C0 reproduces V7.5 exactly (5,725 cell-years, maximum difference 0); 534 cells, 6 blocks; decision C1
  shown next to C0 (`results/v8_2_tide/summary.json`). Check files with `cd results/v8_2_tide && sha256sum -c SHA256SUMS.txt`.
  A fresh extract depends on the archive still serving the same scenes; the analysis stage is deterministic given the cache.

### 3.2 Human verification packages (WP15)
```
python scripts/v8_2_build_reviewer_packages.py
```
- Inputs: the frozen HQ-1.1 sample under `data/external/hq11_sample/` (hashes re-verified at build against
  `results/v8_1_hq11/protocol_freeze.txt`) and the treatment review package.
- Deterministic. Presentation order of slot S (`reviewer_A`, `reviewer_B`) is `numpy.random.default_rng(int(sha256("v8_2:hq11:<S>")[:16], 16)).permutation(sorted chip ids)`;
  treatment order is fixed (100 AI-extracted rows first). Output: `results/v8_2_reviewer_packages/` with
  `SHA256SUMS.txt` and `frozen_inputs_manifest.json`; 92 chips, 318 treatment rows. The packages contain no labels or answers;
  the 92 chip PNGs are not copied and must be shipped from `data/external/hq11_sample/chips/`.
- Verify: `cd results/v8_2_reviewer_packages && sha256sum -c SHA256SUMS.txt`. Agreement of returned labels:
  `src/shoreline_remediation/review_agreement.py` (`compare_reviewers`); it reports "human labels pending" until real labels exist.

### 3.3 Example assessment records (WP16)
```
python scripts/v8_2_example_reports.py     # run from a clean, committed tree
```
Writes `results/v8_2_reports/{bay_jimmy_supported,rocky_no_forecast,abstain_unsupported_habitat}.{json,html}` from
`decision_pipeline.run_decision` through `assessment_report.build_bundle`. The pipeline defaults are seed 20261112 and
5,000 draws for the two supported cases (recorded in each record); the unsupported-habitat case abstains and records none.
Inputs: the Louisiana cell `8018_32612` from `site_evidence.load_sites()` (needs `data/demo/p5_sites.csv`, tracked), a
bedrock shoreline (heavy oil, coverage 80, penetration 2 cm) and "kelp" (medium oil, coverage 60).

### 3.4 Performance (WP17)
Report: `docs/V8_2_PERFORMANCE_REPORT.md`; raw data `results/v8_2_perf/`.
```
python scripts/v8_2_perf.py results/v8_2_perf/engine.json            # in-process timings (median of 5; 3 for multi-site)
streamlit run src/shoreline_remediation/dashboard.py --server.headless true --server.port <port> &
node scripts/v8_2_perf.js http://localhost:<port> 4                    # cold, warm and 4 concurrent sessions
```
The browser comparison used a separate checkout of `dcbcbc7` and the working tree with the same scripts, alternating runs
(3 runs per server, `results/v8_2_perf/browser_runs.txt`). Results depend on the machine; the report claims no speed-up.
Stop the server you started when finished.

### 3.5 Public snapshot manifest (WP18)
```
python scripts/v8_2_public_snapshot_manifest.py
```
Classifies every git-tracked file (include, exclude, replace_with_citation), runs a regex secrets scan (path, line and
pattern name only) and an offline dependency licence listing; writes only `results/v8_2_distribution/` (manifest CSV and
summary JSON; `pdf_manifest.csv` is an input). It creates no snapshot and chooses no licence.

### 3.6 Screenshots (WP01/WP03)
```
streamlit run src/shoreline_remediation/dashboard.py --server.headless true --server.port <port> &
node scripts/v8_2_screens.js http://localhost:<port> docs/v8_2_screenshots/<before|after> <label>
```
Real Chromium at desktop 1440x900 and phone (iPhone 13) for the four areas; writes PNGs and page metrics
(`docs/v8_2_screenshots/before/metrics.json`). The "before" captures were taken from the `dcbcbc7` checkout.

### 3.7 Environmental feature audit (WP12) and data acquisition (WP14)
Desk audits; the candidate register is `results/v8_2_features/candidate_register.csv` and the lead register
`results/v8_2_acquisition/lead_register.csv`. No experiment was run (E1 and E2 are drafts), so there is nothing to
re-run beyond reading these files. Source metadata queries (Planetary Computer STAC records, CO-OPS and USGS station
metadata) were made on 10 December 2026 and are described in `docs/V8_2_ENVIRONMENTAL_FEATURES.md`.

### 3.8 Model performance numbers (WP13)
```
python -c "from src.shoreline_remediation import model_performance as MP; import json; print(json.dumps(MP.entries(), default=str)[:2000])"
```
Every metric carries `source` and a locator into a committed file; no model is refit. Inputs include
`results/ml_benchmarks/`, `results/p2_basin_holdout/`, `results/pah_decline/summary.csv`, `results/f5_process_v3/ablation_cv.csv` and the model
cards in `models/`. Their values are tabulated in `docs/V8_2_MODEL_VALIDATION_REPORT.md`.

## 4. Checksum files

`results/v8_2_tide/SHA256SUMS.txt` (written by the analysis script), `results/v8_2_reviewer_packages/SHA256SUMS.txt` (written
by the builder), and the earlier `results/v7_5_monitoring/SHA256SUMS.txt` for the V7.5 inputs. Line format `<sha256>  <relative path>`;
check with `sha256sum -c` from inside the folder. The reviewer package sums list files relative to that folder and exclude the
sum file itself.

## 5. Assessment record digests

- Request digest: `assessment_report.request_digest(req)` = SHA-256 of the canonical JSON of the request (sorted keys,
  compact separators, ASCII, NaN rejected). It is stored as `reproducibility.request_sha256` in `report.json` and shown
  (first 16 characters) in `report.html`. In the dashboard the request is the stored run record without its report.
- Verified on 10 December 2026 by recomputing with `request_digest({"inputs": <the input>})` for the three committed examples:
  `bay_jimmy_supported` `c8c61fcf2c1fadb85082f1cf9593ced40fe8e65746f900cd7cc03a9ec4374da4`; `rocky_no_forecast`
  `275754c84e604cd4c95bc7039d60fe1343c9c8bb18397bb9831de3b2bd622ffa`; `abstain_unsupported_habitat`
  `faed19d6485f62681d368c9265d45ac0291e3f7dcb62380576195b276c2b884c`. All three matched the committed records.
- Replay of a record: call `decision_pipeline.run_decision` with the request in `assumptions.request_parameters` at the git
  commit in `versions`; the pipeline is deterministic for its seed. `to_zip` is byte-stable for a given bundle (fixed
  timestamps).

## 6. Scenario Studio replay digests

`python -m src.shoreline_remediation.scenario_studio run --input <workspace or export> --output <new directory> [--reference <downloaded files>]`
recalculates from the validated saved inputs only (no network, no Streamlit, no Evidence Assessment) and writes
`manifest.json` with `identities`: workspace `input_sha256`, per-scenario `calculation_id` and `scenario_input_sha256`,
and the analysis hashes. `validate` checks without writing; `verify --run <dir> --reference <files>` compares a run with
downloaded files. Exit codes: 0 completed, 1 failed, 2 invalid, 3 incomplete, 4 output exists, 5 verification mismatch. Read-only Evidence
Assessment annotations are recorded outside the identities.

Checked example (replayed into a scratch folder on 10 December 2026, status completed, 1 of 1 scenario calculated):
`examples/scenario_studio/grand_bay_three_hypothetical_points.json` gives workspace `input_sha256`
`c7a2eb91c9a00fad6b376a1243298a3784532bc59cd00a97cad4aabb915ccf99`; scenario `gb-retreat-temporary-change`
`calculation_id` `32bec2ab80d3b696`, `scenario_input_sha256`
`4f08c6121b32285e0095160a9eac738403cf4aaa4bf3c2b7aca085e9900d2d77`; `analysis_sha256`
`c80304049ba7106e38b0300a701412b3a71bd1d951ef63eccb202a7e6151026d`. Hashing policies (`raw-bytes`, `portable-text-v1`) are
those of `integrity.py` and are unchanged.

## 7. What is not reproducible from the repository alone
- Local, git-ignored data (for example the 200-station DIVER soil chemistry behind `pah_decline_v1`, `data/raw/` caches):
  committed result tables are provided, raw inputs must be re-acquired.
- Planetary Computer extraction depends on the archive's continued availability; CO-OPS series were fetched in V8.1 and
  are used from the committed table.
- Any human verification result: none exists. Labels can only come from people using the review apps or packages.
- Hosted deployment and public snapshot: not performed (`docs/V8_2_DEPLOYMENT_GUIDE.md`).
