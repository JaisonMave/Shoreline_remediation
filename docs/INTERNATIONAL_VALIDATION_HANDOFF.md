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

---

# Session IV-2 (25 November 2026): external marsh-edge retreat benchmark (uncommitted at session end; later committed in `84f840d`)

## Starting state

- **Branch:** `model_v5_5` at `1d98153` (the V5.5 baseline), tracking `origin/model_v5_5`, not advanced.
- **Owner's items:** `.vscode/`, `AGENTS.md` and `results/projection_baseline_session6/` were left untouched.
- **Git:** nothing was committed, pushed or merged.

## Protocol

- `docs/EXTERNAL_RETREAT_PROTOCOL.md`, **IV-2.0**, frozen before any candidate dataset was searched for:
  - **Sections 1-8:** the target, sign, eligibility, the three rules, pairing, selection order, independence rules and a
    disclosure of values already seen. SHA-256 `622d5615…`; a frozen copy and checksums are in
    `results/intl_validation_iv2/`.
  - **Addendum A:** fixes dataset qualification and site delineation, written after reading metadata and before any distance
    value.
  - **Section 9:** the results.
- **Management decision supported:** whether an oiled marsh shore will lose enough edge in 1-5 years to justify protection,
  replanting or monitoring.
- **Operational tolerance:** pending. Scoring is descriptive only, and no model status changed.

## Searches completed (25 Nov 2026)

| Class | Searched | Result |
| --- | --- | --- |
| D1 field data, different spill | Web and agency searches for oiled-marsh stake/transect data outside Louisiana (MS, AL, TX, Chesapeake); Wild Harbor (barge *Florida*, 1969); WHOI/MBL archives; Culbertson et al. 2007/2008 | No public field records. Wild Harbor erosion is reported in Culbertson et al., but no data were found. Request drafted (`WH-RETREAT-FIELD`) |
| D2 remote sensing, different spill | MA Shoreline Change Project (USGS OFR 2012-1183; ScienceBase copies of later updates returned 403) | **Qualified as feature proxy (class P)**: Wild Harbor, 2 salt-marsh transects, one post-spill interval |
| S1 new site, same spill | B-120 admin record 6406 (injury report Table I-1 rates are marsh-level and garbled); same USGS release | Leisure Shores (73 transects) and Long Island (65), proxy only. No Leisure Shores field stakes found |
| T1 later Ram Island | Ram Island draft RP/EA, Aug 2023 (SHA-256 `da74c533…`) | No post-2006 surveys. It cites "existing erosion and wave studies" and plans a stone sill and cobble berm (future `DISTURBED`). Proxy: 5 transects |

## Results (proxy shorelines; full table in protocol section 9)

| Site | Spill | Endpoint | Independence | Surveys available | Held-out intervals | Baseline (A) error | Model errors (B Bay Jimmy; C local) | Interpretation |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| Wild Harbor, North Falmouth | barge *Florida* 1969 | proxy retreat (HWL) | Different spill. Retreat held out; recovery-time row A01 is in `marsh_recovery_model` | 1845, 1895, 1938, 1975, 1994, 2009 | 1 (1994-2009, post-spill, starting about 25 years after the spill; 2 mapped marsh transects) | −7.48 m | B +24.23 m; C −7.25 m | B's absolute error 16.75 m larger than persistence (reversal would need an 8.4 m shift; combined uncertainty ±6.7 m). C 0.23 m smaller with 5 surveys over 149 years; precision alone cannot show whether that is detectable |
| Leisure Shores, Mattapoisett | B-120 2003 | proxy retreat | New site, same spill | 1845, 1895, 1978, 1994, 2009 | 1 (spans spill; 73) | +1.43 m | B +33.14; C +4.53 | B's absolute error 31.7 m larger than persistence; C 3.1 m larger |
| Long Island, Fairhaven | B-120 2003 | proxy retreat | New site, same spill (field stakes seen in IV-1, not scored) | 1845, 1895, 1978, 1982, 1994, 2009 | 2 (spans 65; pre-spill 38) | +1.19 / −10.50 m | B +32.91 / +16.38; C +2.81 / −9.41 | B worse in both (by 31.7 and 5.9 m; the pre-spill ranking would reverse with a 2.9 m shift); C 1.6 m larger / 1.1 m smaller |
| Ram Island, Mattapoisett | B-120 2003 | proxy retreat | Known site (T1) | 1845, 1895, 1978, 1994, 2009 | 1 (spans spill; 5) | +7.04 m | B +38.76; C +16.80 | B's absolute error 31.7 m larger than persistence; C 9.8 m larger |
| Wild Harbor | *Florida* | field retreat | Different spill | none public | 0 | not scored | not scored | records unavailable; request drafted |
| Ram Island / Leisure Shores | B-120 | later field surveys | Known or new site | none public | 0 | not scored | not scored | none after 2006; request drafted |
| Île Grande | Amoco Cadiz | total vegetation cover | Recovery windows overlap training (B03/B04) | 1982 NOAA-CNEXO report: quadrat biomass 1978-80, planting trials from 1980 | 0 | not scored | not scored | Biomass and planting outcomes are not total cover. No observation-level overlap with B03/B04. Lead recorded |
| Taean | Hebei Spirit | station sediment PAH | Unused in training | 18 regional campaigns only | 0 | not scored | not scored | No station dictionary or sample records found. Regional series stays descriptive |

