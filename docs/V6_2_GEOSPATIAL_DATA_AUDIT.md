# V6.2 Geospatial data audit (Session 2, Task A)

Branch `model_v6.2`. Read-only audit of how three shoreline inventories are built, and where false marsh-edge classification can enter. Citations are `file:line` in this repository. Statements marked (computed) come from summaries of input columns and metadata only; no outcome column, no Texas data after 2018 and no held-out evaluation material was read. Key citations were re-checked against the code on 2026-12-09 (`build_map_points.py:119, 161`, `naip_edge_extract.py:56-61`, `build_edge_cells.py:42`, `build_p5_demo.py:66`, `run_txy_edge_v2.py:259-261, 657`).

## 1. Purpose and scope

Purpose: state, for each inventory, how the coordinates, land/water split, marsh label, edge geometry, imagery, dates, trend and licence are produced, so that the V6.2 habitat gate can be designed against known failure modes. This audit changes no data, model, status or validation claim.

Inventories:

| Key | Inventory | Location |
|---|---|---|
| LA | Louisiana NAIP edge cells (ESI 10A) | `data/demo/p5_sites.csv`, `data/external/naip_edge/`, `data/external/p1/`, `data/external/p2/` |
| TX | Texas TXY cells | `data/external/txy_marsh_v2/` |
| MP | Six-location external map points (V6.1) | `data/external/map_points_v6_1/` (WorldCover build), `data/external/map_points_v6_1_tm/` (rebuilt, marsh from the tidal-marsh map) |

## 2. Louisiana NAIP edge cells (LA)

| Topic | Finding |
|---|---|
| Coordinate systems | 100 m cells on UTM 15N (EPSG:32615) (`naip_edge_extract.py:35`, `build_edge_cells.py:20-21`). SCAT inputs reprojected to UTM; the all-surveys layer is clipped with lon/lat bounds before `to_crs` (line 29) while the MAX layer is converted to EPSG:4326 first (line 30). The raw SCAT CRS is not recorded (`docs/DATA_CATALOGUE.md:11`), so a silent mis-selection cannot be ruled out. |
| Land-water fraction | 2010: land = NDVI >= tile Otsu AND NIR >= tile Otsu (`naip_edge_extract.py:56-61, 113-118`). Later years: per-tile-year logistic classifier trained on 2010 interiors (lines 128-153); tile-years dropped if land share drifts > 0.10 (line 161). Cell land fraction = nanmean of 2 m pixels (lines 184, 199-205). All 60 2010 tile NDVI thresholds are negative, -0.723 to -0.035 (computed). |
| Marsh classification | ESI code 10A from SCAT survey records, most frequent record per cell (`build_edge_cells.py:42`); not from a habitat map or imagery. |
| Edge geometry | No shoreline line is extracted. Cells are crossed by SCAT lines (points every 20 m, lines 33-38); edge = 2010 land fraction in [0.1, 0.9] (`build_p5_demo.py:66`). Of 9,160 cells in `cells_10A.csv`, 5,950 (65%) are in the band; of 39,320 10A rows in `p5_sites.csv`, 11,828 (30%) are `not_edge_2010` and 12,696 are `in_scope` (computed). |
| Pixel resolution | NAIP 1 m source (2 m grid for cell fraction, 16 m overview for thresholds and exposure); Landsat 30 m SWIR1, sampled 10 x 10 on the 30 m grid (`landsat_edge_fraction.py:96-107`; the docstring says "warped to 10 m"). |
| Tide and season | No tide field in any file. Flight windows (computed): 2010 May 10 to Jul 31; 2013 Sep 27 to Oct 7; 2015 Apr 30 to May 3; 2017 Sep 8 to 12. `docs/NAIP_EDGE_LOSS_PLAN.md:68` assumes tide and season "mostly cancel within blocks"; this is an assumption, not a test. |
| Cloud and missing data | NAIP has no cloud mask; haze handled by thresholds and the drift rule. 2010 valid fraction is 1.0 for all 9,160 cells (computed). Fetch treats NaN as water (`exposure_metrics.py:70`). Landsat: QA mask 0b111010 (cirrus bit not masked), cell needs >= 90% valid. |
| Trend estimation | `pre_rate = (land_A - land_B) * 100 / 9.0` yr, epochs A 1998-2000 and B 2007-2009 (mid-points 1999.55 and 2008.55), Landsat 5 SWIR1 with endmembers from 2010 NAIP interiors eroded 2 px; per-pixel median needs >= 5 scenes. Scenes used: A 69 of 88, B 57 of 67 (computed). |
| Provenance and uncertainty | NAIP and Landsat fetched live, no raw files stored. Repo statements: NAIP rates read about 1.2 m/yr below field erosion (`build_p5_demo.py:139-140`); Landsat land-fraction maps "not very clean" (`docs/REVIEW_NOTES.md:55-56`). |
| Licence | NAIP and Landsat public domain; NOAA SCAT a US Government work (`docs/DATA_CATALOGUE.md:11-14`). |

