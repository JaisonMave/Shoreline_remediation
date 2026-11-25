# International study locations: session handoff (25 November 2026)

Plan: `docs/INTERNATIONAL_VALIDATION_PLAN.md`. Protocol and results: `docs/INTERNATIONAL_VALIDATION_PROTOCOL.md` (IV-1).
Sources: `data/external/intl_cases/SOURCE.md`. Earlier work: `docs/REMEDIATION_SCENARIOS_HANDOFF.md` (R1–R10, unchanged).

## Starting state

- **Branch and starting commit:** branch `codex/scenario-prediction-plan`, HEAD `f5d34bf`.
- **Owner's untracked items:** `.vscode/`, `AGENTS.md`, `docs/INTERNATIONAL_VALIDATION_PLAN.md` and
  `results/projection_baseline_session6/`. All were left untouched.
- **Commits:**
  - This work was committed with the owner's authorisation as platform V5.5: "Add international shoreline explorer and
    exploratory retreat benchmark".
  - The branch was then renamed on GitHub and locally from `codex/scenario-prediction-plan` to `model_v5_5`.
  - V5.5 is a platform version. No scientific model status changed.

## Stage status

| Stage | Status |
| --- | --- |
| 1. Case inventory and independence audit | **Complete**: source manifest, case registry, per-endpoint admission table, B-120 stake transcription, Hebei Spirit regional table, Amoco Cadiz windows, alias audit |
| 2. Reproducible external benchmark | **Complete for the admissible pairs**: protocol IV-1 written before scoring, two exploratory Ram Island scores, eight documented abstentions, exported evaluation record |
| 3. Map and stakeholder workflow | **Complete**: Explore study locations world view, accessible list, case panel, outcome detail, evidence and export, screening routed through `run_decision()` |
| 4. Verification and handoff | **Complete**: tests, browser checks at two widths and without tiles, frozen decision reports, full suite (see below) |

## Case-by-case readout

| Case | What was obtained | Scored | Why the others abstain |
| --- | --- | --- | --- |
| **Bouchard B-120, Ram Island (MA, 2003)** | Injury report PDF from NOAA DIVER. Appendix H Table H-3 gives raw values for 41 stakes x 3 surveys (Oct 2005, Apr 2006, Oct 2006), in feet. The transcription reproduces Table H-1 except for one printed median that the report's own raw data contradict | Retreat, **exploratory only**: B1 refitted on the 9 untrampled Ram Island stakes, and the Bay Jimmy rate transferred, each against persistence on one pair | No stake is documented as untreated, because the categories are trampling status. No coordinates, no exact days and no pre-spill rate. The trampling contrast is not a documented technique. Stem counts are not total cover |
| **Amoco Cadiz, Île Grande (France, 1978)** | Secondary summaries only: Hoff 1995 Table 1 and NOAA *Oil Spills in Marshes* Appendix B (already training rows B03/B04) | None | Baca et al. 1987 is blocked (HTTP 403 automated-access challenge). No transect or quadrat data are accessible. The recovery-time windows are training data of `marsh_recovery_model` and literature evidence A014 (publication overlap) |
| **Hebei Spirit, Taean (Korea, 2007)** | Kim et al. 2017 supplement, Table S1: 18 campaigns x 4 PAH groups (min, max and mean, ng/g dw), cross-checked against the abstract | None | Station-by-date records are not public; the KIOST record has no files and the article is paywalled. The analyte panel, depth, oiling class and anchors are incompatible with `pah_decline_v1`, and there are no hopanes. Regional summaries are shown as a trend only |
| **Bay Jimmy (development site)** | Existing data | Not re-scored | Within-site results stay as recorded (P-RET-1, R9) |

**Scores (IV-1, metres).** Identical pair: cutoff 15 Apr 2006, target 16 Oct 2006, 9 stakes, one forecast.

| Rule | Forecast (m) | Signed error (m) |
| --- | ---: | ---: |
| B0 persistence | 0 | −0.078 |
| B1 refitted | 0.017 | −0.061 |
| Bay Jimmy rate (2.193 m/yr) | 1.105 | +1.027 |

