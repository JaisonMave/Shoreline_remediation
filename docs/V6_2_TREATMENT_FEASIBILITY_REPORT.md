# V6.2 Session 4, Task D: feasibility of treatment-effect estimation (quantified data-gap report)

Date: 9 December 2026. Status: implemented and tested software output; **no treatment effect was estimated, no model was fitted,
nothing was ranked, nothing was wired into `run_decision()` or the registry.**

Rules: `docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md`, frozen before the table existed (digest in
`results/v6_2_treatment/feasibility_protocol_freeze.txt`; the script refuses to run if the digest differs). The rules were applied
exactly; ambiguities were resolved in the most conservative direction and are listed in section 7.

## 1. Method

- Script: `scripts/v6_2_treatment_feasibility.py`. Inputs and their SHA-256 are in `results/v6_2_treatment/feasibility_summary.json`
  (`treatment_response_v1.csv`, its manifest, `acquisition_candidates.csv`, V6 `treatment_data_readiness.json` read-only).
- A **cell** = habitat x technique (catalogued `technique_code`, else an explicit `not_in_catalogue:` label) x endpoint (with
  `endpoint_detail`, matrix, depth, PAH-sum definition, analytical basis and original unit as part of the key, so PAH sums,
  matrices, depths and bases are never pooled) x comparator type (`untreated_control`, `unoiled_reference`, `before_after_only`,
  `none_documented`). 121 cells exist: 16 for the four protocol endpoints (retreat, vegetation cover, stem density, PAH) and 105
  for `other:` endpoints (listed, counted, but not scored against M1–M5 because the protocol defines no method for them).
- Rows that count (protocol section 1): `primary_measurement`; `derived_value` parsed from a primary-study file; `literature_summary`
  only with mean, dispersion and n and a primary-study source (here only the Zengel 2015 S1 table). `ai_extracted` and
  `illustrative_assumption` never count. Strict count: **1,304 of 1,404 rows** (all Bay Jimmy). A separate "if AI rows were
  verified" column applies the same mean+dispersion+n rule to `ai_extracted` rows: 1,353 rows. AI rows about the Bay Jimmy plots
  are merged into group `bay_jimmy_plots` so the same plots are not counted twice.
- Per cell, from counted rows only: independent studies (one per `independence_group`), sites, units per arm, survey time points,
  shared surveys (exact dates and year-label-only), pre-treatment surveys, dispersion present in both arms (reported SD/SE with n,
  or derived from >= 2 plot-level rows), initial oiling recorded in both arms, assignment, selection flag, shared-control count,
  repeated-measure units, M1–M5 status and shortfall text. Full matrix: `results/v6_2_treatment/feasibility_matrix.csv`.

## 2. Result in counts

| Quantity | Value |
| --- | --- |
| Cells (all / protocol endpoints) | 121 / 16 |
| Cells with >= 1 counted study | 86 (all Bay Jimmy, salt marsh); 35 cells have no counted study (AI rows only) |
| Maximum independent studies in any cell, strict | **1** |
| Same, if every AI row were verified | 2 (three non-protocol cells: clam density, macroinfaunal density, *Fucus* cover; high-pressure heated washing, beach/rocky) |
| Same, ignoring `endpoint_detail` (upper bound) | 1 |
| Cells meeting M3 (>= 5 studies each meeting M2) | **0** |
| Cells meeting M4 (>= 3 sites, >= 3 units per arm, repeated surveys) | **0** |
| Cells meeting M5 (BACI) | **0** (no pre-treatment survey exists for any protocol endpoint) |
| Cells meeting M2 (one study) | 4 (vegetation cover, manual and mechanical removal, vs untreated control; primary plot-level and S1 summary levels of the same plots) |
| Cells meeting M1 | 1, descriptive only: shoreline retreat, `manual_removal` vs untreated control, Bay Jimmy |

## 3. What exists versus what each method requires (protocol endpoints, salt marsh ESI 10A, Bay Jimmy only)

