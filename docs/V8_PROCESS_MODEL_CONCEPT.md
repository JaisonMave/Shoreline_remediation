# V8.0-1: conceptual process model of oiled-shoreline recovery

Branch `model_v6.3`, 9 December 2026. Package V80-1 of `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work, not independent
human review.

The diagram links contamination, vegetation, sediment stability, erosion, transport, treatment and natural recovery.
Each link is labelled with how much the repository supports it. Sources are limited to records and results in this
repository: literature effect rows in `data/knowledge/literature_effects.csv` (by `effect_id`, all `status = Proposed`,
i.e. AI-extracted or transcribed and not human-verified) and committed analyses. No citation was added from memory.

Labels:

- **M-val** — mechanism with a validated model in this repository (inside its stated scope only).
- **M-emp** — mechanism supported by repository data or analyses, not by a validated model.
- **H-lit** — hypothesis: reported in literature records here, but not reproduced or quantified transferably in this
  repository.
- **H** — hypothesis with no record in the repository.

```
 oil stranding ──(1)──> soil PAH ──(2)──> PAH decline (natural attenuation)
      │                    │  ▲
      │                    │  └──(8)── burial / dilution
      │                   (7) transport of oiled sediment ◄──(6)── edge erosion
     (3)                                                       ▲   ▲
      ▼                                                       (5) (4)
 vegetation stress ──(4a)──> root / belowground loss ──(4b)──> sediment stability
      │                                                           ▲
      └──(9) recovery of cover ◄── planting (11), treatment (10) ─┘ (12) harm
 hydrodynamic exposure (fetch, open water) ──(5)──> edge erosion
```

## Links

| # | Link | Label | Repository support | What it does **not** show |
| --- | --- | --- | --- | --- |
| 1 | Oiling class → soil PAH (0–2 cm) | M-emp | 200 DWH stations, PAH sums by oiling class (`results/pah_decline/by_oiling_class.csv`) | Concentration only; no mass (no volume, bulk density or support) |
| 2 | Soil PAH declines over time | M-val | `pah_decline_v1`: first-order decline per oiling class, validated within DWH station scope. Two-pool alternative NO-GO (E-V64-4a, +0.006 MAE) | Other spills, depths or analytes (TPH ≠ PAH) |
| 3 | Oiling → vegetation cover loss | M-emp | `veg_recovery_v1` (experimental): 37 study-year-zone units from 9 DWH studies, oiled vs reference | A transferable recovery trajectory: E-V64-5a found none (heavy oiling: every curve worse than constant) |
| 4a | Vegetation death → root / belowground loss | H | No root or belowground data in the repository | — |
| 4b | Root loss → lower sediment stability | H | No soil-strength data in the repository | — |
| 4 | Heavy oiling → faster edge erosion | H-lit | E001–E020 report oiled-minus-reference retreat differences for DWH marshes from −0.13 m/yr (E012) to +2.6 m/yr (E015); several are not significant (E002 p = 0.36, E018 p = 0.31), E001 reports no difference after October 2011, and the E017 authors do not attribute their difference to oil. In this repository, adding SCAT oiling to the edge-loss model over-corrects heavy cells in held-out basins (E-V64-2a NO-GO) | A transferable oiling effect on retreat |
| 5 | Hydrodynamic exposure (fetch, surrounding open water) → edge erosion | M-val | `edge_loss_v1`, validated by leave-one-basin-out in three Louisiana basins; fails outside them (Texas TXY-3.0 worse than no change) | Other regions; storms and wind/wave fields are not inputs (feature audit gaps, V6.3-4) |
| 6–7 | Edge erosion exports oiled sediment and PAH | H | `process_model_v3` erosion-export term (opt-in) did not beat the empirical decline curve: F5 v3 gate FAIL (0.7925 vs 0.7635); Phase C coupling gate FAIL (`docs/V6_ML_AND_PROCESS_FINDINGS.md`) | That erosion measurably changes station PAH |
| 8 | Burial / dilution lowers surface PAH | H | Burial-dilution term in `process_model_v3`, not promoted (same gate) | — |
| 9 | Vegetation cover recovers naturally (reference) | M-emp | Oiled/reference contrasts in the 37 DWH units; natural recovery is the reference option in the engine | Recovery time at a site (no validated curve) |
| 10 | Treatment → oil removal or vegetation change | H-lit | Marsh records A001–A016, B035–B051 and C016–C040 (cutting, flushing, sorbents, washing agents, bioremediation, burning). Most are confounded, have no untreated oiled control, or are abstract-only (see their `notes`). V6.5 frozen feasibility: M3 = 0 and M4 = 0, so no effect estimate qualifies | Any treatment effect size for a new site |
| 11 | Planting → vegetation cover | H-lit | A006–A008, A016 and Zengel 2021 planting data (one site, Bay Jimmy) | Transfer beyond one site |
| 12 | Aggressive treatment → harm (secondary damage) | H-lit | Rocky/cobble EVOS hot-water washing records B001–B024 (one programme: AD-noted as not independent); marsh: mechanical removal delays recovery (A014, A015); burning harms plants when soil heats (C029, C030, abstract-only) | Harm magnitudes for a new site |

## Consequences for V8 integration

- Only links 2 and 5 carry validated numbers, each inside its own scope. Link 1 supports inputs to link 2.
- Cross-endpoint coupling (links 4, 6–7, 8) is not supported by repository data. The Phase C and F5 v3 gates failed, so
  the endpoints stay independent (V80-5).
- Treatment links (10–12) stay evidence-screening and harm warnings. They do not become multipliers on a forecast.
- Vegetation cover is one biological indicator. It is not complete ecosystem recovery: fauna, soil function and
  belowground biomass are not modelled.