## 3. Texas TXY cells (TX)

| Topic | Finding |
|---|---|
| Coordinate systems | UTM 15N (EPSG:32615) for grid and warps; ESIL lines clipped in 4326 then reprojected (`run_txy_edge_v2.py:29, 57-59`). |
| Land-water fraction | 2012 NAIP, per-tile Otsu on NDVI and NIR at 16 m (lines 184-193), first-valid fill (two flight dates per cell, `docs/EXTERNAL_RETREAT_PROTOCOL_V3.md:28-29`). Cell fraction = 10 x 10 nearest samples, gated NaN if valid < 0.90 (lines 259-261). Inventory t_ndvi -0.809 to 0.238 (computed). |
| Marsh classification | ESI 10A substring on NOAA ESIL lines (line 57). No marsh map or imagery check is applied to the cohort (`SOURCE.md:13, 46`). |
| Edge geometry | None. Cohort = cells intersecting 10A lines (1,920 candidates, 350 rank-spaced by sorted (ix, iy), lines 96-98). Land fraction is a feature, not a filter; eligibility gates are coverage and agreement only (lines 652-663). Of 279 eligible cells, 168 (60%) have 2012 land fraction in [0.1, 0.9], 44 above 0.9 and 67 below 0.1, so 111 (40%) are land-only or water-only (computed). |
| Pixel resolution | NAIP 1 m averaged to 16 m; Landsat 5 30 m nearest. |
| Tide and season | NAIP 2012-05-22 to 2012-06-01 (54 items); Landsat A 2000-06-26 to 2002-10-22, B 2009-05-18 to 2011-10-31 (computed). No tide field. |
| Cloud and missing data | Landsat cloud < 30 and QA mask; NAIP none. The 2012 margin raster is 74.4% valid (`prefreeze_report.json`); missing pixels are NaN in land fraction but read as water in fetch rays (line 304). All 279 eligible cells have valid fraction 1.0 (computed). Scenes skipped: 37 for endmember contrast < 0.02, 3 for < 500 clear pixels. |
| Trend estimation | `pre_rate = (land_A - land_B) * 100 / 9.0`, mid-points 2001.0 and 2010.0 (lines 37, 632-634); agreement gate `|land_2012 - land_B| <= 0.4` (line 657) is the only temporal consistency test and it truncates the eligible set. |
| Provenance and uncertainty | SHA-256 manifest verified (11 of 11, computed). Stated limit: retreat may reflect several drivers; no causal oil effect (`SOURCE.md:9, 58-59`). |
| Licence | NOAA ESIL: no access or use constraints beyond the not-for-navigation warning (`SOURCE.md:21`). NAIP and Landsat public domain by user ruling over the Planetary Computer wrapper label (`SOURCE.md:37-44, 55-56`). |

