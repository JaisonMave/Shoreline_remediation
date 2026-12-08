# External chemistry benchmark protocol

**Protocol ID / version:** CHEM-1.1  
**Date:** 2026-12-07

**FROZEN: CHEM-1.1, 2026-12-07.** The user accepted the orchestrator's direct protocol audit as the review gate. This version supersedes CHEM-1.0 and clarifies the post-freeze DIVER metadata-only cohort gates. It was revised before any outcome rows or values were accessed. The whole-file SHA-256 (UTF-8, CRLF normalized to LF) is recorded in `results/external_chem_v1/protocol_freeze.txt`. Outcome access and analysis are permitted only where this protocol's gates explicitly allow them. GRIIDC remains pending license/dictionary gates; EDI remains pending; DIVER may proceed only through its prescribed post-freeze metadata-only qualification. Production model cards and statuses remain unchanged.

## Status and gates

| Candidate | Phase 1 disposition | Draft role and gate |
|---|---|---|
| GRIIDC `Y1.x114.000:0003` | Metadata-qualified for design/parameter-family fit; no dictionary, clear reuse license, package inspection, or unit-basis confirmation. | **Mechanistic benchmark candidate only.** No outcome access until audit approval and protocol freeze; no data use or numerical benchmark until license/terms, dictionary, analyte identities, basis, trial/mesocosm IDs, and repeat structure are confirmed. It is not presently a frozen-model test. |
| EDI `edi.2258.1` | Pending; package and EML blocked, no dictionary/license. Summary describes a freshwater enclosure study. User-provided ZIP not present. | Pending; do not use or classify as a model test. A future freshwater mechanistic comparator would be a distinct scope, not salt-marsh transfer. |
| EDI `edi.2024.1` | Pending; package access blocked and study scope/schema unknown. User-provided ZIP not present. | No-go until accessible package metadata, dictionary, and reuse terms establish a specific eligible design. |
| NOAA DIVER Northeast and Great Lakes ERDDAP `/info` descriptors | Descriptor metadata obtained; no observation rows requested. Broad mixed-sample schemas do not identify an eligible shoreline cohort. | After audit approval and protocol freeze, metadata-only cohort qualification may proceed before any outcome columns are opened. Then either stop if a gate fails or score only by the criteria below; no outcome-informed cohort selection. |

The source metadata notes under `data/external/griidc_al_marsh_mesocosm/` and `data/external/edi_shoreline_enclosures/`, `results/external_chem_v1/phase1_qualification.md`, and metadata-only NOAA DIVER ERDDAP `/info` descriptors inform only these gates. The DIVER descriptors are schema metadata, not observations.

## GRIIDC benchmark definition

- **Target population:** the documented Alabama `Juncus roemerianus` salt-marsh mesocosms in the six reported trials, sampled at two and ten weeks after oil exposure. It is not a field-spill population and does not represent a frozen shoreline model's external validation cohort.
- **Observation unit:** one mesocosm at one post-exposure time point. Cores are subsamples nested within a mesocosm, not independent observations. Repeated time points from a mesocosm are paired; mesocosms are nested within trial.
- **Separate mechanistic outcomes:** (1) paired PAH concentration, reported in µg/kg, analyzed analyte-by-analyte only when the dictionary confirms analyte identity and comparable mass basis; (2) paired PAH:hopane ratio, retained in its documented definition/unit without assuming a basis; and (3) paired live `Juncus` stem count, with denominator and reporting unit verified from the dictionary—do not assume a per-mesocosm denominator. These are separate descriptive outcomes, never pooled or substituted for one another. Each is eligible only after license/terms and dictionary gates are cleared. **TPH is a separate secondary endpoint in mg/kg only if the dictionary confirms its basis and comparability.** Do not sum PAHs unless the dictionary establishes a comparable analyte set and basis.
- **Other variables:** sampling time (weeks after exposure) is the time axis; initial oil dose is reported as L/m² and is an exposure descriptor, not a standardized feature until its field definition is verified. Stem count is a separate ecological endpoint, not a chemistry substitute. Month labels (July/October) are not treated as exact calendar dates.
- **Temporal contrast:** the sole within-mesocosm contrast is week 10 minus week 2 after exposure, separately for each eligible endpoint and mesocosm. No baseline-at-zero value is assumed. Do not calculate a decay rate or half-life from these two post-exposure measurements.

## Comparisons and benchmark metrics

These GRIIDC endpoints are descriptive mechanistic outcomes, not a direct validation of `pah_decline_v1`. Keep frozen `pah_decline_v1` off the GRIIDC direct-validation path unless a metadata-only compatibility audit, completed before outcome access, establishes matching analyte identity, temporal target, dose definition, units, and measurement basis. If any compatibility element is unresolved, no prediction or comparison using `pah_decline_v1` is allowed. No other mechanistic model is designated here; no mechanistic-model performance score is authorized.

