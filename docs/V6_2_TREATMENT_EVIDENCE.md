# V6.2 Session 4: treatment-response evidence (summary and evidence matrix)

Date: 9 December 2026. Branch `model_v6.2`, uncommitted.

**Update 9 December 2026 (v2):** see section 7. Counts below are the v1 (Session 4) record; the current table, feasibility matrix and evidence matrix are v2 (1,824 rows, 140 cells, max 2 independent studies, still no cell meeting M3, M4 or M5).

**Conclusion.** The existing observations do not support estimating treatment effects relative to natural recovery.
- The best cell, for any habitat, technique and endpoint, holds **one** independent study: the Bay Jimmy plots,
  Deepwater Horizon, one site.
- No cell meets the pre-specified requirements for meta-analysis (M3), hierarchical estimation (M4) or before-after-
  control-impact (BACI) analysis (M5).
- **No exploratory inferential analysis was run.** A quantified data-gap report is delivered instead.

**What did not change:**
- No model was fitted.
- No treatment is ranked.
- Nothing is wired into `run_decision()`, the registry or the knowledge tables.
- No external data request was sent and no data file was downloaded.

## 1. Deliverables

| Deliverable | File(s) |
| --- | --- |
| Source and provenance inventory, duplicate check (Task A) | [V6_2_TREATMENT_SOURCE_INVENTORY.md](./V6_2_TREATMENT_SOURCE_INVENTORY.md); `results/v6_2_treatment/source_inventory.csv` (50 sources); `duplicate_overlap.csv` (28 overlap groups) |
| Data-acquisition scan and priority list (Task B) | [V6_2_TREATMENT_DATA_ACQUISITION.md](./V6_2_TREATMENT_DATA_ACQUISITION.md); `results/v6_2_treatment/acquisition_candidates.csv` (29 candidates) |
| Treatment-response dataset and data dictionary (Task C) | [V6_2_TREATMENT_RESPONSE_DATASET.md](./V6_2_TREATMENT_RESPONSE_DATASET.md). Module `src/shoreline_remediation/treatment_response.py` (schema `treatment-response/1`). Builder `scripts/build_treatment_response_v6_2.py`. Outputs `results/v6_2_treatment/treatment_response_v1.csv` (1,404 rows), `treatment_response_dictionary.csv` and `treatment_response_manifest.json` |
| Pre-specified feasibility rules (Task D) | [V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md](./V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md). Digest `4b9a78cb…` in `results/v6_2_treatment/feasibility_protocol_freeze.txt`, written before the table existed |
| Feasibility report and data-gap report (Task D) | [V6_2_TREATMENT_FEASIBILITY_REPORT.md](./V6_2_TREATMENT_FEASIBILITY_REPORT.md). Script `scripts/v6_2_treatment_feasibility.py`. Outputs `results/v6_2_treatment/feasibility_matrix.csv` (121 cells), `feasibility_summary.json` and `bay_jimmy_descriptive.csv` |
| Evidence matrix (Task E) | Section 3 below. Script `scripts/build_treatment_evidence_matrix_v6_2.py`. Outputs `results/v6_2_treatment/evidence_matrix.csv` (127 rows) and `evidence_matrix_manifest.json` |
| Tests | `tests/test_v6_2_treatment.py`, `tests/test_v6_2_treatment_feasibility.py`, `tests/test_v6_2_treatment_matrix.py` |

## 2. Evidence base by kind (Tasks A and C)

| Evidence kind | Rows in `treatment_response_v1.csv` | Source |
| --- | --- | --- |
| `primary_measurement` | 627 | Zengel 2022 GRIIDC erosion workbook (351); Zengel (B) plot vegetation in the GRIIDC compiled file (276) |
| `derived_value` | 594 | Retreat and rates derived from the erosion workbook |
| `literature_summary` | 83 | Zengel 2015 S1 group means. Transcription checked as strings (83 of 83 found in S1), not re-verified numerically |
| `ai_extracted` | 100 | 50 treated/comparator pairs from `data/knowledge/literature_effects.csv`. The rows are agent transcriptions; the `checked_by` field holds an owner attestation, not a recorded human verification against the source |
| `illustrative_assumption` | 0 | Studio starter values and elicited priors were inventoried (Task A) and excluded |

All primary and derived rows come from **one plot network**: Bay Jimmy, Barataria Bay, Deepwater Horizon.
- Zengel 2015 and Zengel 2022 report the same plots (inventory DG-01 and DG-02), so they are one independence group.
- Treatment classes were not randomised; mechanical plots are where crews worked. Every counted cell is therefore
  flagged "confounded by selection".
