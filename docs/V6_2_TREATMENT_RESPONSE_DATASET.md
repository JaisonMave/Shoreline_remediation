# V6.2 treatment-response evidence table (`treatment-response/1`)

Session 4, Task C. A versioned, row-level, traceable table of treated and comparator observations. It is descriptive. It
contains no effect size, no model and no ranking, and software validation here is not scientific validation of any treatment.

Files: `results/v6_2_treatment/treatment_response_v1.csv` (1,404 rows), `treatment_response_manifest.json` (input SHA-256,
counts), `treatment_response_dictionary.csv` (field dictionary). Code: `src/shoreline_remediation/treatment_response.py`
(schema, `validate_row`, `validate_table`, `finalize`), `scripts/build_treatment_response_v6_2.py` (build), tests in
`tests/test_v6_2_treatment.py`. Rebuild: `python scripts/build_treatment_response_v6_2.py` (deterministic; the test compares a
fresh build with the stored CSV).

## 1. Schema rationale

One row is one observation, or one published summary statistic, of one unit (plot, plot group, transect) at one time. A row
links to a `treatment_records/1` record through `treatment_record_id`; it does not copy or replace the record. Status words come
from `treatment_records.STATUSES`, the untreated bases from `UNTREATED_BASES`, and catalogued technique codes from
`treatment_records.treated_codes()`. **`treatment_records.py` is not edited**: the V6 schema already covers units, status,
basis and technique, and everything new (endpoint, value, unit, time, dispersion, provenance) is outside its scope.

Decisions:
- **Arm and status.** `arm` is treated | untreated_control | unoiled_reference | treatment_unknown. An untreated or reference
  row needs a documented basis; `treatment_unknown` is never coded `untreated` (validator-enforced). A comparator the source does
  not state as an untreated oiled control is `treatment_unknown`, even if it probably is one.
- **Technique.** Exact catalogue match only. A source label that is not catalogued (for example nutrient addition) stays in
  `technique_label_original`, `technique_code` is blank and the row carries `technique_code:not_in_catalogue`. Untreated and
  reference arms have a blank technique and no flag.
- **Missing values.** Blank plus `field:not_reported` in `missing_flags`. `finalize()` adds the flags; nothing is imputed.
  `value_harmonised` is the exception: its blank is explained by `harmonisation_rule = not_harmonised:<reason>`.
- **Evidence kind.** `primary_measurement` (values read from a source data file), `derived_value` (authors' DSAS rates, or rates
  derived here from primary rows), `literature_summary` (published group means, transcribed in the repo), `ai_extracted`
  (anything an earlier AI agent extracted from a PDF or web page), `illustrative_assumption` (none used in this table).
- **Additional fields beyond the brief:** `phase` (pre_treatment | post_treatment | spans_treatment | not_reported),
  `treatment_record_id`, `technique_label_original`, `untreated_basis`, `assignment`, `oiling_initial_basis`, `physical_key`,
  `overlap_row_ids`, `missing_flags`, `time_origin`, `schema_version`. Dates use `date` or, when only a year or period is known,
  `survey_label`; `days_since_origin` is counted from `time_origin` (Bay Jimmy: 2010-04-20, a convention, not the date oil
  arrived; literature rows: treatment, as reported).

## 2. Sources and what was read

| Source | File (sheet) | Rows | Kind |
|---|---|---|---|
| Zengel 2022 erosion, GPS edge positions | `data/external/zengel2022/zengel2022_griidc_erosion.xlsx` (GIS field erosion points) | 334 | primary_measurement |
| same, shear strength | (Shear strength) | 17 | primary_measurement |
| same, cumulative retreat since the plot's first survey on or after 2010-12-04 | derived with `recovery_trajectories.field_positions`; baseline (zero) surveys omitted | 132 | derived_value |
| same, DSAS annual / lumped rates | (DSAS annual, DSAS lumped), N, SD (in notes), SE | 165 + 165 | derived_value (authors) |
| same, field GPS rate by plot and period | (GIS field erosion) | 132 | derived_value |
| Zengel (B) vegetation, plot-year | `data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx` (Dataset); plot type from the erosion workbook | 276 (total cover 108, Spartina cover 108, height 60) | primary_measurement |
| Zengel 2015 S1 group means | `data/external/zengel2015/zengel2015_group_means.csv` | 83 | literature_summary |
| Literature table | `data/knowledge/literature_effects.csv` | 100 (50 treated/comparator pairs) | ai_extracted |

Arms: treated 612, untreated_control 501, unoiled_reference 285, treatment_unknown 6. Bay Jimmy rows: 1,304. Linked records:
`bj:untreated_heavy`, `bj:manual_removal_heavy`, `bj:mechanical_removal_heavy`, `bj:unoiled_reference` (from
`validation/treatment_data_readiness.bay_jimmy_records`); the planted plots have no V6 record (`treatment_record_id:not_reported`).
Counts by endpoint are in the manifest. Not opened: CWV archives, EVTHD, Refugio, EVOS lingering-oil and bioremediation data,
GRIIDC held data; nothing was fetched.

