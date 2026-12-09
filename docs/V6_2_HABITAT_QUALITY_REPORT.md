# V6.2 habitat-quality comparison report (HQ-1.0)

Status: in progress (Session 2). Protocol: `docs/V6_2_HABITAT_EVALUATION_PROTOCOL.md`, frozen in
`results/v6_2_habitat_eval/protocol_freeze.txt` (sha256 `b29288ea…`). Results sections are added only after the
evaluation labels are built under the rule freeze.

## Deviations

Each deviation is dated and recorded before the labels it affects were built.

### DV-1 (2026-12-09): R1 retrieval from the NWI state downloads instead of the map-service query

- **Protocol text:** R1 polygons come "from the public Wetlands map service"
  (`fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0`).
- **Problem:** on 2026-12-09 that endpoint answered every query that returns polygon geometry with
  `{"error":{"code":500,"message":"Error performing query operation"}}`, for any output projection
  (EPSG:4326 or the UTM zone), any format (`json` or `geojson`), and with `maxAllowableOffset`,
  `geometryPrecision` or `resultRecordCount` set. Attribute-only queries (`returnGeometry=false`) worked.
  They cannot give the area shares or the marsh-water contact that the label needs.
- **Change:** the same dataset, USFWS NWI wetlands polygons with the same `ATTRIBUTE` code, is read from the official
  state geodatabase downloads (`documentst.ecosphere.fws.gov/wetlands/data/State-Downloads/{ST}_geodatabase_wetlands.zip`):
  - MS and AL for GB-1.0, which straddles the state line;
  - MA for Ram Island and Wild Harbor;
  - LA for the section 9 sample.

  Each cell is read by bounding box from layer `{ST}_wetlands` (case-insensitive) and reprojected from
  the NWI Albers projection to the point's UTM zone. The label rules, code map, thresholds, pad and split do not
  change. Downloaded 2026-12-09; zip SHA-256 values are in
  `data/raw/v6_2_habitat_reference/nwi_state/ZIP_SHA256SUMS.txt` (Git-ignored raw cache) and in
  `data/external/map_points_v6_2_reference/SOURCE.md`.
- **Effect expected:** none on the labels' definition. The state downloads may be a newer edition than the one the
  map service serves, so dates of the mapping are taken from the downloaded files.
- **Labels seen before this change:** none. No R1 label of any set had been retrieved.

### DV-2 (2026-12-09): R2 Overpass mirror fallback

- **Protocol text:** R2 polygons come from OpenStreetMap through the Overpass mirror `overpass.private.coffee`.
- **Problem:** on 2026-12-09 that mirror answered with an HTML error page:
  `runtime error: open64: 2 No such file or directory /opt/osm/db//osm3s_osm_base`.
  `overpass-api.de` and `overpass.kumi.systems` also failed through this environment's proxy.
- **Change:** the builder tries `overpass.private.coffee` first, then `maps.mail.ru/osm/tools/overpass`. It uses the
  first answer that parses as Overpass JSON and stores the mirror used in each cached response. The query, tags,
  radius and thresholds do not change.
- **Effect expected:** none on the definition. Mirrors can lag the OSM database by minutes to days; the
  `osm3s.timestamp_osm_base` of each cached response is recorded.
- **Labels seen before this change:** none.

## Development review (development blocks only; in-sample, not a result)

Reference labels were built for the 100 development points only, before any evaluation label existed. The 62 US
development points had labels: 41 `REF_EDGE`, 1 `REF_MARSH_NO_EDGE` and 20 `REF_NOT_MARSH`, all from NWI; none was
`REF_UNAVAILABLE`. That gives a base rate of 0.66.

**R2 (OSM saltmarsh), non-US:**
- Usable (≥ 1 ha): Guadalete (767 ha mapped) and Ile Grande (23 ha).
- Not usable: Taean (0 elements).
- At none of the 27 Guadalete or Ile Grande development points does OSM map saltmarsh. The nearest OSM saltmarsh polygon is 133 m to 4.9 km away. OSM is presence-only and incomplete, so its absence is not evidence of non-marsh.

