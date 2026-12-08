# External chemistry benchmark protocol

**Protocol ID / version:** CHEM-2.0  
**Date:** 2026-12-07

**FROZEN: CHEM-2.0, 2026-12-07.** This V2 protocol is separate from and does not amend frozen CHEM-1.1. No V2 chemistry concentration values have been accessed or analyzed. The V2 dispositions below are final for this run unless a stated pending gate is later cleared under a new protocol.

## Candidate dispositions

| Candidate | V2 disposition | Rationale |
|---|---|---|
| GRIIDC `Y1.x114.000:0003` | **Quarantined; no outcome access.** | The downloaded archive is 25,153 bytes and SHA-256 `a2d62a849c8b6e381e544342542e81d7c09a9b315101882c04d05f8fe58ce359`, rather than the descriptor's 25,105 bytes and `5e7ab74d1c35efeffca2b8bf80869f7c29f488a7a5a1ee65e69ef50482c0db2b`. The archive was not opened, extracted, or re-downloaded. Rights terms and dictionary gates are also unresolved. |
| Local EVTHD Gulf of Alaska records | **Metadata-qualified only; excluded from the frozen-model score.** | 100 provisional repeated station groups meet the recorded metadata funnel, but the station key is inferred, depth does not establish a consistent sediment-core interval, and no verified frozen-model oiling-class mapping exists. The requested log-time slope equation is not the frozen `pah_decline_v1` model, which uses linear elapsed time and class-specific `k_per_year`. No substitute model, refit, or post hoc class mapping is permitted. |
| EDI `edi.2258.1` and `edi.2024.1` | **Pending; no analysis.** | The required user-provided package is absent from `data/raw/manual_drop/`; scope, dictionary, and terms are not verified. |
| Piles Creek | **Scope-gated exclusion; no re-query or score.** | Homogenized 0-10 to 0-20 cm cores do not support the frozen model's 0-2 cm target. The prior DIVER incident remains disclosed in V1 and is not changed by this protocol. |
| NOAA DIVER | **No V2 query or score.** | No new DIVER observations are requested under this protocol. Preserve the prior V1 incident record and do not use DIVER results. |

## Analysis authorization and claim boundary

No concentration rows or values are authorized for the V2 chemistry track. The only permitted work for this run is preservation of the metadata qualification, checksum quarantine, compatibility findings, and pending/exclusion statuses stated above. Do not open GRIIDC, EVTHD, EDI, or Piles Creek outcome values; do not calculate slopes, concentration summaries, model metrics, or comparisons. A future change requires a separately authorized versioned protocol written and hashed before any new outcome access.

The 100 EVTHD groups are provisional metadata groupings, not proof of independent stations or a consistent depth horizon. Their count does not establish a valid frozen-model test. No result or status here changes production model cards or model status.

## Pre-freeze access disclosure

GRIIDC metadata and the mismatched archive checksum were recorded without opening the archive. EVTHD source manifests, sample metadata, dictionaries, and CSV headers were inspected; PAH and aromatic-alkane files were read header-only, with no concentration rows or values. EDI remains pending because the manual drop is absent. No Piles Creek re-query or new DIVER query was made. These facts are recorded in `results/external_chem_v2/phase2_qualification.md`.