**Counts:** 2 spills, 4 sites, 145 salt-marsh transects and 5 forecast intervals, all identical A/B/C comparisons.

**Counts restated:** 5 intervals at 4 marshes. Three B-120 intervals span the spill and one precedes it. The +33 to +39 m
error range applies to the three spill-spanning intervals.

**Local calibration (C):** used 3-5 earlier surveys over 137-149 years, back to the 1845 T-sheets. Its differences from
persistence were below twice the published survey uncertainty, the frozen section 5 label. That label is a reporting
convention, not a detectability test (corrected in session IV-2.1; see `results/intl_validation_iv2/interval_table.csv`).

## Files

- **New:**
  - `docs/EXTERNAL_RETREAT_PROTOCOL.md`
  - `scripts/fetch_ma_shoreline_change.py`
  - `validation/external_retreat_benchmark.py`
  - `tests/test_external_retreat.py` (13 tests)
  - `data/external/ma_shoreline_change/`: `SOURCE.md`, `site_intersects.csv`, `shoreline_dates.csv`,
    `site_transect_rates.csv` and `nwi_e2em_{wild_harbor,leisure_shores,long_island,ram_island}.json`
  - `results/intl_validation_iv2/`: `protocol_freeze.txt`, `protocol_IV-2.0_frozen.md`, `evaluation_record.json`,
    `pairs.csv`, `attrition.csv`, `membership.csv` and `summary.txt`
- **Edited:**
  - `data/external/intl_cases/cases.csv`: new case `INTL-FLORIDA-WILDHARBOR`.
  - `data/external/intl_cases/endpoints.csv`: `WH-RETREAT-PROXY`, `WH-RETREAT-FIELD` and `B120-RETREAT-PROXY`; the
    `AC-COVER` reason now records the 1982 lead.
  - `data/external/intl_cases/source_manifest.csv`: 4 sources.
  - `src/shoreline_remediation/intl_cases.py`: IV-2 loader, `scored_endpoints`.
  - `src/shoreline_remediation/ui_intl_cases.py`: IV-2 outcome view, merged scores in summary and export.
  - `validation/intl_benchmark.py`: skips IV-2 endpoints and adds the missing text for `WH-RETREAT-FIELD`.
  - `validation/intl_independence_audit.py`: Wild Harbor and Leisure Shores aliases; excludes IV-2 files.
  - `tests/test_intl_cases.py` and `tests/test_intl_explorer.py`: five locations and IV-2 exports.
  - `scripts/build_catalogue.py`: dataset `EXT-MA-SHORELINE`.
  - `data/meta/catalogue.csv` (+7 rows, 3 refreshed) and `docs/DATA_CATALOGUE.md`.
  - Regenerated `results/intl_validation/*`: IV-1 scores identical; adds the `WH-RETREAT-FIELD` abstention and refreshed
    input hashes.
  - `README.md`, `CHANGELOG.md` and this handoff.
