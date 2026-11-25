# Guadalete estuary: qualification for a 1-4-year test of the frozen Bay Jimmy retreat rule

Metadata-only qualification, 25 November 2026. Reproduce with `python -m validation.guadalete_qualification`. Outputs are in
`results/guadalete_qualification/`: `layer_inventory.csv`, `candidate_pairs.csv`, `qualification_record.json` and
`summary.txt`. Nothing was scored. No geometry, coordinate, DSAS distance, rate or habitat area was read.

**Decision: pending a specific check.** The release contains dated marsh-habitat maps that give **5 candidate year pairs**
lying wholly within 1-4 years. Whether each pair yields a comparable marsh-edge position on fixed transects is a geometry
question. It must be fixed in a newly frozen protocol before any position is extracted.

## Source

- **Release:** Rodríguez-Rojo, Vergara Oñate, Del Río Rodríguez and Peralta González (2026), *Multi-decadal salt marsh
  dynamics and shoreline change along the northern bank of the Guadalete River (SW Spain, 1956-2022)*. Zenodo
  [10.5281/zenodo.24279815](https://doi.org/10.5281/zenodo.24279815), concept DOI 10.5281/zenodo.24279814.
- **Dates and version:** published 2026-11-16; record updated 2026-11-24; no version string.
- **Licence:** CC BY 4.0.
- **Related:** article doi:10.1016/j.jenvman.2026.130821 (not read) and the technical report Zenodo
  [10.5281/zenodo.24278232](https://doi.org/10.5281/zenodo.24278232). Only the report's abstract was read.
- **Retrieval:** anonymous HTTPS, HTTP 200, 25 Nov 2026. Each file matched Zenodo's size and MD5 and passed the ZIP CRC
  check. Files are kept in gitignored `data/raw/guadalete/` with `retrieval_log.json`.

| File | Bytes | SHA-256 | Used for |
| --- | ---: | --- | --- |
| [`03_DSAS_Analysis_north_GuadaleteRiver.zip`](https://zenodo.org/api/records/24279815/files/03_DSAS_Analysis_north_GuadaleteRiver.zip/content) | 602,458 | `d700c66b…cf22489` | DSAS layers: dates, counts and uncertainty fields only |
| [`02_Processed_GIS_Layers.zip`](https://zenodo.org/api/records/24279815/files/02_Processed_GIS_Layers.zip/content) | 233,254,481 | `eac59584…6753585` | Habitat layer catalogue; year, tide, CRS and category fields only |
| [`04_Data_Tables_Scripts.zip`](https://zenodo.org/api/records/24279815/files/04_Data_Tables_Scripts.zip/content) | 477,699 | `801f0fb1…d414b05f` | Uncertainty table, sheet names and CSV header only |
| [`README.pdf`](https://zenodo.org/api/records/24279815/files/README.pdf/content) | 165,817 | `49c312de…12171ce9c1` | Kept; text is CID-encoded and was not extracted |

- **Why `02` was downloaded:** the small DSAS ZIP has only two shoreline dates per run. The area workbook's sheet names
  showed habitat maps for seven more years, which met the condition for fetching the processed-geometry package.
- **Not downloaded:** `01_Raw_Data.zip`, the 3.04 GB raw orthophotos.

## What the data contain

- **DSAS package** (DSAS v6.1, EPSG:25829):
  - Two runs, 1956-2022 (416 transects) and 1978-2022 (435 transects).
  - Each transect has exactly **two** dated positions.
  - Dates are 1 October placeholders, effectively year-only. Uncertainty is 10 m.
  - The only leads are 66 and 44 years, so **0 of 3 DSAS pairs** fall within 1-4 years.
  - The rates (LRR, EPR, NSM, SCE) were not read; they use the full period.
- **Habitat polygons** (`Geodatabase_north_GuadaleteRiver.gpkg`):
  - **10 years: 1956, 1978, 1990, 2004, 2008, 2010, 2013, 2016, 2019 and 2022.**
  - Each year has the same four categories: medium marsh, low marsh, bare mudflat and natural channel.
  - All layers are labelled low tide (`Marea.baja`) and use EPSG:25829. The year is the only date field.
  - A marsh edge would be the boundary between marsh and mudflat or channel, derived from these polygons. That is a
    different construction from the DSAS edge lines, which exist only for 1956, 1978 and 2022.
- **Positional uncertainty** (publisher table, metres):

  | Year | Total positional error | Digitising | Georeferencing | Pixel |
  | --- | ---: | ---: | ---: | ---: |
  | 1956 | 3.19 | 3 | 0.4 | 1 |
  | 1978 | 3.07 | 3 | 0.4 | 0.5 |
  | 2022 | 5.03 | 5 | 0.5 | 0.25 |

  **No values exist for 1990-2019.**

## Candidate pairs

The frozen IV-2.1 rule was applied: a year-only date spans 1 Jan-31 Dec, and the whole possible lead must lie within
1.0-4.0 years. Of the 45 year pairs from the habitat maps:
- **5 are candidates:** 2008→2010 (1.00-3.00 yr), 2010→2013, 2013→2016, 2016→2019 and 2019→2022 (each 2.00-4.00 yr).
- 2004→2008 is `LEAD_UNRESOLVED` (3.0-5.0 yr).
- The remaining 39 are `LEAD_OUTSIDE_1_4`.

Pairs mixing a DSAS line with a polygon-derived edge would be `FEATURE_OR_SOURCE_MIX`.

## Exclusions and limits recorded now

- **No oil spill** is documented at this estuary, so this would be a geography-only, unoiled test. That is outside the
  oiled population behind r_BJ.
- The estuary is human-modified (coastal squeeze is described). Interval-specific disturbance is not documented.
- Year-only dates: exact flight dates (PNOA) are not in the files used.
- Uncertainty for the five candidate pairs is not published. The 2022 value alone (≈5 m) is comparable to a three-year
  Bay Jimmy forecast (≈6.6 m).
- **Independence:**
  - Geography: SW Spain, distinct from Bay Jimmy (LA), Grand Bay (MS) and Buzzards Bay (MA).
  - Source: no Guadalete DOI, author or file appears in `src/`, `validation/`, `models/`, `data/knowledge/` or `results/`.
    The "Cadiz" matches there refer to the Amoco Cadiz spill.
- **Published outcomes already encountered:** the companion report abstract states a mean retreat of **2.4 m/yr
  (1956-2022)** and net contraction of 78.4% (low marsh) and 44.3% (medium marsh), with subzones Z1-Z6 differing. Any
  later benchmark is therefore **not blind** to the long-term site rate, which is close to r_BJ (2.19 m/yr). The DSAS
  rates, intersect distances, areas and the article were not read.

## Pending checks (for the next session, under a new frozen protocol)

1. **Geometry.** Can the low- and medium-marsh polygon boundaries be turned into one marsh-edge crossing on fixed,
   cutoff-safe transects in each candidate year? Are the category definitions stable across 2008-2022? The protocol must
   fix the following before any position is extracted:
   - edge definition (low-marsh or any-marsh seaward boundary);
   - transect source;
   - crossing rules;
   - sign;
   - exclusion of channel-interior boundaries.
2. **Dates.** Obtain PNOA flight dates from an anonymous source. Otherwise score with year-only bounds and label every pair
   `YEAR_ONLY`.
3. **Uncertainty.** Decide before scoring how to treat 2008-2019, which have no published positional error.
