# V6.2 future work

These items are ordered by scientific value per unit of effort. None of them is authorised yet; each needs an owner
decision or a new data source. See [V6_2_SCIENTIFIC_LIMITATIONS.md](./V6_2_SCIENTIFIC_LIMITATIONS.md) for why each
one matters.

## Owner decisions that unblock work

| Id | Decision | Unblocks |
| --- | --- | --- |
| D3 | Label the `pah_decline_v1` reference row as an extrapolation outside DWH context | Fix of F1, the highest-severity open defect. This is a `run_decision()` output change |
| D1, D2 | External map-point inventory, and whether the map shows only habitat-confirmed locations | Better habitat reliability outside Grand Bay |
| D6 | Send the CWV-1.0 Q1–Q7 and Massachusetts metadata requests | A possible second treatment site (CWV) |
| D7 | Remove unused UI functions (F15) | Smaller code surface |
| D8 | Release target, PR and tag | Publishing this research release |

## Science

1. **Texas Tier 2 blind test** of `edge_loss_v1` and HT-1.0 on post-2018 imagery, under the frozen HT-1.0 protocol.
   This is the only clean test of Texas transfer left. It needs owner approval to spend the data.
2. **Treatment evidence:**
   - Ingest OR&R 42, which needs a georeferencing protocol frozen first.
   - Seek multi-site treated-vs-untreated data until M3 (≥ 5 independent studies) or M4 (≥ 3 sites) of the frozen
     feasibility protocol is met.
   - Until then, no treatment-effect model.
3. **HQ-1.1 habitat qualification:**
   - Add an independent second labeller (human) for the visual reference.
   - Retrieve NOAA C-CAP (R3).
   - Rescore Texas and Louisiana cells.
   - Freeze a new protocol before any label is read.
4. **Regional retreat models:** robust regression, spline GAM and hierarchical candidates are pre-specified in
   [V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md](./V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md). They become justified only with more
   independent basins or regions; three Louisiana basins are too few.
5. **PAH transfer:** a compatible independent dataset is needed before `pah_hgbr_l1_mono_v1` can be tested off DWH.
   EVTHD and Refugio stay closed.

## Software

1. Run the Evidence Assessment pipeline only on demand in the Studio quick view (F2).
2. Add an "as recorded" qualifier to habitat pills on cells that HQ-1.0 did not rescore (Texas, Louisiana).
3. Add a per-option expander for the Advisor evidence table on mobile.
4. Make `scripts/build_habitat_evidence_v6_2.py` portable: it uses Unix-only `fcntl` for a download lock. It is an
   analysis script, not a runtime one.
5. Merge the duplicate helpers named in F14 (the HT formula and `conformal_offsets`).
6. Run a human accessibility review with a screen reader. V6.2 checked contrast and text labels only.