- **B1 refitted:** its 0.017 m gain over persistence is within recording precision, on one winter-to-summer pair.
- **Bay Jimmy rate:** applied unchanged, it overpredicted Ram Island retreat by 1.027 m over the evaluated interval (April to
  October 2006), about 14-fold. The local refit is a separate exploratory comparison. No model was promoted.
- **Verdicts:** neither rule can pass, because no acceptance criterion was agreed. No registry state changed.

## Independence audit (results/intl_validation/independence_summary.csv)

- **Amoco Cadiz:**
  - Training data: `data/marsh_recovery_cases.csv` rows B03 and B04 (both `include = 1`).
  - Evidence and priors: literature effect A014, the elicited prior, the treatment-condition row and mangrove screening (by
    analogy).
  - The case text also appears in F11 and historical replay reports.
- **Bouchard B-120 and Hebei Spirit:** no use in training, evidence, priors, model cards or code.
  - The "Buzzards Bay" hits are the 1969 T/B Florida and 1974 Bouchard 65 spills, which are different incidents.
  - The "Baca" hits in the Exxon Valdez database are unrelated field values.

## What was built

**Data (new folder `data/external/intl_cases/`):**
- `cases.csv`, `endpoints.csv`, `b120_stakes.csv`, `hebei_regional_pah.csv`, `amoco_recovery_windows.csv`,
  `source_manifest.csv` and `SOURCE.md`.
- The B-120 injury report PDF is **not committed**.
  - **Why:** redistribution terms are unclear. It is a joint federal/state Trustee draft with contractor authors and no licence
    statement.
  - **Where it is kept:** locally at `data/raw/bouchard_120/` (gitignored).
  - **How to fetch it:** `python scripts/transcribe_b120_stakes.py --download` downloads it from the NOAA DIVER URL in the
    manifest and rejects any file whose SHA-256 differs.
  - **Check:** a fresh download reproduced `b120_stakes.csv` byte for byte.
  - Each stake row records the source URL and SHA-256. `data/external/bouchard_120/SOURCE.md` gains a section.
- The catalogue gains 7 rows and the `EXT-INTL-CASES` dataset. The rows were added in place rather than through a full
  rebuild, because a rebuild on this CRLF checkout would rehash every text file. `docs/DATA_CATALOGUE.md` was regenerated.
- The Springer supplement (.docx) is **not** in the repository, because its redistribution terms are not stated. Its URL and
  SHA-256 are in the manifest.

**Code (new modules):**
- `src/shoreline_remediation/intl_cases.py`: loaders and checks (no Streamlit).
- `src/shoreline_remediation/ui_intl_cases.py`: the world view and case panel.
- `scripts/transcribe_b120_stakes.py`.
- `validation/intl_independence_audit.py`.
- `validation/intl_benchmark.py`: reuses `projections.evaluation.rates_at` and `remediation_benchmark.scores`.

**Code (edited files):**
- `ui_landing.py`: view switch. The Louisiana view is unchanged when selected.
- `dashboard.py`: imports the new module and keeps its state alive.
- `scripts/build_catalogue.py`: one dataset entry.

**Results:** `results/intl_validation/` holds `evaluation_record.json`, `predictions.csv`, `attrition.csv`, `summary.txt`,
`independence_audit.csv` and `independence_summary.csv`.

**Tests:** `tests/test_intl_cases.py` (31 tests) and `tests/test_intl_explorer.py` (13 tests).

**Docs:** `docs/INTERNATIONAL_VALIDATION_PROTOCOL.md`, this handoff, README, CHANGELOG and one pointer in
`docs/REMEDIATION_SCENARIOS_HANDOFF.md`.

### UI behaviour

- **Entry point:** Map page, then **Explore study locations**. The world view has 4 markers. External markers carry a shaded
  precision circle (±1, 2 and 20 km), and every label and legend says the points are approximate.