## 3. Zengel 2015 versus 2022 overlap

Both papers report the same Bay Jimmy plots, so all Bay Jimmy rows share `independence_group = bay_jimmy_plots`; they are one
body of evidence, not two. One row per physical observation (`physical_key`, unique within the group):
- plot-level rows (2022 erosion workbook, Zengel (B) vegetation) are canonical;
- the 2015 S1 group means are a different aggregation level (plot_group, statistic mean) and are kept as separate
  `literature_summary` rows. Where an exact plot-level counterpart exists (total cover and Spartina cover, 2011 and 2012,
  main study: 16 rows) `overlap_row_ids` lists the plot rows summarised, and S1 n equals the number of plot rows in every case;
- S1 shoreline retreat (m/yr, "2011"/"2012") is probably the same plots as the DSAS annual increments, but the period
  correspondence is not stated, so it is not linked (noted in the row);
- same-date duplicate GPS readings of one transect are kept as separate rows (`:r2`, `survey_label`), 4 cases; the derived retreat
  averages them (as `field_positions` does).

## 4. Harmonisation rules

Identity only. A value gets `value_harmonised` only when the original is already in the endpoint's canonical unit
(cumulative_shoreline_retreat m; vegetation_cover_total %; other:marsh_edge_erosion_rate m/yr, positive = erosion): 578 rows,
value and unit unchanged. Everything else is `not_harmonised:<reason>`. In particular:
- PAH: the 7 Zengel 2015 tPAH rows (marsh surface soil, 0-10 cm, 43-45 compound sum, basis not recorded) and the 2 water-column
  PAH50 literature rows are never harmonised with each other or with any other PAH source. A validator rule blocks a harmonised PAH
  value and requires the sum definition, basis and matrix (or an explicit flag).
- DIST_TRANSECT is an edge position, not retreat, and is not harmonised; field GPS erosion rates are not merged with DSAS
  remote-sensing rates (separate endpoints).
- Literature values stay as reported (units, bases, matrices and time origins differ). Total plant canopy cover (can exceed 100%) and
  Fucus cover are separate `other:` endpoints, not `vegetation_cover_total`.

## 5. What was not merged, and why

- Literature rows with no numeric treated and comparator values (75: effect-only, case counts, ranges, qualitative): they report
  an effect, not an observation of a unit, and effect sizes are out of scope. Ids are in the manifest.
- 13 oiled-versus-unoiled contrasts (`oiling_effect`, E002-E020): exposure contrasts, not treatment comparisons. Natural-attenuation
  rows E005/E006 are kept (oiled untreated arm plus the unoiled reference named in the metric).
- B023, B024, B030, B031, B054, B055: ratios, durations, thresholds, a count of products, a before/overnight comparison.
- Zengel 2015 "ND" rows (3), and S1 rows are not re-checked against `zengel2015_S1_Table.xlsx` in this task
  (`transcribed_in_repo_unverified`).
- Wave power (a derived exposure covariate), aerial-imagery metadata, other Zengel (A), Hester, Silliman, Lin, etc. vegetation
  sources (no treatment arms), and lat/lon of GPS points (not carried).
- Exxon Valdez literature rows (B001-B027) are included only as already-extracted literature numbers (`ai_extracted`); no EVTHD data
  was read, and any use of Exxon Valdez evidence for validation or fitting needs a new owner-approved protocol.

## 6. Known limitations

- Literature rows are AI-extracted. The `checked_by` column holds an owner attestation (2026-11-14), recorded in each row's
  notes; it is not independent human verification, so the rows stay `ai_extracted`. Two rows are abstract-only.
- Treatment dates, intensity, equipment and repeats are not recorded for the Bay Jimmy groups (`phase = not_reported`, except the
  S1 2010 pre-treatment rows). The month of the 2013-2016 vegetation surveys is not recorded.
- Bay Jimmy: one site, 5 to 9 plots per group, classes not randomised (planting versus unplanted inside mechanical areas was
  randomised). Mechanical plots number 9 in the DSAS workbook but 5 in the vegetation data and S1; the relation to the planted and
  unplanted mechanical plots is not documented. The S1 'Mechanical (Control)' is a mechanically treated comparator, not untreated.
- DSAS N is a transect count and not independent replication; repeated visits of one plot share `repeated_measure_id`.
- Comparator type in literature rows is as stated by the extraction (`untreated_oiled_control`); 'no' becomes `treatment_unknown`.
- Edits to existing files: none.


## 7. v2 update (9 December 2026): Zengel 2021 rows and the owner attestation

