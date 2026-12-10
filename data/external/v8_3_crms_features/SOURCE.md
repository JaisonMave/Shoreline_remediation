# V8.3 CRMS / SSURGO / SoilGrids cell predictors (12,696 in-scope marsh-edge cells)

Built by `scripts/v8_3_crms_cell_features.py` (`python scripts/v8_3_crms_cell_features.py --fetch --check`; offline once the
caches below exist). Cell list: `data/demo/p5_sites.csv`, `status == "in_scope"`. No outcome column (`observed_rate`,
`lobo_pred`, `p2_heldout_M1`) and no `pre_rate` is read for feature construction. `--check` reads `water_*`, `fetch_mean_m` and
`pre_rate` only to print descriptive correlations among predictors. No model of `observed_rate` was fitted or evaluated.

## Sources and licence
- CRMS soil properties: CPRA of Louisiana, CRMS, CIMS "Soil Properties" export (cims.coastal.la.gov), acquired 2026-11-12;
  see `data/external/crms_soil/SOURCE.md` (sha256 of CSV 0bf7f73b...eeb50). Licence not found; CRMS disclaimer says public
  information, byline credit requested (applicability ASSUMED). Citation: "Coastal Protection and Restoration Authority (CPRA) of
  Louisiana. YYYY. Coastwide Reference Monitoring System-Wetlands Monitoring Data. Retrieved from CIMS database."
- CRMS site-year vegetation/hydrology: `data/external/crms/crms_marsh_site_year.csv`, copied from
  github.com/anamikadristi/coastal-marsh-vegetation-extreme-events (MIT; derived from CPRA CRMS, NASA MOD13Q1); `data/external/crms/README.md`.
- SSURGO map-unit and horizon values: USDA NRCS Soil Data Access (sdmdataaccess.sc.egov.usda.gov), queried 2026-12-10 at each cell
  point. SoilGrids v2.0: ISRIC rasters (files.isric.org), `bdod` and `soc`, 0-5 and 5-15 cm, mean, read at cell points over /vsicurl/.
  Licences for SSURGO/SoilGrids not checked in this repo (SoilGrids is distributed by ISRIC under CC BY 4.0 to the best of general
  knowledge, NOT verified here).

## Forecast-time rules (issue time 2010-01-01)
| group | window | forecast-time available? |
|---|---|---|
| `crms_soil_*` | CRMS soil samples 2006-03-23 to 2009-07-23 (<= 2009-12-31) | yes |
| `crms_sy_*` | CRMS site-years 2006-2009 (n years per site 1-4, median 4) | yes |
| `post_crms_*` | only samples dated 2016-08-10 to 2021-09-09 (none exist <= 2009, none in 2010-2015) | NO. Not forecast-time available; do not use in a forecast evaluation |
| `ssurgo_*`, `sg_*` | static soil survey / modelled grid, no sampling date; released well before / after 2010 and SoilGrids used covariates to ~2020 | quasi-static, LABELLED, argued not time-varying but NOT strictly forecast-time clean |
`crms_forecast_time_safe` = True marks the `crms_*` columns only; it does not cover `post_`, `ssurgo_`, `sg_`.

## Processing
1. Soil: each core (Station ID, date): mean over 0-24 cm weighted by overlap of each sample interval (e.g. "0 to 4") with 0-24 cm
   (intervals beyond 24 cm ignored; cores missing some depths use what exists, no depth-coverage threshold, no extrapolation).
   Core -> station mean over dates -> CRMS site (first 8 chars of Station ID) mean over stations; site position = mean station coordinates.
   Variables: bulk density g/cm3, organic matter %, organic density g/cm3, moisture %, soil salinity ppt (header-unlabelled whether porewater or extract).
   Pre-2010 sand/silt/clay, belowground biomass and total carbon: none exist (first records 2016+), hence `post_` columns (station-level same procedure, samples > 2009).
2. Site-year: mean over years <= 2009 of flood_gs_pct (% growing-season flooding), wlm_gs_mean (water level, source units), sal_gs_mean (ppt),
   ndvi_gs_mean (MODIS NDVI), cover_total (% vegetation cover). Modal marsh_type_base per site is in `site_summaries_pre2010.csv`;
   `crms_nearest_marsh_type_pre2010` gives the modal class of the nearest site within 10 km (descriptive; same-class restricted interpolation NOT done).
