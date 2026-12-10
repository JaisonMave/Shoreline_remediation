# SOURCE - V8.3 X-LT5 pre-2010 land-loss history predictors (HIST)

Built by `scripts/v8_3_history_features.py`; output `cell_history_features.csv` (12,696 P-BENCH cells; cell, basin, ix, iy, cell_2km, lat, lon from `data/external/v8_3_crms_features/cell_crms_features.csv`). Feature construction only: no retreat outcome was read.

## Source used
USGS data release "Land area in coastal Louisiana (1932 to 2016) - land area spatial data - multi-date composites for specific years" (Couvillion 2018; basis of USGS SIM 3381, Couvillion et al. 2017).
Parent item: https://www.sciencebase.gov/catalog/item/5be09ce7e4b0b3fc5cf33e55 . Metadata cites: Couvillion, B.R., 2018, ... U.S. Geological Survey data release, https://doi.org/10.5066/P99LJJZZ (DOI as stated in the ScienceBase item metadata).
Each period is its own child item "Circa YYYY Land Area in Coastal Louisiana - Spatial Data - Landsat TM": 30 m GeoTIFF, EPSG:32615 (UTM 15N, same CRS as the 100 m cell grid), values 1 = land, 2 = water, 0 = outside coverage. Classification: modified NDWI (green/MIR) thresholds plus supervised/unsupervised correction and manual recoding (FGDC metadata). The Landsat Collection 2 / Planetary Computer fallback was NOT needed and was not used.

Only the periods below were downloaded (the circa 2010-2016 items and the 1932-1977 items were never fetched). Scene dates are the `caldate` values in each item's FGDC metadata (cached in `data/raw/v8_3_history_cache/*_lw.xml`).

| Period | ScienceBase item | Landsat TM scene dates (YYYYMMDD) |
|---|---|---|
| 1985 | https://www.sciencebase.gov/catalog/item/5be09fc8e4b0b3fc5cf33e7d | 19850119, 19850126, 19851011, 19851203 |
| 1988 | https://www.sciencebase.gov/catalog/item/5be09fdce4b0b3fc5cf33e82 | 19871202, 19871204, 19880126, 19880128 |
| 1990 | https://www.sciencebase.gov/catalog/item/5be09fefe4b0b3fc5cf33e85 | 19901030, 19901101, 19901124, 19910214 |
| 1995 | https://www.sciencebase.gov/catalog/item/5be0a00ae4b0b3fc5cf33e87 | 19950910, 19950928, 19951005, 19951007 |
| 1998 | https://www.sciencebase.gov/catalog/item/5be0a01fe4b0b3fc5cf33e8a | 19980217, 19980224, 19980303, 19980310 |
| 1999 | https://www.sciencebase.gov/catalog/item/5be0a02fe4b0b3fc5cf33e8d | 19991024, 19991116, 19991118, 19991127 |
| 2002 | https://www.sciencebase.gov/catalog/item/5be0a049e4b0b3fc5cf33e90 | 20020103, 20020108, 20020202, 20020227 |
| 2004 | https://www.sciencebase.gov/catalog/item/5be0a0a2e4b0b3fc5cf33e96 | 20041013, 20041015, 20041105, 20041107 |
| 2006 | https://www.sciencebase.gov/catalog/item/5be0a0fce4b0b3fc5cf33e9b | 20061028, 20061104, 20061213, 20070125 |
| 2008 | https://www.sciencebase.gov/catalog/item/5be0a115e4b0b3fc5cf33e9e | 20080929, 20081001, 20081008, 20081026 |
| 2009 | https://www.sciencebase.gov/catalog/item/5be0a15ee4b0b3fc5cf33ea2 | 20091103, 20091105, 20091112, 20091114 |

## Licence statement
USGS data release, U.S. Government work; the metadata use constraint reads: "Acknowledgement of the U.S. Geological Survey, Wetland and Aquatic Research Center as a data source would be appreciated in products developed from these data, and such acknowledgment as is standard for citation and legal practices for data source is expected by users of this data. Sharing new data layers developed directly from these data would also be appreciated by WARC staff. As this dataset is intended for coars..." (acknowledge USGS WARC as data source). The metadata also states the data are intended for coastwide / basin-scale multi-decadal analyses and "may not be appropriate for analyses at finer spatial or temporal scales" (see caveats). No explicit licence identifier is given in the metadata; none is asserted here.