## 4. Six-location external map points (MP)

Locations and radii: GB-1.0 5 km; GV-1.0 5 km; Ram Island 3 km; Wild Harbor 3 km; Ile Grande 4 km; Taean 10 km (`build_map_points.py:72-79`).

| Topic | Finding |
|---|---|
| Coordinate systems | UTM zone from longitude (`build_map_points.py:82-84`): GB-1.0 EPSG:32616; GV-1.0 32629; Ram Island and Wild Harbor 32619; Ile Grande 32630; Taean 32652 (computed). Cell origin on the absolute 100 m grid; `lat/lon` is the cell centre. |
| Land-water fraction | WorldCover 2021 v200: land = any class except 80 and 0 (line 119), nearest to 8 m, 2 x 2 mean to 16 m (lines 115-120). Candidate cells: land fraction 0.15-0.85 (line 161). |
| Marsh classification | V6.1 first build: WorldCover class 90 (line 65). Rebuild: tidal-marsh share of the cell's WorldCover land pixels >= 0.5 (Global tidal marshes 2020 v2.6; lines 171, 175). 146 of 259 points are marsh; 25% of marsh points have `tm_share_land` below 0.706 and the minimum is 0.508 (computed). |
| Edge geometry | No shoreline is extracted; every point is in the land-fraction band by construction. 21 of 146 marsh points have land fraction < 0.30 (computed). The habitat window is 13 x 13 pixels at 8 m (104 m, overlapping neighbours; lines 164-167). |
| Pixel resolution | WorldCover 10 m, tidal marsh 10 m, Landsat 8 30 m (sampled 10 x 10 on the 30 m grid), C-CAP and JRC GSW 30 m. |
| Tide and season | WorldCover annual product (no date); tidal marsh 2020; Landsat 8 epochs 2013-04-04 to 2015-10-31 and 2020-04-02 to 2022-10-27 chosen by cloud only (line 219). No tide stage. |
| Cloud and missing data | Missing WorldCover tile is class 0, i.e. open water; the valid gate in `cell_land_fraction` therefore never removes a point (lines 119-120; `run_txy_edge_v2.py:259-261`). No tile-gap count is recorded. Landsat: cloud < 30, QA mask without cirrus. Scenes used 297 of 316 (A 144, B 153; 18 skipped for < 200 clear pixels, 1 for contrast). |
| Trend estimation | `pre_rate = (land_A - land_B) * 100 / 7` yr, Landsat 8 only, epoch mid-points 2014.0 and 2021.0 (line 284); endmembers from 2021 WorldCover land interiors (lines 205-214), minimum 200 clear pixels (line 234) versus 500 in LA/TX. |
| Provenance and uncertainty | SOURCE states trend uncertainty about +/- 1 m/yr. NAIP comparison at 139 points: Spearman -0.07, median absolute difference 0.94 m/yr, same sign 39%. 48 of 259 points have `water_1km_t0` outside the P5 training p01-p99 range 0.235-0.982 (computed). |
| Licence | WorldCover CC BY 4.0; tidal marsh CC BY 4.0 (doi:10.5281/zenodo.8420753); Landsat public domain by user ruling. |

Point counts, WorldCover build then rebuild (marsh / points): GB-1.0 60/73 then 60/80; GV-1.0 60/80 then 39/59; Ram Island 11/29 then 16/29; Wild Harbor 6/26 then 11/31; Ile Grande 29/49 then 13/33; Taean 11/31 then 7/27; total 177/288 then 146/259.

### 4.1 V6.1 habitat check and AI visual check

V6.1 checked the rebuilt set against C-CAP 2016 (three US locations), JRC GSW and the tidal-marsh map. The tidal-marsh agreement is near-circular because that map defines the marsh points. The GSW edge test does not discriminate (81% of all points sit on a GSW edge); the check can reject but not confirm an edge.

