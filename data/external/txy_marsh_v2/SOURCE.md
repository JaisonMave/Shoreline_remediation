# TXY marsh-retreat prefeatures: sources and methods

Generated: 2026-12-07. This record describes the corrected V2 pre-spill feature set. The protocol is not frozen, no outcomes were accessed, and no outcome metrics were computed.

## Study scope and interpretation

The physical transfer scope is fixed as ESI 10A marsh retreat along the Texas Upper Coast. The feature target is shoreline land loss/retreat, not an oil-effect estimate. Incident proximity is exploratory only; it is not used to select cohort cells or determine prefeature eligibility. No causal oil effect is claimed. Observed retreat can reflect multiple physical and environmental drivers.

## Sources and attribution

### NOAA shoreline classification

- **Source:** NOAA Office of Response and Restoration (OR&R), Environmental Sensitivity Index (ESI), Texas Upper Coast 2013; ESIL shoreline-type lines. The ESIL line layer was used, selecting records whose `ESI` field contains `10A`. The ESIP polygon layer was not used for the current cohort.
- **Attribution:** NOAA OR&R, *Sensitivity of Coastal Environments and Wildlife to Spilled Oil: Upper Coast of Texas: ESIL (ESI Shoreline Types - Lines)*. Acknowledge the originators, publishers, contributors, and sources. NOAA warns that the ESI maps are not for navigation and should not replace field surveys or consultation with relevant agencies.
- **Source URLs:**
  - https://www.fisheries.noaa.gov/inport/item/40833
  - https://www.fisheries.noaa.gov/inport/item/46697
  - https://response.restoration.noaa.gov/esi_download
- **Local raw files:** `data/raw/txy_v2/TX_UpperCoast_2013_Metadata.zip`, `data/raw/txy_v2/TX_UpperCoast_2013_Shapefiles.zip`, and extracted `data/raw/txy_v2/esil/esil.{shp,dbf,shx,prj}`.
- **Rights/use:** NOAA InPort reports no access constraints and no use constraints beyond the not-for-navigation warning and source acknowledgment request.

### USDA NAIP

- **Source:** U.S. Department of Agriculture (USDA), Farm Production and Conservation Business Center (FPAC-BC), Geospatial Enterprise Operations (GEO) Branch, National Agriculture Imagery Program (NAIP), 2012 imagery. The 54 opened items are dated 2012-05-22 through 2012-06-01; item IDs and dates are in `naip_2012_scene_inventory.csv`.
- **Attribution and source URLs:**
  - USDA FPAC-BC GEO Branch, National Agriculture Imagery Program.
  - https://catalog.data.gov/dataset/national-agriculture-imagery-program-naip-imagery
  - https://naip-usdaonline.hub.arcgis.com/
  - Planetary Computer catalog wrapper: https://planetarycomputer.microsoft.com/dataset/naip
- **Rights ruling:** The user explicitly ruled the underlying USDA source data public domain despite the Planetary Computer collection wrapper carrying a proprietary catalog label. This ruling was applied; the wrapper label was not treated as a licensing blocker.
- **Local raw raster:** `data/raw/txy_v2/land16.tif` (ignored by Git; 16 m, EPSG:32615; 2012 only). Raw NAIP COGs were not saved locally.

### USGS/NASA Landsat

- **Source:** U.S. Geological Survey (USGS) / National Aeronautics and Space Administration (NASA), Landsat 5 Collection 2 Level-2, queried from the Planetary Computer `landsat-c2-l2` collection. Only pre-spill epochs were used: A = 2000-01-01 to 2002-12-31 and B = 2009-01-01 to 2011-12-31; both restricted to April-October and `eo:cloud_cover < 30`. Scene IDs and processing decisions are in `landsat_prespill_scene_inventory.csv`.
- **Attribution and source URLs:**
  - USGS/NASA Landsat Collection 2 Level-2.
  - https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2
  - https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products
  - https://www.usgs.gov/faqs/are-there-any-restrictions-use-or-redistribution-landsat-data
- **Rights ruling:** The user explicitly ruled the underlying USGS/NASA source data public domain despite the Planetary Computer collection wrapper carrying a proprietary catalog label. This ruling was applied; the wrapper label was not treated as a licensing blocker. USGS source attribution is retained.
- **Local raw imagery:** Landsat COGs were streamed for processing and not saved as raw image files.