## Leakage statement
Every value uses only imagery dated 1985-2009. `check_pre2010()` rejects any period whose nominal year is > 2009 or any scene date on/after 2010-01-01 (latest scene used: 2009-11-14; the 2006 composite includes scenes up to 2007-01-25). `ITEMS` contains no post-2009 item and `stage_download` refuses one. No composite mixes pre- and post-2010 scenes, so no splitting was necessary. Unit tests cover the filter (a 2011 scene and a 2009 period containing a 2010 scene are rejected). No outcome file (observed_rate, pre_rate, T3, LT) is opened by the script.

## Construction
- 100 m cell land fraction per year = land/(land+water) over a 5x5 supersample (20 m spacing, nearest 30 m pixel) of the 100 m cell; NaN if < 50% of the cell is classified.
- hist_loss_rate_cell = -100 x OLS slope of land fraction vs calendar year over all 11 periods (>= 6 valid required); percentage points of land lost per year (positive = loss). hist_loss_rate_{250m,500m,1km}: same on the disc-mean land-fraction series (disc of radius R on the 100 m grid, centre-to-centre distance <= R, all grid cells of the window, not only P-BENCH cells).
- hist_frac_converted_{250m,500m,1km}: disc sum of (30 m pixels land in 1985 AND water in 2009) / disc sum of (land in 1985 with a valid 2009 class). Literal single-scene definition. NaN when < 0.25 cell-equivalents of 1985 land in the disc.
- Confirmed loss pixel (used for the two measures below): water in the last >= 2 periods (trailing run) AND land in >= 2 earlier periods; loss year = first period of the trailing water run (upper bound on the conversion year). This removes single-scene flicker.
- hist_dist_to_pre2010_loss_m: Euclidean distance from the 100 m cell centre to the nearest confirmed-loss 30 m pixel centre (30 m resolution; 0 = cell centre pixel is itself a loss pixel; cap 10 km, never reached: hist_dist_censored = 0 everywhere).
- hist_years_since_last_loss_cell / hist_years_since_last_loss: 2009 minus the latest loss year in the cell / in the 250 m disc (NaN if no loss; hist_any_loss_250m flags this). Minimum possible value is 1.
- hist_source = USGS_SIM3381_Couvillion2018_circa_land_water_30m.

## Coverage
All 11 periods cover 100% of the 12,696 cells in all three basins (Barataria 5,386, Breton 3,206, Terrebonne 4,104); hist_n_years_cell = 11 everywhere. Slopes 100% non-null. frac_converted 99.4-100% (NaN where no 1985 land in the disc), years_since_last_loss_cell 71-80% non-null (cells with no confirmed loss pixel in the cell), years_since_last_loss (250 m) 98-100%.

## Caveats
- Single-date marsh-edge land/water classifications are water-level and season sensitive; the mean land fraction of the cells jumps non-monotonically (e.g. 1995: 0.47, 1998: 0.72, 2009: 0.49), so cell-scale slopes are noisy; neighbourhood slopes are smoother. The producers state the product is for coastwide/basin scale analyses.
- Landsat 30 m georegistration error (about 1 pixel) can create spurious edge loss; confirmed-loss pixels are fragments along the whole marsh-edge, so the distance is small for almost every cell (median 30 m) and the 250 m years-since measure is nearly constant (value 1 for 93% of cells); both carry little cross-cell contrast and the modeller should not expect much from them.
- Periods are irregularly spaced (1985-2009, 11 composites), each an aggregate of 4 scenes in an autumn/winter window; "year" is the nominal circa year.
- The final composite (autumn 2009) precedes the 2010 NAIP flight by months; loss between them is not captured. Correlation of 2009 cell land fraction with the NAIP 2010 100 m land fraction is 0.65 (different sensors/classification).
- Expert/human verification of the classification was not performed here; USGS accuracy statements are in SIM 3381.
- WIS wave hindcast: not used (see report).
