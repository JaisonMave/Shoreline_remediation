# V6.2 habitat definition evidence for the 259 external map points

Built on 2026-12-09 by `python scripts/build_habitat_evidence_v6_2.py` (one process per location with `--only`, then
`--merge-only`; about 2 min for the first location and about 3 min for the other five run in parallel, including the one-off
200 MB Zenodo download). It computes **features only**: no classification, no threshold, no evaluation. It reads no
reference habitat dataset (no NWI, OpenStreetMap, CORINE, C-CAP) and no image-check labels, and only the six external
locations of `data/external/map_points_v6_1_tm/points_inputs.csv` (read-only; 259 points). Raw cache: `data/raw/map_points_v6_2/`
(Git-ignored, 527 MB). Seed constant 20261209 (no stochastic step exists).

## Cell convention (confirmed)

`scripts/build_map_points.py`: CELL = 100 m; the cell is [ix*100, (ix+1)*100) x [iy*100, (iy+1)*100) in the point's UTM crs
(origin = lower-left corner), and `lat`/`lon` are the WGS84 coordinates of the cell **centre** (ix*100+50, iy*100+50); the
script's re-derivation matches the inventory exactly (max difference 0 deg). Here the cell is 10 x 10 pixels of a 10 m grid
whose origin is a multiple of 10 m (exactly aligned). The build computed `tm_share_land` on an 8 m grid with a 13 x 13 pixel
block (104 m, 4 m beyond the cell to the south and east), so reproduction is close, not exact (see Checks).

## Files

- `habitat_evidence.csv`: one row per `point_id` (259), 52 columns: identifiers, `lat`, `lon`, `crs`, the features below, per-group
  coverage flags (`wc_covered`, `gtm_covered`, `jrc_covered`, `s2_covered`) and `<group>_missing_reason` columns
  (`wc`, `gtm`, `jrc`, `conn`, `s2`, `contact`, plus `s2_amplitude_missing_reason`). A feature is NaN only when the matching
  reason column is non-empty (verified: 0 violations).
- `s2_scene_inventory.csv`: every Sentinel-2 candidate (cloud <= 60 %, June-September 2020-2022) per location with `used` and `skip_reason`.
- `source_items.csv`: every STAC item / Zenodo file used, href without SAS token, date.
- `SHA256SUMS.txt`.

## Features (definitions)

All shares are fractions 0-1; "cell" = the 100 pixel cell; "land" = WorldCover 2021 class != 80 and != 0 (as in the build).
1. WorldCover (esa-worldcover, v200, 2021, 10 m, nearest resampling): `wc_valid_share` (class != 0), `wc_water_share` (class 80, of
   all cell pixels), shares of the cell's land pixels `wc_tree` (10), `wc_shrub` (20), `wc_grass` (30), `wc_crop` (40), `wc_built` (50),
   `wc_bare` (60), `wc_wetland` (90), `wc_mangrove` (95). Snow/ice (70) and moss (100) are not reported.
2. Global tidal marshes 2020 v2.6 (value 1 = tidal marsh; 0 = anything else *or not mapped*): `gtm_share_land` (marsh share of land pixels),
   `gtm_share_cell`.
3. JRC GSW v1.3 (30 m, nearest to 10 m): `jrc_valid_share` (occurrence <= 100; 255 = no data), `jrc_occ_mean`, `jrc_water_share`
   (occurrence >= 50), `jrc_seasonal_share`, `jrc_new_water_share`, all over valid pixels (NaN if valid share < 0.5, reason `jrc_nodata`).
   `transitions` legend from the STAC asset: 0 not water, 1 Permanent, 2 New permanent, 3 Lost permanent, 4 Seasonal, 5 New seasonal,
   6 Lost seasonal, 7 Seasonal to permanent, 8 Permanent to seasonal, 9 Ephemeral permanent, 10 Ephemeral seasonal. Seasonal-type =
   {4, 5, 6, 8, 10}; new water = {2, 5}.
4. Connectivity: window 200 x 200 px (2 km) centred on the cell centre, water = occurrence >= 50, 8-connectivity.
   `water_open_connected_share` = share of the cell's water pixels in a component that touches the window border or has area >= 1 km2;
   `water_small_isolated_share` = components < 5 ha not touching the border; `water_component_max_ha` = largest intersecting component
   (area within the window, hence <= 400 ha). NaN with `no_jrc_water_in_cell` when the cell has no water pixel (35 points).
