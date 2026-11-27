# V5.5 upgrade handoff

## Continuation after the V5.5 upgrade

The reviewed upgrade is committed in `1a4c2a1`, `690efaa`, `0700e20` and `5dc500e`.
The stage table and session references to uncommitted work below describe their historical
pre-commit state. Stage 5 records the completed browser checks.
New product work starts at the [Scenario Studio handoff](./SCENARIO_STUDIO_HANDOFF.md)
and [roadmap](./SCENARIO_STUDIO_ROADMAP.md). The open-task register here continues to own
legacy scientific/QA follow-ups; they do not gate hypothetical scenario creation.


Current continuation record for the five-stage V5.5 upgrade. Historical records:
- [V5.1 handoff](./V5_1_HANDOFF.md)
- [regional expansion handoff](./REGIONAL_EXPANSION_HANDOFF.md): GB-1.0, GV-1.0, CWV, chemistry track

| Stage | Scope | Status |
| --- | --- | --- |
| 1 | Windows reproducibility and hashing policy | **Done 27 Nov 2026** (uncommitted) |
| 2 | Reconcile current project summaries | **Done 27 Nov 2026** (uncommitted) |
| 3 | Grand Bay and Guadalete evidence in the dashboard | **Done 27 Nov 2026** (uncommitted; no real-browser check yet) |
| 4 | CWV metadata qualification (no outcome access) | **Done 27 Nov 2026**: gate blocked (a documented no-go); uncommitted |
| 5 | Stakeholder journey: automated and real-browser checks | **Done 27 Nov 2026**: browser-verified at 1440 and 390 px; uncommitted |

Each stage is a separate session. Nothing in this upgrade is authorised to promote a model, add treatment-effect
claims, or change the production pathway `dashboard.py → site_view.py → ui_pipeline.py → decision_pipeline.run_decision()`.

## Stage 1: Windows reproducibility and hashing policy (27 November 2026)

**Start state:** branch `model_v5_5`, HEAD `0314362`, no tracked modifications. Untracked user items were left alone:
`.vscode/`, `AGENTS.md`, `results/projection_baseline_session6/` and `shoreline-iv21.bundle`.
`core.autocrlf=true` (system config); Git settings were not changed.

**Diagnosis (verified):**
- Both recorded failures reproduced: 102 catalogue paths, and 12 `p5_edge_loss_v1` training files.
- For every path, the `HEAD` blob SHA-256 equals the recorded digest, and the working copy equals the blob after
  CRLF→LF. Each was CRLF conversion only: no genuine change, stale record or other defect.
- The 102-path baseline still applied exactly.
- The 102 split into:
  - 18 verbatim acquisitions. The 8 with `SOURCE.md` checksums match the LF blob, so the CRLF copies were *not*
    the acquired bytes.
  - 84 repository-owned text files.
- Latent defect found: 9 Massachusetts shoreline extracts (`EXT-MA-SHORELINE`) had LF blobs and no attribute. A fresh
  Windows checkout would have converted them, as Grand Bay's would have before its `-text` entries.
- Six repository-owned CSVs were committed with CRLF blobs and CRLF-byte records. This ruled out a dataset-wide
  CRLF→LF rule without rewriting records.

**Behaviour changed, and why:** see [HASH_POLICY.md](./HASH_POLICY.md).
- `raw-bytes` (category A) applies to verbatim acquisitions, binaries and undeclared datasets (the default).
- `portable-text-v1` (category B) applies to explicitly designated repository-owned text. It requires strict UTF-8 with
  no NUL, and changes CRLF→LF only.
- Frozen protocols (category C) keep their own conventions, untouched.
- The catalogue's `sha256` column keeps its schema and every value. Each value's meaning (the LF Git-blob digest, or
  the CRLF bytes for 6 listed exceptions) is now stated per file.

**Modified files:**
- `src/shoreline_remediation/integrity.py` (new): policy implementation.
- `scripts/build_catalogue.py`: `PORTABLE_TEXT_DATASETS`, `PORTABLE_TEXT_SUFFIXES`, `PORTABLE_TEXT_EXCEPTIONS`,
  `hash_policy()`. `sha256()` takes a policy and `build()` applies it. There is a one-line doc-header pointer.
- `scripts/build_p5_demo.py`: training-file provenance digests use `portable-text-v1`. It was not rerun.
- `tests/test_p5_demo.py`: provenance check uses the same policy; the assertion is still strict.
- `tests/test_hash_policy.py` (new): 24 tests.
- `.gitattributes`: 27 exact `-text` paths for verbatim acquisition extracts; the file is now LF.
- `docs/HASH_POLICY.md` (new).
- `docs/DATA_CATALOGUE.md`: the same one-line pointer. The regenerated output matches the live file.
- `CHANGELOG.md`, `docs/V5_1_HANDOFF.md`, `docs/REGIONAL_EXPANSION_HANDOFF.md`: one-line pointers.
- This file.

**Working-tree refresh:** 18 acquisition files previously held CRLF copies; each was content-identical to `HEAD` after
CRLF→LF.
- Each was backed up to the session scratchpad, removed and restored with `git checkout -- <path>`.
- Each is now byte-identical to its `HEAD` blob and `git status` shows no change for them.
- No other file was checked out and no renormalisation was run.

**Not changed:** any data value, recorded digest, observation, GB-1.0 or GV-1.0 protocol, score or freeze record,
CWV-1.0 freeze, model card, registry status or recommendation logic. `projections/runner.py` and the benchmark
code fingerprints were not edited. Their pre-existing CRLF→LF code hashing is documented as equivalent.

**Verification:**
- Fresh `git checkout-index` of all tracked `data/` and `models/` files went to a scratch directory, once with
  `core.autocrlf=true` and once with `false`.
  - All 203 catalogue rows and all 12 model-card digests verify in both checkouts.
  - Raw-only hashing would fail 90 rows in the CRLF checkout.
- Targeted: `python -m pytest -q tests/test_hash_policy.py tests/test_data_catalogue.py tests/test_p5_demo.py
  tests/test_grand_bay_gps.py tests/test_guadalete_gv.py tests/test_evthd_qualification.py tests/test_projections.py
  --tb=short -p no:warnings` gave **203 passed**.
- Full suite, documented environment (Windows PowerShell 5.1, Python 3.11.9):
  `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`
  - Result: **1,189 passed, 0 failed, 2 skipped** of 1,191 (468.78 s).
  - Previous: 1,163 / 2 / 2. The difference is the 24 new tests plus the 2 former failures, which now pass.
  - Skips: `test_habitat.py::test_transcription_matches_the_pdf_text` (pdftotext not installed) and
    `test_v5_1_governance.py::test_noaa_transcription_matches_the_source_pdf_text`.