After audit approval, protocol freeze, license clearance, and dictionary confirmation, report each paired difference separately in its verified unit: PAH concentration in µg/kg per analyte; PAH:hopane ratio in its documented definition/unit; stem count with the dictionary-confirmed denominator and reporting unit; and TPH as a separate secondary endpoint in mg/kg only if its basis is verified. Summarize within-mesocosm paired changes, then equal-weight trial summaries; do not pool endpoints or analytes. Any future model comparison must be explicitly permitted by the compatibility gate and frozen before outcomes are opened; no fitting, tuning, or calibration on held-out trials.

## Clustering, missingness, uncertainty, and exclusions

Trial is the outer independent cluster; mesocosm is the measurement unit; core/sample is nested subsampling. Use leave-one-trial-out evaluation only if a fixed model is ultimately eligible, fitting or calibration exclusively on the other trials. With six trials, estimates are small-sample and descriptive. Report per-trial metrics and the equal-trial mean; do not let trials with more mesocosms dominate. For uncertainty, bootstrap whole trials, report percentile 95% intervals, and explicitly flag that six clusters yield unstable intervals. No core-level bootstrap or standard error treating cores as independent is allowed.

Exclude records with unverified analyte identity, units or mass basis; unverified stem-count denominator/unit; unmatched week-2/week-10 mesocosms; absent trial identifiers; ambiguous composite/depth basis; incompatible methods; missing endpoint; or unresolved rights. TPH is excluded unless the dictionary confirms its basis. No primary imputation. Give counts at each gate and attrition reason. Keep nondetects/qualifiers as censored or qualified records only if the dictionary specifies an auditable treatment; otherwise exclude from the primary endpoint and tabulate separately. No conversion between dry and wet basis without a documented conversion measurement.

## EDI and DIVER stop rules

EDI records remain pending until packages are available without bypassing access controls, dictionaries and licenses are explicit, and the pre-outcome design is identifiable. EDI freshwater observations, if ever cleared, cannot be pooled with GRIIDC salt-marsh mesocosms and cannot establish salt-marsh or field-spill transfer. `edi.2024.1` remains unclassified absent identified scope.

DIVER Northeast and Great Lakes remain pending. After audit approval and protocol freeze, metadata-only qualification may inspect descriptors/schema, not outcome columns, to determine whether there are eligible shoreline sediment/soil records with relevant oil-exposure context, repeated station/time observations, compatible analyte/matrix/depth/basis, and permissible use. If any gate fails or remains ambiguous, stop before opening outcome columns. If all gates pass, open only the eligible outcome columns and score the unchanged frozen `pah_decline_v1` strictly against its own frozen target, horizon, feature and unit definitions; require exact analyte, time, dose, and unit/basis compatibility, otherwise stop. Report MAE, RMSE, signed bias, and R² when defined in the target's native units, against a no-change persistence baseline using the last eligible observation. Treat station as the independent unit, keep all observations from a station together, and calculate uncertainty by station-cluster resampling. Do not harmonize or choose cohorts after viewing outcomes. Phase 1 requested no data rows.

Stop before outcome access if audit approval or protocol freeze is absent; if GRIIDC license/terms, dictionary, analyte/basis definitions, trial identifiers, or paired mesocosm structure cannot be verified; or if DIVER metadata-only eligibility gates fail. After gates pass, stop GRIIDC summaries if fewer than four trials provide paired records for an endpoint; do not substitute another endpoint. No result-based change to endpoint, threshold, analyte selection, inclusion rule, cohort, or model is allowed. No conclusion about field shoreline remediation, causal oil effects, or production model performance is supported by the GRIIDC mechanistic outcomes.

## Phase 1 access disclosure

The following access events are disclosed; no surfaced values are repeated or used to set criteria:

- A targeted search of the existing frozen `EXTERNAL_RETREAT_PROTOCOL.md` surfaced its historical Results section while prior rules were being checked.
- During Phase 0, the orchestrator read the requested pre-existing `models/p5_edge_loss_v1.json`, `models/pah_decline_v1.json`, and `models/pah_hgbr_l1_mono_v1.json`; these cards include historical model/validation summary fields. They are not new TXY or chemistry candidate outcomes and must not be used to adjust cohort selection or thresholds. No historical values are repeated here.
- The geo Phase 1 agent reported opening `docs/P1_PRESPILL_CHECK_PLAN.md`, which contains outcome material for an unrelated cohort.
- The chemistry Phase 1 agent reported that existing `docs/DATA_ACQUISITION.md`, `research_notes/Public data for shoreline transfer/chemistry.md`, and selected source-catalogue descriptions contained unrelated result summaries.
- The beach Phase 1 agent reported exposure to Brazil summaries, an EVOS aggregate summary, and Galeta-derived result material in existing documents/search excerpts.

The Phase 1 reports state that target sample rows/new cohort outcomes were not scored. These events preclude claiming perfect global blinding, but they do not qualify any dataset or permit use of surfaced results. No chemistry candidate outcome rows were scored for this protocol.