- **Local only (gitignored):** `data/raw/ma_shoreline_change/*.zip` and `data/raw/bouchard_120/` (the B-120 PDF, as before).

## Commands

```
python scripts/fetch_ma_shoreline_change.py        # downloads and verifies the USGS zips; NWI cached unless --refresh-nwi
python -m validation.external_retreat_benchmark    # IV-2 scores -> results/intl_validation_iv2/
python -m validation.intl_benchmark                # IV-1 (unchanged scores)
python -m validation.intl_independence_audit
python -m pytest -q tests/test_external_retreat.py tests/test_intl_cases.py tests/test_intl_explorer.py
python -m pytest -q tests --tb=short
```

## Verification

- **Sign convention:** end-to-end retreat equals the publisher's −NSM for all 145 salt-marsh transects to within 0.011 m. It
  agrees in sign with −LRR on 95% of transects.
- **Tests:** IV-2 tests 13 passed; international plus IV-2 tests 59 passed.
- **Decision reports:** the four frozen reports are byte-identical (Bay Jimmy `4da6fa96`, typed marsh `32926391`, rocky 1A
  `d6d10541`, mangrove `658ec338`; 0 app exceptions).
- **Browser** (Playwright Chromium, local headless `streamlit run`, 1440x1000 and 390x844):
  - The world view draws 5 markers. A click near Wild Harbor opened Wild Harbor, and list selection works at both widths.
  - Both Wild Harbor outcomes rendered: the IV-2 table (A, B, C with units, observed, forecast, error, uncertainty) and the
    field "Not scored. Missing" message.
  - The Ram Island proxy outcome and the existing IV-1 outcomes render.
  - The JSON export labels `WH-RETREAT-PROXY` as IV-2.0.
  - Overflow was 0 px, with no page errors and no new server-log warnings. The desktop console showed Streamlit's own
    metrics-config fetch timing out, which is not from the app.
- **Full suite** (`python -m pytest -q tests --tb=short -p no:cacheprovider`, Git Bash, 471 s): **1,089 collected,
  1,085 passed, 4 failed, 0 skipped.**
  - The failure identities are the four baseline ones: `test_data_catalogue::test_every_data_file_is_catalogued_and_unchanged`
    and `test_p5_demo::test_model_card_has_provenance` (CRLF), and `test_habitat::test_transcription_matches_the_pdf_text` and
    `test_v5_1_governance::test_noaa_transcription_matches_the_source_pdf_text` (NOAA `pdftotext`).
  - The catalogue failure lists none of the new or edited data files.
  - The 15 additional tests are the 13 IV-2 tests, a fifth location in the parametrised explorer test, and the new IV-2 outcome
    test.
  - The run followed every code and data change. Only README, CHANGELOG and this handoff were edited afterwards.

## Unresolved issues

- **Proxy only:** no field retreat dataset from a different spill was obtainable. The headline is a proxy-shoreline result with
  about ±5 m survey uncertainty, one post-spill interval and 2 transects, starting 25 years after the spill.
- **No early post-spill test:** every interval is beyond the 4.05-year P-RET-1 lead range, and the B-120 intervals span the
  spill, because this release has no shoreline after 2009.
- **Leisure Shores location:** the centre is low confidence (a renamed marina listing).
- **B-120 Part I PDF:** `data/external/bouchard_120/shoreline_injury_assessment.pdf` was committed in an earlier session. It has
  the same authorship (joint federal/state Trustees with contractors) and no licence statement, so its redistribution status
  needs the same review that kept the injury report local. This is a separate provenance follow-up; it was not changed here.
- **Unsent requests:** the drafted data requests (`WH-RETREAT-FIELD`, `B120-RETREAT-PROXY`, `AC-COVER`, `HS-PAH-STATION`)
  have not been sent.

## Next concrete task

