# V8.2 WP11 — Tide-controlled satellite monitoring (results, E-V82-11a)

Status: **DESCRIPTIVE research layer.** No forecast, marsh-loss or sea-level inference. The protocol
(`docs/V8_2_TIDE_CONTROLLED_MONITORING_PROTOCOL.md`) was committed in `83e14e7` **before** any comparison was run;
nothing in it was changed afterwards. Script: `validation/v8_2_tide_controlled_monitoring.py` (`extract`, then
`analyse`). Outputs: `results/v8_2_tide/` with `SHA256SUMS.txt`.

## Question
The V8.1 investigation found that the tide level at image time rose over 2014–2024 in five of the six V7.5 monitoring
blocks. Does controlling tide stage change the Landsat water-fraction (MNDWI > 0) trends, and which control is usable?

## Data
- The exact 954 Landsat 8/9 Collection 2 L2 scenes of the V7.5 pilot (`results/v7_5_monitoring/scenes_used.csv`),
  re-read by id from Microsoft Planetary Computer with the V7.5 reader, QA mask and grid; per-scene MNDWI cached in
  the git-ignored `data/raw/v8_2_tide_cache/` (all 954 of 954 scenes retrieved).
- Scene tide levels: `results/v8_1_dashboard/scene_tide_stage.csv` (NOAA CO-OPS verified 6-min water level, MLLW,
  interpolated to scene time; gauges 19–49 km from the blocks).

## Software check (C0)
The C0 reproduction matches `results/v7_5_monitoring/cell_year_indicators.csv` **exactly**: 5,725 cell-years compared,
largest absolute difference 0, none missing. Every other control therefore differs from V7.5 only by scene selection or
model, not by processing.

## Results (534 cells, 6 blocks)

| Control | What it keeps | Cells with a trend | Scenes kept | Usable by the frozen rule |
|---|---|---|---|---|
| C0 original | all scenes, annual pixel median (≥3 scenes) | 534 | 954 | reference |
| C1 fixed band | scenes within ±0.15 m of the block median tide | 532 (99.6 %) | 679 | **yes** |
| C2 tide-matched | per pixel-year, the clear scene nearest the median tide (within 0.15 m) | 534 | 679 | yes |
| C3 season | July–September only | 399 (74.7 %) | 438 | yes |
| C4 regression | per cell OLS wf ~ year + tide over single scenes (≥15 scenes, ≥6 years) | 534 | per cell | yes (usable) |
| C5 band + season | C1 ∩ C3, ≥2 scenes | 433 (81.1 %) | 281 | **no** (one block < 6 years) |

- **Tide effect (C4):** the per-scene tide coefficient was positive and significant (p < 0.05) in a majority of cells in
  **2 of 6** blocks (365_1619: 77 %, 417_1630: 77 %); 406_1624 49 %, 415_1633 35 %, 351_1616 25 %, 405_1631 0 % (median
  coefficient negative there). The frozen rule requires ≥ 4 of 6 blocks for C4 to be shown.
- Adding tide to the per-scene regression lowered the cell year-trend in 80 % of cells (median 0.0091 → 0.0080 per
  year); 75 % of cells keep a year coefficient with p < 0.05 after tide adjustment. These p-values treat scenes as
  independent and are descriptive.
- C1 vs C0: the trend sign changed in a median 9.9 % of cells per block (1.9–17.6 %). Median cell trends are 0 in five of
  six blocks under both, because most cells are entirely water or entirely land in every annual median.
- Rank correlation of cell trends with the 2010–2015 observed edge-loss rate (descriptive; the same cells): C0 ρ = 0.27,
  C1 ρ = 0.25, C4 ρ = 0.34 (n = 532–534). Spatially dependent cells; not a validation.
- Sensitivity: band ±0.10 m keeps 449 cells (C1) and 502 scenes; ±0.20 m keeps 534 cells and 832 scenes; the share of
  sign changes falls with the wider band (median 8.6 % at ±0.10, 3.9 % at ±0.20).

## Decision (pre-registered rule)
C4 usable but the tide coefficient criterion failed (2 < 4 blocks) → **C1 is shown next to C0** in Evidence &
Confidence → Research layers → Landsat monitoring, with its retention, sign-change share and caveats. C0 is kept as the
reference table; neither indicator feeds any forecast or observation update.

## Limitations
Gauges are 19–49 km away and stand for each block; MLLW datum per station; the MNDWI > 0 water threshold is not
validated for these marshes; cells are spatially dependent, so the bootstrap intervals (2,000 resamples, seed
20261210) under-cover; Landsat 8 and 9 are pooled (same OLI design, C2 L2 harmonised). Water fraction is not marsh loss,
and acquisition-time water levels are not a measure of sea-level rise. No independent shoreline observations for these
blocks were found that could be used without opening a protected track.
