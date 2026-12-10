# V8.3 data-acquisition survey, round 2 (availability only)

Status: availability probe only. No modelling, no outcome data read, no large downloads, no commits.
Checked 2026-12-10 from this environment with small HTTP requests (each response under about 1 MB).
Study bbox: lon −91.2 to −89.2, lat 28.9 to 29.9 (Terrebonne, Barataria, Breton Sound).
Reference: `data/external/v8_3_physical/SOURCE.md`, `docs/V8_3_LIMITATIONS_AND_RESEARCH_GAPS.md` §2.

Probe notes:
* "Reachable" means a successful HTTP response from the proxy during this session. It does not mean the full dataset was downloaded.
* Studied-area sizes are estimates from the bbox (about 194 km × 111 km, about 21,500 km²) unless stated otherwise.
* Licences are as stated by the provider page or STAC record where read. Where no statement was found, the entry says UNVERIFIED.

## 1. NAIP later years over the bbox (Microsoft Planetary Computer STAC)

* Reachable: yes. `POST https://planetarycomputer.microsoft.com/api/stac/v1/search`, collection `naip`, bbox [−91.2, 28.9, −89.2, 29.9], one datetime window per calendar year, `limit` 300.
* Collection record: `GET https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip` (HTTP 200). Its `license` field reads "proprietary". That is a catalogue field and conflicts with the public-domain statement in `SOURCE.md`. Licence: UNVERIFIED against the USDA FSA source page, which the proxy was not checked for.

| Year | Items returned (first page, limit 300) | Flight dates seen | GSD (m) |
|---|---|---|---|
| 2010 | 300 (capped; not fully paginated) | 2010-05-10 to 2010-08-01 | 1.0 |
| 2011 | 0 | none | – |
| 2012 | 0 | none | – |
| 2013 | 300 (capped) | 2013-09-26 to 2013-10-07 | 1.0 |
| 2014 | 0 | none | – |
| 2015 | 300 (capped) | 2015-04-30 to 2015-08-26 | 1.0 |
| 2016 | 0 | none | – |
| 2017 | 300 (capped) | 2017-09-08 to 2017-09-12 | 1.0 |
| 2018 | 0 | none | – |
| 2019 | 300 (capped) | 2019-07-07 to 2019-09-06 | 0.6 |
| 2020 | 0 | none | – |
| 2021 | 281 (below cap, so complete for this query) | 2021-11-15 to 2021-12-02 | 0.3 |
| 2022 | 142 (below cap, complete) | 2022-01-03 to 2022-01-30 | 0.3 |
| 2023 | 300 (capped) | 2023-04-30 to 2023-06-10 | 0.3 |
| 2024 | 0 | none | – |
| 2025 | 300 (capped) | 2025-05-13 to 2025-09-08 | 0.6 |

* Coverage: the bbox is covered by item footprints in 2010, 2013, 2015, 2017, 2019, 2021, 2022, 2023 and 2025. Full per-year counts and tile-footprint completeness were not established because pagination was not followed. UNVERIFIED for complete coverage.
* Resolution: 1.0 m (2010–2017), 0.6 m (2019, 2025), 0.3 m (2021–2023). Later resolutions need resampling to the 100 m cell grid and to the land/water rule used for 2010.
* Size: at 1 m, a full bbox 4-band pass is tens of GB; a per-year land/water mosaic at 16 m (as used for 2010) is about 36 MB per basin (from `SOURCE.md`). Estimate only.
* Blocker: none found for the STAC search. Flight-season differences (April–September for 2015 and 2019, versus autumn and winter for 2013 and 2021–2022) and different GSDs will affect the marsh-edge classification and need a noise-ceiling check. Not yet tested.

## 2. USACE Wave Information Study (WIS), Gulf of Mexico hindcast

* Reachable: NO. Blocked by environment network policy. The proxy returned HTTP 502 on CONNECT to `www.wis.usace.army.mil:443` and `chl.erdc.dren.mil:443`. Not worked around.
* Endpoint, years, resolution, licence, size: UNVERIFIED (not retrieved).

## 3. USGS CoNED topobathymetric model, northern Gulf / Louisiana