- One untreated group is the shared control for both manual and mechanical removal.

Other duplicates found in the existing knowledge base (Task A) affect earlier pooled literature numbers, not this
session's counts:
- `literature_pooling._study_id` merges nine Deepwater Horizon DOIs under one label and splits Lin 2002 into two (DG-09).
- DeLaune 1984 is one experiment with a shared control, reported as two rows (DG-11).
- Amoco Cadiz recovery windows reuse the marsh-recovery training rows (DG-21).

The lead session corrected two Task A statements:
- `run_benchmark.py` exists, at `src/shoreline_remediation/run_benchmark.py`.
- The screening catalogue's knowledge checksums are SHA-256 of the same files with CRLF line endings. The content has
  not drifted, but the raw-bytes checksum is not portable across line endings.

## 3. Evidence matrix (Task E)

**What it covers:**
- One row per ESI habitat and catalogued technique: 8 habitats × 15 techniques = 120 rows.
- 7 further rows for habitats that the literature rows describe without a stated ESI class.

**Where each column comes from:**
- **Feasibility and harm:** the Evidence Assessment screening catalogue, read-only.
- **Observed evidence, uncertainty and missing information:** the Task D feasibility matrix.

**How to read it.** Each row is descriptive, and **the display order is alphabetical, not a ranking**.
- "Not excluded" means only that the do-no-harm rules did not exclude the technique. It is not a recommendation or an
  efficacy claim.
- Advisory harm notes are AI-proposed and not expert-reviewed.

| Quantity (120 catalogue rows) | Count |
| --- | --- |
| Excluded by screening in every combination | 44 |
| Excluded in at least one combination | 67 |
| Harm-flagged in at least one combination | 36 |
| With counted observed treatment-response evidence | 3: salt marsh 10A with manual removal, mechanical removal (observed but **excluded by screening** in all 20 combinations), and planting after mechanical cleanup (other endpoints only) |
| With only unverified AI-extracted literature rows | 3 catalogue rows (3A low-pressure flushing; 5 and 8A high-pressure heated washing), plus 6 non-catalogue rows |
| With no treatment-response observations at all | 115 of 127 |

**Salt marsh (10A) rows with evidence:**

| Technique | Feasibility (screening) | Observed evidence | Outcome-specific uncertainty | Main limitations and missing information |
| --- | --- | --- | --- | --- |
| Manual removal | Not excluded in 20 of 20 combinations. 1 advisory trampling note (unreviewed) | 1 study at 1 site. M1 (descriptive) for retreat; M2 for vegetation cover | 5 plots treated vs 9 untreated. Dispersion is derivable from plots. No transferable interval. The PAH analytical basis is not reported | Non-random assignment, a shared control, and oiling recorded as a class only. To meet M3: 4 more independent studies for cover and 5 for PAH (log-ratio methods do not apply to retreat, which needs at least 2 independent studies). To meet M4: 2 more sites |
| Mechanical removal | **Excluded in 20 of 20 combinations** (hot-water and heavy mechanical rule) | 1 study at 1 site. M2 for vegetation cover | Retreat since the common origin is **not observed**: the baselines are 2011 and 2014, against 2010 for the other arms. Cover: 9 vs 9 plots | As for manual removal. The screening exclusion stays authoritative; the observation does not override it |
| Planting after mechanical cleanup | Not excluded in 20 of 20 combinations | Planted vs unplanted rows on non-protocol endpoints (Spartina cover, erosion rate) | Not assessable on protocol endpoints | Comparator is mechanically treated and unplanted, so this is not natural recovery |

Mangrove (10D), rocky (1A, 8A), gravel and mixed beaches (5, 6A) and sand beaches (3A, 4) have no counted treated-vs-
untreated observations for any platform endpoint.

## 4. Statistical feasibility (Task D, frozen rules)

The rules were written before the table was built, and their digest was verified after.

| Method | Cells meeting it | Shortfall in the best cell |
| --- | --- | --- |
| M1 Paired treated vs control, descriptive | 1 (retreat, manual removal) | An effect estimate needs at least 2 independent studies |
| M2 Log response ratio inputs | 4 (vegetation cover, manual and mechanical, at two aggregation levels of the same plots) | PAH fails because its analytical basis is not reported |
| M3 Random-effects meta-analysis | 0 | 4 more independent studies with mean, SD and n per arm (cover); 5 (PAH, plus a basis) |
| M4 Hierarchical estimation | 0 | 2 more sites with at least 3 units per arm and repeated surveys (3 for mechanical retreat) |
| M5 BACI | 0 | No pre-treatment survey on any protocol endpoint; needs 2 sites with surveys before and after treatment |

