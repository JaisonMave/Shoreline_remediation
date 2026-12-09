# V6.2 dataset provenance and licensing record

Scope: datasets used in V6.2 Session 2 (habitat definition evidence for the 259 external map points, the HQ-1.0 reference
labels and the input-quality audit), as recorded in the repository on 2026-12-09. This is a provenance record, not a legal
opinion. Where the repository does not record a licence, the entry says so and must be verified by a person before any
redistribution. Raw caches under `data/raw/` are Git-ignored and are not redistributed by this repository.

## Licence status key

- **Recorded with wording**: the licence name and the attribution wording are in a repository file.
- **Named only**: the repository names a licence or paraphrases its terms, but does not hold the wording.
- **Not recorded in repo - verify**: no licence statement found in the repository files read for this record.

Generally known licences are shown "(to verify)" where the repository does not itself quote the licence text.

## Dataset table

| Dataset | Version / edition | Provider | Access URL / endpoint | Retrieval date | Resolution | Temporal coverage | Role in V6.2 Session 2 | Licence as recorded in repo | Licence status |
|---|---|---|---|---|---|---|---|---|---|
| ESA WorldCover | 2021, v200 | ESA WorldCover project; via Microsoft Planetary Computer | STAC `https://planetarycomputer.microsoft.com/api/stac/v1` (collection `esa-worldcover`); tiles `ai4edataeuwest.blob.core.windows.net/esa-worldcover/v200/2021/map/` | 2026-12-09 (build date; per-tile retrieval not recorded separately) | 10 m | 2021 | P1 definition input | CC BY 4.0 (c ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium) | Recorded with wording |
| Global tidal marshes | 2020, v2.6 (Zenodo record 8420753, published 2023-10-09) | Worthington et al.; Zenodo, doi:10.5281/zenodo.8420753 | `https://zenodo.org/api/records/8420753/files/tidal_marsh_v2_6.zip/content` | 2026-12-09 (one-off download in the build; MD5 checked) | 10 m | 2020 | P1 definition input | CC BY 4.0 (name and citation) | Recorded with wording (name and citation; full licence text not stored) |
| JRC Global Surface Water | v1.3 (occurrence and transitions, 1984-2020) | JRC; Pekel et al. 2016, Nature 540, 418-422, doi:10.1038/nature20584 | `ai4edataeuwest.blob.core.windows.net/jrcglobalwater/occurrence/` and `.../transitions/` (via Planetary Computer) | 2026-12-09 | 30 m, nearest-resampled to 10 m | 1984-2020 | P1 definition input | "Copernicus programme; free use with attribution" (paraphrase) | Named only |
| Sentinel-2 L2A | L2A (processing baselines 04.00 and later use the -1000 offset); STAC `sentinel-2-l2a` | Copernicus / ESA; via Microsoft Planetary Computer | `https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a/items/...` | 2026-12-09 | 10 m (B11 20 m, bilinear to 10 m) | June-September 2020, 2021, 2022; tile cloud cover <= 60 % | P1 definition input | "Free and open licence"; attribution "Contains modified Copernicus Sentinel data [2020-2022]" | Named only |
| Landsat 8 Collection 2 Level-2 | C2 L2 (STAC `landsat-c2-l2`) | USGS; via Microsoft Planetary Computer | `https://planetarycomputer.microsoft.com/api/stac/v1` (collection `landsat-c2-l2`) | 2026-12-08 (V6.1 build; not a Session 2 retrieval) | 30 m | 2013-2015 and 2020-2022, April-October, cloud < 30 % (V6.1 trend) | Not a Session 2 habitat input. V6.1 edge-trend input. Role in V6.2 to confirm | Public domain (USGS) | Named only |
| USDA NAIP | 2021 (US points) | USDA FPAC-BC; via Microsoft Planetary Computer (collection `naip`) | `https://planetarycomputer.microsoft.com/api/stac/v1` (collection `naip`) | Session 2 retrieval date not recorded in the files read; V6.1 check 2026-12-08 | 1 m | 2021 | Input-quality comparison; R4 screening (image-check method, not ground truth) | Public domain (USDA NAIP) | Named only |
| USDA NAIP (earlier work) | 2010, 2012 (Louisiana also 2013, 2015, 2017; Texas 2012) | USDA FPAC-BC; via Microsoft Planetary Computer | `naip` collection (as above) | 2026-11-11 (Louisiana EXT-NAIP entry); 2026-12-08 (DER-HT-REV3) | 1 m | 2010-2017 | Not a V6.2 input, reference or P1 source. Earlier model-fitting and covariate work | Public domain (USDA) | Named only |
| USFWS National Wetlands Inventory, state geodatabases | Editions for MS, AL, MA, LA; edition date not recorded (taken from downloaded files) | USFWS | `https://documentst.ecosphere.fws.gov/wetlands/data/State-Downloads/{ST}_geodatabase_wetlands.zip`, layer `{ST}_wetlands` | 2026-12-09 | Vector polygons (source scale not recorded) | Edition not recorded | R1 (US points: GB-1.0, Ram Island, Wild Harbor) | Not recorded for these downloads. The MapServer layer is recorded as "US Government work (USFWS)" in earlier entries | Not recorded in repo - verify |
| OpenStreetMap via Overpass | Snapshot per response (`osm3s.timestamp_osm_base` stored in cache) | OpenStreetMap contributors; mirrors `overpass.private.coffee` (first), `maps.mail.ru/osm/tools/overpass` (fallback) | Mirror endpoints above (`overpass-api.de` and `overpass.kumi.systems` failed through the proxy) | 2026-12-09 | Vector | Per-response snapshot time, recorded in cache | R2 (non-US locations only; usable if saltmarsh >= 1 ha in radius) | ODbL (named in the protocol only) | Named only. ODbL to verify |
| NOAA C-CAP CONUS | 2016 | NOAA Office for Coastal Management | Not recorded in the files read | 2026-12-08 (V6.1 check; not retrieved in Session 2) | 30 m (to verify) | 2016 | R3, consistency only. Read from the existing `habitat_crosscheck.csv` per protocol section 4 | US Government work (public domain) | Named only |