- **Selecting a case:** a marker click or the **Study location** list (keyboard accessible) opens the same case panel. An empty
  map click changes nothing.
- **Zoom:** World or Region. Region says that no station coordinates exist.
- **Case panel:**
  - Shows the location and its source, the historical oil (fixed; hypothetical oils stay in the Louisiana scenario panel),
    documented oiling and recorded cleanup.
  - Outcome switch: for each outcome, the status badge, status sentence, reason, unit, candidate model and scope.
  - Detail views:
    - Ram Island: stake points, the derived mean, the frozen forecasts and an error table with counts.
    - Trampling: category means and the published contrast, described as descriptive.
    - Amoco Cadiz: published windows (open-ended where the source says "more than").
    - Hebei Spirit: campaign mean and min-max on a log axis, not joined by a line.
  - Each unscored outcome states exactly what is missing. A custodian and the exact data request sit in an expander.
- **Screening:** Ram Island and Île Grande offer **Run habitat screening (no site record)**. It builds the existing record-less
  salt-marsh run request (historical oil category, documented heavy oiling, no scope status), stores it with
  `site_view.store_run` and opens the Assessment page, where `ui_pipeline` calls `run_decision()`. Taean does not offer it,
  because the inputs would be invented.
- **Louisiana state:**
  - **Back to the Louisiana detail view** keeps the selected cell, restores the Assessment site picker and drops a stored run
    that belongs to an external case.
  - The Bay Jimmy case button selects the worked-example cell.
- **Sources and export:** an expander lists every source with its HTTP status and storage. JSON and CSV downloads carry the
  case, endpoint, evidence status, reason, provenance, benchmark version, scores and data hashes.

## Verification

All counts are from this session.

**Focused tests (PowerShell and Git Bash):**
- `python -m pytest -q tests/test_intl_cases.py tests/test_intl_explorer.py --tb=short`: 44 passed, 0 failed, 0 skipped.
- The tests cover:
  - Loading and provenance.
  - Duplicate station/date rejection, incompatible units and coordinate validity or precision.
  - A coordinate without provenance staying list-only.
  - Treatment ambiguity: unknown, never untreated.
  - Publication overlap (B03/B04 and the audit).
  - A hand-computed fixture benchmark, plus the real Ram Island values computed by hand from Table H-3.
  - An abstaining case.
  - Registry states unchanged.
  - Export rows and payloads.
  - All four locations and every outcome switch in AppTest.
  - The map pick and empty click, screening through the Assessment page and back to Louisiana with the cell preserved, and
    the Bay Jimmy hand-off.
- Software tests use clearly labelled fixtures.

**Frozen decision reports** (`python -W ignore scripts/capture_projection_baseline.py --out <scratch>`): all four reports are
byte-identical to `results/projection_baseline/`. The hashes are Bay Jimmy `4da6fa96`, typed marsh `32926391`, rocky 1A
`d6d10541` and mangrove `658ec338`, with 0 app exceptions.

**Browser** (Playwright Chromium against a local headless `streamlit run`, 1440x1000 and 390x844, plus a 1440 run with map tiles
blocked):
- Every interaction worked:
  - Marker clicks on Ram Island and Taean, and an empty ocean click (no selection).
  - List selection of all 4 locations at each width, plus the region zoom.
  - All 10 outcome switches (30/30 status checks), the Hebei PAH-group switch, and the JSON (4 endpoints, IV-1) and CSV
    (5 lines) downloads.
  - Île Grande screening opens the Assessment with the case named. Back to Louisiana shows the Run panel, and the Bay Jimmy
    hand-off works.
- Horizontal overflow was 0 px on Home and Assessment at both widths.
- There were no page errors. Console errors appeared only in the tiles-blocked run (the blocked tile fetches).
- With tiles blocked, every location stayed reachable from the list, and the markers still drew on the blank map.
- **Faults found and fixed during the browser review:**
  - The "Î" glyph was missing from the map labels. An unsupported `character_set` value then blanked the map, and a quoted
    character string fixed it.
  - The B1 chart drew the transferred Bay Jimmy forecast as well, which squashed the scale.
  - The y-axis title and the summary table were clipped.
  - The log axis had dense minor gridlines.