- Same command from Git Bash: 1,189 passed, **2 failed**, 0 skipped (465.68 s).
  - The 2 failures are the two PDF tests above. They run there because Git Bash's PATH has `/ucrt64/bin/pdftotext`,
    which is xpdf 4.06, not Poppler.
  - Example: `noaa_3A_003` parsed `['B','A','A','A','V']` against the recorded `['D','B','A','A','A']`. The trailing
    `V` suggests the regex captured header text from xpdf's different `-layout` output.
  - This is a tool-environment discrepancy, not evidence that the transcription is wrong. It is also not evidence
    that the transcription is verified.
- `git diff --check`: exit 0, apart from line-ending conversion warnings.

**Scientific claims:** unchanged. This is software integrity only.

**Unresolved:**
- The NOAA PDF-transcription check is still unverified. It skips without `pdftotext` and fails under xpdf 4.06.
  - Next action: run it with Poppler `pdftotext`, or make the test require Poppler and skip otherwise.
  - Then compare any mismatch against the PDF by hand before changing a transcribed rating.
  - NOAA ESI ratings still need source verification and human review.
- Nothing is committed. A commit needs owner authorisation, and `git add` will store `.gitattributes` and the edited
  scripts with LF.

**Next precise task (Stage 2):** reconcile README.md, CHANGELOG.md, docs/ROADMAP_STATUS.md, docs/ROADMAP.md and the
regional handoff's current-status sections against committed result artifacts. Cover V5.5 scenarios and replay,
IV-1/IV-2/IV-2.1, GB-1.0, GV-1.0, CWV, the chemistry-track closure, and the test status from this stage. Replace
"historical CRLF failures" wording in current-status text. Keep historical entries.

## Stage 2: current documentation and continuation state (27 November 2026)

**Start state:** branch `model_v5_5`, HEAD `0314362`. Stage 1 changes were present and uncommitted, and were preserved.
The untracked user items were untouched.

**Findings before editing:**
- `README.md` and `docs/ROADMAP_STATUS.md` stopped at the 25 Nov CWV block. They did not mention GB-1.0, GV-1.0 or the
  chemistry-track closure.
- `README.md` still sent readers to the V5-era `docs/HANDOFF.md` as "current state", labelled the V5.4 dashboard
  "current", and quoted the 25 Nov test baseline (1,093 / 3 / 2) with CRLF failures.
- `CHANGELOG.md` had no entries for commits `f25a242` (GB-1.0), `5f235e4` (chemistry) or `1607f23` (Guadalete and GV-1.0).
- `docs/INTERNATIONAL_VALIDATION_HANDOFF.md` headed the IV-2 and IV-2.1 sessions "UNCOMMITTED", but both are in
  `84f840d`.
- `docs/ROADMAP.md` was headed "status on 14 November 2026" with no pointer to current status.

**Numbers were taken from committed artifacts**, and each quoted figure was checked against its source:
- GB-1.0 from `results/grand_bay_gps/summary.txt`; 26 dates from `positions.csv`.
- GV-1.0 from `results/guadalete_gv/summary.txt`.
- IV-1 from `results/intl_validation/summary.txt`; IV-2 from `results/intl_validation_iv2/summary.txt`.
- EVTHD and Refugio from their `results/*_qualification/summary.txt`.
- Tests from the Stage 1 PowerShell run.

`tests/test_current_status_docs.py` asserts that the headline figures appear in both the docs and the source artifacts.

**Modified files:**
- `README.md`:
  - new "Current status" block;
  - GB-1.0, GV-1.0 and chemistry-track paragraphs;
  - V5.4 dashboard and V5 findings relabelled historical;
  - reading order now starts here;
  - current test result.
- `docs/ROADMAP_STATUS.md`: the V5.5 section is now a current status table that separates software state from
  scientific status. The title says the V5 snapshot below is historical.
- `docs/ROADMAP.md`: a historical-document pointer at the top. The register is unchanged.
- `CHANGELOG.md`: three entries, for GB-1.0 with the catalogue registration, the chemistry closure, and Guadalete with
  GV-1.0.
- `docs/REGIONAL_EXPANSION_HANDOFF.md`: current status summary at the top. It states that dated "next task" lines are
  historical unless repeated in the register below.
- `docs/INTERNATIONAL_VALIDATION_HANDOFF.md`: the two session headings now say "uncommitted at session end; later
  committed in `84f840d`". Session text is unchanged.
- `tests/test_current_status_docs.py` (new).
- This file.

**Scientific claims:** unchanged; wording was clarified only.
- The GB-1.0 ranking is described as offset-sensitive and not a validation.
- Persistence was not beaten at Wild Harbor or Guadalete.
- Validated scope stays `edge_loss_v1` and `pah_decline_v1` within DWH.

No result artifact, protocol, freeze, model card or registry entry was edited.

**Verification:**
- Targeted: `python -m pytest -q tests/test_current_status_docs.py --tb=short -p no:cacheprovider` gave **26 passed**.
  - The first run failed on one link: the regional handoff links to the Git-ignored CWV store, which is absent here.
  - The test now exempts Git-ignored targets, and the absence is recorded in task 2 below.
- Full suite (Windows PowerShell): `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`.
  - Result: **1,215 passed, 0 failed, 2 skipped** (482.92 s), that is, 1,189 plus 26 new.
  - Skips: the two NOAA PDF-transcription checks (`pdftotext` not installed).
- `git diff --check`: exit 0, apart from line-ending conversion warnings.
- No browser check was needed or performed: there were no UI changes.

**New finding:** the local CWV archive directory `data/external/diver_dwh/cwv_2011_2013/` does not exist in this
checkout. Earlier records describe it as retained locally, so Stage 4 cannot re-inspect it without the owner restoring it.

## Open task register

