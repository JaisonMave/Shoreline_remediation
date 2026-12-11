# v8_3_pm4_inputs: derived input tables for X-PM4 (V8.3, decision D18)

Built 2026-12-11 by `scripts/v8_3_pm4_download.py` and `scripts/v8_3_pm4_inputs.py [elev|wave]`. No outcome (retreat, cover, PAH) was
read; nothing is fitted. Raw downloads are in the git-ignored `data/raw/v8_3_pm4_cache/` (NOAA CO-OPS hourly water level, 6-minute wind).
Definitions below were fixed before any simulator comparison.

## cell_land_elevation.csv.gz, site_land_elevation.csv.gz (land-only platform elevation)
* Sources: USGS CoNED NGOM2 1 m topobathy DEM (NAVD88; same COG and windowed read as `scripts/v8_3_process_features._f1_group`, see
  `data/external/v8_3_process/SOURCE.md`) and the 2010 NAIP 16 m land/water mosaics already used by the physical features
  (`data/raw/v8_3_physical_cache/land16_<basin>.tif`, `data/raw/v8_3_extra_basins/<basin>/land16.tif`, `data/raw/v8_3_site_features_cache/`).
* Definition: `elev_land_median_m` = median of the finite CoNED pixels of the 100 m x 100 m window (centred on the cell/site) whose
  mosaic pixel is land (value >= 0.5; unknown mosaic pixels excluded). `n_land_px`, `n_valid_px`, `n_mask_known_px` are pixel counts
  (10,000 per window). The window is registered to the mosaic by metre offsets from the cell centre; the 1-2 m NAD83(2011)/WGS84
  difference is ignored. The land-only value is USED where `n_land_px >= 100`; otherwise the PM-L proxy is used and the row is flagged.
* Coverage: 30,102 cells (12,696 original + 17,406 extra-basin rows of the three extra basins), 30,021 (99.7%) with >= 100 land pixels
  (per basin 99.4-100%). CRMS sites: 341 sites; a NAIP 2010 mosaic covers 269; 261 have >= 100 land pixels (80 sites fall back to the PM-L
  CoNED window median).
* Caveats: CoNED is a mixed-epoch (2002-2020) lidar composite, biased high under dense marsh vegetation (decimetres, uncorrected).

## cell_gated_wave_power.csv.gz, gated_wave_groups.csv (tide-gated incident wave power)
* Water level: NOAA CO-OPS `hourly_height`, datum MSL, metric, GMT, gauges already in the repository (Grand Isle 8761724, Port Fourchon
  8762075, Eugene Island 8764314, Shell Beach 8761305, LAWMA Amerada Pass 8764227, Pilottown 8760721) plus Pilots Station East 8760922.
  A gauge is usable in a window if >= 90% of the window's hours are valid (Eugene Island starts in 2015 and Pilottown is below 90%, so
  neither was used; used gauges and cell counts are in `gated_wave_groups.csv`). Each cell uses the nearest usable gauge.
* Wind: NOAA CO-OPS 6-minute wind at the cell's existing `wind_station` (Grand Isle or Pilots Station East), hourly mean speed and
  vector-mean direction, >= 5 records per hour (rules of `v8_3_physical_features.read_wind_hourly`).
* Per-hour onshore power P(class, cell): Young & Verhagen (1996) fetch-limited Hs, Tp from the cell's 16 fetch sectors, constant
  open-water depth 1.5 m, linear-theory energy flux (1/16) rho g Hs^2 Cg, times max(cos(shore normal - wind-from bearing), 0); class = 16
  sectors x 0.5 m/s speed bins. This reproduces the PM-L `wave_power_onshore_w_m` to 5e-4 W/m when run on the 2005-2009 wind.
* Gate (Marani et al. 2011 definition: power only while the water level is above the marsh platform):
  `p_onshore_gated_w_m` = (1/H) sum_h P(class_h) 1[WL_h > zr]; `p_onshore_ungated_hourly_w_m` = (1/H) sum_h P(class_h); H = hours with both
  wind and water level valid. `p_onshore_ungated_d08_w_m` = the ungated mean with depth 0.8 m (Valentine 2021 definition).
  `flooded_hours_frac` = mean 1[WL > zr]. zr = platform elevation relative to MSL = z_land-only - (MHW_navd88 - TR/2) (the simulator's
  MSL = MHW - TR/2 convention; gauge MSL assumed equal to the cell MSL).
* Windows: `w2010_2025` (erosion rows) and `w2010_2014` (LANDSAT 1999-2008 and HIST 1985-2009 rows: the earliest 5 available years, FLAGGED
  stationarity assumption). Over all cells the gated power is 48% of the ungated hourly power; mean flooded fraction 0.43 (2010-2025).
* Limitations: depth of wave generation not tied to the water level; gauge water levels (open coast/bay) are not marsh-interior levels;
  tidal epochs not harmonised; one cell has no fetch-based power (NaN) and is not in any scored row.