| Endpoint / technique (vs untreated control) | Studies | Sites | Units treated / control | Surveys (shared exact dates) | Pre-treatment | Dispersion both arms | Oiling recorded | Assignment | M1 | M2 | M3 shortfall | M4 shortfall | M5 shortfall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Retreat, manual removal | 1 | 1 | 5 / 9 | 6 (6) | 0 | derived from units (retreat not ratio-scale, so no M2) | class only (Heavy / Heavy) | non-random class | **descriptive only** | n/a (retreat can be <= 0) | M3 n/a | 2 more sites (this site meets units and repeats) | 2 sites + pre-treatment surveys |
| Retreat, mechanical removal | 1 | 1 | 2 and 4 / 0 | 5 and 2 (0) | 0 | n/a | class only | non-random class | **fail: not observed** (section 4) | n/a | n/a | 3 more sites | 2 sites + pre-treatment |
| Vegetation cover (plot-level), manual removal | 1 | 1 | 5 / 9 | 2 (0; year labels only) | 0 | derived | class only | non-random class | fail (no exact dates) | pass (1 study) | 4 more studies with SD and n | 2 more sites (this site meets units and repeats) | 2 sites + pre-treatment |
| Vegetation cover (plot-level), mechanical removal | 1 | 1 | 9 / 9 (5 after 2012) | 6 (0) | 0 | derived | class only | non-random class | fail (no exact dates) | pass (1 study) | 4 more | 2 more sites | 2 sites + pre-treatment |
| Vegetation cover (S1 group means), both techniques | 1 | 1 | 5 / 9 (n from S1) | 2 (0) | 0 | reported SE with n | class only | non-random class | fail | pass (same plots as above) | 4 more | 2 more (S1 group n used as units; no unit-level data at this level) | 2 sites + pre-treatment |
| Sediment PAH (tPAH 43–45 compounds, marsh surface soil, depth 0, basis not reported) | 1 | 1 | 1 group (n 5 or 9) / 1 | 2 or 1 (0) | 0 | reported SE with n | class only | non-random class | fail (no exact dates) | **fail: analytical basis not reported** | 5 more studies, plus a reported basis | 2 more sites (manual removal; S1 group n as units) or 3 (mechanical: one shared survey only) | 2 sites + pre-treatment |
| Stem density, soil TPH | 0 | 0 | none in the table | | | | | | n/a | n/a | needs 5 studies | needs 3 sites | needs 2 sites |

Notes: "units" for S1 rows are the group `n`, not unit-level data. `stem_density` and `soil_tph` have no row at all (no cell).
Unoiled-reference cells (42) cannot meet M1–M5 as a treatment control (section 7, item 1). All other habitats (rocky, mixed
beach, sand beach, mesocosm, hard substrate) exist only as `ai_extracted` rows: counted studies 0, 35 cells with no counted study.

## 4. Mechanical-removal retreat since the common origin: not observed

The derived retreat is measured from each plot's own first dated survey on or after 2010-12-04. Manual-removal, untreated and
unoiled plots share the 2010-12-04 baseline. The mechanical plots do not: baseline 2011-11-13 (2 plots) and 2014-09-26 (4 plots),
with data from 2012 and 2015 respectively. Retreat since the common origin is therefore **not observed** for mechanical removal; the
two mechanical cells have comparator type `none_documented` (the control exists but with a different baseline). The descriptive
table writes these as `status = not_observed` with blank values.

## 5. Dependence and bias

- **Repeated measures.** Plots are surveyed 2–6 times (`repeated_measure_units` in the matrix). Any later model must use one time
  point per plot or a plot random effect; the plots are not independent across surveys.
- **Shared controls.** One untreated group (`bj_main_untreated_heavy`, 9 plots, 5 after 2012 for vegetation) is the comparator for
  both manual and mechanical removal (`shared_control_k_max` = 2 in the PAH and vegetation cells). Any effect size would need the control n split
  or a multivariate variance; the two treatment comparisons are not independent of each other.
- **Study dependence.** Zengel 2015 (S1 group means), the Zengel 2022 erosion workbook and the Zengel (B) vegetation file describe the
  same plots: one `independence_group`, one study. Primary and S1 cells for vegetation cover are the same evidence at two aggregation
  levels, not two studies (upper bound ignoring `endpoint_detail` is still 1). The AI row for Zengel 2022 is merged into the group.
- **Selection bias.** Assignment is `non_random_class` for every Bay Jimmy cell: techniques were applied to chosen plot classes, not randomised
  (only planting within mechanical areas was randomised, and those rows are `other:` endpoints). Initial oiling is a class assigned by the source
  (Heavy for all treated and untreated plots; NOO for the reference), not a measured value, so equality of initial oiling between arms
  cannot be checked. All 86 cells with counted evidence are labelled "confounded by selection". Treatment dates, intensity and equipment are not recorded
  (`phase` not reported), so no pre-treatment baseline exists for the protocol endpoints.

## 6. Closing the gaps: acquisition candidates (conditional; suitability not assumed)

Candidates are in `results/v6_2_treatment/acquisition_candidates.csv` (ranks by `docs/V6_2_TREATMENT_DATA_ACQUISITION.md`). Nothing
was downloaded or requested. If a candidate were obtained **and** proved suitable, the most it could add to a cell is stated below; it
does not become a study in any cell merely by being obtained, and it cannot join a PAH cell unless its sum definition, matrix, depth
and basis match.