| # | Task | Next concrete action | Blocker |
| --- | --- | --- | --- |
| 1 | Owner review of the V5.5 upgrade (Stages 1-5 plus pre-commit review) | Review the proposed commits C1-C4 ("Pre-commit review" section) and authorise them, or ask for changes | Owner authorisation (nothing is committed) |
| 2 | CWV-1.0 gate (blocked; see `docs/CWV_QUALIFICATION_MATRIX.md`) | Owner confirms the refined metadata-only request (matrix section 5) and sends it, or authorises sending it. Optionally restore `data/external/diver_dwh/cwv_2011_2013/` so the R1/R6/R8 blank-form, procedure and QA-plan pages can be read. Then rerun the matrix before any outcome access | Custodian answers Q1-Q7. **Explicit dependency:** the local store is absent. The committed `dwh_treatment/CWV_*` manifests are a different (Louisiana CleanupAreas) workplan and cannot substitute. Sending needs explicit authorisation |
| 3 | Mobile world-map framing, sidebar overlap and minor UI polish (Stage 5 remaining list) | Viewport-aware world zoom so every location shows at 390 px; chart label vs zero line; two download icons; deck.gl focus-stop name | None (software polish; not blocking review) |
| 4 | NOAA rating transcription verification | Install Poppler `pdftotext` and rerun the two PDF tests; check any mismatch against the PDF by hand | Poppler not installed; xpdf 4.06 misparses the layout. Human review is still required (D36) |
| 5 | Massachusetts field edge records (IV-2.1) | Owner reviews and sends the two drafts in `docs/EXTERNAL_RETREAT_DATA_REQUESTS.md` | Owner authorisation to send |
| 6 | Operational error/bias tolerance for retreat benchmarks | Owner defines the use case and justifies any tolerance. For GB-1.0, GV-1.0 and IV-2 (results already known) it cannot be described as a prespecified acceptance criterion; their scores and descriptive status stay as recorded | Owner decision; until then, results stay descriptive |
| 7 | GV follow-up (changed edges or DSAS lines) | Only if wanted: freeze a new GV version first; GV-1.0 must not be replaced | Owner priority; new estimand |
| 8 | Expert review (F11 reports) | Collect responses to the 10 prepared reports | No responses obtained; expert review must not be claimed |
| 9 | Segment-level DWH treatment records (F6) | Digitise OR&R 42 under a written plan | Source not digitised; owner time |
| 10 | Commit C1-C4 on `model_v5_5` (see the commit plan) | Owner authorises; then stage per the plan (`site_view.py` hunk split) | Owner authorisation |

**Next precise action:** owner review of the uncommitted V5.5 upgrade (register task 1). Then:
- confirm and send, or authorise sending, the refined CWV metadata-only request (task 2);
- decide the operational tolerance (task 6).

The Stage 5 wording checks that were listed here were completed in Stage 5.

## Stage 3: Grand Bay and Guadalete benchmark evidence in the dashboard (27 November 2026)

**Start state:** branch `model_v5_5`, HEAD `0314362`. The Stage 1 and 2 changes were present and uncommitted, and were
preserved. The untracked user items were untouched. The Streamlit skill (bundled docs for Streamlit 1.67.0) was read
before any UI change.

**Design decision:** the benchmark locations are **not** rows in `data/external/intl_cases/`.
- The IV-1 evaluation record (`results/intl_validation/evaluation_record.json`) pins those files' SHA-256, and the current
  files still match it.
- Adding rows would break that record's provenance, and regenerating it would overwrite a completed benchmark output.
- Instead, a separate loader holds each benchmark's fixed description, and the explorer lists, maps and renders the
  benchmarks beside the cases. The selection model is shared; the panel is separate.

**What was built:**
- `src/shoreline_remediation/benchmark_evidence.py` (new; no Streamlit, decision, registry or site-view import).
  - **Reads only:**
    - each `results/.../evaluation_record.json` and `protocol_freeze.txt`;
    - GV's `combined_date_sensitivity.csv`.
    - It never reads `data/raw/`, source geometry, transects or positions.
  - **Checks before display.** Any failure raises `BenchmarkUnavailable` with the reason:
    - the protocol version, and the record SHA-256 against the freeze record;
    - a descriptive claim class;
    - finite numbers and consistent counts;
    - the site-balanced (GB) and equal-pair pooled (GV) MAE, recomputed from the per-site and per-pair values.
  - **View models contain:**
    - a headline and a qualified ranking;
    - comparator MAE and bias with units and aggregation;
    - counts at each level;
    - detail tables;
    - uncertainty statements, with unpublished values shown as "not published";
    - supported and unsupported claims, references, source and reuse terms.
  - **Exports** are derived-summary JSON and CSV, with `model_status_changed: false`.
- `src/shoreline_remediation/ui_intl_cases.py`:
  - benchmark markers (highlight colour, legend "Research benchmark (evidence only)");
  - list entries labelled "research benchmark GB-1.0 / GV-1.0", with map-pick and region-zoom support;
  - a benchmark summary table;
  - `render_benchmark_panel`: main finding, metrics and supported/unsupported claims first; then expanders for endpoint
    and method, counts and independence, comparison detail, uncertainty, and protocol/results/sources; then two
    downloads.
  - No screening button is offered and nothing is run. Two alt texts that still said "three"/"four" locations were
    corrected.
- `src/shoreline_remediation/ui_landing.py`: the world-view coverage line now mentions benchmark locations.

**Fixed values, with tests:**
- Map points are the WGS84 centroids of each benchmark's used transect anchors. They were computed once with pyproj from
  the committed `transects.csv` and are re-checked by a test when pyproj is installed; pyproj is not a dashboard
  dependency.
- The GB point lies inside the release bounding box.
- The GB date scope matches `pairs.csv`.

**Values displayed** (from the records):

| | GB-1.0 | GV-1.0 |
| --- | --- | --- |
| Primary comparison | site-balanced MAE (equal site weight), identical set: persistence 4.45 m, Bay Jimmy rate 2.42 m, local rate 3.90 m | equal-pair pooled MAE over 5 intervals: persistence 0.26 m, Bay Jimmy rate 6.30 m |
| Counts | 11 sites; 155 of 194 transects; 241 site surveys; 996 identical + 100 two-survey pairs | 1 estuary; 5 intervals; 1,025-1,138 transects per interval |
| Ranking shown | lowest MAE for B, "display order only"; offset smaller than 5 m reverses B vs A at 10 of 11 sites, so treated as indeterminate there | persistence closer at 5 of 5 pairs and in all 64 date assignments (B pooled 5.86-6.74 m) |
| Uncertainty | RTK line uncertainty not published; the 5 m value is borrowed context, a reporting convention | not published for 4 intervals; at least 5.03 m for 2019-2022 |

**Modified files:**
- `src/shoreline_remediation/benchmark_evidence.py` (new)
- `src/shoreline_remediation/ui_intl_cases.py`
- `src/shoreline_remediation/ui_landing.py` (the `WORLD_LINE` text)
- `tests/test_benchmark_evidence.py` (new; 27 tests)
- `tests/test_intl_explorer.py`: the location-list assertion now includes the two benchmark labels, an intended change.
- `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md`: Stage 3 entries.
- This file.

**Not changed:**
- `run_decision()`, `decision_pipeline.py`, `site_view.py` and `ui_pipeline.py`;
- the model registry, protocols, freeze records and benchmark outputs (`results/` untouched);
- `data/external/intl_cases/`;
- the existing case panels and screening.

