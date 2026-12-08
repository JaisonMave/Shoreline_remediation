# MPX-1.0: external check of map-point retreat forecasts (pre-registered protocol)

Status: **pre-registered, written before any forecast or score at the test locations**. Author: Claude Code (protocol
fork, 8 December 2026). This file is committed and pushed before the scorer is written or run. Its SHA-256 is recorded by
the scorer in `results/map_point_external_check_v1/evaluation_record.json`, and the scorer refuses to run if the digest
of this file differs from the committed one.

## 1. Purpose and what a result can change

MPX-1.0 asks one descriptive question: at study locations outside Louisiana and Texas, where retreat has been observed,
do the two retreat models shown on the V6.1 comprehensive map beat a no-change forecast?

- It is **not a promotion test**. No registry entry, model state, scope tier, recommendation category or
  `run_decision()` behaviour changes in this run, whatever the result.
- A pass at a location only supports a *proposed* scope note for that named location, which needs owner sign-off in a
  later change.
- A fail or "not assessed" outcome is reported with the same prominence as a pass.

## 2. Models scored (unchanged, no refit)

| Model | How it is run | Notes |
| --- | --- | --- |
| `edge_loss_v1` | `point_forecasts.edge_loss_forecast(values, status="external_point", marsh=True, lat, lon)`. This is the existing adapter, via `site_evidence.predict_edge_loss`. | Graded "Extrapolation (outside the validated scope)" at every unit. 90% interval from the adapter. |
| HT-1.0 rev. 2 | `point_forecasts.ht_forecast(values, calibration=None)`. This is the runtime formula and card in `models/hier_transfer_v1.json`. | No unit lies in Louisiana or Texas, so every unit uses the **uncalibrated prior** site term, with interval offsets (−3.108, +2.856) m/yr. No refit and no new site terms. HT-1.0 stays stopped at revision 2, and the Texas Tier 2 data stay unspent. |
| No change | 0 m/yr | No interval. |

Rates are in m/yr; **positive means landward retreat** of the marsh edge.

## 3. Test locations, observation windows and units

Only map locations with observed edge positions in the repository are tested. Ile Grande (Amoco Cadiz) and Taean (Hebei
Spirit) have no observed edge-position series here and are **not tested**. The report lists them as such.

| Location (map id) | Observed source (already in the repository) | Window scored | Pre-window Landsat epochs (sensor) |
| --- | --- | --- | --- |
| Grand Bay, Mississippi (`GB-1.0`) | USGS RTK-GPS vegetation-water boundary lines 2013-2020. GB-1.0 transects and signed positions in `results/grand_bay_gps/{transects,positions}.csv` (read only). | Per transect: from its site's GB-1.0 origin survey (2013-09-19, 2014-03-13, 2014-11-17 or 2015-02-24) to the **last survey on which the transect has a `USED` position** (at most 2020-11-13). The elapsed time must be ≥ 4.0 years. | E1 2002-04-01/2004-10-31 (nominal 2003.0); E2 2009-04-01/2011-10-31 (nominal 2010.0); Landsat 5 TM only |
| Guadalete estuary, Spain (`GV-1.0`) | Mapped low+medium marsh boundary (Zenodo 10.5281/zenodo.24279815). GV-1.0 transects and positions in `results/guadalete_gv/{transects,positions}.csv` (read only). Dates are year-only, nominal 1 July. | Transects of the GV-1.0 pair set `2019-2022` with `VALID` positions (the GV-1.0 status label) in **both 2013 and 2022** (9.0 years). | E1 2002-04-01/2004-10-31 (2003.0); E2 2009-04-01/2011-10-31 (2010.0); Landsat 5 TM only |
| Wild Harbor, Massachusetts (`INTL-FLORIDA-WILDHARBOR`) | USGS OFR 2012-1183 DSAS intersects, `data/external/ma_shoreline_change/site_intersects.csv`. Only transects that pass the IV-2 Addendum A salt-marsh test (`validation.external_retreat_benchmark.membership`, NWI E2EM within 20 m). | Shorelines **1994 → 2009** (both proxy high-water lines, so there is no datum mix; year-only, nominal 1 July; 15.0 years). | E1 1984-04-01/1986-10-31 (1985.0); E2 1991-04-01/1993-10-31 (1992.0); Landsat 5 TM only |
| Ram Island, Massachusetts (`INTL-B120-RAMISLAND`) | As for Wild Harbor (site `RAM_ISLAND`). | 1994 → 2009, as above. | As for Wild Harbor |

