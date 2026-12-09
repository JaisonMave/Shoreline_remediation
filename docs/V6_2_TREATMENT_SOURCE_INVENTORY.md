# V6.2 Session 4, Task A: treatment and natural-recovery source inventory

Status: audit record. No effect sizes were computed, no model was fitted, and no registry, knowledge CSV, frozen
result or `run_decision()` path was changed. Outputs: `results/v6_2_treatment/source_inventory.csv` (50 records) and
`results/v6_2_treatment/duplicate_overlap.csv` (28 overlap groups, DG-01 to DG-28).

## 1. Method

- Read the files listed in the Session 4 task. Large files were summarised with pandas, not dumped.
- SHA-256 is of raw bytes (`hashlib`). Two files are CRLF: `zengel2015_group_means.csv` raw `585d4ff7...`, LF-normalised `335ba128...`, which is the value stored in `results/ml_benchmarks/treatment_data_readiness.json`.
- Not opened or hashed: `data/external/dwh_treatment/CWV_Feb2011_FieldObservations.tar`. Its SHA-256 is cited from its SOURCE.md. The DIVER ArchivePackageContents listings were read only as listings. No CWV site-level data, GRIIDC held data, EVTHD or Refugio concentrations, or Texas imagery were used. The EVOS bioremediation and lingering-oil folders were read at metadata level only.
- Evidence kind (per record, row-level counts where rows differ):
  - `primary_measurement`: field or lab data as recorded by the source.
  - `derived_value`: computed by a repo script or rule from another record.
  - `literature_summary`: qualitative or abstract-level summary.
  - `ai_extracted`: value extracted by an AI agent from a paper or report. Where a human attestation exists, it is recorded as the verification status, not as a kind.
  - `illustrative_assumption`: starter, elicited, or assumed value. The Studio starters, `elicited_priors.csv`, `mangrove_screening.csv`, and the `ASSUMED` process rows fall here.
  - Synthetic files (`lhs_scat_process_dataset.csv`, `scenario_training_dataset.csv`) are excluded. They are outside the five kinds and are labelled synthetic in `scripts/build_catalogue.py`.
- The `kind` of a literature row is the kind of the repo record, not of the underlying study. Most underlying studies are primary field or mesocosm experiments.

## 2. Sources by evidence kind (record counts)

| Evidence kind | Records (rows) | Main sources |
|---|---|---|
| primary_measurement | Zengel 2015 S1 table (1 table; 83 non-null cells) and transcription (86 rows); Zengel 2022 erosion workbook (33 DSAS plots, 25 GIS plots, 334 stake points); Zengel 2022 compiled vegetation (1,158 rows); B-120 stakes (369 rows, transcribed); Hebei PAH summaries (72 rows, reported); Huettel GRIIDC files (3 files, not analysed); CRMS soil (16,508 rows, no PAH or treatment); DIVER PAH inputs (not in repo) | `data/external/zengel2015/`, `zengel2022/`, `zengel2022_meta/`, `intl_cases/b120_stakes.csv`, `intl_cases/hebei_regional_pah.csv`, `huettel2018/`, `crms_soil/` |
| derived_value | Literature rows E005-E007 (3); pooled groups (33); verdicts (33); row-level pooling table (144); `tables/evidence_effect.csv` (10 Zengel contrasts); readiness JSON (16); `veg_recovery` and `p3_treatment` outputs; `technique_screening.json` (catalogue) | `results/f8_pooling/`, `results/veg_recovery/`, `results/p3_treatment/`, `results/ml_benchmarks/treatment_data_readiness.json` |
| literature_summary | Literature rows with abstract-only status (19); `treatment_conditions.csv` (14); `treatment_evidence_untested.csv` (54); `intl_cases/amoco_recovery_windows.csv` (3) | `data/knowledge/`, `intl_cases/` |
| ai_extracted | Literature rows (122 of 144); `marsh_recovery_cases.csv` (71, automated reader, unverified); `tables/noaa_response_rating.csv` (126) | `data/knowledge/literature_effects.csv`, `data/marsh_recovery_cases.csv` |
| illustrative_assumption | `elicited_priors.csv` (10); `mangrove_screening.csv` (14); `quick.py` STARTERS (18); `process_parameter_priors.csv` treatment rows (2, ASSUMED); `ecological_score.csv` (13, assumed); `noaa_oil_category.csv` (4, ASSUMED) | `src/shoreline_remediation/scenario_studio/quick.py`, `data/knowledge/` |
| excluded (synthetic) | `lhs_scat_process_dataset.csv` (800 rows, `treatment_applied` labels); `scenario_training_dataset.csv` (100 rows) | `data/` |
| metadata or no data | EVOS bioremediation pilot (EML only; data HTTP 401); EVOS lingering oil; Wakashio; Brazil 2019; EDI enclosures; GRIIDC Weeks Bay mesocosm; OR&R 42 PDF (not saved); TROPICS report (not extracted); DIVER CWV listings (3) | `data/external/` |