**Verification:**
- Targeted: `python -m pytest -q tests/test_benchmark_evidence.py tests/test_intl_explorer.py tests/test_intl_cases.py
  -p no:cacheprovider --tb=short -W ignore` gave **73 passed**.
  - The first run of the new file had 3 test-side failures, which were fixed:
    - a regex was too broad (it matched "geometry" in a reference label);
    - the AppTest download-button attribute name was wrong;
    - "not published" is in a table, not markdown.
  - Existing test `test_world_view_lists_all_five_locations_without_the_map` failed as expected on the new list entries;
    its assertion was updated.
- **Recommendation behaviour:**
  - Command: `python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_stage3`.
  - All four decision reports (Bay Jimmy mapped, typed marsh, rocky ESI 1A, mangrove) are **byte-identical** to
    `results/projection_baseline`, with 0 app exceptions.
  - The summary differs only in Bay Jimmy's visible controls. That is the "Explore future scenarios" expander added in
    `6842911` and documented in `docs/REMEDIATION_SCENARIOS_HANDOFF.md`, which predates this stage.
- **Running app (agent API, not a browser):**
  - Command: `streamlit run src/shoreline_remediation/dashboard.py --server.headless=true --server.port=8765
    --server.enableAgentApi=true`, driven over HTTP.
  - Explore study locations → each benchmark rendered with status `ready` and 0 exception elements.
  - The metrics matched: 4.45/2.42/3.90 m and 0.26/6.30 m.
  - Both served downloads were fetched and parsed: JSON rules and protocol SHA correct, no geometry keys; CSV with 3 and
    2 rows, units stated.
  - The server log showed no warnings or tracebacks.
- **Browser verification: not performed.** No browser tool was available in this session. The automated AppTest and
  agent-API checks do not test layout, chart sizing, mobile overflow or visual design.
- **Full suite** (Windows PowerShell): `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`.
  - Result: **1,242 passed, 0 failed, 2 skipped** (463.29 s), that is, 1,215 plus 27 new.
  - Skips: the two NOAA PDF-transcription checks (`pdftotext` not installed).
  - After the run, only status-document text changed (test counts). Rerunning `python -m pytest -q
    tests/test_current_status_docs.py tests/test_benchmark_evidence.py -p no:cacheprovider -W ignore` gave 53 passed.
  - `git diff --check`: exit 0.

**Limitations:**
- The benchmark panels have no chart. Tables and metrics were judged sufficient for five comparisons. A per-site chart
  could be added only if it does not imply independent replicates.
- Map points are approximate centroids, not stations. *(Corrected in Stage 5: the original "about ±4 km" had no documented
  basis and was removed.)*
- No type checker is installed (`mypy` and `ty` absent); the edited files compile.

## Stage 4: CWV-1.0 metadata qualification (27 November 2026)

**Start state:** branch `model_v5_5`, HEAD `0314362`, with 26 working-tree entries (Stages 1-3 modified and new files,
plus the untracked user items). All were preserved.

**Result:** [CWV_QUALIFICATION_MATRIX.md](./CWV_QUALIFICATION_MATRIX.md) is now the single current CWV record. It
contains the inventory, a 13-row matrix, the minimum material to unblock, the refined request and the decision.
**Decision: no-go for outcome access is retained.**
- Nine data prerequisites (R1-R9) are unresolved; none failed.
- Local use (R11): the owner's authorisation is documented, but source-use permission is unresolved (corrected in
  Stage 5). Source overlap (R10) is satisfied as a disclosure only.
- Redistribution (R12) and local archive availability (R13) are unresolved.

**Findings:**
- **The local CWV store is absent.** `data/external/diver_dwh/cwv_2011_2013/` (Git-ignored) is not in this checkout and
  no copy exists elsewhere in the repository. It is recorded as explicit dependency R13. The link test's skip of
  Git-ignored targets is not evidence that the store exists.
- **The committed manifests are not the target.** `data/external/dwh_treatment/CWV_{Feb,Spring,Fall}2011_ArchivePackageContents.txt`,
  `CWV_Feb2011_FieldObservations.tar` and `results/f6_f7/cwv_*.html` belong to the Louisiana
  `CWV-MarshResponseCleanupAreas` workplan (F6; 14 Bay Jimmy plots). None mentions Mississippi or Alabama.
  - They show only the DIVER packaging pattern: `about/` dictionaries, metadata XMLs and `herbaceoussitesetup` feed
    names.
  - Earlier handoff text from Stages 2-3 that said to "work from the committed manifests" is corrected here.
- **Every CWV-specific item rests on recorded findings.** Page and field references from the 25 Nov sessions were
  reused, not repeated, and cannot be re-verified locally.
- **Unknown storm handling.** Hurricane Isaac (2012) reconnaissance is recorded in the fall-2012 addendum. CWV-1.0
  does not say whether a storm counts as "disturbance". Settling that needs a versioned clarification before outcome
  access.
- **Restoration would help only in part.** Restoring the store could partly resolve R1 (2011 unit and label), R6
  (procedure) and R8 (QA plan) from blank-form and plan pages. Joins, dates, per-site continuity, histories and terms
  need custodian answers (Q1-Q7). No item needs observation rows.

**Custodian request:** the 25 Nov draft was refined in matrix section 5. It names the four target packages and
excludes the CleanupAreas packages. It asks for the feed column list, and covers sign, precision, storm history and
the applicability of the processing-procedures document. It explicitly asks that no populated forms or observation
rows be sent. It was **not sent**. The owner approved a metadata-only request on 25 Nov and should confirm the refined
wording before it is sent.

**Not done, by design:** no download or restoration, no archive or observation access, no data-table headers, no
fitting or scoring, no protocol change and no message.

**Modified files:**
- `docs/CWV_QUALIFICATION_MATRIX.md` (new)
- `docs/REGIONAL_EXPANSION_HANDOFF.md`: the current-status CWV bullet, and a "superseded" note on the old draft request.
- `docs/ROADMAP_STATUS.md`: the CWV row.
- `README.md`: the matrix link in "Blocked".
- `CHANGELOG.md`: a Stage 4 entry.
- `tests/test_current_status_docs.py`: the matrix added to the link-checked current documents.
- This file: the stage table, register task 2, the corrected next-task text and this section.

**Verification:**
- Frozen protocol: `sha256sum docs/CWV_FIELD_TRANSECT_PROTOCOL.md` gave `765833a8…5d6e5`, matching the `.sha256`
  file. `git check-attr text` gives `unset`, and `git status` shows no change to the protocol or its checksum.
- `git status --porcelain` for the protocol, its checksum, `data/external/dwh_treatment/` and `results/f6_f7/` reports
  no changes.