| Candidate (rank) | Conditional effect on cell counts |
| --- | --- |
| C01 (1), Zengel 2021 GRIIDC plot-level data, Bay Jimmy, 2013–15 | Probable overlap with the same plots (plot ID match unverified): if so, adds **0 independent studies**. It could add plot-level PAH with n and dispersion, dated surveys and a stated basis, which would resolve the PAH basis gap and the exact-date gap inside the existing study, and add a mechanical + planted arm. M3 shortfall unchanged (needs 5 studies). Licence unresolved. |
| C22 (2), Arthur Kill planting | Planting only; reference sites left unvegetated (not an untreated control). At most +1 study in a replanting cell, 0 in the removal cells. |
| C21 (3), Chalk Point, nutrients/trenching/flushing | At most +1 study in salt-marsh PAH cells for those techniques, if the PAH definition matches; comparator unverified; treatment applied to the heaviest-oiled stations (selection bias). |
| C20 (4), Delaware Bay sand-beach nutrients | New habitat (sand beach); randomised blocks with a documented untreated arm; hopane-normalised basis, so it cannot join any current PAH cell. At most 1 study in a new cell. |
| C09 (5), mesocosm replanting | Mesocosm, diesel, not shoreline evidence; at most 1 study in a replanting cell. |
| C14 (6), Exxon Valdez cleanup surveys | Any use needs a new owner-approved protocol (EVTHD track closed). Non-random treatment; oiling differs between arms. |
| C18 (7), Amoco Cadiz sediment removal | Secondary windows only; at most +1 study (if sediment removal is accepted as `mechanical_removal`). |
| C03 (8), NOAA OR&R 42 set-asides | Same area as the Bay Jimmy plots: probably the same group, +0 studies; map-derived. |

Counting the best case (every candidate suitable, independent, and mapped into one salt-marsh cell), the largest possible gain is a few studies in
different technique cells; no candidate set reaches 5 independent studies in one cell with matching endpoint, technique and
comparator. M3 therefore stays unmet under any realistic acquisition from this list. M1 for an effect estimate (2 independent studies) and M4/M5
(3 and 2 sites) are the nearer targets, and each needs new independent sites, not more plots at Bay Jimmy.

## 7. Conservative readings and deviation notes (the protocol was not edited)

1. **Comparator for M1–M5** is a documented untreated *oiled* control. The unoiled reference is a different comparison (not a treatment contrast;
   oiling differs), so its cells are scored fail. If the owner reads "documented untreated" as including the unoiled reference, M1 would pass
   in those cells too, still at one study.
2. **"Shared dates"** is read as exact dates. Vegetation and S1 rows carry year labels only (month not recorded). Under this reading M1 fails for vegetation cover and PAH.
   The column `m1_year_labels_accepted_studies` shows the alternative (1 study each; it would only add descriptive status, never M3/M4).
3. Plot-level primary data supply SD directly from units (as M2 allows). Reported SE is converted with n. No SD, n, date or oiling value was imputed.
4. S1 group means (`transcribed_in_repo_unverified`) count under the literal protocol rule (primary study, mean+dispersion+n). They are the same plots as the primary rows, so they add no study.
5. "Confounded by selection" is applied to `non_random_class` and also where assignment is not reported. The record does not show that treatment followed oiling
   severity within the Heavy class, so the label is the conservative reading of the protocol, not a finding about the mechanism.
6. M4 "units per arm" uses the minimum n over surveys shared by both arms.
7. The M3 analysis functions (`lrr_effect`, `reml_tau2`, `random_effects_hksj`: REML, HKSJ 95% interval with t(k-1), prediction interval with t(k-2),
   control n split for shared controls) are implemented with numpy/scipy and unit-tested on synthetic fixtures only. They are not wired to the real table,
   because no cell qualifies; `run_m3_analysis` raises `NotImplementedError`. The M4 hierarchical model is not implemented.
   The protocol's time-point rule needs treatment dates, which are not recorded; had an analysis been run, `days_since_origin` (a convention, not treatment date) would have been the only option and would have been flagged.

## 8. Descriptive table (protocol section 3, third bullet)

`results/v6_2_treatment/bay_jimmy_descriptive.csv`, labelled "descriptive, one site, not an effect estimate". It lists mean retreat since
2010-12-04 per exact survey date for manual-removal plots (n = 5) and untreated plots (n = 9), 2011-11-13 to 2016-10-05, with the
`row_id`s behind each mean, plus two `not_observed` rows for mechanical removal. It has no effect size, p-value, interval or dispersion, and it is
not evidence that manual removal changes retreat: the arm means differ by 0.005 to 0.7 m at the six dates, plots were not randomised, and there is
no pre-treatment survey. It cannot be used to rank techniques.

## 9. Conclusion

- 121 cells; the best cell holds **1 independent study** (Bay Jimmy, one site); 0 cells meet M3, M4 or M5; 1 cell meets M1 (descriptive only);
  4 cells meet M2 at one study.