**One rule change, made on development blocks before the freeze (`seasonal_max` 0.3 → 0.5):**
- Of the 41 development `REF_EDGE` cells, 29 carried `SEASONAL_WATER` at 0.3. Tidal flooding shows up as JRC seasonal water at marsh edges.
- Qualified (primary positive) development cells at each threshold, against R1. The threshold sets the qualified/probable split, so the secondary positive count (36, of which 33 `REF_EDGE`) is the same at every value.

| `seasonal_max` | Qualified | `REF_EDGE` | False positives | Blocks |
| --- | --- | --- | --- | --- |
| 0.3 | 6 | 6 | 0 | 4 |
| 0.4 | 10 | 10 | 0 | 5 |
| **0.5 (chosen)** | 13 | 13 | 0 | 6 |
| 0.6 | 17 | 17 | 0 | 6 |
| none | 25 | 24 | 1 | 7 |

- **Why 0.5:** "seasonal water is a majority of the cell" can be read on its own terms. It is not the best value on the development points (no threshold gives more). It keeps the check for managed or seasonal ponds (aquaculture, salinas), which the V6.1 visual check showed are the main false-edge mechanism outside the US.
- **Supporting screen:** on the 32 development-block points with V6.1 AI visual labels, 0.5 turned 2 visual `marsh_edge` points and 1 visual `open_water` point from probable to qualified.
- **Other rules:** no other rule was changed.
- **Noted, not changed:**
  - `ISOLATED_WATER` excluded 3 NWI `REF_EDGE` cells at Grand Bay and Wild Harbor whose water is interior marsh ponds. NWI counts pond-marsh contact (E2EM next to E2UB) as an edge; the gate does not count it as a shoreline edge. This is a definitional difference.
  - `NO_TIDAL_MARSH` (tidal-marsh map share < 0.2) missed 5 NWI edge cells. P1 cannot recover these without using the reference as an input.

The development dry run of `validation/v6_2_habitat_evaluation.py` is in `results/v6_2_habitat_eval/metrics_development.json`. It checks the code only. Its numbers are in-sample, because the rules were set on these points, and must not be quoted as performance.

**Rule freeze:** `results/v6_2_habitat_eval/rules_freeze.txt` (2026-12-09T04:01Z) records:
- rules digest `fd133efb…`;
- SHA-256 of `habitat_qualification.py`, `habitat_evidence.csv` and both validation scripts.

The evaluation labels were built after it.

## Evaluation results (HQ-1.0, frozen rules, US evaluation points)

**Build sequence and inputs:**
- The evaluation labels were built once, after the rule freeze verified: `reference_eval.csv`, sha256 `e9fe8cd6…`, 2026-12-09T04:08Z, recorded in `results/v6_2_habitat_eval/reference_eval_digest.txt`.
- The metrics come from `python -m validation.v6_2_habitat_evaluation --set evaluation`, which refuses to run unless the freeze and the reference digest both verify. Output: `results/v6_2_habitat_eval/metrics_evaluation.json` and `per_point_evaluation.csv`.
- 63 US evaluation points (GB-1.0 44, Ram Island 13, Wild Harbor 6). All 63 have an NWI label (0 `REF_UNAVAILABLE`); guard points are excluded.
- P1 categories: 20 qualified, 21 probable, 22 non-marsh, 0 insufficient data (coverage 1.00).

**Base rate.** 49 of 63 evaluation points are NWI `REF_EDGE` (**0.78**, Wilson 0.66–0.86). Picking at random would
already score 0.78. The NWI edge definition (marsh ≥ 10% and tidal water ≥ 5% of the cell, in contact) is lenient for
100 m cells in these marsh-and-bay landscapes.

### Primary analysis against R1 (NWI)