* Reachable: yes, for the ScienceBase record. `GET https://www.sciencebase.gov/catalog/item/61df2301d34ed79294021f13?format=json`, title "Topobathymetric Model of the Northern Gulf of Mexico, 1885 to 2021" (NGOM2, publication 2022-06-01). Its bbox (−93.9995 to −87.5072, 28.6991 to 31.1266) contains the study bbox.
* Also reachable: `GET https://sciencebase.usgs.gov/manager/item/61df2301d34ed79294021f13/...` for the `.tif.xml` metadata (4 KB, read). No useconst or licence text was found in that record: licence UNVERIFIED.
* Years: topography surveys 2002–2020; bathymetry 1885–2021 (per the metadata abstract). Pre-2010 vintage is therefore partial and tile-dependent. Vintage per tile UNVERIFIED.
* Resolution: 1 m topobathymetric DEM. CRS and vertical datum: NAVD88 per the abstract.
* Size: the COG `NGOM2_CoNED_Topobathy_DEM_1m_cog.tif` is listed as 490,947,154,103 bytes (about 491 GB) for the full model extent. Not downloaded. A study-area subset would need a windowed read (not tested). The metadata `.gdb.zip` is about 147 MB and the `.gpkg` about 523 MB.
* Blocker: full-extent size. Subsetting would need windowed COG access; untested. The CoNED model's vintage of 2002–2020 for topography is not the same epoch as the 2010 retreat baseline.
* Not found: a ScienceBase CoNED record specific to Louisiana beyond NGOM2.

## 4. NOAA CO-OPS water-level and wind stations, bbox, 2005–2009 data

* Reachable: yes. Metadata: `GET https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=waterlevels` (303 stations, 780 KB). Data: `GET https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=monthly_mean&datum=MSL&station=<id>&begin_date=20050101&end_date=20091231&units=metric&time_zone=gmt&format=json`. Public domain, per `SOURCE.md` (CO-OPS); UNVERIFIED on this run.
* Stations in the bbox and their 2005–2009 monthly coverage (months returned):

| Station | Name | Months (2005–2009) | Notes |
|---|---|---|---|
| 8760922 | Pilots Station East, S.W. Pass | 60 | full 5 years; already used for wind |
| 8761724 | Grand Isle | 58 | full 5 years; already used for wind |
| 8762075 | Port Fourchon, Belle Pass | 58 | full 5 years; not yet used |
| 8762482 | West Bank 1, Bayou Gauche | 54 | full 5 years; lake-sheltered per `SOURCE.md` |
| 8761927 | New Canal Station | 47 | full 5 years; lake-sheltered per `SOURCE.md` |
| 8764044 | Berwick, Atchafalaya River | 47 | full 5 years; outside the study bbox west edge (−91.24) |
| 8764227 | LAWMA, Amerada Pass | 45 | 2006–2009 only |
| 8761305 | Shell Beach | 16 | 2008–2009 only |
| 8761955 | Carrollton | 9 | 2009 only |
| 8760721 | Pilottown | no data | error: product not offered in period |
| 8764314 | Eugene Island | no data | error: product not offered in period |

* Resolution: point stations, 6-min to monthly means here.
* Wind: the CO-OPS `mdapi` `type=wind` query returned HTTP 400, so no extra wind-station list was retrieved this way. Station 8761724 sensors were listed (`/mdapi/.../stations/8761724/sensors.json?type=wind`). No additional wind station beyond the two in `SOURCE.md` was confirmed.
* Size: under 20 KB per station as monthly means. Trivial.
* Blocker: none for water levels. These are point series, not per-cell hydrodynamics. Hourly/6-min pre-2010 water-level data were not probed.

## 5. CPRA CRMS Surface Elevation Table (SET) and accretion data (CIMS)

* Reachable: yes. The CIMS data-download pages return HTTP 200:
  * `https://cims.coastal.louisiana.gov/DataDownload/DataDownload.aspx?type=surface_elevation` (SET)
  * `https://cims.coastal.louisiana.gov/DataDownload/DataDownload.aspx?type=accretion` (feldspar accretion)
  * The CRMS project list on the SET page shows project records. For example, AT-0002 covers 10/19/2009 to 01/22/2026. Download is by project, site or station through a web form, which returns a comma-delimited file.
* Coverage: CRMS stations are sparse. Count of stations in the study bbox: UNVERIFIED (the form was not submitted).
* Resolution: point stations; measurement interval 6 months to 2–3 years per the page.
* Licence: the page carries a CPRA disclaimer ("Information that fulfills this data request has been carefully prepared from the best available sources of data"). The full terms were not located in this session: UNVERIFIED.
* Size: small once filtered to the study bbox.
* Blocker: station selection and file retrieval need the web form (a manual-looking interaction). Not automated here. No blocker from the network.

