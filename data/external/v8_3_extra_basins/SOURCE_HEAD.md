# v8_3_extra_basins: TRAINING-ONLY extra Louisiana basins for pre-registered experiment X-LT6 (decision D13)

Access date: 2026-12-10. Built by `scripts/v8_3_extra_basins.py` (thin wrapper; the existing pipelines are imported unchanged).
These cells are **training data only**: they are never scored, and no model, rate comparison or score was computed here. The
T3 target is provided (same definition as `validation/v8_3_x_lt3.py`, imported) so that the modelling step can use it.
No Texas data are used: the Texas state line appears only as a boundary mask (Louisiana polygon), and the protected
post-2018 Texas hold-out was not read. Oil is 0 by construction (`max_oiling = NOO`, `rank = 0`); there is no SCAT segment
(`segment` empty, `esi_main = NA`).

## Basin boundaries (public source)
- CPRA/CWPPRA coastal basins, public ArcGIS feature layer `cwppra_basins` (https://services2.arcgis.com/bsK00WEpBiA0imM5/arcgis/rest/services/cwppra_basins/FeatureServer/0,
  fields BASIN_ID, UNIT, BASIN; item b17f4fc1ec5744ddb3577becddc7551d; fetched as GeoJSON, outSR 4326). Used units: `Pontchartrain`,
  `Teche/Vermilion`, `Mermentau`, `Calcasieu/Sabine`. Licence: not stated by the service; no redistribution of the polygons is made here.
- Louisiana state polygon: US Census TIGERweb State_County layer 0, STATE = 22 (public domain), buffered by 500 m; every cell centre must
  lie inside it (excludes Texas, including the Sabine Lake side, and Mississippi).
- Pontchartrain is restricted to the bbox lon -89.95..-89.20, lat 29.80..30.35 (marsh fringe: Biloxi Marsh, Lake Borgne, eastern Lake
  Pontchartrain) inside the CWPPRA polygon; the other basins use the whole polygon.
- Original-basin exclusion: no new cell lies within 5 km of any SCAT cell of `data/external/p2/la_cells_basins.csv` (Terrebonne, Barataria,
  Breton and Birdfoot, 45,404 cells; used only as an exclusion mask, no outcome column is read). The CWPPRA polygons of the three original
  basins do not overlap the new polygons; the original "Breton" SCAT cells reach into the Lake Borgne / Biloxi Marsh area, which the 5 km
  buffer removes from Pontchartrain.

## Cell selection (how it differs from P-BENCH)
P-BENCH cells are the 100 m cells (EPSG:32615 lattice, `cell = ix_iy`) crossed by SCAT-surveyed ESI 10A shoreline of the three DWH
basins, filtered to `status == in_scope` (NAIP 2010/2015 valid >= 0.9, 0.1 <= land fraction <= 0.9, block share shift <= 0.15, Landsat pre-spill
trend present and within 0.4 of NAIP). Here there is no SCAT line and no habitat code, so cells are selected from the imagery itself:
1. 2010 NAIP land/water mosaic at 16 m (`exposure_metrics.build_land16`: per-tile Otsu NDVI and NIR, same 2010 rule), 12 km margin.
2. Lattice cells whose 100 m neighbourhood (16 m grid) has land fraction 0.02..0.98 (loose prefilter) and whose centre is within
   **N = 200 m** of **open water**. Open water = 2010 water wider than 200 m (morphological opening) in 8-connected components of at least 1 km2
   (excludes ponds and channels; without the opening, pond networks of fragmented marsh dominated and fetch was far below P-BENCH).
3. Domain, Louisiana mask and 5 km original-basin exclusion (above).
4. Block-cluster sample: 1 km blocks with >= 3 candidates are drawn in seeded random order (seed 0) until about 7,000 candidates; inside a block at
   most 30 candidates are kept (seeded). P-BENCH has a median 9, 95th percentile 24, maximum 56 cells per block.
5. F1 elevation filter (CoNED `elev_median_m` <= 1.2 m NAVD88 and elevation valid fraction >= 0.5) to drop levees, ridges and developed ground.
   1.2 m is the P-BENCH 99.9th percentile (1.07 m; maximum 1.65 m). This conditions selection on a predictor (documented selection effect).
6. Exact rule on the 2 m NAIP 2010 record (`v8_3_naip_lt_extract` block extraction): 0.1 <= land fraction <= 0.9 and valid fraction >= 0.9.
   Cells passing are the output cell set (`cells.csv`). The T3 cohort filters (>= 6 valid epochs, last valid epoch >= 2023, block share shift <= 0.15)
   are NOT applied to the cell set; they are flags in `t3_target.csv.gz` (`in_cohort`, and `in_cohort_qc020`) exactly as in X-LT3.
Known differences: (a) no habitat information - cells are marsh/water edges by imagery and elevation, not ESI 10A; swamp, cheniers and
shell/sand edges are not excluded; (b) no oil, no SCAT segment (`T3-seg` units cannot be formed; use the 1 km block); (c) the pre-spill-trend and
Landsat agreement rules of `in_scope` are NOT applied as filters: `cell_e0_features.csv` carries the P-BENCH `status` computed with the same function
(`scripts/build_p5_demo.basin_status`, `pbench_status_rule`) so that the modelling step may apply it; (d) cells are drawn from a random subset of
1 km blocks, not the whole basin; (e) fetch and open-water exposure of the sample are lower than P-BENCH (see feature summaries in the report).

