# Galveston / TXY shoreline-edge protocol

**Protocol ID / version:** TXY-1.0  
**Date:** 2026-12-07

**FROZEN: TXY-1.0, 2026-12-07.** The user accepted the orchestrator's direct protocol audit as the review gate. The whole-file SHA-256 (UTF-8, CRLF normalized to LF) is recorded in `results/txy_edge_v1/protocol_freeze.txt`. Outcome access and analysis are permitted only where this protocol's gates explicitly allow them. TXY remains stopped: a usable shoreline observation cohort, model-transfer alignment, and reuse rights are not qualified; no outcome score is currently authorized.

## Status and gates

| Gate | Phase 1 finding | Draft gate |
|---|---|---|
| Incident | NOAA IncidentNews and USGS ORDA identify the Texas City Kirby 27706 incident on 2014-03-22. | Candidate event only; the approximate incident point is not a shoreline boundary or exposure label. |
| Shoreline observations | The response service is safety-zone polygons, not shoreline observations. National Shoreline metadata has a title/time-frame ambiguity and no checked segment vintage or count. | No segment admitted until a rights-cleared source supplies dated, stable shoreline segments and defensible exposure/reference labels. |
| Image dates | The reviewed catalog metadata lists NAIP dated 2014-10-14 and Landsat dated 2014-03-21 and 2014-03-29. A 2012 NAIP candidate is not verified in the reviewed metadata. | Do not infer 2012 or 2014 pre-spill baseline coverage. NAIP 2014-10-14 and Landsat 2014-03-29 are post-spill and ineligible as features. Landsat 2014-03-21 is pre-spill by calendar date but is not acquired or coverage-verified. |
| Frozen model | `p5_edge_loss_v1` defines its card target as the 2010–2015 annual marsh-edge loss rate, in m/yr per 100 m cell, with 2010 feature vintages. | **Stop scoring under current conditions.** Target-period/feature-vintage alignment for this post-2014 transfer is unresolved; no predictions or scores unless the mismatch is resolved before outcome access. |
| Rights | NAIP and Landsat catalog collection licenses are described as `proprietary`; item-level licenses are absent. National Shoreline has attribution/use conditions but no explicit open license in the reviewed record; the response item license is blank. | No acquisition, use, or redistribution until applicable rights and attribution gates are cleared. |

The Phase 1 qualification note in `results/txy_edge_v1/phase1_qualification.md` is the authoritative dataset metadata input for this protocol.

## Secondary scaffold: Golden Ray

| Gate | Phase 1 finding | Draft disposition |
|---|---|---|
| Incident | NOAA IncidentNews and USGS ORDA identify the St. Simons Sound Golden Ray incident on 2019-09-08. | Secondary candidate only; the incident/response point is not a shoreline observation or exposure boundary. |
| Shoreline geometry | Phase 1 identified no qualified shoreline-vector source; the public Golden Ray service is a point layer. | No shoreline cell or segment cohort is admitted. Geometry and shoreline coverage remain unresolved. |
| Rights | Rights for the identified point service and image catalog copies are not established. | No acquisition or use until rights are cleared. |
| NAIP candidates | Phase 1 catalog metadata lists a NAIP item dated 2019-11-10. It does not qualify shoreline coverage or usable pre/post-event observations. | The 2019 candidate is unverified for outcome/feature use. Any other user-specified candidate NAIP years remain metadata-pending and unverified; no year or coverage is inferred here. |

**No Golden Ray scoring is authorized.** Its multiple discharges/removal context also prevents treating it as a simple single-release exposure without separately qualified metadata and a new approved protocol. This is a pending scaffold, not an outcome-qualified validation cohort.

## Target, population, unit, and features

- **Target population:** shoreline segments demonstrably exposed to the 2014-03-22 Kirby 27706 spill within a documented spill-response footprint, plus reference segments supported by an explicit untreated/reference designation. Proximity to the approximate incident point or inclusion in a response safety zone is not sufficient. No eligible shoreline cohort is established in the Phase 1 metadata.
- **Observation unit:** one 100 m marsh-edge cell with the model-card target value in m/yr; repeated measurements/segments within a `cell_2km` block are not independent. No eligible shoreline-cell cohort is established in the Phase 1 metadata.
- **Outcome:** the frozen `p5_edge_loss_v1` card target is the **2010–2015 annual marsh-edge loss rate (m/yr per 100 m cell)**. This target interval spans years before and after the 2014-03-22 incident; it is not a post-spill-only response measure. The unresolved issue is temporal/feature alignment when transferring this frozen target and its 2010 feature vintages to the post-2014 spill context—not an undefined card target. **That alignment, absent rights clearance, and absent qualified shoreline cohort each independently stop scoring under current conditions.** No replacement target or time window may be selected after outcomes are accessed.
- **Model inputs:** only the frozen 2010 feature vintages, if independently verified and rights-cleared, are eligible; no post-spill feature is permitted. The 2012 NAIP candidate is not verified in the reviewed metadata and cannot be treated as available coverage. The verified NAIP item dated 2014-10-14 is post-spill and cannot be a pre-spill feature or establish pre-spill baseline coverage. The 2014-03-21 Landsat item is calendar-date eligible only, but is not acquired or coverage-verified; the 2014-03-29 Landsat item is post-spill. Do not infer any 2010/2012/2014 baseline coverage from item dates or model-card year labels.
- **Temporal alignment:** the frozen target interval remains 2010–2015; the frozen feature vintage remains 2010. The Phase 1 design does not establish shoreline-cell coverage or an independent post-2014 target for this spill. Do not redefine the target as a different post-event horizon. No target score is allowed until transfer alignment and all cohort, feature, and rights gates are resolved before outcome access.

