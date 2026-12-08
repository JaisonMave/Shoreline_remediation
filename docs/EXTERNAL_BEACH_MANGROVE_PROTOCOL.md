# External beach and mangrove protocol

**Protocol ID / version:** BEACH-MANGROVE-1.0  
**Date:** 2026-12-07

**FROZEN: BEACH-MANGROVE-1.0, 2026-12-07.** The user accepted the orchestrator's direct protocol audit as the review gate. The whole-file SHA-256 (UTF-8, CRLF normalized to LF) is recorded in `results/external_beach_mangrove_v1/protocol_freeze.txt`. **NO-GO for outcome access or confirmatory scoring in this run:** EVOS, Brazil, and Galeta remain quarantined because result-bearing material was surfaced before protocol freeze. This track has no valid frozen-model validation and does not change any production model card or status.

## Status and gates

| Candidate | Phase 1 metadata disposition | Draft disposition |
|---|---|---|
| EVOS lingering-oil records, DOI `10.24431/rw1k1h`, `10.24431/rw1kaio` | Local metadata/schema notes; rights unstated; later synthesis described as draft; not qualified for analysis. | **NO-GO / quarantined** from confirmatory scoring this run because an EVOS aggregate summary was surfaced. No measurements or summary values may be used. |
| IBAMA Brazil 2019 bulletins | Provisional source lead; accessible file-level schema and explicit reuse terms not established. | **NO-GO / quarantined** from confirmatory scoring this run because Brazil summaries were surfaced before these protocol drafts were written. |
| NCEI 9400033, Bahia Las Minas/Galeta | Public catalog metadata, 1986–1991; no file-level schema and no explicit license in inspected metadata. | **NO-GO / quarantined** from confirmatory scoring this run because Galeta-derived result material was surfaced. |
| PANGAEA 964110 | CC BY 4.0 catalog record describes 2022 tar-ball/rafting-organism sampling. | **Excluded from the 2019 cohort**; it is not a 2019 candidate. It is not substituted as a control or outcome series. |

The source metadata in `data/external/evos_lingering_oil/PHASE1_metadata.md` and `data/external/brazil_2019_beaches/PHASE1_source_metadata.md`, together with `results/external_beach_mangrove_v1/phase1_qualification.md`, are the authoritative metadata inputs. They do not establish eligible outcomes, licenses for analysis, or a valid external model test.

## Target, population, unit, and variables

There is **no confirmatory target population admitted in this run**. EVOS, Brazil, and Galeta records are quarantined regardless of apparent schema fit, and PANGAEA 964110 is not a 2019 cohort. No further raw outcome records or values will be accessed, extracted, calculated, or reported. Materials already surfaced—including the disclosed Brazil summaries, EVOS aggregate summary, and Galeta-derived material—are quarantined and will not be used, repeated, or treated as evidence.

For governance clarity, the intended scientific scope is not a common pooled endpoint: beach-segment oil persistence and mangrove response are distinct outcomes and would require separate protocols and populations. Phase 1 metadata does not establish a common operational outcome definition or unit for any of the three quarantined candidates. Consequently, this protocol fixes **no numerical outcome/unit and no observation-level analysis** rather than allowing a later analyst to choose an endpoint after seeing results.

## Eligibility, exclusion, comparisons, and analysis disposition

All records and summaries from EVOS, Brazil, and Galeta are excluded from confirmatory and exploratory scoring in this run. Exclusion applies to raw observations, derived values, published/local summaries, candidate selection, threshold setting, model fitting, tuning, validation, and interpretation. Do not use an exposed cohort as a baseline, calibration set, reference group, or source for a prior. No comparison, baseline, aggregation, or performance metric is computed for this quarantined track.

PANGAEA 964110 is excluded from a 2019 Brazil cohort by its metadata-described 2022 collection and different sampling target. Its open-license label does not override cohort mismatch. No candidate can be reclassified by inspecting outcomes. No transfer or external-validation claim is permitted.

## Independence, missingness, uncertainty, and stopping

Because the cohorts are quarantined, there are no admitted independent units, missingness denominators, uncertainty estimates, or attrition counts to calculate. Do not report a null result as evidence of no effect or no model skill. Stop without analysis. This no-go is final for the current run; any future consideration requires a separately authorized protocol created before accessing any new outcome material, independent resolution of rights/schema gates, and a contamination assessment. It must not retroactively unquarantine this run.

## Claim boundary and production status

The Phase 1 metadata establishes only source descriptions, access/licensing caveats, and the quarantine decision. It does not establish beach persistence, recovery, mangrove response, causal effects, model performance, or transferability. No frozen-model validation is claimed. Production model cards and statuses remain unchanged.

## Phase 1 access disclosure

The following events are disclosed neutrally; no surfaced result values are cited, repeated, or used to set eligibility, thresholds, or interpretation:

- A targeted search of the existing frozen `EXTERNAL_RETREAT_PROTOCOL.md` surfaced its historical Results section while prior rules were being checked.
- During Phase 0, the orchestrator read the requested pre-existing `models/p5_edge_loss_v1.json`, `models/pah_decline_v1.json`, and `models/pah_hgbr_l1_mono_v1.json`; these cards include historical model/validation summary fields. They are not new TXY or chemistry candidate outcomes and must not be used to adjust cohort selection or thresholds. No historical values are repeated here.
- The geo Phase 1 agent reported opening `docs/P1_PRESPILL_CHECK_PLAN.md`, which contains outcome material for an unrelated cohort.
- The chemistry Phase 1 agent reported exposure to unrelated result-summary material in existing `docs/DATA_ACQUISITION.md`, research notes, and selected source-catalogue descriptions.
- The beach Phase 1 agent reported that result-bearing content in existing `docs/INTERNATIONAL_VALIDATION_PROTOCOL.md` and `docs/GALETA_MANGROVE_DESCRIPTION.md` was opened; `docs/DATA_ACQUISITION.md` was also opened. Brazil summaries appeared in search excerpts, an EVOS aggregate status summary appeared in an ISO metadata abstract, and Galeta-derived result material was surfaced.

The Phase 1 reports state that target sample rows/new cohort outcomes were not scored. That fact is distinct from the access events above and does not support a claim of perfect global blinding. The affected EVOS, Brazil, and Galeta cohorts remain quarantined as required.