1. **Owner decision:** agree an operational error and bias tolerance for external marsh-edge retreat (metres over 1-5 years).
2. **Later MA shoreline data:** obtain the MA Shoreline Change 2018/2021 shorelines, which ScienceBase blocked for automated
   access, for example through a browser download into `data/raw/`. Extend `scripts/fetch_ma_shoreline_change.py` to those
   files.
   - This would add post-2003 B-120 cutoffs (2009 to 2014/2018) and post-spill Wild Harbor intervals within 15 years.
   - Score them under a new protocol version (IV-2.1) recorded before the values are opened.
3. **Field data:** send the drafted Culbertson and B-120 Trustee requests for field stake data.

# Session IV-2.1 (25 November 2026): matched 1-4-year external retreat check (uncommitted at session end; later committed in `84f840d`)

## Starting state

- **Branch:** `model_v5_5` at `1d98153`, not advanced.
- **Starting point:** the Session IV-2 work above was present and uncommitted.
- **Owner's items:** `.vscode/`, `AGENTS.md` and `results/projection_baseline_session6/` were left untouched.
- **Git:** nothing was committed, pushed or merged. No data request was sent.

## Question and outcome

**Question:** over 1-4 years at a Massachusetts salt marsh, is the frozen Bay Jimmy rate closer to the mapped change than "no
further retreat"? The candidate was the "2018-2021" update pair.

**Outcome:** no comparable 1-4-year interval exists, so nothing new was scored.

| Edition | Actual survey dates | Feature | At the four marshes |
| --- | --- | --- | --- |
| 2013 update (IV-2.0 target) | 17 Mar 2009 | HWL from orthophotos (vegetated edge on marsh) | all four |
| "2018 update" | USGS CMGP Post-Sandy lidar, 16 Nov 2013 to 27 Dec 2014 | MHW 0.6 m elevation contour on sheltered shores (±2 m; no proxy-datum correction) | labelled 2013 (B-120 marshes) and 2014 (Wild Harbor) |
| "2021 update" | USACE NCMP lidar, 9 May to 5 Sep 2018 | MHW lidar | absent: in Buzzards Bay only Westport-Dartmouth (lon −71.12 to −70.93) |

- **Candidates:** 13 intervals, 0 eligible (`results/intl_validation_iv2_1/candidates.csv`).
- **2009 to 2013/14:** leads of 4.67-5.78 years (`LEAD_OUTSIDE_1_4`) and a change of feature (`FEATURE_CHANGE`).
- **2018:** `NOT_COVERED` at all four marshes.
- **Long Island 1978 to 1982:** year-only dates (`LEAD_UNRESOLVED`) and 0 shared transects.
- **Statewide alternative** (other marshes with 2013/14 and 2018 lidar): excluded before extraction. Both editions are
  elevation contours, the lidar seasons differ, per-segment dates are unavailable (2014 to 2018 spans 3.36-4.68 years), and
  none is an oiled study site.

## Protocol

- **`docs/EXTERNAL_RETREAT_PROTOCOL.md`, Addendum B (IV-2.1):**
  - SHA-256 `1d9a5da6136f1cd70ef1d96009ae4f7d0c225aabf655479c494179fa1e3231db`, recorded in
    `results/intl_validation_iv2_1/addendum_B_freeze.txt` before any 2010-2018 position, intersect distance or rate was read.
  - It discloses the IV-2.0 outcomes already seen.
  - It fixes eligibility (E1 lead from survey dates, E2 same feature, E3 coverage, E4 same transects), and the transect
    matching (seaward-most crossing, `AMBIGUOUS_CROSSING` within 50 m), EPSG:26986, the retreat sign, the aggregation, the
    rule C window and the uncertainty treatment.
  - **Operational tolerance:** pending. No owner-approved tolerance exists. Nothing was promoted.
- **Section 10:** the determination and what it establishes. Section 9's wording was corrected; its scores are unchanged.

## Corrections made (saved results unchanged)

- **Wild Harbor:**
  - Two mapped marsh transects. Over 1994-2009, 31.7 m forecast against 7.5 m observed. The interval starts about 25 years
    after the 1969 spill.
  - The local fit reduced absolute error by 0.23 m against persistence, using 5 surveys over 149 years.
