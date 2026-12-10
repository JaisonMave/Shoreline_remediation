# E-V82-11a: tide-controlled Landsat water-fraction indicators (pre-registered protocol)

Status: **frozen before any tide-controlled indicator is computed** (commit recorded in
`docs/autonomous_v8_2/EXPERIMENT_REGISTER.csv`). Work package WP11. This is descriptive research, not a model and not a
forecast.

## What was already seen (stated for honesty)

- The V7.5 tide-uncontrolled indicators and trends (`results/v7_5_monitoring/`, E-V75-3a).
- The tide level at each scene time and its trend with year (`results/v8_1_dashboard/scene_tide_stage.csv`, V8.1):
  scene tide rose 1.3–2.0 cm/yr in 5 of 6 blocks.
- No water fraction under any tide control has been computed.

## Question

Does controlling for tide stage at image time change the 2014–2024 per-cell water-fraction trends of the six V7.5
pilot blocks? If so, which control is usable (enough retained data), and should the dashboard show it in place of, or
next to, the uncontrolled indicator?

## Data (fixed)

- Same cells, blocks, years (2014–2024, April–October), sensor (Landsat 8/9 C2 L2), cloud filter (< 30 %), QA mask,
  30 m grid, MNDWI > 0 water rule and pixel-to-cell assignment as `validation/v7_5_monitoring_pilot.py`.
- Tide level per scene: `results/v8_1_dashboard/scene_tide_stage.csv` (NOAA CO-OPS verified 6-min water level,
  MLLW, nearest gauge with data, linearly interpolated). The 1 scene without a level is excluded from tide-based controls.
- Reference level per block: L_ref = median scene tide level of that block (all years).

## Indicators (per cell-year unless stated)

| Id | Control | Rule |
| --- | --- | --- |
| C0 | none (V7.5 reproduction) | Pixel annual median MNDWI over all clear scenes (≥ 3), then share of pixels > 0. Must reproduce `cell_year_indicators.csv` exactly. This is a software check |
| C1 | fixed tide band | As C0, using only scenes with \|tide − L_ref\| ≤ 0.15 m (≥ 3 clear scenes per pixel-year) |
| C2 | tide-matched single scene | Per pixel-year, the clear observation from the scene whose tide is nearest L_ref, if within 0.15 m. Water = MNDWI > 0 |
| C3 | seasonal matching | As C0, using only scenes of July–September (≥ 3) |
| C4 | statistical adjustment | Per cell: scene-level water fraction (share of clear pixels with MNDWI > 0; scene used if ≥ 50 % of the cell's pixels are clear). OLS wf ~ 1 + year + tide over all scenes; the year coefficient is the tide-adjusted trend. Needs ≥ 15 scenes over ≥ 6 years |
| C5 | combined | C1 band and C3 season together (≥ 2 clear scenes per pixel-year, as the joint filter is strict) |

Trend for C0, C1, C2, C3 and C5: Theil–Sen slope of cell-year water fraction against year. A cell needs ≥ 6 years,
the V7.5 rule.

## Outputs and metrics

1. **Retention:** scenes, cell-years and cells with a trend, per control and block. Also temporal coverage (years
   with data).
2. **Per-block median cell trend** for each control, with a cell bootstrap 90 % interval (2,000 resamples, seed
   20261210). Spatial dependence between cells is acknowledged: the interval is descriptive and under-covers.
3. **Paired change:** per cell, trend(Ck) − trend(C0). Report the median and the share of cells whose sign changes.
4. **Tide effect:** C4 tide coefficient per block (median over cells), and the share of cells with p < 0.05. This is
   not corrected for multiplicity and is descriptive.
5. **Sensitivity:** C1 and C2 with band ±0.10 m and ±0.20 m. C4 without the tide term (year only). Gauge distance
   (19–49 km) is reported next to every block.
6. **Secondary, descriptive:** Spearman ρ between C0, C1 and C4 cell trends and the 2010–2015 edge-loss
   `observed_rate`. This is not validation: it covers a different period and is the same NAIP-derived quantity family.

## Decision rule for dashboard integration (fixed now)

A control is **usable** if it retains a trend for ≥ 70 % of the 534 C0 cells and ≥ 6 years in every block.

The dashboard shows the C4 tide-adjusted trend next to C0 (never replacing it) only if both hold:
- C4 is usable;
- the C4 tide coefficient is positive (more water at higher tide) with p < 0.05 in ≥ 50 % of cells in ≥ 4 of the 6
  blocks.

If C4 fails either condition but C1 is usable, C1 is shown next to C0 instead. Otherwise the layer stays as it is
(C0, descriptive), and the caveat text is updated with the results. No indicator is called a measure of marsh loss,
and nothing about relative sea-level rise is inferred from acquisition-time water levels.

## Independent shoreline observations

An independent 2014–2024 edge-position dataset for these blocks is not in the repository. The 2010–2015 edge-loss
rates come from the same NAIP/Landsat family and cover an earlier period. No independent comparison is therefore
possible within this protocol, and none is claimed.

## Limitations, stated before results

- Gauges are 19–49 km away: local tide phase and amplitude differ.
- MNDWI > 0 is a fixed, unvalidated threshold.
- 30 m pixels are mixed at 100 m cell edges.
- Cells within a block are spatially dependent.
- Only 6 blocks exist.
- Landsat 8 and 9 are treated as compatible (same OLI design; collection 2 harmonised surface reflectance). Landsat 7
  and Sentinel-2 are not mixed in.