- Tests: `python -m pytest -q tests/test_current_status_docs.py tests/test_hash_policy.py tests/test_data_catalogue.py
  -p no:cacheprovider -W ignore` gave **109 passed**, 0 failed, 0 skipped.
  - This covers link checks of the new matrix and the other current documents, the CWV-1.0 raw-byte freeze test in
    `test_hash_policy.py`, and catalogue integrity.
  - External URLs in the matrix are recorded references; they were not fetched this session.
- `git diff --check`: exit 0.
- The full suite was **not** rerun for this documentation-only stage. The last full run is Stage 3's: 1,242 passed,
  0 failed, 2 skipped.
- No scientific benchmark was rerun, and the previous full-suite result is not presented as fresh.

**Next precise task:** Stage 5 stakeholder journey verification, including the two wording checks listed under
"Next precise task (Stage 5)" above.

## Stage 5: stakeholder-journey verification, corrections and close-out (27 November 2026)

**Start state:** branch `model_v5_5`, HEAD `0314362`, 27 working-tree entries from Stages 1-4 plus the untracked user items,
all preserved. A pre-Stage-5 diff and copies of the untracked files were saved to the session scratchpad, so Stage 5
changes can be separated from Stages 1-4 (list below).

### Wording corrections (requested)

- **A. Grand Bay independence.**
  - "Sites (independent unit; …)" and "Sites are the unit" in `benchmark_evidence.py`, and "are the independent unit"
    in `README.md`, now read: "Metrics weight each site equally; repeated transects and intervals are not counted as
    independent site replications. The 11 sites lie within one reserve and are spatially correlated."
  - `docs/GRAND_BAY_GPS_RESULTS.md` and the GB-1.0 protocol are scored or frozen records and were not edited.
- **B. Map location accuracy.**
  - Removed `precision_km` (the unsupported ±4 km) from both benchmark specs.
  - The panel now says "Approximate study-area location, not a sampling station", and no extent or accuracy circle is
    drawn (radius 0). The region-zoom caption claims no accuracy.
- **C. CWV R11.** `docs/CWV_QUALIFICATION_MATRIX.md` now separates (a) the owner's documented authorisation from
  (b) the source's own use terms, which are unresolved: no licence or explicit permission is established.
  - Under CWV-1.0 §2 and §7.3, owner-authorised local work is not blocked, so the gate is unchanged. This is stated
    as not a conclusion that use is licensed.
  - Matching edits: `CHANGELOG.md` (Stage 4 entry) and the Stage 4 section of this file.

### Defects found and fixed

| # | Found by | Defect | Fix | Origin |
| --- | --- | --- | --- | --- |
| 1 | Report check | Every downloaded marsh report said "There is no soil or sediment chemistry model", while the same report uses `pah_decline_v1` | `ui_theme.SCOPE_LIMITS["marsh"]` now states the PAH-sum model and its card's own limits: within DWH only, physical loss plus degradation, degradation not shown, no treatment variable | Pre-existing since V5 (`06479f3`) |
| 2 | Browser, both widths | World-map labels overprinted: Grand Bay on Bay Jimmy (new in Stage 3); Wild Harbor on Ram Island (pre-existing) | Per-location label placement (`LABEL_SIDE`); world view recentred from 18°E to 5°W so left labels are not clipped | Stage 3 and pre-existing |
| 3 | Browser | The GB sensitivity table showed the literal "None" for an undefined rule C, contradicting its caption | `detail_frame`: whole affected column as text, "not defined"; the export keeps JSON null | Stage 3 |
| 4 | Server log | Fix 3's first version mixed float and text, so Streamlit logged an Arrow traceback on each render | Column-wise text conversion; Arrow round-trip test | Introduced and fixed in Stage 5 |
| 5 | Browser | The GB per-site table hid its 11th row behind internal scroll | Benchmark detail tables use `height="content"` | Stage 3 |
| 6 | Browser, 390 px | Benchmark counts table pushed the Count column off-screen | Counts rendered with `st.table` (wraps) | Stage 3 |
| 7 | Server log | `site_habitat` widget created with `default=` while also set via Session State, which logged a Streamlit policy-warning stack trace | `site_view.py`: default set once through Session State, the same pattern `ui_intl_cases` uses; the default stays salt marsh | Pre-existing |

After the fixes, the last server log (`st_browser5.log`, all 10 final browser runs) had **0 tracebacks**: no policy
warning, Arrow fallback or connection reset.

### Automated checks

The journey items mapped to existing tests, reused rather than duplicated:
- **Pathway:** `test_v5_1_governance` (static production imports, abstention, governance) and
  `test_whatif_replay::test_screening_adapter_matches_the_dashboard_pipeline_call`.
- **Bay Jimmy, natural recovery and classes:** `test_v54_results`, `test_comparison`.
- **Retreat, cover and tPAH controls and row-for-row CLI replay:** `test_whatif_replay`, `test_cover_replay`,
  `test_tpah_replay`, `test_future_scenarios_view`.
- **Unsupported and missing data:** `test_v5_1_governance`, `test_v54_results`, `test_ui_stage4`.
- **Benchmarks:** `test_benchmark_evidence`.
- **Registry:** `test_v5_1_governance::test_validated_set_is_unchanged…`, `test_intl_cases::test_registry_states…`.

New tests:
- `tests/test_stage5_journey.py` (3): report carries its scope limits, version provenance and outcome; marsh limits do
  not deny the soil model the report uses; a Bay Jimmy assessment survives a round trip through both benchmark
  panels unchanged, with no benchmark leakage.
- `tests/test_benchmark_evidence.py` (+5): independence wording; no numerical location accuracy and no extent circle;
  "not defined" display; distinct label placement for close markers; Arrow serialisation.

**Decision baseline**, by the documented procedure: `python -W ignore scripts/capture_projection_baseline.py --out
<scratchpad>/baseline_stage5_final`.
- Run twice: once at the start of Stage 5 and once after all fixes.
- Both times, all four reports (`bay_jimmy_mapped`, `typed_marsh`, `rocky_esi_1A`, `mangrove`) were
  **byte-identical** to `results/projection_baseline`, with 0 app exceptions.
- The only summary difference is Bay Jimmy's visible controls: the "Explore future scenarios" expander (27 expanders
  against 26). It was added in `6842911` and is documented in `docs/REMEDIATION_SCENARIOS_HANDOFF.md`. The reference
  baseline was not regenerated.

### Real-browser verification (performed)

- **Tool:** Chromium via Playwright 1.65.2, headless, against the documented `python -m streamlit run
  src/shoreline_remediation/dashboard.py` (plus `--server.headless=true --server.port=8766`).