The V6.1 blind visual check is one AI visual interpretation of chips by a single fresh subagent, not expert or field review and not ground truth. Result: 14 of 39 inventory marsh-edge points confirmed (0.36); overall agreement 25/54 = 0.46 (Wilson 95% 0.34 to 0.59); 6 chips unclear. Of the 25 rejected marsh-edge points, 14 were upland or built (aquaculture ponds, dikes, fields), 10 open water, 1 tidal flat or beach. Taean: 0 of 7. Treat these numbers as a small, noisy, single-interpreter signal that the inventory is contaminated, not as an accuracy estimate.

## 5. Ranked causes of false marsh-edge classification

Ranking: (i) whether an independent check already shows the failure, (ii) how many points or cells it can affect.

| Rank | Cause | Evidence | Impact |
|---|---|---|---|
| 1 | MP: edge = WorldCover permanent-water boundary; ponds, aquaculture, dikes, roads and built edges count as land or marsh (`build_map_points.py:119, 161, 171`) | Visual check rejected 14 of 25 marsh-edge points as upland or built; Taean 0 of 7; 14/39 confirmed | Highest; directly observed |
| 2 | TX: no land-fraction band; cohort is line-intersecting cells (`run_txy_edge_v2.py:57-62, 652-663`; protocol forbids a land-change gate) | 111 of 279 eligible cells (40%) land-only or water-only at 2012 (computed) | High on TX; frozen protocol, reported not fixed |
| 3 | LA: ESI 10A label comes from SCAT records, not imagery (`build_edge_cells.py:33-42`); NAIP band is the only guard | 11,828 of 39,320 10A rows (30%) not edges in 2010 (computed) | High for LA edge-cell counts |
| 4 | LA: NDVI-Otsu rule misreads turbid water and dark or bare land (`naip_edge_extract.py:56-61, 113-118`) | All 60 tile NDVI thresholds negative; repo records failure on turbid/plume tiles (`docs/NAIP_EDGE_LOSS_PLAN.md:79-81`, `docs/REVIEW_NOTES.md:50-52`) | High in plume areas, moderate elsewhere |
| 5 | MP: missing WorldCover tiles read as open sea; no coverage flag (lines 115-120) | No tile count recorded | Unknown; plausible at coast and tile edges |
| 6 | Tide stage and season not recorded or controlled | LA flights differ by season; MP Landsat chosen by cloud only; no tide field | Medium to high for band membership, especially LA and Taean |
| 7 | MP: tidal-marsh majority rule with marginal shares and an overlapping 104 m window (lines 164-175) | Marsh `tm_share_land` min 0.508; 25th percentile 0.706 | Medium |
| 8 | MP: mixed 100 m cells and resampling (10 m to 8 m to 16 m) | 21 of 146 marsh points have land fraction < 0.30 | Medium |
| 9 | LA/TX: tile seams with per-tile thresholds and first-valid fill | No seam test in repo | Low to medium |
| 10 | TX: 25.6% of the 2012 margin raster is invalid; gaps read as water in fetch (line 304) | `prefreeze_report.json` valid share 0.744 | Medium on fetch, not on edge placement |
| 11 | LA: SCAT clip order before or after `to_crs` (`build_edge_cells.py:29-30`) | Raw CRS not in repo | Potentially high if triggered; unverified |
| 12 | MP: Landsat trend endmembers from all land classes, minimum 200 pixels (lines 205-234) | NAIP-vs-Landsat trend Spearman -0.07 | Medium to high for trend-driven forecasts |
| 13 | MP: `water_1km` definition differs from training (WorldCover class 80 only versus any non-land NAIP pixel; `exposure_metrics.py:65`) | 48 of 259 points outside training p01-p99 | Systematic input offset |
| 14 | Sampling caps (60 marsh, 20 other, 300 m spacing, seed 20261208) and TX rank-spacing (lines 96-98) | Pool sizes not recorded | Representativeness; cap effect unquantified |
| 15 | V6.1 habitat checks use a different land mask (GSW occurrence < 50, `check_map_point_habitat.py:238`) | 81% of points on a GSW edge | Check cannot confirm an edge |
| 16 | Temporal mismatch across products (WorldCover 2021, tidal marsh 2020, C-CAP 2016, GSW 1984-2020, Landsat 2013-15 and 2020-22) | See section 4 | Medium |
| 17 | The V6.1 AI visual labels are a single AI interpretation, different labeller per build | `map_points_v6_1_tm_imagecheck/SOURCE.md` | Limits the value of the independent check |
| 18 | Landsat QA mask excludes bits 1, 3, 4, 5 but not cirrus (bit 2) | Code, `run_txy_edge_v2.py:371` | Minor |