## Cohort and feature methods

- **Cohort:** 100 m EPSG:32615 grid cells intersecting NOAA ESIL lines with an `ESI` value containing `10A`; cell centroids are restricted to longitude [-94.96, -94.68] and latitude [29.28, 29.52]. There were 1,920 candidates. Sorted `(ix,iy)` rank-spaced sampling retained 350 cells before imagery processing.
- **NAIP land/water classification:** Existing `scripts/naip_edge_extract.py` per-tile Otsu thresholds on NDVI and NIR; land is where both exceed their tile thresholds. The resulting 2012 land/water raster is on a 16 m grid.
- **Water exposure features:** `water_1km_t0` and `water_250m_t0` are circular-disk water fractions computed from the 2012 `land16.tif` at cell centers. The disk radius in pixels is `int(radius_m / 16)`; the fraction denominator is valid land16 pixels, matching the circular-disk convention in `naip_edge_extract.py`. The 1 km feature is `water_1km_t0`.
- **Fetch features:** Mean of 16 compass-ray distances to first land, capped at 10 km; rays leaving the 12 km mosaic margin count as open water to the cap. `log_fetch = log(fetch_mean_m + 16)`.
- **Landsat pre-rate:** 2012 NAIP land/water interiors warped to 30 m and eroded by two pixels. Per-scene clear SWIR1 medians use at least 500 pixels per endmember and endmember contrast of at least 0.02. Epoch medians require at least five clear observations per pixel. `pre_rate = (land_fraction_A - land_fraction_B) * 100 / (2010 - 2001)` in m/year-equivalent land-loss units.
- **Prefeature subset:** 279 of 350 cells pass the predeclared valid-feature coverage/agreement gate: epoch A and B valid fractions >=0.90, 2012 land valid fraction >=0.90, and absolute difference between 2012 and epoch-B land fractions <=0.4. The other 71 are retained in `prefeatures.csv` with `eligibility_reason = failed predeclared coverage/agreement gate`. This is a data-validity filter, not an incident-exposure or reference-label gate.

## Access boundary and interpretation limit

Only 2012 NAIP and the pre-spill Landsat epochs above were requested/read. No NAIP imagery from 2014 or later and no post-spill outcome imagery or labels were requested/read. The 2012 raster is cached only under the ignored raw-data path `data/raw/txy_v2/`; no raw rasters or archives were copied into this external folder. The 279-cell subset is a predeclared valid-feature subset, not a causal or oil-exposed cohort.

## Raw input SHA-256 references

These are raw/ignored inputs, not included in `SHA256SUMS.txt`:

| Raw path | SHA-256 |
|---|---|
| `data/raw/txy_v2/TX_UpperCoast_2013_Metadata.zip` | `AF216AB3AAC9192C7D1136A340751428B4EE7F72B2E4628A65054D7199FBE097` |
| `data/raw/txy_v2/TX_UpperCoast_2013_Shapefiles.zip` | `145B736C6E9B0E4E6F2F00C0342592591988E2C3C6A7C9760CDA28771878FDF2` |
| `data/raw/txy_v2/esil/esil.shp` | `761F581D1C21A5A7B507DD3214693DC402DD7299D1EED68F85E922332F64C013` |
| `data/raw/txy_v2/esil/esil.dbf` | `AAC06C55F4D9DCC1D73A60E1181262AFF95693BE9E1DEB3D4BAE54939CAA28C9` |
| `data/raw/txy_v2/esil/esil.shx` | `448E391857502D3C53BFC0F3663DF9A1B6C9A6C6ED57043EC7EC34E9866954F4` |
| `data/raw/txy_v2/esil/esil.prj` | `84CF5B9A3C1A444F83AC30FF76F8C5035990223027BA69B2F4D628388ADCBD65` |
| `data/raw/txy_v2/land16.tif` | `CE4C31A2AC7EF7E5CA51D04BDC1E856414FF7D7278FB6CE12E4226B357850908` |

`SHA256SUMS.txt` lists derived files in this external directory only. Raw archives and rasters remain under the ignored raw path.