Observed rate per transect:
- **GB:** `(offset_landward_m[end] − offset_landward_m[origin]) / years`.
- **GV:** `(offset_landward_m[2022] − offset_landward_m[2013]) / 9.0`.
- **MA:** `−(Distance_2009 − Distance_1994) / 15.0`, which is the existing `retreat_from_distance` convention.

The sign conventions are those of the frozen benchmarks; landward is positive.

**Units.** A unit is a 300 m × 300 m block of the location's UTM grid (block edges at multiples of 300 m). This is the
spacing of the V6.1 map points, and it limits the counting of spatially correlated neighbouring transects as
independent.
- A unit needs at least **3 transects with an observed rate**.
- The unit's observed rate is the **median** of those transect rates.
- The unit's point is the **medoid transect anchor**: the anchor closest to the median x and median y of the unit's anchors.
- **Transect anchors:**
  - GB-1.0 and GV-1.0: `anchor_x`/`anchor_y` in their `transects.csv`.
  - MA: the transect's 1994 intersect point (`intersect_x`/`intersect_y`, EPSG:26986).
- All anchors are reprojected to the UTM zone that `build_map_points.utm_crs` gives for the location centre.

**Matching to map points.** The existing V6.1 map points are **not scored**, because their inputs (WorldCover 2021,
Landsat 2013-2022) overlap or postdate every window. Instead, one new point is placed at each unit point, and its inputs
are built as in section 4.

## 4. Input timing and construction (pre-window only)

Every input of a unit must come from imagery dated before its window starts. Nothing dated after the window start is
read for inputs: no WorldCover, NAIP after the start, or later Landsat.

The procedure is that of `scripts/build_map_points.py` (the TXY-3.0 endmember method), with the WorldCover land map
replaced by a pre-window Landsat land/water map:
1. **Scenes.** `landsat-c2-l2` items from platform `landsat-5`, within the epoch windows of section 3, with `eo:cloud_cover`
   ≤ 60. The same QA_PIXEL cloud/shadow masking as `build_map_points.landsat_epoch` is used.
   At most **15 scenes per epoch per location** are used: those with the lowest `eo:cloud_cover`, ties broken by the
   earlier acquisition date. This cap is set for run time, before any scoring, and does not depend on outcomes.
2. **Land/water map (from E2).** Per-pixel median MNDWI over E2 scenes, where MNDWI = (green − SWIR1)/(green + SWIR1).
   Water is MNDWI > 0, and land is every other valid pixel. Pixels with no valid E2 observation are no data. The map is
   resampled by nearest neighbour onto the 16 m grid used by the TXY exposure functions.
3. **Exposure inputs.** These come from that E2 land/water map with the TXY functions used by `build_map_points`:
   - `water_1km`: water share within 1 km.
   - `water_250m`: water share within 250 m.
   - `fetch_mean_m`: mean 16-direction fetch, with rays capped as in `build_map_points`.

   They stand in for the training features `water_1km_2010`, `water_250m_2010` and `fetch_mean_m`.
4. **Trend input.** `land_fraction` of the 100 m cell centred on the unit point is computed in E1 and in E2 with the
   endmember procedure. The endmembers are interior land and interior water from the E2 land/water map, eroded by 2
   pixels instead of WorldCover. Then `pre_rate = (land_E1 − land_E2) × 100 m / (t_E2 − t_E1)`.
5. **Validity.** A unit's inputs are invalid if:
   - a cell has < 90% valid pixels in either epoch (the `build_map_points` rule);
   - the 1 km window has > 10% no-data pixels in the E2 map;
   - `point_forecasts.input_problems` reports a problem.

   An invalid unit is **excluded and counted** (reason code), never filled.
6. **No pre-window imagery.** If an epoch search returns no usable scene at a location, all its units are excluded with
   `NO_PRE_WINDOW_IMAGERY`. For such a location only, a separate **concurrent check** table may be reported. It matches
   units to existing V6.1 map points within 300 m and uses their 2013-2022 inputs, so it is labelled "concurrent, not a
   forecast test". It is never pooled and never given a pass or fail. No other unit is ever scored as a concurrent check.

Habitat is taken from the observation source, not from imagery. All four observed sources are marsh-edge sources: GB-1.0
vegetation-water lines, the GV-1.0 marsh boundary and the MA salt-marsh transects. Every unit is therefore passed to the
models with `marsh=True`.

## 5. Metrics

