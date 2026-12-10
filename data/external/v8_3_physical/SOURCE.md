# V8.3 physical predictors of marsh-edge erosion (`cell_physical_features.csv`)

One row per `status=="in_scope"` cell of `data/demo/p5_sites.csv` (12,696 rows: Barataria 5,386; Terrebonne 4,104; Breton 3,206),
keyed by `cell` ("ix_iy", cell centre = (ix*100+50, iy*100+50) m, UTM 15N; verified against lat/lon to <1 m). Built by
`scripts/v8_3_physical_features.py` (stages `mosaic`, `wind`, `hurdat`, `features`; about 12 min mosaics, 5 min wind download,
under 1 min features). **`observed_rate` is never read.** No model of the outcome was fitted or evaluated.
Retrieved/built 2026-12-10. sha256 of the CSV: `2ccc289f94925405fdb95c3e2f8b1b7d22592d627e44d6f1df601345483737e4`.

## Forecast-time status
* Every column without a prefix uses 2010 NAIP imagery (flown 2010-05-10..2010-07-31) and/or 2005-2009 wind: **available at forecast time**.
* `prestorm_*`: HURDAT2 tracks of Katrina/Rita 2005, Gustav/Ike 2008 and any storm 2005-2009: before forecast time, allowed.
* `retro_*`: Hurricane Isaac 2012 and storms 2010-2015 (outcome window): **retrospective, not available at forecast time**.
  Do not use as a forecast predictor. (Storms are not separated by cell flight date: Bonnie, late July 2010, overlaps the 2010 flight window.)

