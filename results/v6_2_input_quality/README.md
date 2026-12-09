# V6.2 input-quality audit: NAIP versus WorldCover/Landsat-derived inputs

Script: `scripts/input_quality_v6_2.py` (subcommands `external <LOC>`, `merge`, `part2`, `records`, `summary`, `sha`). Run date 2026-12-09.
Raw cache (Git-ignored): `data/raw/v6_2_input_quality/` (WorldCover cache, 16 m NAIP maps, tile inventories, logs).
Difference convention: **new minus current** (NAIP - WorldCover/Landsat) in Part 1; **Landsat - NAIP** in Part 2 (NAIP is the 1 m reference there).
Statistics: n, bias (mean difference), MAE, median absolute difference, Spearman r, 95% limits of agreement (bias +/- 1.96 SD of differences, Bland-Altman), and
share of points whose edge-cell status (land fraction within 0.15-0.85) changes. In Part 2 files the columns `edge_current_share` / `edge_new_share` are the in-band share
for NAIP / Landsat respectively.

## Part 1 - external US points (new computation)
Points: the 140 points of `data/external/map_points_v6_1_tm/points_inputs.csv` at GB-1.0 (80; 60 marsh), INTL-B120-RAMISLAND (29; 16 marsh), INTL-FLORIDA-WILDHARBOR (31; 11 marsh).

Method (all functions imported, not copied): `build_map_points.grid/worldcover/LOCATIONS` (WorldCover cache redirected to the raw folder), `build_map_points_naip.tiles_for/calibrate/classify/read_on_grid`
(year-A per-tile Otsu NDVI+NIR thresholds, year-B per-tile logistic regression trained on year-A interiors, drift check 0.10; year pairs MS 2014->2021, AL 2013->2021, MA 2014->2021),
`run_txy_edge_v2.cell_land_fraction` and `exposure_features` (circular water share 250 m / 1 km, 16-ray fetch capped 10 km). NAIP 2021 tiles were read at **8 m**
(area-averaged from the COG overview, nominal 4.8 m; native 0.6 m), mosaicked on the same UTM grid as the WorldCover 8 m map (first valid tile wins, as in the repository), aggregated by 2x2 mean to **16 m**
(needs >=2 of 4 valid 8 m pixels). Grid extent = location radius + 11 km. Pipeline check: re-running the repository functions on WorldCover reproduced the committed current inputs
to <=5e-7 (fetch exactly), so differences are not pipeline artefacts.

Dates: GB-1.0 2021-11-13, -14, -19 (MS and AL tiles); Ram Island 2021-08-26 and 2021-09-04; Wild Harbor 2021-09-04. Per-point flight date in `external_us_point_inputs.csv`.
Tile inventory (usable/dropped by the drift check) is in the raw folder: GB 35 of 41 2021 tiles usable, Ram Island 37/38, Wild Harbor 34/35.

Missing NAIP: WorldCover treats missing tiles as open sea. The existing exposure functions treat NaN as water along fetch rays and exclude NaN from the water-share denominators; I followed them.
NAIP does not cover the open sea far offshore, so fetch rays are partly uncovered (mean valid ray share 0.86 GB, 0.80 Ram Island, 0.94 Wild Harbor; recorded per point). Gaps are therefore counted as water
in fetch (equal to the "gaps as water" sensitivity rows), which is correct offshore but biased low where a gap hides distant land. Rows with ">=0.90 valid" restrict to points whose 1 km disk and rays are >=90% covered
(GB 25, Ram Island 0, Wild Harbor 31). One Ram Island point has no valid NAIP land fraction (cell outside coverage/dropped tile); NaN with reason in `note`.

Files: `external_us_point_inputs.csv` (per point, current vs NAIP, coverage shares, sensitivity columns), `external_us_comparison.csv` (per location x subset x input),
`trend_comparison.csv` (committed NAIP 2014->2021 `naip_trend.csv` vs Landsat 8 `pre_rate`, summarised, not recomputed; MS/MA NAIP flight dates Oct 2014/Jul 2014 vs Nov/Sep 2021).
Also compared: the committed 2 m cell land fraction of the trend build vs WorldCover (row "NAIP 2 m cell"), which isolates the 8->16 m aggregation effect (bias differs by up to 0.04 land fraction between the 2 m and 16 m routes, so aggregation and the 2021 tile subset matter little relative to the NAIP-vs-WorldCover spread).

## Part 2 - existing data only (no download)
* Louisiana (`louisiana_comparison.csv`): Landsat vs NAIP land fraction on the same 100 m cells (p1, p2 basins, naip_edge; one record per cell, both valid >=0.9). Pairs: NAIP 2010 vs Landsat 5 epoch B (2007-2009; endmembers were calibrated on NAIP 2010, so not independent),
  NAIP 2015 vs Landsat 8 epoch C (2014-2016), NAIP 2013 vs epoch C (1-3 yr offset). Epoch C exists only for the p1 cells (p2 has A, B). Only land-fraction columns were read; no 2010-2015 rates.
  Not comparable (`louisiana_not_comparable.txt`): water_250m, water_1km, fetch (NAIP-only, no Landsat-derived version) and pre_rate (Landsat-only; first NAIP is 2010; NAIP 2010-2015 change is the outcome).
* Texas (`texas_comparison.csv`, `texas_not_comparable.txt`): inputs at 2012 only from committed `naip_2012_features.csv`, `landsat_prespill_features.csv`, `prefeatures.csv` (only `prefeature_eligible` from the latter): NAIP 2012 vs Landsat 5 epoch B (2009-2011), epoch A informational.
  The eligible subset (279) is truncated by the repository gate (|NAIP-LandsatB|<=0.4), so its agreement is optimistic. No imagery was requested for Texas and no outcome/rate column was read.

## Part 3
`source_resolution_dates.csv`: sensor, pixel size, aggregation grid, dates, season, tidal control, cloud handling and missing-data handling per input and region.

## Deviations and limitations
* No tidal-stage control in any source; NAIP flight date (Aug-Nov 2021) and WorldCover (annual composite) differ in tide, season and phenology, so part of the difference is water level, not resolution.
* Points were chosen with WorldCover land fraction in 0.15-0.85; this selection on the current input induces regression to the mean in NAIP-minus-current differences and means "edge status changed" is measured against a band all current values lie in. NAIP-based edge status is not truth.
* NAIP year-2021 classes are a statistical classification (logistic regression on year-A interiors), not a validated land/water map; no independent reference was used (NWI/OSM/CORINE and image-check labels were not accessed).
* Fetch is dominated by coverage (see above); fully covered subset is small (n=56, none at Ram Island). Landsat-vs-NAIP comparisons in Louisiana/Texas use Landsat endmembers calibrated on NAIP, so they are partly circular and understate Landsat-only error.
* Trend: the two estimates use different sensors, dates, and classifiers; disagreement is a spread of input uncertainty, not a bias of one against truth.
* Results describe input differences only; they do not change any model status or validation claim.