3. Interpolation: inverse-distance weighting, power 2, up to k=3 nearest sites that have a valid value for that variable within 10 km
   (great-circle; minimum distance floor 0.05 km). NaN if none. Columns: `crms_{soil,hyd,veg,post}_nearest_km` (nearest donor used for the lead variable of the group),
   `_n_used` (donors, 0-3) and `_n_other_basin` (donors whose nearest p5 cell lies in a different basin). Groups: soil = bulk density lead; hyd = flood_gs_pct lead
   (also wlm, sal); veg = ndvi lead (also cover); post = clay lead. Group nearest/n_used describe the lead variable only; other variables may have fewer donors.
   Site basin = basin of nearest p5 cell of ANY status (descriptive).
4. SSURGO: map unit at the cell point; per component, overlap-weighted mean of horizons over 0-24 cm (om_r %, dbthirdbar_r g/cm3, ec_r dS/m), then
   comppct_r-weighted across components. 41 map units. First pass lost 6 batches (300 cells) to HTTP 400; repaired with batches of 10 (0 blank mukeys remain).
   NaN where map unit has no horizon data (water, etc.). SoilGrids: bdod cg/cm3 /100 = g/cm3; soc dg/kg /10 = g/kg.
Caches committed alongside: `ssurgo_cell_mukeys.csv`, `ssurgo_horizons_cells.csv`, `soilgrids_cells_raw.csv`, `site_summaries_pre2010.csv`.

## Coverage (non-NaN share of cells)
| variable | barataria | breton | terrebonne | all |
|---|---|---|---|---|
| crms_soil_* (BD, OM, OD, moisture, salinity), crms_sy cover | 0.962 | 0.837 | 0.960 | 0.930 |
| crms_sy_flood / wlm / sal | 0.962 | 0.837 | 0.942 | 0.924 |
| crms_sy_ndvi | 0.910 | 0.837 | 0.846 | 0.871 |
| post_crms clay/sand/silt | 0.919 | 0.607 | 0.699 | 0.769 |
| post_crms bg biomass / carbon | 0.905 / 0.919 | 0.607 | 0.816 | 0.801 / 0.807 |
| ssurgo_* | 0.652 | 0.697 | 0.724 | 0.687 |
| sg_* (SoilGrids masks most marsh) | 0.164 | 0.104 | 0.061 | 0.116 |
Median nearest donor: soil 3.7 km, hydrology 3.8 km, vegetation 4.4 km, post 4.7 km.
Cells with >=1 donor from another basin (soil group): barataria 7.2%, breton 24.4%, terrebonne 3.2%. This matters for leave-one-basin-out:
interpolated values in a held-out basin can borrow from training basins (predictor data only, not outcome), most for Breton.

## Assumptions and limitations
- Site-level means pool stations; CRMS sites are sparse (399 sites, 382 with pre-2010 soil), cells are interpolated 0-10 km away: features are smooth
  regional fields, not cell measurements. Many cells share donors (effective sample size is far below 12,696; use basin/cell_2km-grouped validation).
- CRMS sites sit inland of the marsh edge; edge-cell conditions (waves, erosion) are not represented. Soil salinity vs porewater unresolved.
- Bulk density, organic matter and moisture are nearly collinear (|rho| 0.96-0.98 in the output); flood_gs_pct ~ wlm_gs_mean 0.98; soil salinity ~ sy salinity 0.74.
- Existing-predictor Spearman (pairwise): CRMS bulk density with water_1km_2010 0.37, pre_rate 0.27; organic matter -0.36 / -0.28; salinity with pre_rate 0.21; others |rho| < 0.2.
- SSURGO/SoilGrids are map/model products, quasi-static, with a source year not forecast-clean; SoilGrids has gaps over marsh (11.6% coverage) so is
  effectively unusable as a coastwide feature.
- Not agent- or expert-verified against CRMS metadata; units from CSV headers only.

## sha256
- `cell_crms_features.csv` (12,696 rows, 42 columns): e6e886a1f9ed617a5ab9b1ab9f0916ed0733b5f03650f320f65ce83b35e1b815
- `ssurgo_cell_mukeys.csv` ad13a5bb026f838917a108da7f541869ce2f328bf27ffb46609672afc0331b5f; `ssurgo_horizons_cells.csv` 4f8df1d5c77be990c798f7dbe5fe3ca0e76e8d3e980b92a62f909fc8569e38ed;
  `soilgrids_cells_raw.csv` c5b6986d71135ccf9e7947f5deaf8b19ee1ee99c565838d3690bfcb53396ac48; `site_summaries_pre2010.csv` 961c86121aebd1053c673c4b94b51a9b56c029e74af2667632081ca6a8a949ab