- **Viewports (actual):** 1440×900 and 390×844 CSS px.
- **Not covered:** this is a desktop browser with an emulated mobile viewport, not a touch device or a mobile user
  agent. No screen reader was used.
- **Evidence:** screenshots, downloads and a JSON log per phase are in the session scratchpad under `browser/out_1440/`
  and `browser/out_390/`. I inspected the screenshots at both widths.

Journey, final run at both widths: 0 page errors, 0 console errors other than Streamlit's own metrics-config fetch
timeout, and no horizontal page overflow at any screenshot.

1. Landing → **Use Bay Jimmy** → **Run assessment**. The finding comes first with its main limitation; observed record
   values are labelled "not predictions"; the effect chart states its interval method, basis and source.
2. The report downloaded (`shoreline_report_marsh.html`) contains:
   - decision outcome, "What this report does not state", and options with screening exclusions;
   - the field comparison with Zengel et al. 2015, scope and limits (including the corrected PAH sentence);
   - version provenance: pipeline f9-v3, commit, seed and draws.
3. **Explore future scenarios** → technique **Manual removal** → retreat 1.8 m/yr and what-if −0.5 m/yr → **Vegetation
   cover** +10 points → **Soil tPAH** 20% reduction. Each is labelled as the user's assumption and "not a forecast".
   Downloaded: retreat what-if JSON and PNG, cover JSON and tPAH JSON.
4. **Replay** of the browser-downloaded files with `python -m src.shoreline_remediation.projections run --scenario <file>
   --output <scratch dir>`:
   - all 3 completed;
   - replayed `whatif.csv` matches the export's embedded rows with **0 differing cells** (37, 56 and 41 rows) under the
     export's own `%.6f` format;
   - the 390 px downloads replay to the same run IDs as the 1440 px ones (`9b2b43022efff265`, `024bf7bb072560e3`,
     `184dd4f1f691d024`).
5. **Map → Explore study locations** → Grand Bay and Guadalete selected from the list (and Grand Bay by keyboard: type
   "Grand Bay", Enter). All five expanders were opened on each.
   - Both downloads per benchmark at both widths: JSON rules 4.45/2.42/3.90 m and 0.26/6.30 m; CSV 3 and 2 rows with
     units; `model_status_changed: false`; reuse terms present; no geometry keys; no ± or "independent unit" text.
6. **Mangrove** (evidence-limited) → run → "Insufficient evidence … natural recovery with monitoring is the default",
   with an abstention chip. Its report carries the abstention and mangrove scope limits.
7. **Stale-state round trip:** Mangrove result → Map → Grand Bay → Assessment shows the same mangrove result (no
   benchmark leakage) → Map → **Back to the Louisiana detail view** works.
8. **Keyboard:** Tab from the top reaches "Skip to main content", the header, navigation, the view switch and the map
   controls in order. One focus stop inside the deck.gl map has no accessible name.

### Remaining defects and limitations (not fixed)

- At 390 px the default world view shows only Europe and Africa. The American and Asian locations are off-screen at
  the fixed world zoom, though every location stays in the list and Region zoom centres on a selection. This is
  pre-existing; a proper fix needs viewport-aware zoom.
- On mobile, Streamlit's collapsed-sidebar control (») overlays the first line of content (framework chrome).
- In the Bay Jimmy effect chart, the dashed zero line passes through the "Manual removal…" label (pre-existing).
- "Download scenario inputs" and "Download projection CSV" have no download icon, unlike their neighbours (cosmetic).
- Wide detail tables (GB sensitivity, GV per-interval) scroll horizontally inside the table at 390 px. The headline
  metrics fit.
- The report's version block records HEAD `0314362` with no indication of uncommitted changes. This is pre-existing in
  the decision pathway and not changed here.
- One unnamed focus stop inside the deck.gl map (third-party component).
- No chart was added to the benchmark panels; the tables and metrics compare five or fewer quantities without
  obscuring uncertainty.

### Stage 5 changes (separate from Stages 1-4)

- **Code:**
  - `src/shoreline_remediation/site_view.py`: the `site_habitat` default (new in Stage 5).
  - `src/shoreline_remediation/ui_theme.py`: the marsh scope-limit sentence (new in Stage 5).
  - `src/shoreline_remediation/ui_intl_cases.py`: label placement, world-view centre, `detail_frame`, wrapping counts
    table, location wording.
  - `src/shoreline_remediation/benchmark_evidence.py`: independence wording, `KIND`, `precision_km` removed.
- **Tests:** `tests/test_benchmark_evidence.py` (+5 tests and one changed assertion); `tests/test_stage5_journey.py`
  (new).
- **Docs:** `docs/CWV_QUALIFICATION_MATRIX.md` (R11), `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md` and this
  file.
- **Not changed:**
  - `decision_pipeline.py`, `ui_pipeline.py`, `run_decision()` outputs, `models/` and the registry;
  - everything under `results/`, the protocols and freeze records, `data/`, and the catalogue.
  - `git status` on those paths is empty, and the CWV-1.0 SHA-256 still matches.

### Verification commands

- Targeted UI and governance:
  `python -m pytest -q tests/test_v54_results.py tests/test_v54_shell.py tests/test_ui_stage2.py tests/test_ui_stage3.py
  tests/test_ui_stage4.py tests/test_v52_pages.py tests/test_dashboard_v5.py tests/test_v5_1_governance.py
  tests/test_stage5_journey.py tests/test_intl_explorer.py tests/test_benchmark_evidence.py
  tests/test_current_status_docs.py tests/test_comparison.py -p no:cacheprovider --tb=short -W ignore`
  - Git Bash result: 371 passed, 1 failed.
  - The failure is `test_noaa_transcription_matches_the_source_pdf_text`, which runs only because Git Bash's PATH has
    xpdf `pdftotext` (known since R10 and Stage 1); PowerShell skips it.
- `python -m pytest -q tests/test_benchmark_evidence.py` gave 32 passed. `tests/test_stage5_journey.py` gave 3 passed.
- **Full suite** (Windows PowerShell): `python -m pytest -q tests --tb=line -p no:cacheprovider -rs` gave **1,251 passed, 0 failed, 2 skipped** (495.93 s). That is 1,242 plus 1 Stage 4 link-check case plus 8 new Stage 5 tests. Skips: the two NOAA PDF-transcription checks (`pdftotext` not installed).
- `git diff --check`: exit 0.

### Readiness

- **Software:** the stakeholder journey works end to end in a real browser at both widths. Downloads and replays are
  reproducible, recommendations are byte-identical to the frozen baseline, and the server log is clean.
  Remaining items are cosmetic or mobile-layout limitations, listed above. **Ready for owner review**, not an
  operational release.