- **Counts:** 5 intervals at 4 marshes. Three B-120 intervals span the spill and one precedes it. +33 to +39 m applies to the
  three spill-spanning intervals only.
- **"Within measurement precision":** now described as the frozen reporting convention, not a detectability test.
  - The new `interval_table.csv` gives each rule's change in absolute error against persistence, the shift that would reverse
    the ranking, and the combined published uncertainty √(u_c² + u_t²), assuming independent errors and using the larger
    published value per survey.
  - Wild Harbor: B is 16.75 m worse (reversal shift 8.4 m); C is 0.23 m better (reversal shift 7.4 m); combined uncertainty
    ±6.7 m.
- **Where corrected:** README, CHANGELOG (IV-2 entry), protocol section 9, this handoff's IV-2 table, and the dashboard
  (endpoint reasons, IV-2 table and captions).

## Files

**This session, new:**
- `validation/external_retreat_qualification.py`
- `docs/EXTERNAL_RETREAT_DATA_REQUESTS.md`
- `data/external/ma_shoreline_change/later_editions.csv` and `site_edition_coverage.csv`
- `results/intl_validation_iv2_1/`: `addendum_B_freeze.txt`, `protocol_IV-2.1_addendum_B_frozen.md`, `candidates.csv`,
  `qualification_record.json` and `summary.txt`
- `results/intl_validation_iv2/interval_table.csv`
- Local only (gitignored): `data/raw/ma_shoreline_change/metadata/USGS.*.xml` (6 FGDC files, SHA-256 in
  `later_editions.csv`)

**This session, edited:**
- Uncommitted IV-2 files from the previous session:
  - `docs/EXTERNAL_RETREAT_PROTOCOL.md`: section 9 wording, Addendum B and section 10.
  - `validation/external_retreat_benchmark.py`: `versus_persistence`, `interval_table` and the summary note.
  - `scripts/fetch_ma_shoreline_change.py`: the `--later-editions` option.
  - `tests/test_external_retreat.py`: 9 tests added.
  - `data/external/ma_shoreline_change/SOURCE.md`.
  - Regenerated `results/intl_validation_iv2/`: `evaluation_record.json` adds `versus_persistence` and a new code hash, and
    its scores and groups are identical; `summary.txt` adds the note and the interval lines.
- Files already modified against HEAD:
  - `data/external/intl_cases/endpoints.csv`: the reasons and requests of the three IV-2 endpoints.
  - `data/external/intl_cases/source_manifest.csv`: 4 sources.
  - `src/shoreline_remediation/ui_intl_cases.py`: a `vs persistence (m)` column with help text, `iv2_comparison_text`,
    per-interval captions and the IV-2.1 sentence.
  - `tests/test_intl_explorer.py`.
  - `data/meta/catalogue.csv` (2 rows inserted, 2 refreshed) and `docs/DATA_CATALOGUE.md`.
  - `README.md`, `CHANGELOG.md` and this handoff.

**Unchanged:** `run_decision()` and the decision pipeline, `models/registry.json`, the IV-1 results, and the IV-2.0 scores.

## Data requests (drafts, not sent)

Both are in `docs/EXTERNAL_RETREAT_DATA_REQUESTS.md`.
1. **Wild Harbor:** to Dr Christopher M. Reddy, WHOI Marine Chemistry & Geochemistry (verified on the WHOI staff page; a
   co-author of Culbertson et al. 2008), asking him to forward to Culbertson and Valiela.
   - The article's corresponding-author line could not be read: the publisher and MBLWHOI repository refused automated
     access.
2. **B-120:** to the NOAA Restoration Center, Attn Bouchard B-120 Administrative Records Management, 28 Tarzwell Drive,
   Narragansett, RI 02882, copied to the USFWS RP/EA contact (both from the 2023 RP/EA).
   - It asks for post-2006 stake surveys, the ACRE (2009) Ram Island wave and alternatives study, oiling and treatment
     history, and sill/berm dates.

## Commands

