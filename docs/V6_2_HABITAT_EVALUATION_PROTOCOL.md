# HQ-1.0: evaluation protocol for the V6.2 habitat qualification of external map points

Version HQ-1.0, written 9 December 2026 (V6.2 Session 2), **before any reference label named in section 4 was
fetched or viewed**. An independent design review (a fresh reviewer that saw no labels) was applied before the freeze.

- **Freeze record:** `results/v6_2_habitat_eval/protocol_freeze.txt` holds the SHA-256 of this file's LF-normalised
  text, written before the reference builder runs.
- **Self-attested timing:** the owner did not authorise commits in this session, so the freeze records are not
  timestamped by Git.
- **Changes:** any later change is a deviation (section 10).

This is a check of **map inputs** (is a point really a salt-marsh edge?). It is not a validation of any retreat model,
and its result changes no model, registry state, scope tier or recommendation.

## 1. Question

On identical, spatially held-out evaluation points, is the V6.2 habitat qualification (P1) in better agreement with an
NWI-derived salt-marsh-edge definition than the V6.1 inventory flag (P0)?

Target (owner brief): at least 0.80 marsh-edge precision for P1. Here that is measured as agreement with the
NWI-derived edge definition (`REF_EDGE`), cross-checked by a blind visual check. The target is reported, never forced
(section 8).

## 2. Candidate frame

The 259 points of `data/external/map_points_v6_1_tm/points_inputs.csv` (unchanged; six locations). Both pipelines
classify exactly these points. Recall is estimable only **within this frame**: marsh edges the V6.1 point selection
never offered are not counted.

## 3. Pipelines compared

- **P0 (existing):** `marsh_edge == True` in `points_inputs.csv` (tidal-marsh map share of WorldCover land ≥ 0.5, on a
  WorldCover edge cell with land share 0.15-0.85).
- **P1 (V6.2):** the category from `src/shoreline_remediation/habitat_qualification.py`:
  `qualified_marsh_edge`, `probable_marsh_edge`, `non_marsh_shoreline` or `insufficient_data`, with reason codes.
  - Primary positive: `qualified_marsh_edge`.
  - Secondary positive: `qualified_marsh_edge` or `probable_marsh_edge`.
  - `non_marsh_shoreline` and `insufficient_data` are not positives. They are outside the precision numerator and
    denominator, and count as misses in recall.
- **P1-noTM (exploratory, lineage probe):** P1 with the tidal-marsh-map conditions removed, so that marsh rests on
  WorldCover class 90 and Sentinel-2 vegetation. It is reported only as exploratory.

**P1 definition sources:** ESA WorldCover 2021, Global tidal marshes 2020 v2.6, JRC Global Surface Water (occurrence,
transitions), Sentinel-2 L2A 2020-2022, through `data/external/map_points_v6_2/habitat_evidence.csv`.
**P1 may not use:** NWI, OpenStreetMap, NOAA C-CAP, NAIP or AI visual labels as rule inputs.

## 4. References

### R1, primary (US locations only: GB-1.0, INTL-B120-RAMISLAND, INTL-FLORIDA-WILDHARBOR)

USFWS National Wetlands Inventory (NWI) polygons, from the public Wetlands map service
(`fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0`, fields `ATTRIBUTE`,
`WETLAND_TYPE`).

- **Query:** each point's 100 m cell plus a 30 m pad, in the inventory's UTM CRS. No `maxAllowableOffset`; paging
  continues while `exceededTransferLimit` is returned.
- **Independence:** NWI is a photo-interpreted product, independent in method from every P1 source. Lineage through
  the Global tidal marshes map's training data is possible and unverified. If it exists, it inflates agreement for P0
  and P1 alike.

**Code mapping.** A compound `ATTRIBUTE` (e.g. `E2EM1P/US2P`) is split at "/", and only the first component classifies
the polygon.

| Class | Codes |
| --- | --- |
| Marsh | First component begins `E2EM` and carries none of the special modifiers `h` (diked/impounded), `f` (farmed), `s` (spoil), `x` (excavated) or `r` (artificial). Ditched (`d`) marsh stays marsh |
| Tidal open or unvegetated | Begins `E1`, `M1`, `M2`, `E2UB`, `E2US`, `E2AB`, `E2RF`, `E2RS` or `R1` (tidal riverine) |
| Other wetland | Every other code, including `E2EM` with an excluded modifier, `E2SS` (slightly lowers precision), and `P*`, `L*`, `R2`-`R5` |
| Unmapped | Cell area covered by no NWI polygon: developed or diked land, upland, or unmapped water |