## Sources
| Data | Organisation, title, URL | Accessed | Licence | Resolution / CRS |
|---|---|---|---|---|
| Land/water 2010 | USDA FSA National Agriculture Imagery Program (NAIP) 2010, via Microsoft Planetary Computer STAC `naip` (https://planetarycomputer.microsoft.com/api/stac/v1) | 2026-12-10 | public domain (US government) | 1 m source, aggregated to 16 m; EPSG:32615 |
| Wind | NOAA CO-OPS Data API, product `wind` (https://api.tidesandcurrents.noaa.gov/api/prod/datagetter), stations 8761724 Grand Isle and 8760922 Pilots Station East, S.W. Pass; 6-min, metric, GMT, 2005-01-01..2009-12-31 | 2026-12-10 | public domain | point stations |
| Storm tracks | NOAA NHC HURDAT2 Atlantic best track, `hurdat2-1851-2025-092326.txt` (https://www.nhc.noaa.gov/data/hurdat/) | 2026-12-10 | public domain | 6-hourly (linearly interpolated to hourly) |

Raw downloads and the three basin mosaics (`land16_<basin>.tif`, float32 land=1/water=0/NaN no data, ~36 MB) are in
`data/raw/v8_3_physical_cache/` (git-ignored). The mosaic uses the existing rule of `scripts/exposure_metrics.build_land16`
(per-tile Otsu thresholds on NDVI and NIR). Valid share of mosaic: Barataria 0.849, Breton 0.848, Terrebonne 0.769 (Gulf/outside tiles).
The old `data/external/p1/naip2010_land16.tif` covered only part of Barataria; three new per-basin mosaics (12 km margin) replace it for this work.

## Columns (units)
* `land_pixel_at_cell_2010` (0/1): land flag of the 16 m pixel at the cell centre. `wind_station`, `wind_station_dist_km`: nearest of the two stations (km, UTM straight line).
* `fetch_<bearing*10>_m` (m, 16 columns, e.g. `fetch_0225_m` = bearing 22.5 deg): distance from the cell centre, towards the compass bearing from which wind blows, to the first land pixel after the first water pixel; cap 10,000 m; leaving the mosaic counts as open water. `fetch_mean16_m`: mean of the 16.
* `shore_normal_deg` (deg, compass bearing of the seaward normal = steepest decrease of the land field Gaussian-smoothed with sigma 100 m; NaN if gradient < 1e-5/m, none); `shore_gradmag_per_m`.
* `land_frac_100m|250m|500m` (0-1, disk, valid pixels only); `mosaic_valid_frac_250m|500m`; `edge_px_density_250m_per_km2` (land pixels with a 4-neighbour water pixel per valid km2, pixel counts not metres); `n_land_patches_500m` (4-connected land patches touching the 500 m disk) and `_min10px` (patches of >=10 pixels, about 2,560 m2).
* Wave climatology (hourly wind 2005-2009 binned into 16 sectors x 0.5 m/s; share of all valid hours; calm hours kept):
  `wave_power_mean_w_m` (W/m per crest length, depth 1.5 m), `wave_power_mean_w_m_d1p0`, `_d2p5` (depth sensitivity 1.0 and 2.5 m), `wave_power_p90_w_m` (hour-weighted 90th percentile, d=1.5), `wave_height_mean_m` (mean Hs, m, includes calm hours), `wave_period_mean_s` (mean Tp over hours with waves), `exposure_dir_weighted_fetch_m` (fetch weighted by sector share x U2 mean, m), `dom_wave_dir_deg` (bearing from which most wave power arrives), `dom_wave_dir_power_share`, `shore_cos_to_dom_wave_dir` (cos of angle between seaward normal and dominant wave direction, 1 = facing), `wave_power_onshore_w_m` (sum over sectors of P_sector x max(0, cos(normal - sector))), `wave_power_onshore_frac`, `wind_mean_speed_ms`, `wind_u2_mean_m2s2` (station values).
* Storms: `<prefix>_<storm>_min_dist_km` (km to track polyline, hourly-interpolated), `_vmax_kt_at_closest` (kt, interpolated HURDAT2 maximum sustained wind at the nearest track point), `_right_of_track` (+1 right, -1 left of the direction of motion). Storms: `retro_isaac2012` (AL092012), `prestorm_katrina2005` (AL122005), `_rita2005` (AL182005), `_gustav2008` (AL072008), `_ike2008` (AL092008). Aggregates over storms reaching >=34 kt: `*_storm_min_dist_km_<period>_any`, `*_n_storms_within_200km_<period>`, `*_max_vmax_kt_within_200km_<period>` (period 2010_2015 retro; 2005_2009 prestorm). Storms within 200 km 2010-2015: Bonnie 2010, Lee 2011, Isaac 2012, Karen 2013; 2005-2009: Arlene, Cindy, Katrina, Rita 2005, Gustav, Edouard, Fay 2008, Ida 2009.
* NaN: none (0 of 12,696 cells in any column).

## Wave model and assumptions
* Young & Verhagen (1996, Coastal Engineering 29, shallow-water fetch-limited growth; coefficients entered from memory, **to verify**) give Hs and Tp from 10 m wind U, fetch F and constant depth d. The deep-water limit is Hs = 0.241 U2/g (checked). Energy flux P = rho g Hs2/16 x Cg, with Cg from the linear dispersion relation at Tp and d (reduces to rho g2 Hs2 Tp/(64 pi) in deep water); rho = 1000 kg/m3. Rationale for wave power as an erosion driver: Marani et al. 2011 (GRL, to verify) and Leonardi, Ganju & Fagherazzi 2016 (PNAS, to verify; roughly linear erosion-wave power relation).
* Assumed constant open-water depth 1.5 m (sensitivity 1.0 and 2.5 m); real bathymetry not used. Sector fetch is the single bearing ray at the sector centre (no +-12 deg averaging), no wind-setup/water-level modulation, no wind-height correction (anemometer heights not checked), waves limited by fetch not by wind duration.
* Wind is point data from only two stations; each cell takes the nearest. Terrebonne cells (all 4,104) use Grand Isle, 50-117 km away; only 270 Breton/Barataria cells use Pilots Station East.

## Data gaps and limitations
* Grand Isle valid hours by year (>=5 of 10 six-minute values): 2005 0.96, 2006 0.98, **2007 0.41 (Feb-May, Dec missing)**, 2008 0.82 (Oct missing), 2009 0.86. Pilots Station East: 2005 0.58 (Aug-Dec missing, i.e. Katrina/Rita storm hours absent), **2006 0.18**, 2007 0.56, 2008 0.71, 2009 0.54, with large spring gaps: the climatology is biased toward summer/autumn and under-weights winter cold-front winds. Other stations in the area (Pilottown, Shell Beach, Port Fourchon, LAWMA, Eugene Island) have no pre-2010 wind data; New Canal (8761927) and Bayou Gauche (8762482) are inland/lake sheltered and were not used.
* 2005-2009 wind is a short climatology, includes hurricane hours where the station reported, and is not the 2010-2015 wind. Cells share one climatology per station, so cross-cell variation in the wave columns is driven mainly by fetch (correlation with fetch_mean_m about 0.95); they add little independent information beyond direction weighting.
* The 2010 land mask has per-tile Otsu thresholds, speckle and tidal-stage effects; edge density and patch counts at 16 m are sensitive to classification noise. Fetch ignores narrow-channel geometry and vegetation.
* HURDAT2 best-track winds are not local surface winds; distance/side are proxies for surge/wave exposure.
* This file contains no observed outcomes and no validation of predictive value. Software checks only; not scientific validation.

## Self-check results (software validation, not outcome validation)
* Own 16-direction mean fetch vs existing `fetch_mean_m`: Pearson r = 0.9999, median abs difference 0.0 m, 99.9% within 100 m.
* 1 - `land_frac_250m` vs existing `water_250m_2010`: r = 1.0000.
* Correlations of `wave_power_mean_w_m` with existing predictors: fetch_mean_m 0.95, water_1km_2010 0.52, water_250m_2010 0.33, pre_rate 0.22.
