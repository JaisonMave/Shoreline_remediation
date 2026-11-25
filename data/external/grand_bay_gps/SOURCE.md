# Grand Bay NERR GPS marsh shorelines, 2013-2020: source manifest for protocol GB-1.0

Acquired 25 November 2026 for `docs/GRAND_BAY_GPS_PROTOCOL.md`. Rebuild with `python scripts/fetch_grand_bay_gps.py --nwi`
(downloads only if the raw files are missing, then verifies size, SHA-256 and ZIP CRCs).

## Source

- **Data release:** Terrano, J.F., Smith, K.E.L., Pitchford, J.L., Archer, M., and Brochard, M., 2021, *Shorelines from
  high-resolution WorldView satellite imagery, real-time kinematic global positioning data, and aerial imagery for 2013 to
  2020 for study sites within Grand Bay National Estuarine Research Reserve, Mississippi*: U.S. Geological Survey data
  release, https://doi.org/10.5066/P9W8TNQM. Publisher: USGS St. Petersburg Coastal and Marine Science Center. Edition 1.0,
  published 2021-07-23; metadata date 2021-11-29.
- **Field data originator:** Grand Bay National Estuarine Research Reserve (GBNERR), Mississippi Department of Marine
  Resources; published with the reserve's permission.
- **Terms:** Access constraints "None". Use constraints: "The U.S. Geological Survey requests to be acknowledged as
  originator of the data in future products or derivative research." Fees: none. Acknowledge USGS SPCMSC and GBNERR. The
  WorldView imagery products of this release were not downloaded.
- **Retrieval:** anonymous HTTPS GET, no redirects (final URL = original URL), HTTP 200, 25 Nov 2026 14:26-14:28 UTC.
  Full log with headers: `data/raw/grand_bay_gps/retrieval_log.json` (gitignored with the raw files).

| File (raw, gitignored in `data/raw/grand_bay_gps/`) | Bytes | SHA-256 | Server Last-Modified |
| --- | ---: | --- | --- |
| `Shorelines_GPS_2013_2020.zip` | 228,058 | `e4ada4c30675e2ff51e4a3612e56cfad3cedfb472bae0127adc95a792fd5161d` | 29 Nov 2021 |
| `GPS_pts_with_near_dist_2013_2020.zip` | 292,469 | `74629384985feb3fbc43be5ac9b344af7a82b31d59c86a888ff6e036b81260ad` | 29 Nov 2021 |
| `Site_descriptions.zip` | 18,934 | `1864e659c176297904bcea0e681fa306455ec56283c48f313894f9a1c066fd4d` | 29 Nov 2021 |
| `Shorelines_GPS_2013_2020_metadata.xml` (catalogue copy) | 30,056 | `29ecf85a7082fdc7f067711b924938570482dbc23aafa417db8b4d68055ae480` | 2 Aug 2021 |
| `Shorelines_GPS_2013_2020_metadata.html` (catalogue copy) | 75,608 | `8ef393fd80ecf0adcb5a8c6172bb11ed86e0d4fdc02a773e8fcc039d25df5a90` | 21 Sep 2021 |
| `Point_shorelines_GPS_2013_2020_metadata.txt` | 24,099 | `fa57142c6135228b1dd7bbed4da29efbfd809c812429b79de8e8a64564319d0a` | 29 Nov 2021 |
| `Grand_Bay_site_descriptions_metadata.txt` | 32,460 | `ece7fe4b8543c961b9014ff6e303f407b201f3493a96680f3b029cddfbc49239` | 29 Nov 2021 |
| `data_release_landing.html` (https://doi.org/10.5066/P9W8TNQM) | 16,155 | `738ceb1a28ff82a6e3f4f96a472517d455f276ddb95c42e5fea14155a82f1097` | 9 Sep 2026 |

All three ZIPs pass `zipfile.testzip()`. The GPS ZIP contains the shapefile set plus its own metadata (`.txt`, `.xml`).

## What the measurements are (metadata, read before any coordinate)

- **Feature:** RTK-GPS points 5-10 m apart along the vegetation-water boundary, "which typically represented the top of an
  erosional scarp"; where no scarp was visible, the most suitable dense-vegetation shoreline. Lines are "connect the dots"
  between points (XTools Pro); positions between points are interpolated.
- **Instruments:** Trimble R8 Model 3 (2013-2018; ±10 mm + 1 ppm RMS horizontal) and Trimble R10 (2018-2020; ±8 mm +
  0.5 ppm). The `Accuracy` attribute (5 m for all 289 lines) is a general aerial-imagery value from Hapke and others (2011)
  applied by the publisher; "A formal accuracy assessment ... has not been conducted". Operator interpretation of the edge is
  not quantified.
- **CRS:** NAD83 UTM zone 16N, metres. Bounding box −88.471897 to −88.391891 E, 30.321685 to 30.387815 N.
- **Dates:** 35 exact-day surveys, 2013-09-19 to 2020-11-13. The 3:00 PM time in `Date_` is a placeholder.
- **Records:** 289 polylines. 276 `Source = GBNERR`, 13 `Source = USGS` (five 2017 dates). `Type = GPS` throughout. The
  AMBUR fields `SHORE_LOC`, `CLASS_1-3` and `GROUP` are empty placeholders. `Id` is 0 on more than one record, so it is not a
  key; `record_index` (file order) is used.
- **Site identity:** the line file has no site field. The point file labels 11 sites (BHM, BSI, GBE, MBN, MBS, MBW, MET,
  PACM, PACN, PACS, SPAL) on 10 of the 35 dates. Its metadata says 2013-2015 dates were excluded, but the file contains
  2013-09-19, 2014-11-17 and 2015-06-11 points. **Defect:** its DBF fields `Northing` and `Easting` are swapped relative to
  the point geometry; GB-1.0 uses the geometry and checks the swap on every point.
- **Habitat (2021 site descriptions):** *Spartina alterniflora* and *Juncus roemerianus* salt marsh at all 11 sites, mostly
  scarped and muddy. GBE, BSI, PACM and PACS include "no scarp; gradual slope" plots with sandy sediment (two PACS plots
  bare).
- **Not established by the source:** Deepwater Horizon or other oiling, cleanup or treatment, restoration, armouring,
  construction, and storm impacts at these reaches.
- **Source overlap:** USGS releases doi:10.5066/P1HZES2R (Point Aux Chenes/Grand Bay 1848-2023) and doi:10.5066/P13VT3ET
  (five sites, 2020-2023) can republish the same reserve campaigns. A reach and campaign present in more than one release is
  one observation. No Grand Bay data is used by any registered model or earlier benchmark in this repository.

## Files in this folder (tracked)

| File | Content |
| --- | --- |
| `line_records.csv` | One row per line record: `record_index`, `Id`, `Date_`, `Year`, `Accuracy`, `Source`, `Notes`, `Type`, ISO `date`. No geometry and no `Shape_Leng`. |
| `point_site_dates.csv` | GPS point counts per site and date. No coordinates or `NEAR_DIST`. |
| `site_descriptions.csv` | 2021 plot descriptions without coordinates, elevations or distances. |
| `nwi_e2em_grand_bay.json` | USFWS NWI polygons with `ATTRIBUTE LIKE 'E2EM%'` over the padded bounding box (150 polygons: 144 `E2EM1P`, 6 `E2EM1N`), EPSG:26916, with the query and retrieval date (25 Nov 2026). Fetched after the GB-1.0 freeze. |
