# External beach and mangrove protocol

**Protocol ID / version:** BEACH-MANGROVE-2.0  
**Date:** 2026-12-07

**FROZEN: BEACH-MANGROVE-2.0, 2026-12-07.** This is a non-blinded, exploratory protocol. It does not amend or reopen BEACH-MANGROVE-1.0, and it does not admit EVOS, Brazil, or Galeta for confirmatory scoring. V2 outcome access is permitted only for the 2015 EVOS survey files specified below and only after this file's hash is recorded in `results/external_beach_v2_exploratory/protocol_freeze.txt`.

## Scope and allowed files

- **Dataset:** the five 2015 EVOS lingering-oil survey CSVs listed in `results/external_beach_v2_exploratory/metadata_qualification.md`: chain of custody, gravimetric data, oil composition, site information, and survey data.
- **Excluded:** `data/external/evos_lingering_oil/synthesis_2015_2025/EVOS_2026_Lingering_Oil_Status.csv`, all other years/cohorts, and all Brazil and Galeta records. Do not use any synthesis, status summary, or previously surfaced result to select rows, thresholds, or interpretations.
- **Purpose:** exploratory descriptions of the 2015 survey only. No frozen-model validation, predictive score, hypothesis test, causal estimate, or production-model decision is authorized.
- **Blinding:** the track is explicitly non-blinded due to the pre-registration exposure documented in V1. Do not claim independent confirmation or pristine blinding.

## Data definitions and joins

Read the 2015 data rows only after freeze. Before calculating summaries, document row counts, duplicate keys, missingness, field coding, qualifiers, and join cardinality for each file. Validate sample/pit/site relationships using `SIN` and other identifiers only when the observed key structure and source documentation establish the mapping. Do not force many-to-many joins or silently drop duplicates.

Use surface/subsurface classes, oil-presence definitions, gravimetric fractions, TPAH units/basis, shore-type categories, armoring, or platform-retention warning categories only if the 2015 source documentation or code lists explicitly define them. Do not infer surface/subsurface status from depth alone; do not interpret a blank, non-detect, or below-detection value as zero or absence without a documented rule. Do not infer armoring from the field `Shore type prone to persistent oil`. Do not invent a platform-warning crosswalk.

If definitions, rights, units, or joins remain unresolved, report the affected analysis as not estimable and show the metadata gate that failed. Do not substitute proxies. Retain the source's native unit and basis; do not harmonize or aggregate incompatible measurements.

## Descriptive outputs

For each analysis that passes its documented-definition and join gates, report eligible n, missing n, excluded n by reason, unique sites, and the number of repeated samples/pits. Use descriptive counts and distributions only:

1. Surface/subsurface oil occurrence, only if both depth class and oil-occurrence definitions are explicit.
2. Gravimetric oil and TPAH distributions by documented shore type, only if units/basis and joins are explicit; report them as separate outcomes.
3. Armoring and platform-retention warning descriptions only if explicit fields and an attributable codebook mapping are present.

Show medians, interquartile ranges, and observed ranges where the measurement scale supports them. Do not run significance tests, pool unlike endpoints, calculate a recovery/decay rate, or infer a causal relationship.

## Stops, rights, and claim boundary

The Phase 1 metadata note reports no license statement for the source. Do not redistribute raw records. If use terms cannot be verified from the 2015 source documentation, keep outputs internal and report the rights limitation; do not publish or transmit row-level material. Stop any analysis whose field definitions or joins cannot be audited. No outcome-informed thresholding, row selection, or cohort substitution is allowed.

All findings are exploratory descriptions of the 2015 EVOS survey only. They do not establish beach persistence, causal effects, mangrove response, model performance, or transferability. Production model cards and V1 statuses remain unchanged.

## Pre-freeze access disclosure

The pre-freeze qualification read only the five 2015 CSV headers and safe local metadata. It did not open 2015 data rows or the 2026 draft synthesis file. V1 documents disclose prior result-bearing exposure; that contamination is preserved and this V2 track remains non-blinded.