| Pipeline | Positives (blocks) | Edge precision | Wilson 95% | Block bootstrap 95% | Recall (Wilson) | False positives |
| --- | --- | --- | --- | --- | --- | --- |
| P0, V6.1 flag | 41 (13) | **0.93** | 0.81–0.97 | 0.84–0.98 | 0.78 (0.64–0.87) | 3, all open or unvegetated tidal |
| P1 primary (qualified) | 20 (10) | **0.95** | 0.76–0.99 | 0.83–1.00 | 0.39 (0.26–0.53) | 1, open or unvegetated tidal |
| P1 secondary (qualified + probable) | 41 (12) | 0.88 | 0.74–0.95 | 0.76–0.94 | 0.73 (0.60–0.84) | 5, open or unvegetated tidal |
| P1-noTM (exploratory) | 13 (7) | 1.00 | 0.77–1.00 | 1.00–1.00 | 0.27 | 0 |

- **P0 vs P1:** P1 qualified is almost a subset of P0: 19 points are in both, 1 is P1 only, and 22 are P0 only.
  - NWI edge rates: P0∩P1 0.95, P0 only 0.91, neither 0.48.
  - P1 − P0 edge precision: +0.02, block bootstrap −0.07 to +0.12, with 0 resamples dropped. **No demonstrated difference.**
- **By location** (point estimates; intervals not reported where n < 10):

  | Location | P0 precision (n) | P1 precision (n) |
  | --- | --- | --- |
  | GB-1.0 | 0.97 (32) | 1.00 (13) |
  | Ram Island | 0.71 (7) | 0.83 (6) |
  | Wild Harbor | 1.00 (2) | 1.00 (1) |

- **Sensitivity:**
  - Strict R1 variant (marsh ≥ 25%, tidal ≥ 10%): P0 0.73, P1 **0.60**, P1 secondary 0.66.
  - Lenient variant: as primary.
  - Under the strict definition P1 is worse than P0. P1 qualified cells hold less mapped marsh, because the rule requires open connected water.

### R4: blind NAIP visual check (AI image interpretation, secondary)

**Method:**
- A fresh subagent labelled 300 m NAIP 2021 chips (100 m cell outlined) of all 46 US evaluation positives of P0 or P1 secondary.
- It was blind to NWI, the categories and the earlier labels, and saw the chips in a shuffled order.
- 0 unclear. See `data/external/map_points_v6_2_reference/VISUAL_CHECK_R4.md`.

**Visual marsh-edge precision:**
- P0: 25/41 = **0.61** (Wilson 0.46–0.74).
- P1 qualified: 8/20 = **0.40** (0.22–0.61).
- P1 secondary: 23/41 = 0.56.

R4 falls below 0.70 for P1, so under protocol section 8 it **contradicts** the NWI result.

**R4 by cell of the P0/P1 table:**
- P0∩P1: 8/19 visual marsh edge.
- P0 only: 17/22.

Seen this way, the points that P1 withheld from "qualified" were more often visual marsh edges, and `SEASONAL_WATER` appears on 14 of the 17. This is a post-hoc reading of evaluation data. It must not be used to re-tune HQ-1.0; it motivates a new protocol on fresh points.

**NWI and visual labels disagree:**
- Of 38 P0 positives that NWI calls `REF_EDGE`, the visual check labels 24 marsh edge, 8 open water, 4 upland or built and 2 flat or beach.
- Among P1 qualified points, visual open-water cells have a median NWI marsh share of 0.25: a marsh fringe in a mostly-water cell is an NWI edge but looks like open water on the chip.
- Neither is ground truth. NWI mapping dates are older than 2021; the visual labels are one AI interpretation at chip scale.

### R2 and R3

**R2 (OSM saltmarsh present in the cell, non-US evaluation points; presence-only, screening):**

| Location | P0 positives (OSM present) | P1 positives (OSM present) |
| --- | --- | --- |
| Guadalete | 25 (4) | 11 (2) |
| Ile Grande | 9 (2) | 4 (1) |
| Taean | not assessed (no OSM saltmarsh) | not assessed |

OSM mapping is incomplete, so the absence of a polygon is not evidence of non-marsh. **Non-US precision is not assessed.**

