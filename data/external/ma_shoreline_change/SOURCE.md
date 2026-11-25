# Massachusetts Shoreline Change Project, Buzzards Bay: site extract for protocol IV-2

Acquired 25 November 2026 for `docs/EXTERNAL_RETREAT_PROTOCOL.md` (IV-2.0 and Addendum A). Rebuild with
`python scripts/fetch_ma_shoreline_change.py`.

## Source

- **Data release:** USGS Open-File Report 2012-1183, Massachusetts Shoreline Change Project, 2013 update (DSAS v4.3).
  - Catalogue: https://pubs.usgs.gov/of/2012/1183/data_catalog.html
  - The ScienceBase copies of the later 2018/2021 updates returned HTTP 403 to automated requests, so they were not used.
- **Files used** (Buzzards Bay region, HTTP 200). The raw zips are kept local in `data/raw/ma_shoreline_change/`, which is
  gitignored, and are verified by SHA-256:

  | File | Bytes | SHA-256 |
  | --- | ---: | --- |
  | `BuzzardsBay_intersects_LTw.zip` | 1,136,292 | `5a959d6d54e358232cf9480f58b97f40cce4a1ba02b017140d84a2a7a1a25255` |
  | `BuzzardsBay_shorelines.zip` | 4,815,911 | `ffaf8d7e4c0403e3d692c46ff3f55bc655a951ee85d6f105e088e84d2d3b2fcd` |
  | `BuzzardsBay_transects_rates_LTw.zip` | 506,275 | `207ca3b62ed29a04b9c8422ccdb0196259f9e4b17e1b383f2c5017138b368376` |

- **Licence:** the metadata `Use_Constraints` says "Public domain data from the U.S. Government are freely redistributable with
  proper metadata and source attribution". Acknowledge the U.S. Geological Survey and the Massachusetts Office of Coastal Zone
  Management.
- **Salt-marsh test:**
  - Source: USFWS National Wetlands Inventory, MapServer layer 0
    (https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0).
  - Polygons with `ATTRIBUTE LIKE 'E2EM%'` (estuarine intertidal emergent) were queried in a ±0.02° box around each site
    centre and returned in EPSG:26986.
  - Saved with their query and retrieval date in `nwi_e2em_<site>.json`.

## What the measurements are (from the metadata, read before any value)

- **Feature:**
  - Historic shorelines (1844-1994 and 2009) are proxy **high-water lines (HWL)** from T-sheets and orthophotos. On marsh
    shores the 2009 HWL was digitised at "the outer limits of emergent marsh vegetation".
  - The 2000 shoreline is a lidar **mean high water (MHW)** contour.
  - Under IV-2 this is a **feature-proxy dataset (class P)**, not a field marsh-edge survey.
- **Distance:** `Distance` is metres along a fixed DSAS transect from an **offshore** baseline, so every value is negative.
  - Retreat (landward, positive) since the origin is −(Distance − Distance_origin).
  - **Independent check:** for every salt-marsh transect, end-to-end retreat equals the publisher's −NSM (net shoreline
    movement) to within 0.011 m (`site_transect_rates.csv`; `tests/test_external_retreat.py`).
- **Dates:** a date of 1 July marks a shoreline whose month and day are unknown (`YEAR_ONLY`).
- **Datum:** the HWL-to-MHW proxy bias is applied by DSAS only in rates, not in these distances. Pairs that mix the lidar MHW
  with HWL surveys are flagged `DATUM_MIX`.
- **Uncertainty** (`shoreline_dates.csv`, ± m):
  - 10.8 for 1844-1948.
  - 5.1 for 1972-1994.
  - 2.3-4.3 for 2009.
  - 2.3 for the 2000 lidar (from the metadata).

## Files in this folder

| File | Content |
| --- | --- |
| `site_intersects.csv` | Every intersect point of every transect whose latest point lies within 1,000 m of a site centre: original `Distance`, date string and X/Y, plus the site and distance to centre |
| `shoreline_dates.csv` | One row per shoreline date: sources, feature count, year-only flag, uncertainty (median, min, max) |
| `site_transect_rates.csv` | Publisher DSAS statistics (NSM, LRR, SCE) for those transects, used only to verify the sign convention |
| `nwi_e2em_<site>.json` | NWI salt-marsh polygons around each site, with their query |

## Sites (protocol Addendum A)

| Site | Spill | Class | Centre (source) |
| --- | --- | --- | --- |
| Wild Harbor River marsh, North Falmouth | barge *Florida*, 16 Sep 1969 | D2-proxy (different spill) | MassDEP Buzzards Bay GRP site BB-30 |
| Leisure Shores, Mattapoisett | Bouchard B-120, 27 Apr 2003 | S1-proxy | Brandt Cove Marina, formerly Leisure Shores Marina (low confidence) |
| Long Island, Fairhaven | Bouchard B-120 | S1-proxy | GNIS 614839 |
| Ram Island, Mattapoisett | Bouchard B-120 | T1-proxy | GNIS 614860 |

## Limits

- **Few surveys reach the marsh transects.** Only 1845, 1895, 1978/1982 and 1994 reach these transects, plus 2009 everywhere,
  1938/1975 at Wild Harbor, and 1978 at Ram Island (one transect). The 2000 lidar reaches none of them.
- **No post-2003 B-120 cutoff.** This release has no shoreline after 2009, so B-120 pairs span the spill.
- **Wild Harbor coverage:** only 2 of the 71 nearby transects pass the salt-marsh test. The DSAS transects follow the
  harbour's open shore rather than the interior of the Wild Harbor River marsh.
- **Oiling and treatment per transect are not documented.**

## Later editions checked for protocol IV-2.1 (25 November 2026; metadata and years only)

`python scripts/fetch_ma_shoreline_change.py --later-editions` writes two files:
- **`later_editions.csv`:** title, survey dates, lidar source and use constraints, parsed from the USGS FGDC metadata, with
  each metadata file's URL and SHA-256. The XML is kept locally in `data/raw/ma_shoreline_change/metadata/`.
- **`site_edition_coverage.csv`:** the shoreline years present within each site's 1 km envelope, from the Massachusetts CZM
  service *MA Shoreline Change Project (2018 Update)*, layer 12. These came from distinct-value queries with no geometry.

**Findings:**
- **"2018 update" shoreline:**
  - Survey: USGS CMGP Post-Sandy lidar, flown 16 Nov 2013 to 27 Dec 2014.
  - Feature: a mean-high-water elevation shoreline, at MHW = 0.6 m for Buzzards Bay. Crenulated sheltered coast uses the
    contour method (±2 m); there is no proxy-datum correction for sheltered shores.
  - Coverage: labelled 2013 at Leisure Shores, Long Island and Ram Island, and 2014 at Wild Harbor.
- **"2021 update" shoreline:** USACE NCMP lidar, flown 9 May to 5 Sep 2018. In Buzzards Bay it covers only the Westport and
  Dartmouth shore (longitude −71.12 to −70.93), so it reaches none of the four sites.
- **Not obtained:** the 2018- and 2021-update shoreline, transect and intersect files. They are served only by ScienceBase,
  which returned a Cloudflare challenge to automated requests. The MassCZM service gives shoreline years but not survey dates
  or uncertainty.
- **No position read:** no 2010-2018 shoreline position was extracted. Protocol IV-2.1 (Addendum B) excluded every candidate
  interval before extraction; see `results/intl_validation_iv2_1/`.