```
python scripts/fetch_ma_shoreline_change.py --later-editions   # USGS metadata + MassCZM year coverage (no positions)
python -m validation.external_retreat_qualification            # IV-2.1 -> results/intl_validation_iv2_1/
python -m validation.external_retreat_benchmark                # IV-2.0 (scores unchanged) + interval_table.csv
python -m pytest -q tests/test_external_retreat.py tests/test_intl_cases.py tests/test_intl_explorer.py -p no:cacheprovider
python -m pytest -q tests --tb=line -p no:cacheprovider
```

## Verification

- **IV-2 and international tests:**
  `python -m pytest -q tests/test_external_retreat.py tests/test_intl_cases.py tests/test_intl_explorer.py -p no:cacheprovider`:
  68 passed before the UI-test extension. The extended IV-2 outcome UI test also passes.
- **Full suite** (`python -m pytest -q tests --tb=line -p no:cacheprovider`, Git Bash, 468 s): **1,098 collected, 1,094
  passed, 4 failed, 0 skipped.**
  - Against the prior 1,089 / 1,085 / 4, the +9 are the new IV-2.1 tests in `tests/test_external_retreat.py`.
  - The failure identities are unchanged: `test_data_catalogue::test_every_data_file_is_catalogued_and_unchanged` and
    `test_p5_demo::test_model_card_has_provenance` (CRLF), and `test_habitat::test_transcription_matches_the_pdf_text` and
    `test_v5_1_governance::test_noaa_transcription_matches_the_source_pdf_text` (NOAA `pdftotext`).
  - The catalogue failure lists none of the touched data files.
- **Reproducibility:**
  - IV-2.0 rerun: pairs (apart from the added `versus_persistence` key) and groups are identical.
  - IV-1 rerun: endpoint scores are identical; only the `endpoints.csv` input hash changed.
  - Addendum B checksum re-verified by the test and by the qualification run.
- **Browser** (Playwright Chromium, local headless `streamlit run`, 1440x1000 and 390x844):
  - The Wild Harbor proxy outcome shows the corrected reason, the `vs persistence (m)` column (16.75 and −0.23), per-interval
    captions with rule C history ("5 surveys from 1845 (149 years)") and the IV-2.1 sentence.
  - "within measurement precision" no longer appears.
  - The B-120 proxy outcome shows 4 interval captions.
  - The JSON export carries IV-2.0 with the IV-2.1 reason.
  - Overflow was 0 px with no page errors.
  - Found and fixed in this check: the new column was clipped at 1440 px, so the headers were shortened and given help text.
- **Not changed:** the decision pipeline and `run_decision()` (no decision files touched), and the registry.

## Unresolved issues

- **No matched 1-4-year interval:** the public record has no comparable 1-4-year interval at the four marshes, so the Bay
  Jimmy rate stays untested outside Louisiana at its development lead times (up to 4.05 years).
- **Unverified date inference:** "2013" at the B-120 marshes is taken to mean on or after 16 Nov 2013 because of the
  metadata's source list. The per-segment `Date_` was not readable (ScienceBase challenge).
- **Unread contour metadata:** the Buzzards Bay contour-shoreline metadata record itself could not be located; the
  south-coast profile record and the 2012-2014 contour description were used.
- **Unverified contact route:** the corresponding-author line of Culbertson et al. 2008 was not verifiable.
- **Carried over from IV-2:** the Leisure Shores location confidence, and the redistribution status of the B-120 Part I PDF.

## Next precise task

1. **Owner:** review and send the two requests in `docs/EXTERNAL_RETREAT_DATA_REQUESTS.md`, and decide an operational error
   and bias tolerance for "prioritise a field resurvey".
2. **If field edge records arrive:**
   - Add them as class D1/S1/T1 under a new addendum written before the values are opened.
   - Reuse `site_pairs` and `versus_persistence` in `validation/external_retreat_benchmark.py` with dated stake positions.
3. **Optional:** download the 2018-update Buzzards Bay intersects (DSAS v5.0) from ScienceBase in a browser into
   `data/raw/ma_shoreline_change/`.
   - This would confirm per-segment survey dates. It cannot make the 2009 to 2013 pair eligible, because the change of
     feature remains.