- **No exploratory inferential analysis was run.** Protocol section 3 requires a cell meeting M3 (>= 5 independent studies) or M4 (>= 3 sites); the table
  has 1 study and 1 site. A pooled estimate, a random-effects model or a hierarchical model on this data would rest on one site and a shared control,
  and would not be identifiable.
- Gap to M3 in the vegetation-cover and PAH cells: 4 more independent studies with mean, SD and n per arm (PAH: 5, plus a reported analytical basis).
  Gap to M4: 2 more independent sites (3 where the one site fails units or repeats) with >= 3 units per arm and repeated surveys. Gap to M5: 2 more sites with pre- and post-treatment surveys on both arms.
- Treatment-effect estimation from this evidence base is not feasible under the pre-specified rules. The Evidence Assessment pathway and its
  evidence-based abstention for treatment benefit are unchanged.

Reproduce: `python scripts/v6_2_treatment_feasibility.py` (outputs are byte-identical across runs);
tests: `python -m pytest -q -p no:cacheprovider tests/test_v6_2_treatment_feasibility.py tests/test_v6_2_treatment.py`.


## 10. v2 update (9 December 2026): Zengel 2021 rows and owner-verified literature rows

The v1 findings above (sections 1-9) are unchanged and remain the Session 4 record (`feasibility_matrix.csv`, `feasibility_summary.json`,
`bay_jimmy_descriptive.csv`). The same frozen protocol (digest `4b9a78cb...`, checked against the freeze record; file unchanged) was re-applied to
`treatment_response_v2.csv`: `python scripts/v6_2_treatment_feasibility.py` writes `feasibility_matrix_v2.csv`, `feasibility_summary_v2.json` and
`bay_jimmy_descriptive_v2.csv`.

**Rule applied.** Protocol section 1: "An `ai_extracted` row can count once it is verified against its source by a human." The owner's blanket
attestation of 2026-12-09 is treated as that verification (it is not a row-level record and not an expert review). A verified `ai_extracted` row
counts when it has mean, dispersion and n; Bay Jimmy AI rows join the `bay_jimmy_plots` group; duplicate reports of plot rows never count.
Reviews or guidance documents that quote a primary study (protocol: "adds no study") were not separated out row by row, so the 2-study cells below
may overstate independence; this cannot change any outcome here (maximum 2 studies against the requirement of 5).

| Quantity | v1 | v2 |
| --- | --- | --- |
| Table rows | 1,404 | 1,824 |
| Rows counted under the protocol | 1,304 | 1,638 |
| Cells | 121 | 140 |
| Cells with at least 1 counted study | 86 | 124 |
| Max independent studies in any cell | 1 | **2** |
| Cells meeting M3 / M4 / M5 | 0 / 0 / 0 | **0 / 0 / 0** |
| Cells meeting M1 (descriptive only) / M2 | 1 / 4 | 1 / 4 (same cells) |

**What changed, and why.**
- 19 new cells, all from the Zengel 2021 rows (new endpoint definitions): 4 tPAH, 1 total cover (planted plots), and 14 non-protocol cells
  (oil cover, Juncus, Paspalum, Spartina, height). Each holds 1 study (the Bay Jimmy plots). The 4 tPAH and 1 cover cell are protocol endpoints; all
  fail M1-M5 (no counted untreated-control comparator for the planted arm, no analytical basis for tPAH). No existing protocol cell changed its
  M1-M5 result.
- Another 19 existing cells went from 0 to 1 or 2 counted studies because the verified literature rows now count. All are non-protocol endpoints
  (invertebrate, algal and canopy cover, oil cover, diversity). Three heated-washing cells (hardshell clam density, macroinfaunal density, Fucus
  cover; untreated control) reach 2 independent studies; none meets M2 (positive mean, dispersion and n per arm at a shared survey).
- Zengel 2021 adds no independent study: the 15 plots with matching Zengel (B) values are linked (135 rows), and the remaining rows are the same plot
  network. The Bay Jimmy cells therefore stay at 1 study, 1 site.

**Section 3 of the protocol.** No cell meets M3 (>= 5 independent studies each meeting M2), and no cell meets M4 (>= 3 independent sites with >= 3
units per arm and repeated surveys). **No inferential analysis was run.** The deliverable remains the data-gap report. The descriptive paired
table (M1 at one study) is unchanged (14 rows). Evidence matrix rebuilt from v2: 127 rows, 12 with counted evidence (3 in v1), maximum 2 studies.

**Not changed:** no effect size, model or ranking; nothing wired into `run_decision()`; the Bay Jimmy conclusion (one site, non-random class
assignment, treatment dates not recorded) stands. OR&R 42 (PDF present, not ingested) and the closed EVTHD, Refugio and CWV tracks were not used.