**Per cell** (the inventory's 100 m square):

- `ref_marsh_share` = marsh area / cell area;
- `ref_tidal_share` = tidal open or unvegetated area / cell area;
- `ref_contact` = minimum distance between the marsh part and the tidal part inside the cell is ≤ 5 m.

| Label | Rule (primary; thresholds 0.10 / 0.05) |
| --- | --- |
| `REF_EDGE` | `ref_marsh_share ≥ 0.10` and `ref_tidal_share ≥ 0.05` and `ref_contact` |
| `REF_MARSH_NO_EDGE` | `ref_marsh_share ≥ 0.10`, not `REF_EDGE`. Unmapped water facing a real marsh lands here, which lowers precision |
| `REF_NOT_MARSH` | `ref_marsh_share < 0.10`; sub-type = the largest of unmapped, tidal open or unvegetated, other wetland |
| `REF_UNAVAILABLE` | The query failed after three retries, or the service returned an error |

**Pre-registered sensitivity variants.** These are reported and never used for the decision:

- strict: marsh ≥ 0.25 and tidal ≥ 0.10;
- lenient: marsh ≥ 0.05 and tidal ≥ 0.05.

The primary rule is lenient enough that a small creek in an interior-marsh cell counts as an edge, which can raise
precision. NWI vintage varies: much of Massachusetts NWI is old mapping, which can lower precision where marsh has
since been lost.

### R2, secondary (non-US locations only)

OpenStreetMap polygons tagged `natural=wetland` + `wetland=saltmarsh`, fetched through the Overpass mirror
`overpass.private.coffee` (retrieval date recorded; ODbL).

- `ref2_marsh_present` = saltmarsh share of the cell ≥ 0.10. This tests **marsh presence only**, not edges.
- **Usability:** a location's R2 is usable only if its mapped saltmarsh within the location radius totals at least
  1 ha.
- **Not used at US locations:** there, OSM wetlands are often imported from NWI or state data, so R2 is
  non-independent of R1.

### R3, secondary consistency (US)

NOAA C-CAP 2016 class 18 majority, from the existing
`data/external/map_points_v6_1_tm_habitat/habitat_crosscheck.csv`. C-CAP uses NWI as ancillary data, so this is a
consistency check only, not independent of R1.

### R4, required for the target claim (US evaluation positives)

A new blind AI visual check of **every US evaluation point that is a P0 or P1 primary positive**.

- **Method:** that of `scripts/build_map_point_image_check.py` (NAIP true-colour chips, 300 m across, the 100 m cell
  marked).
- **Labeller:** a fresh subagent that does not see pipeline flags, reference labels or which pipeline selected a
  point.
- **Status:** screening, not ground truth. "Unclear" chips are excluded.

The V6.1 AI labels (`data/external/map_points_v6_1_tm_imagecheck/labels.csv`) are not evaluation evidence.

**Disclosure.** Before this protocol, the author had seen aggregate V6.1 results that include evaluation-block points:

- the V6.1 AI check confirmed 14 of 39 flagged points;
- error modes (upland or built, open water);
- per-location confirmation counts;
- C-CAP agreement counts.

No per-point knowledge of evaluation-block points may be used in development.

## 5. Spatial separation

1. **Blocks:** each point's cell centre, in its inventory CRS, falls in a 2,000 m × 2,000 m block aligned to
   multiples of 2,000 m.
2. **Assignment:** within each location, the blocks containing at least one candidate point are ranked by
   `sha256(f"{location_id}|{bx}|{by}|HQ-1.0")`. The first `ceil(n_blocks / 3)` are **development**; the rest are
   **evaluation**.
3. **Guard:** an evaluation point whose cell centre is closer than 500 m to any development point's centre is moved
   to `guard` and excluded from both sets. Development points stay.
4. **No rebalancing:** blocks are not reassigned.
5. **Split file:** written before any reference label is fetched, as `results/v6_2_habitat_eval/split.csv`.

## 6. Development and the rule freeze

1. **Development labels first.** The reference builder first fetches R1 and R2 labels for **development points only**
   (`data/external/map_points_v6_2_reference/reference_dev.csv`).
2. **What development may use.** P1 rules and thresholds may be set from:
   - P1 definition features for all points (no labels);
   - the development labels;
   - V6.1 AI labels of development points;
   - physical reasoning.
3. **Rule freeze.** `results/v6_2_habitat_eval/rules_freeze.txt` records the SHA-256 of:
   - `src/shoreline_remediation/habitat_qualification.py` and its rule-parameter digest;
   - `data/external/map_points_v6_2/habitat_evidence.csv`;
   - the evaluation script `validation/v6_2_habitat_evaluation.py`;
   - the reference builder `validation/v6_2_habitat_reference.py`, which holds the NWI code map.
4. **Evaluation labels second.** Only after the rule freeze does the builder fetch R1 and R2 for evaluation points,
   into `reference_eval.csv`. It refuses unless both freezes verify, and it records the file's SHA-256.
5. **One scored run.** The evaluation script verifies every digest before reading. A crash before any metric is
   computed may be fixed and rerun, with disclosure. The rules are not changed after the rule freeze.

## 7. Metrics (evaluation points only)

For P0 and P1 (primary and secondary positives), on all US evaluation points together (**primary analysis**) and by
location. Location-level intervals are reported only where n ≥ 10.

- **Base rate:** `REF_EDGE` among all evaluation points with a reference. This is the precision of picking at random.
- **Edge precision:** `REF_EDGE` / positives with a reference. Reported with a Wilson 95% interval and a block
  bootstrap 95% interval (resampling evaluation blocks within location; 2,000 resamples; seed 20261209). Resamples
  with zero positives are dropped and counted.
- **Marsh precision:** (`REF_EDGE` + `REF_MARSH_NO_EDGE`) / positives.
- **Recall within frame:** positives among `REF_EDGE` points / `REF_EDGE` points (Wilson 95%).
- **Coverage of P1:** share of points not `insufficient_data`.
- **False positives** by reference type.
- **Counts:** n points, n positives, n `REF_UNAVAILABLE` (flagged if above 10% of positives), n guard.
- **P0 vs P1:** P0 precision restricted to points that P1 classifies. A 2×2 table of P0 and P1 positives, with the
  `REF_EDGE` rate in P0∩P1, P1 only and P0 only.
- **Difference:** P1 − P0 edge precision, by the same block bootstrap. If more than 5% of resamples are dropped, the
  difference is "not assessed".
- **Sensitivity:** strict and lenient R1 variants.
- **R4:** visual precision of P0 and P1 positives (unclear excluded; Wilson 95%).
- **Secondary:**
  - R2 marsh-presence agreement at non-US locations ("not assessed" where R2 is unusable);
  - R3 consistency (US);
  - P1-noTM (exploratory).

## 8. Interpretation rules (fixed now)

Power. With fewer than 30 positives, the lower-bound rule can be met only if observed precision is about 0.95 or
higher. "Consistent with the target, not demonstrated" is therefore the expected outcome unless P1 is near perfect.

| Outcome | Rule |
| --- | --- |
| **Target met against the NWI-derived reference** | Primary P1 edge precision on US evaluation points has **both** the Wilson and the block-bootstrap 95% lower bounds ≥ 0.80, **and** R4 does not contradict it (R4 visual precision of P1 positives ≥ 0.70) |
| **Consistent with the target, not demonstrated** | Point estimate ≥ 0.80, but a lower bound is below 0.80 or R4 contradicts |
| **Not met** | Point estimate below 0.80 |
| **Too few to judge** | Fewer than 20 P1 primary positives with a reference, or positives in fewer than 8 evaluation blocks. Report counts and point estimates only |
| **Improvement** | Stated only if the block-bootstrap interval of P1 − P0 excludes 0. Otherwise "no demonstrated difference". With few blocks the percentile interval is optimistic |

**Non-US locations:** precision is **not assessed**, because no authoritative independent reference is available. R2
and R4 are reported as screening.

## 9. Descriptive check of the Louisiana definition (no tuning)

- **Sample:** R1 is applied to a seeded random sample of 200 in-scope ESI 10A cells of `data/demo/p5_sites.csv`
  (seed 20261209). Each cell is a 100 m square centred on its `lat`/`lon` in its UTM zone, an approximation of the
  NAIP cell.
- **Output:** the share of cells in each R1 label. It changes nothing and uses no outcome column.
- **Texas excluded:** no NWI or other post-2018 product is requested over the TXY footprint. NWI mapping there may draw
  on imagery after 2018, which is the unspent HT-1.0 Tier 2 period.

## 10. Limitations and deviations

Known limitations:

- NWI vintage differs by area and may predate the 2020-2021 sources.
- NWI's mapping scale is about 1:24,000, so small edges inside a 100 m cell may be generalised.
- The tidal-marsh map's training data may share lineage with NWI.
- Points are spatially clustered, so Wilson intervals are optimistic.
- Massachusetts contributes few points.
- The frame is limited to V6.1 candidates.
- Outside the US no authoritative reference exists.

Any change after the freeze is recorded, dated and with its reason, in the results report
`docs/V6_2_HABITAT_QUALITY_REPORT.md` ("Deviations"), not in this file, so the freeze digest stays valid.
