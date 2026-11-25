# International shoreline cases: sources and access (Stage 1 of docs/INTERNATIONAL_VALIDATION_PLAN.md)

Acquired 25 November 2026. Machine-readable manifest: `source_manifest.csv`. Case registry: `cases.csv`. Endpoint
admission table: `endpoints.csv`. Loader and checks: `src/shoreline_remediation/intl_cases.py`.

## Files in this folder

| File | What it holds | Record class | How it was made |
| --- | --- | --- | --- |
| `cases.csv` | One row per case: spill, site, habitat, historical oil, documented oiling, an approximate study-area point with its source and precision | metadata | typed from the sources listed in each row |
| `endpoints.csv` | One row per case, endpoint and candidate model: scope, evidence status, reason code, citations, custodian, access status and the exact data request | admission | written before any external score was computed |
| `b120_stakes.csv` | Ram Island / Long Island stake survey: 41 stakes x 3 surveys x 3 variables, values as printed in feet with MS/NA flags | observed (transcribed) | `python scripts/transcribe_b120_stakes.py` from the PDF; self-checked against Table H-1 |
| `hebei_regional_pah.csv` | 18 sampling campaigns x 4 PAH groups: min, max and mean, ng/g dry weight | reported group summary | parsed from the Springer supplement (Table S1); cross-checked against the abstract |
| `amoco_recovery_windows.csv` | Published vegetation recovery-time windows for Brittany marshes | published window (secondary) | copied from the repository transcription and Hoff 1995 |

Transformations (feet to metres, increments, elapsed years) are computed by `validation/intl_benchmark.py` and stored in
`results/intl_validation/`, never written back here.

## Bouchard B-120, Ram Island (Massachusetts, 2003)

- **Retrieved:** the injury report PDF named in the plan (HTTP 200, 5,387,591 bytes, SHA-256 `4236f3b8...`).
- **Not redistributed:** the terms are unclear.
  - It is a draft prepared jointly by NOAA, USFWS, Massachusetts EOEEA and Rhode Island DEM.
  - Its listed authors include contractors (Research Planning, Inc. and ENTRIX, Inc.).
  - Neither the PDF nor the server response carries a licence statement.
- **Where it is kept:** locally at `data/raw/bouchard_120/` (gitignored). To fetch and verify it, run
  `python scripts/transcribe_b120_stakes.py --download`. That command downloads from the NOAA URL when the file is missing,
  rejects any file whose SHA-256 differs, and re-transcribes the table.
- **Check:** on 25 Nov 2026 a fresh download verified against the checksum and reproduced `b120_stakes.csv` byte for byte.
  Each transcribed row carries the source URL and SHA-256.
- **Raw data:** Table H-3 (report page H-9) lists every stake: site 1-41, location (RI Ram Island, LI Long Island), category,
  bare-band width, and scarp height, undercut depth and scarp-edge distance to stake at Oct05, Apr06 and Oct06 (ft).
  - Distance is 0.00 at Oct05 for every stake. It is therefore displacement from a per-stake origin, and positive means
    landward movement.
  - Site 10 lost its stake (MS) by Oct06. Site 20 was not assessed (NA) at Oct06, and site 5 has NA undercut values.
- **Transcription check:** N, minimum, maximum and mean of the one-year distance change reproduce Table H-1 for C, TR and TU,
  and the category counts reproduce the text (TU 18, TR 10, C 13).
- **Source inconsistencies (recorded, not corrected):**
  - Table H-1 prints a TU median of 0.15 ft, but the raw Table H-3 values give 0.53 ft. The text's statement that "medians are
    similar for all categories" follows the printed value.
  - The text says the surveys were in "October 2005, April 2005, and October 2006", but the table columns read Apr06. The
    table is used.
  - Sites 1-4 are Long Island controls, a different marsh. The text counts them among the 41 Ram Island study sites.
  - Table I-1 (historical erosion rates and oiling by marsh) is garbled in the text extraction and is not transcribed.
- **Not available:**
  - Stake coordinates. Figure H-3 shows them on aerial photographs only.
  - Exact survey days (month only).
  - Per-stake cleanup or planting history. The categories describe trampling status in October 2005, and the island received
    emergency planting in June 2003 and June 2004.
  - Pre-spill erosion. The report states that none exists for Ram Island.
- **Custodian and request:** see `endpoints.csv`, B120-RETREAT-B1-REFIT.

## Amoco Cadiz, Île Grande (Brittany, 1978)

- **Primary study (Baca, Lankford and Gundlach 1987, doi:10.7901/2169-3358-1987-1-459):** not retrieved. doi.org resolves to
  meridian.allenpress.com, which returned HTTP 403 with a JavaScript challenge for the article page and for the PDF link
  listed in Crossref (25 Nov 2026). Crossref confirms the title, authors and pages 459-464. A web search found no other
  hosted copy.
- **Accessible secondary summaries:** Hoff (1995) Table 1 (sediment removal, recovery in 5 to >8 years), and NOAA *Oil Spills
  in Marshes* Appendix B as already transcribed in `data/marsh_recovery_cases.csv` (B03 not treated, 4-5 years; B04 intensively
  treated, 4-12+ years).
- **Independence:** these windows are already training rows (B03, B04) and literature evidence (A014). They illustrate the
  case and cannot validate the models that used them.
- **Not available:** survey dates, transect and quadrat IDs, total cover, season, baseline oiling and treatment per marsh.
- **Custodian and request:** see `endpoints.csv`, AC-COVER.

## Hebei Spirit, Taean (South Korea, 2007)

- **KIOST record** (https://sciwatch.kiost.ac.kr/handle/2020.kiost/1199): metadata and abstract only ("There are no files
  associated with this item"). It identifies Kim et al. 2017, Arch Environ Contam Toxicol 73:93-102,
  doi:10.1007/s00244-017-0365-1.
- **Article:** subscription only (Springer "Buy article" page).
- **Supplement:** ESM 1 retrieved (HTTP 200, 21,243 bytes, SHA-256 `8be9b6ac...`). It holds Table S1, with per-campaign
  min-max (mean) of the 16 EPA PAHs, unsubstituted, alkylated and total PAHs from Dec 2007 to May 2015 (18 campaigns).
  - The file is not stored in the repository because Springer states no redistribution terms. The values are transcribed in
    `hebei_regional_pah.csv`. Re-download it from the URL in the manifest to verify the hash.
  - Cross-checks against the abstract:
    - The total-PAH means are 3800 (Dec 2007) and 88.5 (Apr 2008). The maxima are 71,200 and 1,700.
    - May 2015 is 54 times lower than the peak mean (3800 / 69.8) and 481 times lower than the peak maximum (71,200 / 148).
- **Not available:**
  - Station IDs, coordinates, station counts per campaign, sediment type, core depth, compound-level data, hopanes, detection
    limits, background stations and laboratory methods.
  - Units of the abstract's rate constants.
- **Custodian and request:** see `endpoints.csv`, HS-PAH-STATION.

## Map coordinates

Each external case has one **approximate study-area point** with its gazetteer source and precision (`cases.csv`). No station
location is plotted, because no accessible source gives one. Bay Jimmy uses the mapped NAIP edge-cell centroid from
`data/demo/p5_sites.csv`.