## Eligibility, exclusions, and comparison

Admit a segment only if source rights are cleared; segment identity and observation dates are documented; the target is measured with the same stated method/unit; exposure/reference status is supported independently of outcome; and all model inputs meet the pre-spill cutoff. Exclude safety-zone polygons used as shoreline, approximate-point-only matches, undocumented exposure assignments, segments with changed or unmatchable identifiers, incompatible shoreline definitions, post-spill features, and any record whose target or feature year cannot be reconciled. Record each exclusion and its reason before any scoring.

If all gates are later approved and the protocol is frozen, compare the unchanged `p5_edge_loss_v1` model against exactly these prespecified comparators: **Rule A = 0 m/yr** and **Rule B = 2.193 m/yr**. Rule B is a user-specified transfer benchmark, not presumed equivalent to NAIP vegetated-edge loss. If estimand compatibility between Rule B and the frozen 2010–2015 card target is not established before outcomes are accessed, do not score Rule B. It must not be replaced by a newly chosen baseline. Do not refit, recalibrate, or substitute another model or baseline. Use the same eligible 100 m cells and the card's 2010–2015 target for all eligible comparisons; report MAE, RMSE, mean signed error, and R² only where defined, in m/yr. No TXY outcome may enter model or baseline fitting. The unresolved transfer alignment and absent qualified cohort currently prohibit all scoring.

If exposure labels and cell membership are independently established before outcome access, also report a **descriptive oiled-versus-unoiled edge-loss contrast** at the cell level, with errors/uncertainty clustered by `cell_2km`. This is descriptive only: do not interpret it as a causal oil effect, treatment effect, or estimate of cleanup impact. If reliable exposure labels or `cell_2km` identifiers are unavailable, omit the contrast and report the gate failure. Record cleanup status for each segment/reach as documented, not documented, or unknown, with source and timing relative to the target observation. Do not adjust using post-spill information or stratify after seeing outcomes.

## Aggregation, independence, metrics, and uncertainty

Report errors per eligible 100 m cell first, then unweighted median and mean; do not pool transects as independent observations. Spatially adjacent cells within a `cell_2km` block are dependent. For model/comparator uncertainty, resample or estimate errors by whole `cell_2km` blocks, retaining every eligible 100 m cell within the selected block. The incident is one event, so cells do not create independent spill events and cannot support event-level generalisation. Do not claim a metric for a failed or empty cohort.

Quantify uncertainty by resampling whole `cell_2km` blocks, not individual 100 m cells; report the number of independent `cell_2km` clusters and nested 100 m cells, plus percentile 95% intervals. If fewer than 10 independent `cell_2km` clusters remain, label intervals unstable and summaries descriptive only; no significance test or promotion decision follows. Missing outcome or feature values are not imputed. Report eligible counts, attrition reasons, and complete-case coverage. If an outcome is missing or the frozen model cannot produce a prediction from eligible pre-spill features, that unit is unscored; no replacement unit is selected.

## Stop rules and claim boundary

**Current disposition: stop; no outcome access or scoring.** The target/feature-year mismatch is unresolved, rights are not cleared, and no qualified shoreline cohort is established. After audit approval and a valid `protocol_freeze.txt` record, scoring may be considered only if every gate in this document is met before outcomes are opened. No post hoc expansion of footprint, horizon, features, controls, or endpoint is permitted. Even if all gates pass, this is a single-incident, observational, cleanup-confounded external case study; the oiled-versus-unoiled contrast is non-causal and cannot establish a causal oil effect, treatment efficacy, general performance across spills, or operational validation. The production model card and status remain unchanged.

## Phase 1 access disclosure

The following access events are disclosed; no values from the surfaced material are reproduced or used to set this protocol:

- A targeted search of the existing frozen `EXTERNAL_RETREAT_PROTOCOL.md` surfaced its historical Results section while prior rules were being checked.
- During Phase 0, the orchestrator read the requested pre-existing `models/p5_edge_loss_v1.json`, `models/pah_decline_v1.json`, and `models/pah_hgbr_l1_mono_v1.json`; these cards include historical model/validation summary fields. They are not new TXY or chemistry candidate outcomes and must not be used to adjust cohort selection or thresholds. No historical values are repeated here.
- The geo Phase 1 agent reported opening `docs/P1_PRESPILL_CHECK_PLAN.md`, which contains outcome material for an unrelated cohort.
- The chemistry Phase 1 agent reported seeing unrelated result-summary material in existing `docs/DATA_ACQUISITION.md`, research notes, and selected source-catalogue descriptions.
- The beach Phase 1 agent reported exposure to Brazil summaries, an EVOS aggregate summary, and Galeta-derived result material in existing documents/search excerpts.

The Phase 1 reports state that target sample rows/new cohort outcomes were not scored. This disclosure does not imply perfect global blinding. The TXY target measurements were not scored for this protocol; unrelated surfaced results are not qualification evidence.
