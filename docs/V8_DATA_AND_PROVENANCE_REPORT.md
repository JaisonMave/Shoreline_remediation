# V8 data and provenance report

Branch `model_v6.3`, 9 December 2026. The data register is `docs/autonomous/DATA_REGISTER.csv`; the inventory
inherited from V6.2 is `docs/V6_2_DATA_AND_MODEL_INVENTORY.md`. No observational dataset in the repository was
changed by this programme (`scripts/autonomous_guard.py protected`: PASS at every commit).

## Datasets considered in V6.3 to V8

| Id | Dataset | Licence | Decision | Reason |
| --- | --- | --- | --- | --- |
| D-V62-ZENGEL2021 | Zengel 2021 planting data (GRIIDC) | CC0 | Kept (from V6.2) | One site; descriptive only |
| D-V62-ORR42 | NOAA OR&R 42 report | CC0 | Acquired, not ingested | Secondary report; treatment zones not georeferenced in the repository |
| D-V63-BELAND2026 | Beland et al. 2026 data and code (oiling, wave energy) | CC-BY-4.0 | Candidate, not used | Independent measurement team but the same DWH geography; would not test transfer |
| D-V63-EVOS-ADEC | EVOS ADEC beach-walk and bioremediation tests | none stated | Rejected | Deposits hold descriptive metadata only, no research data; same spill as the existing EVOS rows |
| D-V64-STECROIX | Ste. Croix freshwater wetland experimental spill (revisited) | CC-BY-4.0 | Rejected | Freshwater wetland (habitat mismatch); n-alkanes only, no PAH detected |
| D-V64-BIOS | Baffin Island Oil Spill revisited | CC-BY-4.0 | Rejected | Arctic beach backshore (habitat mismatch); 12.7 GB exceeds the resource policy |
| D-V75-BATCH | Batch applicability of 45,404 Louisiana cells | derived | Added (`results/v7_5_batch/`) | Applicability only; no predictions |
| D-V75-LANDSAT | Landsat 8/9 Collection 2 Level-2 via Microsoft Planetary Computer | public (USGS) | Used (E-V75-3a) | Descriptive monitoring pilot, 6 blocks |

## Provenance of the treatment evidence (V6.3-5/6)

The table has 1,824 rows (sha256 `1600ea88…` verified):

| Provenance class | Rows |
| --- | --- |
| Original | 1,047 |
| Derived | 594 |
| AI-extracted | 100 |
| Study summaries | 83 |

A 318-row human-review package exists. No human row-level verification has been done. The independence audit found:
- Salt-marsh cells rest on 1 study, 1 site and 1 spill.
- The seven EVOS hot-water citations are one programme.

## Protected and closed

The following remain unopened or closed (`docs/autonomous/PROTECTED_ASSETS.md`):
- Texas post-2018 imagery and outcomes.
- HT-1.0.
- CWV-1.0 (NO-GO).
- EVTHD and Refugio PAH tracks.
- HQ-1.0 evaluation labels (spent).
- Frozen PAH candidates.
- The treatment feasibility protocol (digest `4b9a78cb…`).

No item was opened to fit or score.

## Derived outputs added (new versioned paths only)

| Path | Content | Integrity record |
| --- | --- | --- |
| `results/v6_3/treatment_audit/` | Count check, independence, provenance, review package | files in folder |
| `results/v6_3_hq11/` | HQ-1.1 protocol freeze record | `protocol_freeze.txt` |
| `results/v6_4_retreat/`, `results/v6_4_veg/`, `results/v6_4_pah/` | Preregistered experiment outputs | files in folder |
| `results/v6_5_treatment/` | Feasibility reproduction (byte-identical to V6.2) | `feasibility_reproduction.json` |
| `results/v7_5_batch/`, `results/v7_5_priorities/` | Batch applicability and data-gap priorities | `SHA256SUMS.txt` |
| `results/v7_5_monitoring/` | Landsat monitoring indicators | `SHA256SUMS.txt` |

## Synthetic data

None was added. No synthetic or rule-generated label was used as a field outcome.

## Private information

No personal data was added. External correspondence (custodians, data owners) was not sent by agents.
