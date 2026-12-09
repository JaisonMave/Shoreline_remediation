# V8 scientific findings

Branch `model_v6.3`, 9 December 2026. Findings of the V6.3 to V8 programme, each with the file that holds it.
Findings are classed as **positive** (a capability shown within scope), **negative** (a pre-specified test failed)
or **structural** (an audit result about evidence or scope). Agent work, not independent human review.

## Structural findings

1. **Scope labels were too generous in four places** (F1, F1b, F1c, F1d). PAH half-life, vegetation curve, mangrove
   damage and beach persistence values were shown as "in range" at sites their models do not describe. All are now
   labelled extrapolations; values are unchanged. (`docs/V6_3_FOUNDATION_AUDIT.md`)
2. **Treatment evidence is much less independent than its row count suggests.** 1,824 rows reduce to one study, one
   site and one spill per salt-marsh cell. The seven EVOS hot-water citations are one programme. The frozen
   feasibility gates give M3 = 0 and M4 = 0, byte-identical to V6.2. (`docs/V6_3_TREATMENT_EVIDENCE_AUDIT.md`,
   `docs/V6_5_TREATMENT_RESPONSE_REPORT.md`)
3. **Feature leakage risks found:**
   - Map-point `pre_rate` outside Louisiana covers 2014–2021, so it is not pre-spill.
   - Zengel wave power overlaps the outcome period. (`docs/V6_3_FEATURE_DICTIONARY.md`)
4. **HQ-1.0 failed for definitional reasons:**
   - The NWI base rate is lenient (0.78).
   - Seasonal water confounds the labels.
   - References are undated.
   HQ-1.1 is frozen but needs human labels. (`docs/V6_3_HQ_1_1_PROTOCOL.md`)
5. **Regional coverage of the validated retreat model:** of 45,404 mapped Louisiana edge cells, 12,696 are validated
   in scope, 11,051 are extrapolations (labelled) and 21,657 abstain. Of the abstentions:
   - 7,729 lack inputs.
   - 6,084 have habitat not established.
   - The rest are outside the model domain (not an edge in 2010, or the river delta).
   (`results/v7_5_batch/`, `results/v7_5_priorities/`)
6. **Grand Bay** lies inside the DWH PAH station area, so the PAH model is in scope there, while edge loss is an
   extrapolation. (`docs/V7_0_MILESTONE_REPORT.md`)

## Negative findings (pre-specified gates failed)

7. **Hierarchical and oiling-term retreat models do not beat `edge_loss_v1` in unseen basins.** MAE was +0.010 to
   +0.013 m/yr worse. The oiling term removes heavy-cell bias but raises heavy-cell error. (E-V64-2a)
8. **No vegetation recovery curve transfers between studies.** Under heavy oiling every curve family is worse than a
   constant. (E-V64-5a)
9. **No evidence for a separate slow PAH pool** over 0.97–3.64 years: the two-pool model is +0.006 worse. (E-V64-4a)
10. **Endpoint coupling stays unsupported.** The only matched data were already used by the failed Phase C test, and
    no new matched data exist. (`docs/V8_MODEL_CONSOLIDATION.md`)

## Positive findings (inside validated scope, unchanged from V6.2)

11. `edge_loss_v1` beats no-predictor retreat in held-out Louisiana basins (MAE 1.296 vs 1.416 m/yr).
12. `pah_decline_v1` beats no change on held-out DWH stations (ln-MAE 0.592 vs 0.631), with 90% interval coverage 0.89.

## Monitoring (descriptive)

13. See `docs/V7_5_MILESTONE_REPORT.md` for the Landsat 2014–2024 pilot (E-V75-3a): per-cell water fraction and NDVI,
    with pixel and clear-scene support. It is descriptive only.

## Software finding

14. The V6.2 out-of-memory kill (exit 137) is not a property of the test suite. A single-process run peaks at 850 MB
    and passes 2,232 tests with 0 failures.