## Pipelines reused
- 2010 mosaic, `water_250m_2010`, `fetch_mean_m`: `scripts/exposure_metrics.py` (`build_land16`, `main`; mosaic reused through a monkeypatch).
  `water_1km_2010`: the `naip_edge_extract.py` step 2 disk convolution (radius 1 km, 16 m grid), evaluated at the cell centres only.
  Regression of that function against `data/external/p2/<basin>/cells_10A.csv` on cached original mosaics (`check` stage): Barataria median |diff| 0.0016,
  95th percentile 0.016; Breton median 0.0013, 95th percentile 0.198 (the original P2 mosaic used a different tile set around Breton).
- Epochs 2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025: `scripts/v8_3_naip_lt_extract.py` functions (`tile_table`, `classify_tiles`, `with_flags`,
  `run_blocks`): per-tile 2010 Otsu thresholds and per-tile logistic classifiers trained on the same quarter-quad's 2010 interior land/water, tile-year QC
  at 0.10 (primary) and 0.20 (sensitivity), 2 m grid, 100 m cells in 1 km blocks. Tile table built over the extent of all sampled blocks of the basin (same
  STAC search for the 2010 step and the later epochs). 2022 has no NAIP; 2021 is a leaf-off campaign (as X-LT3).
- `pre_rate`: `scripts/landsat_edge_fraction.py` unchanged (epochs A = 1998-2000 and B = 2007-2009, Landsat 5, SWIR1 endmember scaling), then
  `(A - B) * 100 / (2008.55 - 1999.55)` as `scripts/build_p5_demo.basin_status` (cells need valid fraction >= 0.9 in both epochs), with the thread pool capped at 4.
- E2 physical features: `scripts/v8_3_physical_features.stage_features` with `load_cells`/`CACHE`/`OUT` substituted (same wind tables from
  Grand Isle 8761724 and Pilots Station East 8760922, 2005-2009; HURDAT2 file of the original run).
- Process features: `scripts/v8_3_process_features` stage functions `stage_f1`, `stage_f2`, `stage_f3`, `stage_h` on the new cells. The `hind_*` extra-storm columns
  are computed on new cells + P-BENCH cell identities so the column set is a superset of P-BENCH's (coordinates only); a basin can still add `hind_<storm>_*` columns for late storms near it (Teche/Vermilion and Mermentau do), so the
  process file columns are a superset of P-BENCH's.
- T3 target: `validation/v8_3_x_lt3.t3_table` and `half_slopes` (imported); `t3 = -100 x OLS slope of land fraction vs decimal flight date`.

## Not built / NA (all basins)
- CRMS soil and vegetation features (E4 `crms_*`, script `v8_3_crms_cell_features.py`): not built (not requested); E4/E6 families therefore NOT available for the new basins.
- Oil columns: 0 by construction (`oil_*` can be set to 0); no SCAT `segment`, `esi_main = NA`.
- The wind climate is the original two-station climatology (nearest station by distance, `wind_station_dist_km` stored): for western basins the station is far away (an
  extrapolated, not local, wind forcing); tide datums use the same station list (lon -92.8..-88) so western cells use distant stations (`nearest_tide_station_km`).
  Distance to Mississippi/Atchafalaya channels uses the same NHD flowline extracts as P-BENCH.
- Hindcast `hind_*` columns are retrospective forcing (E7 only), as in P-BENCH.

## Files per basin (`<basin>/`)
`cells.csv`, `cell_land_by_year.csv.gz` (QC 0.10) and `cell_land_by_year_qc020.csv.gz` (same schema as `data/external/p2/<basin>/cell_land_by_year.csv`, all 8 epochs),
`tile_qc_log.csv.gz`, `t3_target.csv.gz` (T3, SE, cohort flags, half slopes; `*_qc020` columns for the 0.20 variant), `cell_e0_features.csv` (water_1km_2010,
water_250m_2010, fetch_mean_m, log_fetch = ln(fetch_mean_m + 16), pre_rate, pbench_status_rule), `cell_physical_features.csv.gz`, `cell_process_features.csv.gz`
(same columns as the P-BENCH files), `tide_stations_used.csv`. Raw caches (mosaics, block results, classifiers): `data/raw/v8_3_extra_basins/` and
`data/raw/v8_3_naip_lt_cache/<basin>/` (git-ignored).

## Basins built, status
Built: `pontchartrain`, `teche_vermilion`, `mermentau` (priority order 1-3). NOT built: `calcasieu_sabine` (configured in `BASINS`; not run for lack of time; the Louisiana
polygon mask is in place for the Sabine line). The per-basin counts, cohort attrition, per-epoch coverage and feature availability tables below are generated.
Observed selection differences vs P-BENCH medians (E0 inputs; P-BENCH water_1km 0.67-0.75, water_250m 0.60-0.63, fetch_mean_m 740-1480, pre_rate 0.37-1.19 by basin):
Pontchartrain 0.61 / 0.60 / 567 m / 0.64; Teche-Vermilion 0.53 / 0.52 / 1184 m / 0.02; Mermentau 0.57 / 0.58 / 448 m / 0.28 (median water_1km / water_250m / fetch / pre_rate).
Wind station: all new cells use Grand Isle (8761724) at median 85 km (Pontchartrain), 191 km (Teche/Vermilion) and 255 km (Mermentau); nearest tide stations median 21, 40 and 36 km.
