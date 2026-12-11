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

## Generated tables (scripts/v8_3_extra_basins.py source)

### Cells and cohort attrition

| basin | cells | blocks_1km | cells_2km_blocks | ok_2010_valid | edge_0.1_0.9 | >=6 epochs | last>=2023 | T3 cohort (0.10) | T3 cohort (0.20) | lattice_prefilter | in_domain | far_from_original | block_sample | elev_ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pontchartrain | 5975 | 380 | 198 | 5975 | 5975 | 5620 | 5620 | 3734 | 3836 | 53201 | 25737 | 10860 | 7022 | 6803 |
| teche_vermilion | 5684 | 483 | 300 | 5684 | 5684 | 4837 | 4837 | 3826 | 4057 | 58810 | 12979 | 12979 | 7010 | 6728 |
| mermentau | 5747 | 416 | 278 | 5747 | 5747 | 5297 | 5297 | 4035 | 4195 | 63378 | 17186 | 17186 | 7001 | 6894 |

### Per-epoch coverage (valid fraction >= 0.9 at the cell)

| basin | epoch | n_cells | valid>=0.9 (QC 0.10) | frac (0.10) | valid>=0.9 (QC 0.20) | frac (0.20) |
|---|---|---|---|---|---|---|
| pontchartrain | 2010 | 5975 | 5975 | 1.0 | 5975 | 1.0 |
| pontchartrain | 2013 | 5975 | 5390 | 0.9021 | 5956 | 0.9968 |
| pontchartrain | 2015 | 5975 | 5049 | 0.845 | 5803 | 0.9712 |
| pontchartrain | 2017 | 5975 | 5734 | 0.9597 | 5975 | 1.0 |
| pontchartrain | 2019 | 5975 | 5440 | 0.9105 | 5849 | 0.9789 |
| pontchartrain | 2021 | 5975 | 5276 | 0.883 | 5721 | 0.9575 |
| pontchartrain | 2023 | 5975 | 5175 | 0.8661 | 5850 | 0.9791 |
| pontchartrain | 2025 | 5975 | 5538 | 0.9269 | 5952 | 0.9962 |
| teche_vermilion | 2010 | 5684 | 5684 | 1.0 | 5684 | 1.0 |
| teche_vermilion | 2013 | 5684 | 4671 | 0.8218 | 5581 | 0.9819 |
| teche_vermilion | 2015 | 5684 | 5148 | 0.9057 | 5467 | 0.9618 |
| teche_vermilion | 2017 | 5684 | 4975 | 0.8753 | 5555 | 0.9773 |
| teche_vermilion | 2019 | 5684 | 4769 | 0.839 | 5539 | 0.9745 |
| teche_vermilion | 2021 | 5684 | 4912 | 0.8642 | 5518 | 0.9708 |
| teche_vermilion | 2023 | 5684 | 4994 | 0.8786 | 5235 | 0.921 |
| teche_vermilion | 2025 | 5684 | 4850 | 0.8533 | 5207 | 0.9161 |
| mermentau | 2010 | 5747 | 5747 | 1.0 | 5747 | 1.0 |
| mermentau | 2013 | 5747 | 5439 | 0.9464 | 5747 | 1.0 |
| mermentau | 2015 | 5747 | 5460 | 0.9501 | 5722 | 0.9956 |
| mermentau | 2017 | 5747 | 5646 | 0.9824 | 5690 | 0.9901 |
| mermentau | 2019 | 5747 | 5373 | 0.9349 | 5441 | 0.9468 |
| mermentau | 2021 | 5747 | 5462 | 0.9504 | 5747 | 1.0 |
| mermentau | 2023 | 5747 | 5591 | 0.9729 | 5747 | 1.0 |
| mermentau | 2025 | 5747 | 5109 | 0.889 | 5696 | 0.9911 |

### Feature availability

| basin | file | columns | all_NA_columns | partly_NA_columns (n NaN) |
|---|---|---|---|---|
| pontchartrain | cell_e0_features.csv | 7 | none | none |
| pontchartrain | cell_physical_features.csv.gz | 67 | none | shore_normal_deg=1, shore_cos_to_dom_wave_dir=1, wave_power_onshore_w_m=1, wave_power_onshore_frac=1 |
| pontchartrain | cell_process_features.csv.gz | 35 | none | none |
| teche_vermilion | cell_e0_features.csv | 7 | none | none |
| teche_vermilion | cell_physical_features.csv.gz | 67 | none | none |
| teche_vermilion | cell_process_features.csv.gz | 39 | none | none |
| mermentau | cell_e0_features.csv | 7 | none | none |
| mermentau | cell_physical_features.csv.gz | 67 | none | none |
| mermentau | cell_process_features.csv.gz | 41 | none | none |