- **Scientific status is unchanged:**
  - Validated scope is `edge_loss_v1` and `pah_decline_v1` within DWH only.
  - Replay agreement does not show skill.
  - GB-1.0 and GV-1.0 are descriptive.
  - CWV-1.0 is blocked before outcome access, and the refined metadata-only custodian request is **unsent**.
  - Human reviews outstanding: NOAA rating transcription (D36), expert review (no responses), and D41 category rules.
  - No operational tolerance is agreed.

## Pre-commit review and report provenance (27 November 2026)

**Start state (verified):** branch `model_v5_5`, HEAD `0314362`, 30 working-tree entries (Stages 1-5), nothing staged or
committed. I re-checked the reported baseline rather than assuming it: the full suite, decision baseline and protected
paths were re-run or re-inspected below.

### Report provenance (implemented)

- **Problem:** the report's version block held only `git_commit`, from an `lru_cache`d `git rev-parse HEAD`.
  - A report made from modified code looked as if the commit identified its implementation.
  - The cache also went stale if HEAD changed while the app was running.
- **Change:** new `src/shoreline_remediation/provenance.py`. `decision_pipeline._git_commit()` now returns
  `provenance.source_provenance()`, uncached. It is metadata only, and no decision input reads it.
- **Fields (additive; `git_commit` kept):**
  - `source_tree`: `clean`, `modified` or `unknown`;
  - `source_tree_changes`: counts `{staged, unstaged, untracked}`, or null when unknown;
  - `source_tree_scope`: the rule below, in words;
  - `source_tree_note`: present only when unknown, saying why.
- **What counts as a relevant change:**
  - Staged or unstaged changes to tracked files under `src/shoreline_remediation`, `data`, `models` and `results`.
  - Untracked, not Git-ignored files only under `src/shoreline_remediation`, `data` and `models`. The pipeline reads
    fixed tracked paths in `results/`, so an untracked results artifact (for example the owner's
    `results/projection_baseline_session6/`) cannot change a report and does not count.
  - Git-ignored local stores and files outside these paths (`.vscode/`, `AGENTS.md`, bundles, docs) do not count.
- **Unknown, never clean:** Git missing, not a checkout, a Git error or timeout, or a failing runner. Export still
  succeeds.
- **No paths or contents exported:** only counts are recorded.
- **Not cached:** about 0.05 s per report.
- **Shown in:**
  - the HTML report: "Source revision: <commit> — uncommitted changes present (N staged, N unstaged, N untracked
    relevant files). The commit alone does not identify the code and data that produced this report, so the report
    cannot be reproduced from the commit.";
  - the Assessment "Methods" version block and the technical-trace expander.
- **Older reports** without the field read "working-tree status not recorded".
- **Limits:**
  - A clean status does not make a report reproducible: dependency versions, Git-ignored local data and run inputs also
    matter, and the report says so.
  - A dirty flag only warns; it does not identify the modified code.
  - Scenario replay manifests and dashboard what-if JSON downloads are **not** changed (follow-up F4).

### Review findings (combined Stage 1-5 diff)

| # | Severity | Location | Finding and consequence | Action |
| --- | --- | --- | --- | --- |
| R1 | Medium | `decision_pipeline._git_commit` | Commit-only, cached provenance (above) | **Fixed** (provenance module) |
| R2 | Medium | `benchmark_evidence._gv_view` (Stage 3) | The ranking sentence "Persistence closer at every pair" was **hard-coded**. A changed or corrected record would have kept the claim | **Fixed**: computed from the pairs |
| R3 | Low | same; `_gb_view` | Ties were not preserved: the GV "Closer" column labelled an exact tie "B", and the headline counted ties as persistence wins. The GB "lowest MAE" sentence picked one rule on a tie | **Fixed**: "tie" and "tied" outcomes |
| R4 | Low | same | Date-sensitivity text used the maximum across assignments ("closer … at N pairs in every assignment"), which is only true when N = 0 | **Fixed**: "no pair in any assignment" or an explicit min-max range |
| R5 | Low (follow-up) | `projections/runner.py`; dashboard what-if JSON | The replay manifest's `git_dirty` covers only `src/` and is a boolean; downloaded what-if JSON carries no source revision. Pre-existing | Recorded as F4; not changed in this scope |
| R6 | Info | `scripts/capture_projection_baseline.py` | It normalises only `git_commit`, so the new provenance fields appear as differences. Not changed, so that no difference is hidden; see the baseline result | Recorded; an owner decision whether to treat them as volatile |

Verified without change:
- **Hashing semantics:** raw bytes for acquisitions, `portable-text-v1` only for designated repository text, frozen
  protocols on their own conventions.
- **Catalogue:** schema and values unchanged.
- **Version block:** an additive change.
- **Benchmark evidence:** reads committed summaries only, is checked against freeze records and its own aggregation,
  shows unavailable states, and never reaches `run_decision`.
- **Wording:** missing uncertainty reads "not published"; no ± accuracy or independence claim.
- **Tests:** they exercise behaviour. The new tie and range tests use modified fixture records, not wording alone.
- **Protected artifacts:** `git status --porcelain` on `results/`, `models/`, `data/`, the CWV, GB-1.0, GV-1.0 and
  IV-2 protocols, the freeze records and `ui_pipeline.py` is empty, excluding the owner's untracked
  `results/projection_baseline_session6/`. The `decision_pipeline.py` diff is the provenance hook only: the
  `_git_commit` body and imports. The CWV-1.0 SHA-256 is unchanged.

### Fresh verification

- `python -m pytest -q tests/test_provenance.py tests/test_benchmark_evidence.py -p no:cacheprovider --tb=short -W ignore`:
  **59 passed** (24 provenance, 35 benchmark evidence).
- **Decision baseline:** `python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_provenance`.
  - All four reports differ from `results/projection_baseline` **only** by the added
    `version.source_tree`, `version.source_tree_changes` and `version.source_tree_scope`. Here they record `modified`:
    0 staged, 7 unstaged and 3 untracked relevant files.
  - Every field outside `version`, and every pre-existing version field, is identical.
  - 0 app exceptions. The reference baseline was not regenerated.
  - **Comparison rule for future sessions:** `results/projection_baseline` stays the unchanged reference. Expected
    differences are exactly the three reviewed provenance fields above. The version block as a whole is **not** ignored,
    so any other version difference (pipeline version, models, seed, draws, knowledge checksums) must still be explained.
- **Browser (fresh, this session):** report download only, in Chromium (Playwright) at 1440×900.
  - The exported `shoreline_report_marsh.html` shows the unchanged version line, then "Source revision: 0314362… —
    uncommitted changes present (7 unstaged, 3 untracked relevant files) …".
  - UTF-8, 0 page errors, 0 server tracebacks.
  - The rest of the journey was not repeated; the Stage 5 records above still apply.