Literature rows by kind: `ai_extracted` 122, `literature_summary` 19, `derived_value` 3. Untreated control flag: `yes` 79, `no` 56, other or blank 9. Numeric treated mean in 103 rows and control mean in 70.

## 3. Treatment status semantics

- Zengel 2022 erosion: `UNTREATED` is recorded as untreated (oiled, no cleanup). `TREATED-*` are treated. `REFERENCE` is unoiled. No plot is coded as treatment-unknown.
- Zengel 2015: `No Treatment` is the untreated class. The manual and mechanical classes are observational, not randomised. The planting contrast is randomised within mechanical plots.
- B-120 stakes: all 369 rows are `treatment_unknown` at stake level. The `C` category is a trampling control, not a cleanup control.
- Literature: no status column. `untreated` is only the documented control flag. Blanks are not recorded. Rows without a control are excluded from primary pooling.
- Readiness JSON uses `treated` 9, `untreated` 4, `treatment_unknown` 3. It matches `treatment_records.py` STATUSES.
- No source file codes a missing record as untreated.

## 4. Duplicates and overlaps (see duplicate_overlap.csv)

Main findings. The Bay Jimmy records are not independent.

1. DG-01: Zengel 2015 (S1 table, 2015 literature row E004, evidence_effect veg rows) and Zengel 2022 (erosion workbook, E005-E007, evidence_effect erosion rows) describe one plot network at Bay Jimmy. Class sizes match except mechanical (5 in 2015, 9 in 2022). The 2015 table has no plot IDs, so this is inferred from counts and site. `evidence.py` (`BJ_COMMON_LIMITS`) says the same.
2. DG-02: 28 of the 28 Zengel (B) site labels in the GRIIDC compiled vegetation file match 2022 DSAS plot IDs by string. Zengel (A) matches none. This is a label match only. If correct, the vegetation series and the erosion series share plots.
3. DG-03: the 2015 table is transcribed into four records. The CSV matches the S1 table in 83 of 83 non-null cells (string check).
4. DG-09 and DG-10: `validation/literature_pooling.py` `_study_id` keys on the experiment label first. Nine DOIs share the label "Deepwater Horizon 2010". One DOI (Lin et al. 2002) is split into two labels. The key is therefore not a reliable study identity.
5. DG-11: DeLaune et al. 1984 is one experiment, carried as two technology rows (A001 cutting, B035 flushing). Both use the same no-cleanup control.
6. DG-12: 11 Venosa rows (Fowler Beach) are one experiment. Their `year` field (1994) conflicts with the citation (1996).
7. DG-13: Zhu et al. 2004 guidance rows and Garcia-Blanco et al. 2007 describe one Nova Scotia trial (summer 2000).
8. DG-18, DG-19, DG-20: one NOAA report (NCCOS 232, 10 rows, 3 experiments by label), one Hoff 1995 compendium, and one NOAA 2022 table (24 in-situ burns split into bins C031-C034) are each counted as several records.
9. DG-21: the Amoco Cadiz windows in `intl_cases/amoco_recovery_windows.csv` (AC-W1, AC-W2) are the same rows as training rows B03 and B04 in `data/marsh_recovery_cases.csv`. AC-W3 is literature row A014. An external check using them would not be independent of training.
10. DG-22 and DG-23: Bociu et al. 2019 (D001-D008) and the Huettel 2018 abstract rows (D009-D010) probably share the Pensacola buried sSOA experiment with `huettel2018/Alkanes.xlsx`. This is probable, not confirmed.
11. DG-25 and DG-26: the literature rows and the source register are stored three and two times. These copies must not be summed.
12. DG-28: synthetic `treatment_applied` labels exist in `data/lhs_scat_process_dataset.csv`. They are excluded.

## 5. Primary versus not primary

- Primary records in the repo: Zengel 2015 S1 table and its CSV transcription (verified against S1 in this audit); Zengel 2022 GRIIDC erosion workbook (hash matches the readiness record; GRIIDC checksum not matched per SOURCE.md); Zengel 2022 compiled vegetation (Site ID labels not confirmed against the paper); B-120 stakes (self-checked, re-download reproduced byte for byte); Hebei PAH summaries (reported).
- Not primary: the literature register (AI-extracted, owner-attested per row, not re-verified here), NOAA-derived tables (secondary), the marsh recovery cases (automated reader, unverified), and all `illustrative_assumption` and `derived_value` records.
- Verification claims found in the repo: `checked_by` = owner attestation (2026-11-14) on 144/144 literature rows, with no per-row check record. `treatment_conditions.csv` and `elicited_priors.csv` were approved by an AI orchestrator, not a human expert (`EXPERT_REVIEW.md`).