The descriptive table `bay_jimmy_descriptive.csv` shows arm means per survey:
- no effect size, p-value or interval;
- every value traces to a `row_id`;
- labelled "descriptive, one site, not an effect estimate".

## 5. Data-acquisition priorities (Task B, owner approval needed)

1. **C01, Zengel 2021 GRIIDC xlsx (16.7 KB, open).** It has plot-level cover, surface oil and soil tPAH with untreated,
   mechanical and planted arms. It probably uses the same Bay Jimmy plots, so it adds detail, not an independent study.
   Licence unresolved.
2. **C22 Arthur Kill and C21 Chalk Point:** independent marsh spills. Article access is needed, or public reports
   downloaded.
3. **C20 Delaware Bay:** randomised bioremediation on sand with an untreated control. Its hydrocarbon basis is
   hopane-normalised, so it cannot be pooled with tPAH.
4. **C03 NOAA OR&R 42:** a manual browser download of the CC0 PDF, then a georeferencing protocol. It links treatment
   zones and set-asides to cells.
5. **Exxon Valdez items (C12–C15):** a new owner-approved EVOS protocol first. This does not reopen EVTHD.

Even if all the top candidates proved suitable, no cell would reach 5 independent studies
(`V6_2_TREATMENT_FEASIBILITY_REPORT.md`, section 6). Reaching M3 or M4 needs new multi-site field data, not only the
literature that is currently visible.

## 6. Governance checks

- Not touched:
  - CWV archives were not opened.
  - No EVTHD or Refugio concentrations were read.
  - Nothing was downloaded or requested.
  - Frozen paths, `run_decision()`, the registry, model cards, the knowledge tables in place, and the V6 readiness
    record (`results/ml_benchmarks/treatment_data_readiness.json`) are unchanged.
- `untreated` is used only for documented controls. Comparators without a documented basis are `treatment_unknown`.
- Technique codes come only from the catalogue. An uncatalogued label stays as `technique_label_original` with the flag
  `technique_code:not_in_catalogue`.
- PAH sums, matrices, depths and analytical bases are never merged. `value_harmonised` is set only by identity.

Note on `feasibility_matrix.csv`: its `shortfall_m3` column gives the generic five-study shortfall for every cell,
including retreat cells, where the log-ratio methods M2 and M3 do not apply. The report table
(`V6_2_TREATMENT_FEASIBILITY_REPORT.md`, section 3) and the evidence matrix state this correctly.


## 7. v2 update (9 December 2026)

Table v2 and its downstream outputs are the current record. Sections 1-6 above describe the Session 4 (v1) state and are kept as history.

| Item | v1 (Session 4) | v2 (current) |
| --- | --- | --- |
| Treatment-response table | `treatment_response_v1.csv`, 1,404 rows | `treatment_response_v2.csv`, 1,824 rows (+420 Zengel 2021) |
| Literature rows | 100 table rows `ai_extracted`, not counted | same rows, `ai_extracted` kept, status `owner_verified_blanket_2026-12-09`, counted when complete |
| Verification sidecar | none | `literature_verification.csv`, 144 rows |
| Feasibility | `feasibility_matrix.csv`, 121 cells, max 1 study | `feasibility_matrix_v2.csv`, 140 cells, max 2 studies |
| M3 / M4 / M5 cells | 0 / 0 / 0 | 0 / 0 / 0 |
| Evidence matrix | `evidence_matrix_v1.csv`, 3 rows with counted evidence | `evidence_matrix.csv` (built from v2), 12 rows, max 2 studies |
| Source inventory | 50 sources | 52 (adds ZG21-XLSX and H-ORR42-PDF) |

- **Conclusion unchanged.** No cell meets M3 or M4; no inferential analysis was run; treatment-effect estimation is still not feasible under the frozen rules.
- **Owner attestation.** The owner's statement of 2026-12-09 ("I have reviewed the AI extracted literature review and approve everything") is a
  blanket attestation. It is not a recorded row-by-row source check and not an expert review; no expert review is claimed.
- **Zengel 2021** is the same Bay Jimmy plot network, not a new independent study; 135 of its 420 rows duplicate Zengel (B) plot-years and are linked
  by `overlap_row_ids`, not counted twice.
- **OR&R 42** PDF is present, not ingested, not georeferenced.
- Data acquisition: C01 and C03 are obtained (see `V6_2_TREATMENT_DATA_ACQUISITION.md`).
- Tests: `python -m pytest -q -p no:cacheprovider tests/test_v6_2_treatment.py tests/test_v6_2_treatment_feasibility.py tests/test_v6_2_treatment_matrix.py`.
