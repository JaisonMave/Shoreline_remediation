# V7.5 milestone report: spatial and temporal intelligence

Branch `model_v6.3`, 9 December 2026. Programme: `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work, not independent human
review. Nothing in V7.5 makes or stores a new forecast.

## Packages

| Package | Status | Result | Evidence |
| --- | --- | --- | --- |
| V75-1 Spatial units | VERIFIED | Retreat on the 100 m NAIP cell; PAH at the station (no interpolation); reporting by `cell_2km` block and basin; vegetation and beach are not mapped | `docs/V7_5_SPATIAL_UNITS.md` |
| V75-2 Batch assessment | VERIFIED | All 45,404 Louisiana cells. `edge_loss_v1`: 12,696 validated in scope (exactly the fitted cells), 11,051 extrapolation, 21,657 abstain. `pah_decline_v1`: 38,953 / 367 / 6,084. Reasons kept; no predictions stored | `results/v7_5_batch/`, `tests/test_v7_5_batch.py` |
| V75-3 Monitoring | VERIFIED (descriptive) | E-V75-3a Landsat pilot (below) | `results/v7_5_monitoring/`, `tests/test_v7_5_monitoring.py` |
| V75-4 Updating | VERIFIED | `assimilation.py`: same-quantity conjugate-normal update; original forecast kept; status never upgraded. A satellite water fraction is refused as an edge-loss observation (no validated operator) | `tests/test_v7_5_assimilation.py` |
| V75-5 Priorities | VERIFIED | Per-cell action: acquire inputs 7,729; verify habitat 6,084; recheck imagery 2,476; outside the model domain 16,419; none 12,696. Blocks are listed by count (a display convention). Value of information was not computed: no validated loss function exists | `results/v7_5_priorities/` |
| V75-6 Reports | VERIFIED | This report | |

## E-V75-3a Landsat monitoring pilot (preregistered `f232865`, descriptive)

Design:
- Data: Landsat 8/9 Collection 2 Level-2 from the public Planetary Computer catalogue, April–October 2014–2024,
  cloud cover < 30%.
- Sample: six `cell_2km` blocks, the two with the most in-scope cells in each of Barataria, Breton and Terrebonne;
  534 in-scope cells.
- Clear-pixel mask: QA_PIXEL with the fill, dilated-cloud, cirrus, cloud and shadow bits unset.
- Per cell and year:
  - water fraction: the share of 30 m pixels whose annual median MNDWI > 0 (fixed threshold, assumed);
  - NDVI: the mean of the pixel medians.
- A pixel-year needs at least 3 clear scenes.

| Quantity | Value |
| --- | --- |
| Cell-years | 5,725 (440 cells with all 11 years, 39 with 10, 55 with 9; every cell has at least 6, so all 534 have a trend) |
| Pixels per cell (median) | 12 (block medians 9–12) |
| Clear scenes per pixel-year (median) | 12 overall; Terrebonne blocks 6, others 11–17 |
| Scenes returned per block-year (median) | Terrebonne 9; Barataria and Breton 22–24 |
| Acquisition time | 16:25–16:32 UTC |
| Mean water fraction, all cells | 0.489 (2014) → 0.610 (2024) |
| Per-cell Theil-Sen trend in water fraction | median 0.000 / yr, 75th percentile 0.0165, maximum 0.097 |
| Spearman ρ, water-fraction trend vs 2010-era observed edge-loss rate | 0.269 (n = 534, p = 2.7e-10). By basin: Barataria 0.277 (n = 213), Terrebonne 0.254 (163), Breton 0.132 (158, p = 0.10) |

How to read this:
- Cells that lost edge faster around 2010 tend to have gained more open water in 2014–2024, so the monitoring signal
  points the same way as the historical outcome.
- It is **not** a validation of `edge_loss_v1`: the comparison is with observed rates, not forecasts, and it was not
  a gated test.
- The rise in mean water fraction cannot be separated from tide stage, which was not controlled, or from the change
  in sensor mix after Landsat 9 started in 2021.
- With about 12 pixels per cell, water fraction moves in steps of about 0.08, so most per-cell trends are exactly
  zero.
- Terrebonne has fewer scenes per year. Its indicators rest on about half the clear observations of the other basins.
  The search returned fewer scenes there; the cause (orbit-path overlap) was not checked.
- Nothing is inferred about oil or PAH.

## Gates

- **A. Data integrity:** Landsat is public. Windows were streamed, not stored. The registers record D-V75-BATCH and
  D-V75-LANDSAT. Protected-asset guard PASS.
- **B. Software integrity:** 4 batch, 3 monitoring and 8 assimilation tests. Outputs are checksummed.
- **C. Science:** units chosen by the resolution of each model's validation data. Monitoring was preregistered and
  descriptive. Updating is refused where no observation operator exists. No value-of-information claim.
- **D. Integration:** batch and priorities use the same applicability interface as the engine. The new modules are
  not wired into the dashboard.
- **E. Release:** pushed to `origin/model_v6.3`.