## SHA-256
```
897df53e712221e28295b4e3561e835f5aa240e330ff7b411a5b8df643a51ced  mermentau/cell_e0_features.csv
1c0ecb64844cdac04f9a8af86501e3e51a9cc761f371210b6faeaee138d46cdc  mermentau/cell_land_by_year.csv.gz
8d76a950e424cf5bf01e92407f2429e0f99fa81618d6b68ec361d064bc04514c  mermentau/cell_land_by_year_qc020.csv.gz
a318ead0fdd254e7cf7be1fb068eb0207ebb1906a1020a858c0ddf710368791c  mermentau/cell_physical_features.csv.gz
d1f4e4c246447f41200bba652834a06601d3be160276966ad1133c400543fb69  mermentau/cell_process_features.csv.gz
5ebd9b2c9534cad76b4ff72a4b662953ee987ad1120840487f9eb5de976e830e  mermentau/cells.csv
93d805ce9d4ae2c6f9a5da976ccd2a8301160f00a572adbd2d0b9e6869ac100d  mermentau/t3_target.csv.gz
7369f50433008b78fe0e5b9948022ec3dfb113261a4e2f74494f10fb9f6c96ab  mermentau/tide_stations_used.csv
be2c43e225b8fc7f467bba730a0dbec3050ce1f66fc3d719ebfa138cd0e29c4d  mermentau/tile_qc_log.csv.gz
9abde9d0d7c0f222b2e5bf1318504761d89417e174841e0dfdf1524d39da8f04  pontchartrain/cell_e0_features.csv
a2fad4c3501b7306ef66c1296129e1bf10aefe448beee47936595e62b051830c  pontchartrain/cell_land_by_year.csv.gz
7fd1b91eece25e5e471d2076ea4f6065f8592c6e0d5722664ccbb0bf2771f7e0  pontchartrain/cell_land_by_year_qc020.csv.gz
e74b46090c262331ef3e15fce73f2c864b7ffd8355dd8385b3077beca8b176ae  pontchartrain/cell_physical_features.csv.gz
7b94f84bcc8848b4da0fca42eb5728d8f396d61480273cd80fb81be852ec135c  pontchartrain/cell_process_features.csv.gz
1662e2703c7b38c015fd70e7eea1548c138480aaef37fff9712ce8b3d888fce9  pontchartrain/cells.csv
0d68fa226588e1e37c884669547bd2a37322bedd20beda2289ed310ad89c69a0  pontchartrain/t3_target.csv.gz
7369f50433008b78fe0e5b9948022ec3dfb113261a4e2f74494f10fb9f6c96ab  pontchartrain/tide_stations_used.csv
612a33891e0f55bd5316ac0b2e0f305a36828c5021baa748939af7a75cb49fe6  pontchartrain/tile_qc_log.csv.gz
fb64abad5cfd69932cd40473830c2d36ff703b179587dbcce62604a7d6c7f063  teche_vermilion/cell_e0_features.csv
5cf7a4ead71af77ad99e35b8e229a3991f7025746dfbdba917ad1a8607f8217d  teche_vermilion/cell_land_by_year.csv.gz
005b87980e014612e9ec1ec04cc1af2827902718452216c0e90b31cda8ed724d  teche_vermilion/cell_land_by_year_qc020.csv.gz
a4665da440380e73d05d522668ed26589b3313f3c39aa9bb85b0c73587d356ad  teche_vermilion/cell_physical_features.csv.gz
3115d2b78519d669c3eedf7981239434fd0d7a930cd900950eb73ff74e34881a  teche_vermilion/cell_process_features.csv.gz
29681e847636f1e2919030c3173b90a2687bfb0e6f8a928d1fb521eb0ff52ee6  teche_vermilion/cells.csv
be5f397b1929722feb504b014fa5980116b6ee1402210e9d5855dfc992b7ddce  teche_vermilion/t3_target.csv.gz
7369f50433008b78fe0e5b9948022ec3dfb113261a4e2f74494f10fb9f6c96ab  teche_vermilion/tide_stations_used.csv
892c8436b9b0c53b560d451227f1a1389a19e7ff9fa221b7679f30a568322f92  teche_vermilion/tile_qc_log.csv.gz
```

## HIST features for the extra basins (X-LT6, decision D14; added 2026-12-11)
`<basin>/cell_history_features.csv` (same 32 columns as `data/external/v8_3_history/cell_history_features.csv`) built by
`scripts/v8_3_extra_basins_history.py`, a thin wrapper that imports the UNCHANGED functions of `scripts/v8_3_history_features.py`
(substituting only the cell table and output directory) on the same USGS ScienceBase composite (parent item 5be09ce7e4b0b3fc5cf33e55;
the eleven pre-2010 circa-year rasters 1985-2009 in the git-ignored cache `data/raw/v8_3_history_cache/`). Grid check: 40 original cells
(20 Breton, 20 Barataria) recomputed through the wrapper with a different window extent reproduce the shipped original file exactly
(`--check`: 0 mismatches in all 24 numeric hist columns, max abs diff 0.0), so the extra cells use the same 100 m UTM 15N ix/iy convention.
Cells 5975 / 5684 / 5747 (Pontchartrain / Teche-Vermilion / Mermentau). No outcome column is read; the original outputs are untouched.
Higher NaN shares than in the original basins (hist_frac_converted_1km NaN: 818 / 1151 / 303 cells).