- **Narrow screens:** at 390 px the initial world view cannot show all four markers (Ram Island and Taean start off-screen).
  They are reachable by drag or pinch and through the list, and a caption says so.
- **Server log:** only the known `site_habitat` Session State warning (`site_view.py:969`) and openpyxl header warnings. The new
  widgets add no warnings.

**Full suite** (`python -m pytest -q tests --tb=short`, Git Bash with xpdf `pdftotext` on PATH, 516 s): **1,074 collected,
1,070 passed, 4 failed, 0 skipped.** The four failures are the known environment failures recorded at the starting revision
(R10), and none is caused by this work:
- `test_data_catalogue::test_every_data_file_is_catalogued_and_unchanged` and `test_p5_demo::test_model_card_has_provenance`
  compare file bytes on this CRLF checkout.
  - The catalogue failure lists 108 pre-existing CRLF files and none of the new files.
  - The "added or removed" and "uncatalogued" checks pass.
- `test_habitat::test_transcription_matches_the_pdf_text` and
  `test_v5_1_governance::test_noaa_transcription_matches_the_source_pdf_text` run and fail only when `pdftotext` is on PATH. The
  NOAA tables stay "Proposed".

**Release run on the final committed tree**, after the B-120 PDF moved to `data/raw/`, with `-p no:cacheprovider`, 460 s:
- Full suite: **1,074 collected, 1,070 passed, the same 4 failed, 0 skipped**. The catalogue failure again lists only the
  pre-existing CRLF files.
- `python -m pytest -q tests/test_intl_cases.py tests/test_intl_explorer.py`: 44 passed.
- `git diff --cached --check`: clean.
- The earlier browser checks at 1440 and 390 px (map drawn, 0 px overflow, no page errors) were made on the same UI code.

## Known issues and limitations

- **No external validation:**
  - The two Ram Island scores are exploratory: one pair, one site, no agreed criterion, untrampled rather than documented
    untreated stakes, and seasonally mismatched intervals.
  - They change no model status. The "Scored" column in the world view says "exploratory".
- **Approximate coordinates:** every external coordinate is an approximate study-area point taken from a gazetteer, outside
  the study publications. Ram Island uses GNIS 614860 via a third-party listing. Taean uses a beach coordinate from a different
  survey. Verify them against a primary gazetteer before any spatial use.
- **Recorded source inconsistencies:** Table H-1 prints a TU median of 0.15 ft, but the raw data give 0.53. The text says
  "April 2005" for April 2006. Table I-1 could not be extracted.
- **Unverified secondary values:** the Amoco Cadiz windows are taken from the repository's automated transcription of the NOAA
  appendix and from Hoff 1995. They were not re-checked against the NOAA PDF in this session.
- **Existing items:** the known NOAA `pdftotext` check and the CRLF catalogue issues are unchanged (see R10).

## Next precise task

1. **Owner decision:** agree a useful error and bias limit for external marsh-edge retreat (in metres, for a lead time of about
   half a year) before any further external retreat score is computed. Record it in protocol IV-1 section 5 as a new revision.
2. **Data requests:** send the three exact requests in `data/external/intl_cases/endpoints.csv`:
   - B120-RETREAT-B1-REFIT: stake coordinates, exact dates, per-stake cleanup and planting, later surveys.
   - AC-COVER: Baca et al. 1987 through a library, plus transect data from the authors or Cedre.
   - HS-PAH-STATION: KIOST station records.
3. **If B-120 per-stake treatment records arrive:**
   - Re-run `python scripts/transcribe_b120_stakes.py --download` only if the source PDF changes.
   - Add the treatment column to `b120_stakes.csv` as a separate field, keeping the original categories.
   - Re-run `python -m validation.intl_benchmark`, with the agreed criterion added before the run.