5. Sentinel-2 L2A (sentinel-2-l2a), 1 June-30 Sep of 2020, 2021, 2022, eo:cloud_cover <= 60, SCL kept = {4, 5, 6, 7} (dropped 0-3, 8-11),
   box = all point cells + 20 m. Reflectance = (DN + offset) x 1e-4 with offset -1000 for processing baseline >= 04.00, else 0, floored at 0.
   B11 bilinear to 10 m, SCL nearest. A pixel observation needs SCL clear and B03, B04, B08, B11 > 0. Per pixel: median NDVI, water frequency
   (MNDWI > 0 share of clear obs), `n_clear`. Per point: `s2_ndvi_land_median` (median of per-pixel median NDVI over land pixels),
   `s2_ndvi_marsh_median` (land pixels with GTM = 1), `s2_veg_share_land` (land pixels with NDVI >= 0.30; a feature only),
   `s2_water_freq_mean`, `s2_water_share` (freq >= 0.5), `s2_intertidal_share` (0.1 <= freq <= 0.9) over cell pixels with >= 1 clear
   observation, `s2_nclear_median`, `s2_n_scenes` (scenes used at the location, counted per MGRS tile), `s2_date_first/last` (used scenes).
6. Contact counts inside the cell (a pixel's 4 neighbours may lie outside the cell; the pixel itself must not be water):
   `marsh_water_contact_px` (GTM marsh pixels 4-adjacent to JRC water), `marsh_s2water_contact_px` (same with S2 water freq >= 0.5),
   `land_water_contact_px` (WorldCover land pixels adjacent to JRC water).
7. Winter NDVI (`s2_ndvi_winter_land_median`, `s2_ndvi_amplitude`) is implemented (`--winter`) but **not run**: it would roughly double the
   Sentinel-2 reading; these columns are NaN with `winter_not_computed`.

## Sentinel-2 selection and coverage

Cap = 40 least-cloudy scenes **per MGRS tile** (not per location), so a location spanning two tiles is not left uncovered by one tile's scenes.

| Location | Tiles | Candidates | Used | First / last used | Min points' median n_clear |
|---|---|---|---|---|---|
| GB-1.0 | 16RCU | 55 | 40 | 2020-06-11 / 2022-09-29 | 15 |
| GV-1.0 | 29SQA, 30STF | 158 | 80 | 2020-06-15 / 2022-09-08 | 53 |
| Ile Grande | 30UVV | 101 | 40 | 2020-06-08 / 2022-09-18 | 30 |
| Ram Island | 19TCG | 41 | 40 | 2020-06-08 / 2022-09-26 | 18 |
| Wild Harbor | 19TCG | 41 | 39 (one scene had no clear pixel in the box) | 2020-06-08 / 2022-09-26 | 15 |
| Taean | 51SYA, 52SBF | 150 | 80 | 2020-06-11 / 2022-09-29 | 43 |

`n_clear` can exceed 40 where two tiles overlap. The cloud filter is the tile-wide `eo:cloud_cover`, not local. Overpass times are random
with respect to the tide, so S2 water frequency mixes tidal and seasonal variability.

## Checks

- Rows 259 of 259; 0 NaN features without a reason. Coverage: WorldCover, tidal-marsh tiles, JRC and S2 cover all 259 points.
- `gtm_share_land` vs `tm_share_land` in `points_inputs.csv`: max abs difference 0.298 (GB-1.0, a cell with land fraction 0.205), mean 0.023,
  38 points differ by > 0.05, 10 by > 0.10, 5 sit on opposite sides of 0.5. Cause: the 10 m cell-aligned grid versus the build's 8 m 13 x 13 block, most
  visible in cells with few land pixels.
- Reason counts: `conn` no_jrc_water_in_cell 35 points; `s2` no_gtm_marsh_land_pixels_with_s2 95 points (`s2_ndvi_marsh_median` NaN: no GTM marsh land pixel).

## Sources and licences

- Sentinel-2 L2A: Copernicus Sentinel data; free and open licence. Attribution: "Contains modified Copernicus Sentinel data [2020-2022]".
- ESA WorldCover 2021 v200: CC BY 4.0 (c ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium).
- JRC Global Surface Water v1.3: Pekel et al. 2016, Nature 540, 418-422, doi:10.1038/nature20584 (Copernicus programme; free use with attribution).
- Global tidal marshes 2020 v2.6: Worthington et al., CC BY 4.0, doi:10.5281/zenodo.8420753 (Zenodo record published 2023-10-09; MD5 of each file checked by the reused fetch function).
- Access path for Sentinel-2, WorldCover and JRC: Microsoft Planetary Computer STAC (https://planetarycomputer.microsoft.com/api/stac/v1); items signed at read time, SAS tokens are not stored.

## Known problems

- The tidal-marsh map's 0 is "not marsh or not mapped", so `gtm_share_*` = 0 cannot distinguish them; `gtm_covered` only says the tile files exist.
- JRC GSW is 30 m (1984-2020), resampled by nearest neighbour to 10 m; its water is not tide-aware. The cell-level JRC and S2 features are not
  independent of the WorldCover water share in the same cell.
- S2 water (MNDWI > 0) can include wet mud and shaded or turbid pixels; NDVI of mixed pixels at 10 m is a mixture. `s2_veg_share_land` is a feature only.
- Sentinel-2 pixel medians use whatever clear observations exist (>= 1); use `s2_nclear_median` when judging reliability.
- Contact counts depend on 10 m resampling of 30 m JRC data and are not a shoreline length.
- Winter amplitude not computed. No reference habitat data were used, so nothing here validates a habitat.