Errors are `forecast − observed` (m/yr), so a positive error over-predicts retreat. Metrics are computed per location on
the **identical set** of units where all three forecasts exist. Model-specific counts of units without a number are
reported alongside.
- **MAE**: the mean of |error| over units.
- **Median signed error.**
- **Interval coverage**: the share of units whose observed rate lies within the model's 90% interval. It is reported
  against nominal 0.90 for `edge_loss_v1` and HT-1.0 and is **not gated**.
- **Pooled**: the equal-weight mean of the per-location values over the assessed locations (each location weighs the
  same, whatever its unit count).
- **Uncertainty**:
  - 2,000 bootstrap resamples of **whole units within each location**, seed 20261208.
  - A percentile 90% CI (5th-95th) for MAE(model) − MAE(no change), per location and pooled. For the pooled CI, each
    location is resampled independently in each replicate.

## 6. Pass rule (fixed before scoring)

A model **beats no change at location L** only if both of these hold:
1. MAE(model) ≤ 0.90 × MAE(no change) at L, which is an improvement of at least 10%; and
2. the upper bound of the bootstrap 90% CI of MAE(model) − MAE(no change) at L is < 0.

A location with **fewer than 8 units** in the identical set is reported with its metrics as **"not assessed (n < 8)"**,
with no pass or fail.

The pooled result uses the same two conditions and is descriptive only. There is no correction for testing 2 models at up
to 4 locations; each outcome is a separate descriptive statement, not a family-wise claim.

## 7. Single run, outputs and protected paths

- The scorer is `validation/map_point_external_check.py`. It runs **once** on the committed protocol. Any change to the
  scorer's rules, epochs, units or pass rule after a score has been seen is a new protocol version (MPX-1.1), and the
  MPX-1.0 results stay as they are.
- Before scoring, the scorer checks the SHA-256 of this file against the digest recorded at commit. It writes:
  - inputs: Landsat scene inventory and per-unit inputs with reasons;
  - per-unit forecasts and errors;
  - per-location and pooled metrics with bootstrap CIs;
  - the attrition table;
  - `evaluation_record.json`, holding the protocol digest, code digest and package versions.
- Outputs go **only** to `results/map_point_external_check_v1/`, with a Git-ignored raw cache in
  `data/raw/map_point_external_check_v1/`.
- It never writes to frozen paths: `results/grand_bay_gps/`, `results/guadalete_gv/`, `results/intl_validation*/`,
  `results/projection_baseline/`, `results/f5_process/`, `results/p2_basin_holdout/`, `results/pah_decline/`,
  `results/v5_p0/`, `results/v5_beach/`, `models/process_model_v2.json` and `models/p5_edge_loss_v1.json`. It also
  never writes to `models/hier_transfer_v1.json` or `models/registry.json`.
- Tests: `tests/test_map_point_external_check.py`. They cover the protocol digest check, the sign conventions, unit
  aggregation, the pass rule on hand-made numbers, the bootstrap seed and the protected paths. They test software, not
  the scientific result.
- Results document: `docs/MAP_POINT_EXTERNAL_CHECK_RESULTS.md`. It reports every location's outcome, including fails and
  "not assessed", and the attrition.

## 8. Disclosures

- The observed series at Grand Bay, Guadalete and Buzzards Bay were opened before, for the frozen GB-1.0, GV-1.0 and
  IV-2 benchmarks. While drafting this protocol, the author read their structure files (windows, transect counts, pair
  counts) and the GB-1.0 site summary of persistence errors over 1-4 year leads. The author has **not** computed or seen
  any MPX-1.0 forecast or observed 2013-2022, 2013-2020 or 1994-2009 rate at these units.
- During V6.1 UI testing the analyst saw one `edge_loss_v1` and HT-1.0 forecast at a Guadalete map point (0.94 and 1.19
  m/yr). Those inputs were 2013-2022 inputs, which this protocol does not use.
- The pre-window exposure inputs come from 30 m Landsat 5 rather than the 1 m NAIP used to train `edge_loss_v1`, and
  the habitat context differs (Gulf, Atlantic and Iberian marshes against Louisiana ESI 10A). A fail can reflect this
  input mismatch, not only model error, and a pass does not remove it.
- Nothing here changes other governance decisions. `CWV-1.0` stays NO-GO, and the `EVTHD`/`Refugio` PAH tracks stay
  closed. HT-1.0 stays stopped at revision 2, with no freeze and no Tier 2 spend. No Texas NAIP imagery after 2018 is
  requested or opened.