## 6. USGS or CPRA shoreline and marsh-edge datasets with repeat positions after 2015

* USGS ScienceBase "Louisiana" shoreline-change items (for example "Louisiana: shorelines (1853-2001) used to calculate shoreline change rates", ID 582ca4b7e4b04d580bd3790b; and the ST regression transects, ID 582ca4ace4b04d580bd378fb):
  * Reachable: yes (metadata HTTP 200). Bbox −90.96 to −88.81, 29.03 to 30.06.
  * Scope: these are **sandy ocean beaches** (barrier shorelines) per the abstract, not marsh edges. Years end at 2001 for the shorelines and the record is dated 2017. Not suitable for a 2010–2015 marsh-edge second interval. Licence: UNVERIFIED.
* CPRA land-water classification records on ScienceBase (repeat classifications, marsh edge):
  * BS-16 South Lake Lery (ID 6401010dd34edc0ffaf4f0a4): classifications for 2012-11-14 and 2018-11-16. Bbox −89.8785 to −89.7933, 29.7690 to 29.7992 (inside Breton Sound bbox). Files: `BS_16_2012_landwater_classification.zip` (8.2 MB) and `BS_16_2018_landwater_classification.zip` (9.9 MB). Links: `lacoast.gov`. Licence: UNVERIFIED.
  * TE-46 West Lake Boudreaux (ID 63dab9f0d34e9fa19a988b19): 2021-11-30 classification, PDF and JPG only (bbox not provided). A 2012 classification also exists (ID 67c73f03d34ea599a3b9a114; not inspected).
  * BA-35 Pass Chaland to Grand Bayou Pass (ID 611556b5d34ef38cf11d48f4): 2016 habitat classification (JPG and PDF, bbox not provided). Terrebonne/Barataria location UNVERIFIED.
* Resolution and classification method: UNVERIFIED from the records read.
* Blocker: these cover project areas, not the full bbox, and classification products are not full-coverage time series.

## Blocked or unverified summary

| Candidate | Status |
|---|---|
| WIS hindcast (ERDC THREDDS, WIS site) | Blocked by environment network policy (proxy HTTP 502 on CONNECT) |
| CoNED beyond NGOM2 (USGS CoNED landing page) | HTTP 403 from the USGS page; NGOM2 record reachable via ScienceBase |
| CRMS SET / accretion | Reachable, form-based |

## Ranked recommendation

Ranked by expected support for a second retreat interval (the first priority in §2 of the limitations doc) and for per-cell hydrodynamics:

1. **NAIP 2015 and 2019** (STAC, reachable). Direct second retreat interval 2010→2015 and 2015→2019, and a temporal hold-out. 2015 keeps 1.0 m GSD, so the 2010 pipeline can be reused. 2019 is 0.6 m. Check flight season (2015 is April–August; 2010 is May–August) before comparing edges.
2. **CPRA land-water classifications, BS-16 2012/2018** (reachable, 18 MB total). Repeat marsh-edge positions after 2015, inside Breton Sound. Use as an independent check of the NAIP-derived edge, and for a small-area noise ceiling. Not basin-wide.
3. **CoNED NGOM2 1 m DEM** (reachable metadata). The most direct source for per-cell nearshore elevation and bathymetry, which the limitations doc ranks as missing. Requires a windowed COG read; the full file is about 491 GB and was not downloaded. Vintage is mixed (topography 2002–2020).
4. **CO-OPS monthly water levels 2005–2009** at Port Fourchon, Bayou Gauche, New Canal and Berwick (reachable). Context for water-level and tide-range variation, but only at stations, not per cell. Low cost.
5. **CRMS SET and accretion** (reachable via form). Sediment and elevation change at sparse stations; supports the sediment/elevation gap but is not per-cell.
6. **USGS Louisiana shoreline-change** (reachable). Sandy beaches, not marsh edges. Low relevance for this study.
7. **WIS hindcast** is the best candidate for modelled waves but could not be reached (blocked by environment network policy).

## Scope and honesty notes

* No outcome, no model fit, no validation was run. These are availability facts only.
* Nothing from the Texas post-2018 hold-out was probed or used.
* Licence statements not seen in the records read are marked UNVERIFIED. No licence was inferred from the URL.
* Raw probe responses were kept in the session scratchpad, outside the repository.