## 6. Issues found (not fixed here)

- `src/shoreline_remediation/scenario_studio/technique_screening.json` lists knowledge checksums (`decision_pipeline._table_checksums`, first 12 hex of a raw-byte SHA-256) that differ from the LF files in this checkout. Checked by the lead session: they equal the SHA-256 of the same files with CRLF line endings (for example `literature_effects.csv` 0e6dfd62e3a6, `evidence_verdicts.csv` f6cc61bec5d8). The catalogue was built on a CRLF checkout; the content has not drifted. The raw-bytes checksum is not portable across line endings (see `docs/HASH_POLICY.md`). This is noted for owner review; nothing was regenerated.
- `run_benchmark.py` exists at `src/shoreline_remediation/run_benchmark.py` (corrected by the lead session; an earlier draft of this inventory reported it as absent).
- `validation/pah_decline.py` reads DIVER CWVP sample CSVs from `/home/claude/work/...`, which is not in the repo. The frozen outputs cannot be re-derived here.
- `tables/evidence_effect.csv` (approved, 10 rows) has no producing script in the repo. Its rows are derived contrasts from the Zengel data.
- `process_parameter_priors.csv` cites DOI 10.1371/journal.pone.0065087, which is not registered in `literature_sources.csv`. The Zengel (A) source "Zengel et al. 2016a" is also unregistered.
- `year` in `literature_effects.csv` mixes publication and experiment years (C001, C021).
- `remediation_benchmark.py` was not re-run. The stored verdict (`docs/REMEDIATION_MODEL_VALIDATION.md`) is that the linear trend increased error for retreat. Cover and tPAH had one training transition only.
- `results/veg_recovery/summary.txt` stores the verdict SUGGESTIVE. Its leave-one-study-out test treats Zengel (B) as separate from the erosion plots (DG-02).

## 7. Open questions (need an owner or source check, not an analysis)

1. Are the Zengel (B) site labels the same plots as the 2022 DSAS PLOT_IDs? A plot map or the authors' data dictionary is needed.
2. Do the 2015 mechanical classes (n=5) and the 2022 mechanical plots (n=9) overlap, and which is the planting control?
3. Is the Bociu 2019 experiment the same as the GRIIDC sSOA file? Check the authors' data statement.
4. Are Pezeshki 1997 and 2001 (B050, B051) one field test?
5. Which outcome metrics in `literature_effects.csv` are independent by site-year once DOI and site are used as the key?
6. Which copy of `technique_screening.json` inputs was used to build it?

## 8. Not assessed

- No effect size was computed or checked. Stored effect values in `evidence_effect.csv`, `treatment_effects.py` output and `p3_treatment` outputs were not recomputed.
- No record was checked against its primary paper or report (except Zengel 2015 S1 for transcription).
- The OR&R 42 PDF, the DIVER tar and archives, EVOS data, GRIIDC held data, and Texas imagery were not accessed.
- No memory notes were used for this report.


## 9. Update 9 December 2026 (v2)

Two rows were added to `results/v6_2_treatment/source_inventory.csv` (now 52 sources). The sections above are the Session 4 record.
- **ZG21-XLSX**: `data/external/zengel2021/zengel2021_planting_analysis.xlsx` (GRIIDC R6.x813.000:0006, CC0, SHA-256 `db8508f3...`, downloaded 2026-12-09 with
  owner approval). Plot-level cover, oil cover, tPAH (mg/kg) and height for 20 plots, 2013-2015. Same plot network as DG-01 and DG-02, so it adds no
  independent study. SiteIDs were resolved to the erosion-workbook plot IDs and their treatments agree; 45 plot-years (135 values) coincide with Zengel (B)
  rows and are linked as duplicates (see `V6_2_TREATMENT_RESPONSE_DATASET.md` section 7). This resolves the open question DG-02 for these plots at the label level only
  (identical values confirm the match for the 15 matched plots).
- **H-ORR42-PDF**: `data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf` (SHA-256 `4a7dfe44...`, 17,713,154 bytes), obtained 2026-12-09. It supersedes
  the "PDF (not saved)" wording for H-ORR42 above. Present, **not ingested, not georeferenced**; it needs its own protocol.
- Literature rows: the owner's blanket attestation of 2026-12-09 covers the 144 rows of `literature_effects.csv`
  (`results/v6_2_treatment/literature_verification.csv`). It is not a row-level source check and not an expert review. The kind counts in section 2 still
  describe the unmodified source tables.