## 6. Licence and provenance gaps

| Source | Recorded | Gap |
|---|---|---|
| USDA NAIP | Public domain; Planetary Computer wrapper label "proprietary" overruled by user ruling | The ruling is a user decision, not a licence text; no wrapper licence URL stored |
| USGS Landsat C2 L2 | Public domain per catalogue and user ruling | Same wrapper-label issue |
| ESA WorldCover 2021 | CC BY 4.0 | None |
| Global tidal marshes 2020 v2.6 | CC BY 4.0, doi and MD5 recorded | None for the map |
| JRC Global Surface Water v1.3 | "free use with attribution: Pekel et al. 2016" | Licence text not recorded in V6.1 SOURCE files |
| Sentinel-2 L2A (Copernicus) | "Copernicus open data licence" wording | Licence text and URL not recorded in V6.1 SOURCE files |
| NOAA C-CAP 2016 | US Government work | None |
| NOAA ESIL (TX) and SCAT (LA) | No access constraints; US Government work | LA raw CRS not recorded |
| USFWS NWI; OpenStreetMap | Not LA, TX or MP inputs; OSM only as basemap and as a named reference source in the V6.2 evaluation protocol | ODbL and NWI licence text not recorded |

NAIP and Landsat are treated as public domain by user ruling only. JRC and Copernicus licence texts are not recorded in the V6.1 SOURCE files (the V6.2 evidence `SOURCE.md` records attribution wording for both).

## 7. What V6.2 changes

- A new interpretable qualification gate, `src/shoreline_remediation/habitat_qualification.py`, assigns one of `qualified_marsh_edge`, `probable_marsh_edge`, `non_marsh_shoreline` or `insufficient_data`, with reason codes and no probability scores (none is calibrated).
- For the six external locations it reads new per-point evidence in `data/external/map_points_v6_2/habitat_evidence.csv` (259 points): WorldCover class shares including built and cropland, Global tidal marshes 2020, JRC GSW occurrence, seasonality and 2 km window connectivity, Sentinel-2 L2A June to September 2020-2022 NDVI and water frequency, and marsh-water contact pixels. Its facts are in `data/external/map_points_v6_2/SOURCE.md` (features only; no reference habitat dataset or labels were used to build it; winter NDVI not computed).
- Louisiana and Texas cells are qualified from ESI 10A and the existing edge-cell construction only; no new imagery is added for them.
- Results of the gate are reported in `docs/V6_2_HABITAT_QUALITY_REPORT.md`; this audit does not repeat them.
- The V6.1 inventory files are unchanged. The gate never changes a forecast, model state, scope tier or recommendation.

## 8. Checks not completed

- LA raw SCAT CRS (cause 11); MP WorldCover tile-gap count (cause 5); MP candidate pool sizes (cause 14); no imagery check of LA or TX cells exists in the repository.
- SHA-256 manifests verified: `map_points_v6_1` 2/2, `map_points_v6_1_tm` 2/2, `map_points_v6_1_tm_habitat` 2/2, `txy_marsh_v2` 11/11 (computed).