- **Full suite** (PowerShell): `python -m pytest -q tests --tb=line -p no:cacheprovider -rs` gave **1,278 passed, 0 failed, 2 skipped** (491.41 s): 1,251 plus 24 provenance tests plus 3 benchmark tests. Skips: the two NOAA PDF-transcription checks (`pdftotext` not installed).
- `git diff --check`: exit 0.

### Files modified in this review session

- **New:**
  - `src/shoreline_remediation/provenance.py`
  - `tests/test_provenance.py`
- **Edited:**
  - `src/shoreline_remediation/decision_pipeline.py`: the `_git_commit` body; `subprocess` import removed; provenance
    import.
  - `src/shoreline_remediation/ui_report.py`, `ui_components.py`, `site_view.py`: the revision sentence.
  - `src/shoreline_remediation/benchmark_evidence.py`: R2-R4.
  - `tests/test_benchmark_evidence.py`: one assertion updated, 3 tests added.
  - `README.md`, `docs/ROADMAP_STATUS.md`: test count and provenance wording.
  - This file.

### Proposed commits (not staged; for owner approval)

**C1: Hashing policy and Windows reproducibility**
- **Files:**
  - `.gitattributes`
  - `src/shoreline_remediation/integrity.py`
  - `scripts/build_catalogue.py`
  - `scripts/build_p5_demo.py`
  - `tests/test_p5_demo.py`
  - `tests/test_hash_policy.py`
  - `docs/HASH_POLICY.md`
  - `docs/DATA_CATALOGUE.md`: one pointer line, generated by `write_docs`.
- **Purpose:** named hashing policies; the two Windows integrity failures resolved with no recorded digest changed.
- **Dependencies:** none.
- **Validation:** `test_hash_policy.py`, `test_data_catalogue.py`, `test_p5_demo.py`, and the fresh-checkout simulation
  recorded in Stage 1.

**C2: Research benchmark evidence and stakeholder-journey fixes**
- **Files:**
  - `src/shoreline_remediation/benchmark_evidence.py`
  - `src/shoreline_remediation/ui_intl_cases.py`
  - `src/shoreline_remediation/ui_landing.py`
  - `src/shoreline_remediation/ui_theme.py`
  - `tests/test_benchmark_evidence.py`
  - `tests/test_intl_explorer.py`
  - `tests/test_stage5_journey.py`
  - **`src/shoreline_remediation/site_view.py`, hunk at line ~971 only** (the `site_habitat` default). The import and
    caption hunks belong to C3.
- **Purpose:** GB-1.0 and GV-1.0 evidence panels; the browser-found fixes; the corrected report limit.
- **Dependencies:** none on C1.
- **Validation:** `test_benchmark_evidence.py`, `test_intl_explorer.py`, `test_intl_cases.py`, `test_stage5_journey.py`,
  and the decision baseline (reports identical).

**C3: Report provenance: working-tree status**
- **Files:**
  - `src/shoreline_remediation/provenance.py`
  - `src/shoreline_remediation/decision_pipeline.py`
  - `src/shoreline_remediation/ui_report.py`
  - `src/shoreline_remediation/ui_components.py`
  - **`site_view.py`, hunks at lines ~19 (import) and ~170 (caption)**
  - `tests/test_provenance.py`
- **Purpose:** commit plus clean, modified or unknown status in every report.
- **Dependencies:** applies cleanly after C2. `site_view.py` needs hunk separation (`git add -p`, or `git apply
  --cached` of the two hunks).
- **Validation:** `test_provenance.py`, and the decision baseline (only the three version fields added).

**C4: V5.5 upgrade documentation and CWV-1.0 qualification**
- **Files:**
  - `README.md`, `CHANGELOG.md`
  - `docs/ROADMAP_STATUS.md`, `docs/ROADMAP.md`
  - `docs/V5_1_HANDOFF.md`, `docs/REGIONAL_EXPANSION_HANDOFF.md`, `docs/INTERNATIONAL_VALIDATION_HANDOFF.md`
  - `docs/CWV_QUALIFICATION_MATRIX.md`, `docs/V5_5_UPGRADE_HANDOFF.md`
  - `tests/test_current_status_docs.py`
- **Purpose:** current status, the open-task register, the CWV matrix and the refined unsent request.
- **Dependencies:** last, because its documents and link test reference files from C1-C3.
- **Validation:** `test_current_status_docs.py`, and the full suite on the combined tree.

**Hunk notes:**
- `README.md` and `CHANGELOG.md` mix text from every stage but are documentation, so they are kept whole in C4.
  Splitting them would be fragile and give no review benefit.
- Intermediate states (after C1, C2 or C3 alone) were **not** separately executed. Only the combined tree was tested.
  The owner may run the listed targeted tests at each step.
- Line endings: several edited files are LF in the working tree; `core.autocrlf=true` normalises on add.
  `git diff --check` is clean.

**Exclude (untracked, leave uncommitted):**
- `.vscode/` (editor settings);
- `AGENTS.md` (owner's local agent instructions; commit only if the owner wants it versioned);
- `shoreline-iv21.bundle` (Git bundle);
- `results/projection_baseline_session6/` (owner's earlier capture; not read by any code).

Nothing under `data/raw/` or `data/external/diver_dwh/` is involved: both are ignored, and the latter is absent. All
scratch outputs (browser screenshots, downloads, replays, baseline captures) are in the session scratchpad, outside the
repository.

### Follow-ups (in the register)

- **Mobile world-map framing and sidebar overlap** (task 3): viewport-aware world zoom; Streamlit's collapsed-sidebar
  control over the first line on mobile.
- **Minor visual polish** (task 3): the effect-chart label crossed by the zero line; two download buttons without icons;
  an unnamed deck.gl focus stop.
- **F4:** reuse `provenance.source_provenance()` in scenario replay manifests and dashboard what-if downloads.
- **NOAA PDF checks and human source verification** (task 4).
- **Recommendation-category rules (D41) and expert review** (task 8).
- **Unsent CWV metadata request** (task 2). It is not sent by this work.
- **Operational error and bias tolerances** (task 6). No tolerance was invented.
  - Any future tolerance needs a defined use case and a written justification.
  - GB-1.0 and GV-1.0 results are already known, so a threshold chosen now cannot be described as a prespecified
    acceptance criterion for those evaluations. Their original scores and descriptive status stay as recorded.

**Register addition:** F4. Reuse `provenance.source_provenance()` in scenario replay manifests (`runner.py` `git_dirty` covers `src/` only) and in dashboard what-if JSON downloads, which carry no source revision. No blocker; it needs a replay-manifest schema note.