`results/v6_2_treatment/treatment_response_v2.csv` (1,824 rows, schema `treatment-response/1` unchanged) is the current table.
`treatment_response_v1.csv` (1,404 rows) is kept unchanged as the Session 4 record. Build: `python scripts/build_treatment_response_v6_2.py`
(v2, default; also writes `treatment_response_v2_manifest.json`, `treatment_response_dictionary_v2.csv` and `literature_verification.csv`);
`--version v1 --out <scratch dir>` rebuilds v1 byte-for-byte (checked; a test compares it with the stored file).

**1. Zengel 2021 planting-analysis dataset** (`data/external/zengel2021/zengel2021_planting_analysis.xlsx`, GRIIDC R6.x813.000:0006,
CC0, downloaded 2026-12-09 with owner approval; see its `SOURCE.md`).
- 60 site-years (20 plots x 2013-2015) x 7 endpoints = **420 rows**, all `primary_measurement`, `source_file_parsed`, `independence_group`
  `bay_jimmy_plots`, `source_id` `zengel2021_griidc_planting`. Coordinates are not carried.
- Treatment labels (Oiled Control, Reference, Mechanical Treatment, Mechanical Treatment Planted) were checked against the erosion-workbook plot types
  and against the file's own coordinate sheet. All 20 plots agree; the builder stops with an error on any conflict (tested). The planted plots
  appear as `6A`-`6E` in the data sheet ("11-12 (6E)" etc.) and match the workbook's PLANTED plots.
- **Overlaps.** Total cover, Spartina cover and vegetation height for 45 of the 60 site-years (15 plots x 3 years) are the same plot-years as
  existing Zengel (B) rows, with identical values (135 of 135 compared; the builder errors if one differs). These **135 rows** are kept as duplicate
  reports: same `endpoint_detail` as the Zengel (B) row, `survey_label` "<year> (duplicate report, Zengel 2021 dataset)" (so the physical key stays unique),
  and `overlap_row_ids` naming the Zengel (B) row. The feasibility script never counts a non-summary row that has `overlap_row_ids`, so nothing is
  counted twice. The other **285 rows** are new physical observations: oil cover, tPAH, Juncus and Paspalum cover (all 60 site-years each) and
  all endpoints for the five planted plots (not in the compiled vegetation file).
- **tPAH.** Original value and unit kept (`mg/kg`); `value_harmonised` blank. `pah_sum_definition` records the column name and the GRIIDC description
  as relayed by the owner (total PAH including alkylated homologues); the analyte list and count are not in the file. Matrix, sampling depth and
  analytical basis are not stated in the file and carry `not_reported` flags. These rows are not comparable with, and not pooled with, the 43-45
  compound 0-10 cm tPAH of Zengel 2015.
- Marsh zone is not stated in the file; where a 2021 value is a new observation its `endpoint_detail` says so (it is not labelled "zone 1").
- The S1 (Zengel 2015) group-mean rows were not re-linked to the 2021 plot rows: period correspondence is unverified.
- **Independence.** Same plot network as Zengel 2015 and 2022: no new independent study.

**2. Literature verification (owner attestation).** On 9 December 2026 the project owner stated in session: "I have reviewed the AI extracted
literature review and approve everything." This is recorded as `verification_status = owner_verified_blanket_2026-12-09` for the 100 literature
table rows (50 effects x treated/comparator). `evidence_kind` stays `ai_extracted`. The sidecar `results/v6_2_treatment/literature_verification.csv`
has one row per `data/knowledge/literature_effects.csv` row (**144**; 125 `Proposed`, 19 `abstract_only`), with previous status, citation, DOI, reviewer
"project owner", date and scope note; 50 of the 144 entered the table (94 are effect-only, qualitative or non-comparison rows, reason given).
`data/knowledge/*.csv` was not edited. Previous table statuses of the 50: 49 `ai_extracted_owner_attested`, 1 `abstract_only_unverified`
(that CSV already carried an owner note of 2026-11-14; the frozen protocol still required verification before counting).
- This is a **blanket attestation, not a row-by-row source check recorded by row, and not an expert review.** CLAUDE.md's "expert review" is not
  claimed. Abstract-only rows are included in the attestation as stated; their statuses are kept in the sidecar.
- Effect on counting: see the v2 section of `V6_2_TREATMENT_FEASIBILITY_REPORT.md`.

**3. NOAA OR&R 42.** `data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf` is now in the repository. It is **not ingested and not georeferenced**;
that needs its own protocol. `validation/treatment_data_readiness.py` and its frozen V6 record (`results/ml_benchmarks/`) still say the PDF is
absent, so `tests/test_treatment_records.py::test_readiness_record_regenerates_byte_for_byte_and_keeps_the_gates` currently fails (the JSON
records `pdf: false`); that frozen record was not touched.
