# HT-1.0 revision-3 candidate covariates (derived), 8 December 2026

- Files: `cell_covariates.csv` (35,079 rows: one per in-scope edge cell; columns cell, region, site, fetch_mean16_m,
  fetch_wind_weighted_m, elev_navd88_m, elev_ground_m2, elev_rel_site_m), `wind_sectors.csv` (32 rows: share of wind
  energy from each of 16 compass sectors, per region), `SHA256SUMS.txt`.
- Built by `python scripts/ht_rev3_covariates.py all`. Raw downloads are kept in `data/raw/ht_rev3/` (Git-ignored) and
  are not committed. Used only by `validation/hier_transfer_rev3.py` (development; revision 3 not adopted, see
  `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` section 10).
- Every input predates its region's cutoff: Louisiana 2010, Texas 2012. No NAIP image after 2012 and no outcome is read.

## Sources

| Input | Source | Period | Rights as recorded |
| --- | --- | --- | --- |
| Land maps for fetch rays | USDA NAIP via Microsoft Planetary Computer STAC `naip`: 2010 Louisiana, 2012 Texas | 2010, 2012 | Public domain (USDA) |
| Hourly wind, Louisiana | NOAA CO-OPS API, station 8761724 Grand Isle, LA | 2005-2009 | Public domain (NOAA) |
| Hourly wind, Texas | NOAA CO-OPS API, station 8771013 Eagle Point, TX | 2006-2011 | Public domain (NOAA) |
| Lidar DEM, Louisiana | Louisiana Statewide Lidar (LOSCO / LSU), 5 m DEM quarter-quads, NAVD88 (GEOID99), feet; `https://data.ga.lsu.edu/lidar/2000_state/la_lidar_dem/`; 170 quarter-quad zips; quad index `https://maps.ga.lsu.edu/data/la_lidar_quads_LSU_2016A.geojson` | flown 1999-2000s | Free public download; cite "Atlas: The Louisiana Statewide GIS" (LSU). Licence terms not otherwise checked |
| Lidar DTM, Texas | USGS 3DEP `3dep-lidar-dtm` via Microsoft Planetary Computer, project TX_Galveston_2006 (TWDB/USGS), 2 m, NAVD88; 15 STAC items, all checked to be the 2006 project | 2006 | Public domain (USGS) |

The owner asked for these sources to be downloaded on 8 December 2026.

## Method and known problems

- Fetch: 16 rays per cell with the rules of `scripts/exposure_metrics.py`. The rebuilt land maps reproduce the stored
  mean fetch exactly (correlation 1.0, median absolute difference 0 m in both regions). The wind-weighted fetch
  weights each ray by the share of speed-squared from that compass sector.
- Elevation: median ground elevation of each 100 m cell, with at least 500 m^2 of ground. Hydro-flattened water (an
  exact value covering more than 5% of a panel; Louisiana values vary by panel) is masked panel by panel.
- Coverage: elevation for 11,478 of 14,892 Barataria, 1,939 of 12,339 Breton, 654 of 7,498 Terrebonne and 333 of 350
  Texas cells. Breton and Terrebonne are thinly covered by the 2000 survey.
- Datums: the CO-OPS stations publish no NAVD88 tie and the two surveys use different geoids and epochs. Texas absolute
  values sit about 27 m off the Louisiana values (not resolved). Only `elev_rel_site_m` (cell minus its site median)
  is used.
- Not checked: lidar vertical accuracy, vegetation bias in marsh ground returns, and wind-station siting changes.