### Pinned raw archive checksums (NWI state geodatabases, downloaded 2026-12-09)

| File | SHA-256 |
|---|---|
| AL_geodatabase_wetlands.zip | 50a6b286822b5822856101d84cdff895529258eb1d6c8a4658af8ad88a57875e |
| LA_geodatabase_wetlands.zip | b6b669764879848199faab197a6fc66e58affbc92ef144168bf7f3eae934c9e0 |
| MA_geodatabase_wetlands.zip | 1591e0a540abad2be17c15dd8bff1946f6a17927e795f2297b29f8d9b2e3d068 |
| MS_geodatabase_wetlands.zip | f5136f40ec862fffe16987fe897c0203d290be2c8c4e00e256e9a5779f73f02a |

Source: `data/raw/v6_2_habitat_reference/nwi_state/ZIP_SHA256SUMS.txt` (Git-ignored raw cache).

## Independence matrix

| Dataset | Defines P1? | Serves as reference? | Relationship to other sources |
|---|---|---|---|
| WorldCover 2021 | Yes (input) | No | Shared lineage with Sentinel-2 suspected (WorldCover is derived from Sentinel imagery; verify against the product documentation). Sentinel-2 is also a P1 input |
| Global tidal marshes 2020 | Yes (input) | No | Defines the marsh points of the V6.1 inventory, so the V6.1 tidal-marsh check is not independent. Shared training lineage with NWI possible and unverified (protocol section 4) |
| JRC GSW | Yes (input) | No | Independent in method from NWI and OSM. Its water is not tide-aware |
| Sentinel-2 L2A | Yes (input) | No | Not a reference. Its water and NDVI are also P1 inputs, so they are not independent of P1 |
| Landsat 8 C2 L2 | Not in Session 2 habitat features | No | V6.1 trend only |
| NWI (R1) | No | Yes (R1, US points) | Photo-interpreted, independent in method from P1 sources. Possible lineage with the tidal-marsh map (unverified) |
| OSM (R2) | No | Yes (R2, non-US only) | Not used at US locations, where OSM wetlands are often imported from NWI or state data. Independence from P1 not established |
| C-CAP 2016 (R3) | No | Yes (R3, consistency only) | Shared lineage suspected with NWI, because C-CAP uses NWI as ancillary data (protocol section 4). Not treated as independent |
| NAIP 2021 | No | R4 screening (chips, AI labels, not ground truth) | Not a P1 input. Same year as WorldCover 2021 |
| NAIP 2010/2012 | No | No | Earlier model-fitting inputs only |

NWI, OSM and NAIP are never P1 inputs. The P1 feature sources are those listed in `scripts/build_habitat_evidence_v6_2.py`
(features 1-6). The exact feature subset of each rule is defined in protocol section 3, which this record did not read.

## Known licence gaps and actions

1. **NWI state geodatabases**: no licence is recorded for these downloads. Only the MapServer layer is recorded ("US Government
   work"). Action: verify the terms of the state geodatabase files before redistribution.
2. **OpenStreetMap (ODbL)**: named only in the protocol, with no licence wording in the repo. Derived R2 labels may carry ODbL
   attribution and share-alike duties. Action: human review before any redistribution. Also check the terms of the Overpass
   mirrors (`overpass.private.coffee`, `maps.mail.ru`).
3. **JRC Global Surface Water**: terms paraphrased only. Action: record the exact attribution and licence wording.
4. **Sentinel-2 L2A, Landsat 8 C2 L2, USDA NAIP**: named only, with attribution strings. Action: record the full wording
   and confirm the Planetary Computer access terms, which are not recorded.
5. **NOAA C-CAP**: access URL and terms not recorded in the files read. "US Government work" is recorded only from the V6.1
   catalogue entry. Action: record the source URL and terms.
6. **Retrieval dates**: the Session 2 NAIP 2021 retrieval date is not recorded in the files read. WorldCover, tidal-marsh,
   JRC and Sentinel-2 dates are build dates, not per-file dates. NWI edition is not recorded.
7. **Role conflicts to reconcile**: the protocol lists C-CAP as R3 in Session 2 (read from the existing V6.1 file), while
   the record for this task says it was not retrieved in Session 2. The role of Landsat in V6.2 is not confirmed.
8. **Catalogue**: `docs/DATA_CATALOGUE.md` has no V6.2 entries yet. Action: add them, or cite this record from the catalogue.