**R3 (NOAA C-CAP):** not retrieved in Session 2; not assessed.

### Verdicts (protocol section 8, fixed before evaluation)

**Verdicts:**
- **P1 primary:** **consistent with the target, not demonstrated.**
  - The point estimate is 0.95 and the bootstrap lower bound 0.83, but the Wilson lower bound is 0.76 (< 0.80).
  - R4 visual precision is 0.40 (< 0.70), which contradicts the NWI result.
- **P0:** **consistent with the target, not demonstrated.**
  - The point estimate is 0.93 and both lower bounds are ≥ 0.80.
  - R4 is 0.61 (< 0.70).
- **P1 vs P0:** **no demonstrated difference.**
- **The ≥ 80% independently confirmed precision target is not met.** Against NWI both pipelines are near the target, but against a base rate of 0.78. Against the visual check neither reaches 0.70.

### What this means

**Improvements that are real:**
- Every point now carries interpretable reason codes and an `insufficient_data` path.
- The rules record built/crop share, pond connectivity, seasonal water, Sentinel-2 vegetation and marsh-water contact, the evidence missing from V6.1.

**Weaknesses:**
- **Not shown to raise precision.** The qualified category is not shown to be more precise than the V6.1 flag.
- **Visually worse.** On the visual check it is worse, and it keeps only 39% of NWI edges.
- **Not an outcome-ranked grade.** The `qualified` vs `probable` split should not be treated as one until a new evaluation shows it.
- **US-only evidence.** At the non-US locations, where the V6.1 visual check found most false edges (aquaculture, dikes), no independent reference exists.

**Next protocol (HQ-1.1, not started):**
- Pre-register a 100 m-cell edge definition based on shoreline length or a marsh-share band, instead of the lenient NWI area rule.
- Use a reference with a stated mapping date.
- Collect expert or field labels for a sample of non-US points.
- Evaluate on points not used here.

### DV-3 (2026-12-09): section 9 Louisiana sample read by region, not per cell

- **Problem:** per-cell reads of the Louisiana NWI geodatabase re-parse coast-scale estuarine polygons for every
  cell, at about 15–45 s per cell. One `E1UBL` polygon is 53 MB, and 130 features have a perimeter over 200 km.
- **Change:** `validation/v6_2_louisiana_nwi_sample.py` reads the sample's region once and clips per cell. It uses the
  same seeded sample, the same cell construction and the same `nwi_label` function from the reference script. The
  reference script is unchanged, because it is under the rule freeze.
- **Effect:** retrieval only; the labels' definition is unchanged. Section 9 is descriptive and changes no rule.

## Section 9: descriptive NWI check of the Louisiana ESI 10A definition (no tuning)

**Sample and labels:**
- 200 in-scope ESI 10A cells from `data/demo/p5_sites.csv` (seed 20261209). Each cell is a 100 m square centred on the
  cell's lat/lon, an approximation of the NAIP cell. Output: `data/external/map_points_v6_2_reference/louisiana_nwi_sample.csv`.
- NWI labels: `REF_EDGE` 161 (0.81), `REF_NOT_MARSH` 35 (0.18; 31 of them open or unvegetated tidal), `REF_MARSH_NO_EDGE` 4.

**By basin:**

| Basin | `REF_EDGE` | Cells |
| --- | --- | --- |
| Barataria | 73 | 83 |
| Breton | 42 | 50 |
| Terrebonne | 46 | 67 |

**Strict variant:** 112 of 200 `REF_EDGE` (0.56), 82 not marsh.

**Interpretation:** most in-scope Louisiana 10A cells are NWI marsh-water edges under the protocol's definition. About
one in five has under 10% NWI estuarine emergent marsh in the cell. Under the strict definition, nearly half do not
meet it. This describes the Louisiana training cohort only: it changes no rule, model or scope, and uses no outcome
column. NWI's mapping dates in coastal Louisiana are older than the 2010 imagery in places, and the cell geometry is
approximate.
