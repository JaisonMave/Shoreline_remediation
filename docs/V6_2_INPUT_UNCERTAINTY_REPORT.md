# V6.2 Input uncertainty report (Session 2, Task C)

Sources: `results/v6_2_input_quality/` (README, `summary.json`, CSVs, `louisiana_not_comparable.txt`, `texas_not_comparable.txt`), `scripts/input_quality_v6_2.py` (run 2026-12-09), plus one new comparison computed here from `data/external/map_points_v6_2/habitat_evidence.csv` joined to `data/external/map_points_v6_1_tm/points_inputs.csv` on `point_id`. All numbers are copied from those files or computed from them; none is invented.

Reading guide: these are differences between products, not errors against truth. No source controls tidal stage, so part of every difference is water level, season or phenology rather than resolution. Results describe input differences only; they change no model status or validation claim.

## 1. External US points: NAIP 2021 vs WorldCover-derived inputs (Part 1)

Difference = NAIP minus current (WorldCover 2021). 140 points: GB-1.0 (80, 60 marsh), Ram Island (29, 16 marsh), Wild Harbor (31, 11 marsh). NAIP 2021 flights: GB-1.0 2021-11-13, -14, -19; Ram Island 2021-08-26 and 2021-09-04; Wild Harbor 2021-09-04. NAIP read at 8 m (native 0.6 m, area-averaged overview), aggregated to 16 m; WorldCover 10 m class map to 8 m then 16 m. Re-running the repository functions on WorldCover reproduced the committed inputs to <= 5e-7 (fetch exactly), so differences are not pipeline artefacts. Usable 2021 tiles: GB 35 of 41, Ram Island 37 of 38, Wild Harbor 34 of 35. LoA = 95% limits of agreement.

All points:

| Input | Location | n | Bias | MAE | Spearman | LoA low / high |
|---|---|---|---|---|---|---|
| land_fraction | GB-1.0 | 80 | -0.037 | 0.078 | 0.799 | -0.306 / 0.232 |
| | Ram Island | 28 | -0.051 | 0.091 | 0.904 | -0.238 / 0.136 |
| | Wild Harbor | 31 | 0.077 | 0.094 | 0.870 | -0.110 / 0.264 |
| | All three | 139 | -0.014 | 0.084 | 0.813 | -0.270 / 0.241 |
| water_250m | GB-1.0 | 80 | 0.031 | 0.039 | 0.878 | -0.152 / 0.213 |
| | Ram Island | 29 | -0.004 | 0.065 | 0.758 | -0.329 / 0.321 |
| | Wild Harbor | 31 | -0.025 | 0.032 | 0.975 | -0.087 / 0.038 |
| | All three | 140 | 0.011 | 0.043 | 0.867 | -0.197 / 0.219 |
| water_1km | GB-1.0 | 80 | 0.045 | 0.049 | 0.831 | -0.181 / 0.271 |
| | Ram Island | 29 | 0.008 | 0.016 | 0.980 | -0.031 / 0.046 |
| | Wild Harbor | 31 | -0.008 | 0.014 | 0.996 | -0.035 / 0.020 |
| | All three | 140 | 0.026 | 0.035 | 0.910 | -0.152 / 0.203 |
| fetch_mean_m (m) | GB-1.0 | 80 | -8.7 | 191.1 | 0.802 | -761.9 / 744.5 |
| | Ram Island | 29 | -400.3 | 575.6 | 0.881 | -1555.9 / 755.3 |
| | Wild Harbor | 31 | -134.5 | 376.4 | 0.917 | -1388.7 / 1119.8 |
| | All three | 140 | -117.7 | 311.8 | 0.906 | -1128.3 / 893.0 |

Edge-status change (land fraction in 0.15-0.85, NAIP vs WorldCover; every WorldCover value is in the band by selection): GB-1.0 6 of 80 (7.5%); Ram Island 5 of 28 (17.9%); Wild Harbor 2 of 31 (6.5%); all three 13 of 139 (9.4%). Marsh-edge subset: GB-1.0 4 of 60, Ram Island 1 of 16, Wild Harbor 0 of 11, all 5 of 87 (5.7%). Marsh-edge all-three biases: land fraction -0.021 (MAE 0.072, n = 87), water_250m 0.020, water_1km 0.031, fetch -112.0 m.

Fully covered subset (1 km disk and fetch rays >= 0.90 valid): n = 56 overall (GB-1.0 25, Wild Harbor 31, Ram Island 0). All-three results: land fraction bias -0.006, MAE 0.110, Spearman 0.597, 4 of 56 (7.1%) status changes; water_1km bias 0.058, MAE 0.070, Spearman 0.748; fetch bias -55.6 m, MAE 266.6 m, Spearman 0.794. At GB-1.0 only (n = 25) land fraction bias is -0.109 and water_1km bias 0.139. Agreement is lower when coverage is complete, so the all-point figures are optimistic about coverage.

Missing-data reasons. WorldCover treats a missing tile as open sea (class 0), so it has no NaN inside the grid. NAIP is NaN where no tile exists or the tile was dropped by the 0.10 land-share drift check; a cell fraction needs >= 90% valid 16 m pixels; water shares exclude NaN; fetch rays treat NaN as water. Mean valid fetch-ray share is 0.86 (GB), 0.80 (Ram Island) and 0.94 (Wild Harbor). One Ram Island point has no valid NAIP land fraction (outside coverage or dropped tile), hence n = 28. Fetch is dominated by coverage: gaps count as water, which is right offshore and biased low where a gap hides distant land.

## 2. Trend: NAIP 2014->2021 vs Landsat 8 `pre_rate`

Committed NAIP trend (`naip_trend.csv`) summarised, not recomputed. Difference = NAIP minus Landsat 8, m/yr, retreat positive. Landsat 8 epochs 2013-2015 and 2020-2022 (midpoints 2014.0 and 2021.0, 7 yr). NAIP flight dates differ between epochs (Oct 2014 vs Nov 2021 in MS; Jul 2014 vs Sep 2021 in MA).

| Location | Subset | n | Bias | MAE | Spearman | LoA low / high | Same sign |
|---|---|---|---|---|---|---|---|
| GB-1.0 | all | 80 | -1.105 | 1.483 | 0.076 | -5.69 / 3.48 | 0.513 |
| Ram Island | all | 28 | -1.299 | 1.447 | 0.063 | -4.45 / 1.86 | 0.357 |
| Wild Harbor | all | 31 | -1.374 | 1.403 | -0.235 | -2.89 / 0.15 | 0.097 |
| All three | all | 139 | -1.204 | 1.458 | -0.069 | -5.02 / 2.61 | 0.388 |
| All three | marsh-edge | 87 | -1.245 | 1.525 | -0.002 | -5.34 / 2.85 | 0.414 |

Median absolute difference 0.94 m/yr overall. The two estimates use different sensors, dates and classifiers; the disagreement is a spread of input uncertainty, not a bias of one against truth. The trend input is the least reliable of the four inputs.

## 3. Louisiana: Landsat vs NAIP land fraction (limited, non-independent)

Difference = Landsat minus NAIP (NAIP 1-2 m as reference), same 100 m cells, both valid >= 0.9. Spearman is within the pair.

| Pair | Subset | n | Bias | MAE | Spearman | LoA low / high | Edge status changed |
|---|---|---|---|---|---|---|---|
| NAIP 2010 vs Landsat 5 epoch B (2007-2009) | all cells | 25,293 | -0.024 | 0.133 | 0.769 | -0.459 / 0.411 | 19.9% |
| | NAIP in 0.15-0.85 | 13,333 | 0.000 | 0.121 | 0.717 | -0.323 / 0.324 | 11.1% |
| NAIP 2015 vs Landsat 8 epoch C (2014-2016) | all cells | 8,118 | -0.118 | 0.137 | 0.751 | -0.571 / 0.336 | 16.8% |
| | NAIP in 0.15-0.85 | 4,191 | -0.095 | 0.112 | 0.780 | -0.365 / 0.175 | 13.0% |
| NAIP 2013 vs Landsat 8 epoch C (1-3 yr offset) | all cells | 7,758 | -0.177 | 0.217 | 0.608 | -0.742 / 0.388 | 27.6% |
| | NAIP in 0.15-0.85 | 3,977 | -0.134 | 0.182 | 0.535 | -0.541 / 0.274 | 23.9% |

Why this is limited. (1) The Landsat endmembers were calibrated on NAIP 2010 interiors, so the 2010 vs epoch B pair is partly circular and understates Landsat-only error; the 2015 and 2013 pairs use endmembers calibrated on 2010, not those years. (2) Epoch C exists only for the p1 cells. (3) NAIP flights are Jul-Aug 2010, Sep-Oct 2013 and Apr-May 2015 versus Landsat April-October composites, so season and tide differ. (4) water_250m, water_1km and fetch exist only from the NAIP 2010 16 m map, and `pre_rate` only from Landsat (first NAIP is 2010; a NAIP 2010-2015 change is the outcome and was not used), so these cannot be compared (`louisiana_not_comparable.txt`). Only land-fraction columns were read.

## 4. Texas: Landsat vs NAIP 2012 land fraction (limited, non-independent)

Landsat minus NAIP 2012 (22 May to 1 Jun 2012), 100 m cells.

| Pair | Subset | n | Bias | MAE | Spearman | LoA low / high | Edge status changed |
|---|---|---|---|---|---|---|---|
| Epoch B (2009-2011) | all valid cells | 350 | -0.134 | 0.226 | 0.627 | -0.701 / 0.432 | 36.0% |
| Epoch B (2009-2011) | eligible (gated) | 279 | -0.023 | 0.131 | 0.877 | -0.344 / 0.298 | 28.3% |
| Epoch A (2000-2002), 11 yr offset, informational | all valid | 350 | -0.112 | 0.227 | 0.592 | -0.699 / 0.476 | 34.3% |
| Epoch A | eligible | 279 | -0.005 | 0.146 | 0.819 | -0.384 / 0.374 | 28.0% |

The eligible subset is truncated by the repository gate (|NAIP 2012 - Landsat B| <= 0.4), so its agreement is optimistic; the ungated 350-cell row is the honest spread. Landsat endmembers were calibrated on the 2012 NAIP map, so the comparison is not independent. Exposure inputs exist only from NAIP 2012 and `pre_rate` only from Landsat (A 2000-2002, B 2009-2011); the sealed rule forbids NAIP after 2018 and no pre-2012 NAIP was requested, so no NAIP trend exists (`texas_not_comparable.txt`). No outcome or rate column was read.

## 5. Imagery dates and resolutions (Part 3, `source_resolution_dates.csv`)

| Input | Sensor | Native | Aggregated to | Dates | Tide control |
|---|---|---|---|---|---|
| MP land fraction, water, fetch | ESA WorldCover 2021 v200 | 10 m | 8 m then 16 m, 10 x 10 samples per 100 m cell | 2021 composite (no per-pixel date) | None |
| MP comparison NAIP | USDA NAIP 4-band | 0.6 m | 8 m then 16 m | Section 1 dates | None |
| MP `pre_rate` | Landsat 8 SWIR1 | 30 m | 100 m cell | A 2013-04 to 2015-10, B 2020-04 to 2022-10 | None |
| LA land fraction, exposure | NAIP | 1 m (0.6 m later) | 2 m cell grid, 16 m exposure | 2010 May-Jul; 2013 Sep-Oct; 2015 Apr-May; 2017 Sep | None |
| LA trend | Landsat 5 (A, B), Landsat 8 (C) | 30 m | 100 m cell | A 1998-04 to 2000-10, B 2007-04 to 2009-10, C 2014-04 to 2016-10 | None |
| TX land fraction, exposure | NAIP 2012 | 1 m | 16 m | 2012-05-22 to 2012-06-01 | None |
| TX trend | Landsat 5 SWIR1 | 30 m | 100 m cell | A 2000-2002, B 2009-2011 | None |

## 6. New comparison: Sentinel-2 and JRC water share vs WorldCover

Computed in this session from `habitat_evidence.csv` joined to `points_inputs.csv` on `point_id` (259 points, all matched). Difference = product minus WorldCover water share, where WorldCover water = `1 - land_fraction_wc2021` (16 m route). Against `wc_water_share` (class 80 share of the 10 m cell) the results are within about 0.01 in bias and MAE; the two WorldCover definitions differ by up to 0.098 at a single point because of grid and resampling. `s2_water_share` = share of cell pixels with Sentinel-2 MNDWI > 0 in at least half of clear observations; `jrc_water_share` = JRC GSW occurrence >= 50 (30 m, 1984-2020, nearest to 10 m).

Sentinel-2 L2A used June to September only, 2020-06-08 to 2022-09-29 overall (per-location first/last: GB-1.0 2020-06-11 / 2022-09-29; GV-1.0 2020-06-15 / 2022-09-08; Ile Grande 2020-06-08 / 2022-09-18; Ram Island 2020-06-08 / 2022-09-26; Wild Harbor 2020-06-08 / 2022-09-26; Taean 2020-06-11 / 2022-09-29). Median clear observations per point: overall 33 (minimum 15), GB-1.0 25.5, GV-1.0 77, Ile Grande 35, Ram Island 29, Wild Harbor 32, Taean 69.

Missing data: 0 of 259 points have NaN `s2_water_share`, `jrc_water_share` or `wc_water_share`. Other NaN fields do not affect this comparison: `s2_ndvi_marsh_median` is NaN at 95 points (`no_gtm_marsh_land_pixels_with_s2`); `water_open_connected_share` is NaN at 35 points (`no_jrc_water_in_cell`); winter NDVI columns are NaN at all 259 (`winter_not_computed`).

| Location | n | S2 bias | S2 MAE | S2 Spearman | JRC bias | JRC MAE | JRC Spearman |
|---|---|---|---|---|---|---|---|
| GB-1.0 | 80 | -0.087 | 0.138 | 0.775 | -0.084 | 0.160 | 0.618 |
| GV-1.0 | 59 | -0.049 | 0.129 | 0.645 | -0.144 | 0.199 | 0.627 |
| Ile Grande | 33 | -0.153 | 0.227 | 0.527 | -0.110 | 0.178 | 0.616 |
| Ram Island | 29 | -0.147 | 0.150 | 0.891 | -0.092 | 0.130 | 0.829 |
| Wild Harbor | 31 | -0.248 | 0.248 | 0.802 | -0.250 | 0.270 | 0.548 |
| Taean | 27 | -0.339 | 0.341 | 0.405 | -0.193 | 0.312 | 0.228 |
| Overall | 259 | -0.139 | 0.183 | 0.651 | -0.133 | 0.197 | 0.575 |

Overall 95% limits of agreement: S2 -0.512 to 0.234; JRC -0.557 to 0.290. Overall mean water share: WorldCover 0.485, S2 0.346, JRC 0.352. Marsh-edge subset (n = 146): S2 bias -0.094, MAE 0.141, Spearman 0.746; JRC bias -0.127, MAE 0.187, Spearman 0.602.

Interpretation. Both products report less water than WorldCover (about 0.13 lower on average; 0.25 to 0.34 lower at Wild Harbor and Taean). Likely contributors are the selection of points on a WorldCover land-fraction band of 0.15-0.85 (regression to the mean), WorldCover class 80 including water seen in the composite, and MNDWI/occurrence thresholds that treat intertidal and wet mud differently. This is not evidence that either product is right. S2 and JRC are also not independent of WorldCover in the same cell, and JRC is 30 m and not tide-aware; S2 overpasses are random with respect to the tide.

## 7. Practical guidance

Most to least uncertain inputs, from the evidence above:

1. `pre_rate`: sign agreement between Landsat and NAIP is 39% (9.7% at Wild Harbor), Spearman about 0, spread +/- 1 m/yr or more (bias -1.2 m/yr, MAE 1.46 m/yr). Treat the sign of the historical trend as unreliable at the external locations.
2. `fetch_mean_m`: MAE 312 m and LoA about -1130 to 893 m overall; dominated by coverage and by the "gaps are water" rule.
3. Land fraction near the band edges: 9.4% of external points and 11-28% of Louisiana and 28-36% of Texas cells change edge status between products; band membership is an input-sensitive decision, not a fact.
4. `water_250m` and `water_1km`: small bias at the 1 km scale (0.026, MAE 0.035) but spread of about +/- 0.2 overall.
5. Water share from satellite sources versus WorldCover: -0.13 bias with no tide control.

How the gate uses this. `input_quality()` in `src/shoreline_remediation/habitat_qualification.py` grades each point `adequate`, `uncertain` or `missing`:

- `missing` (reason `MISSING_INPUT`) if any required input is absent: for Louisiana `water_1km_2010`, `water_250m_2010`, `fetch_mean_m`, `pre_rate`; otherwise the `_t0` equivalents.
- `TRAINING_SENSOR` (Louisiana) or `OTHER_SENSOR` (all other regions) is always added; only `TRAINING_SENSOR` alone is `adequate`. Every non-Louisiana point is therefore at best `uncertain`, which encodes that the Landsat 8 and WorldCover inputs differ from the Landsat 5 and NAIP training inputs.
- For `external` points, `FEW_SCENES` is added if `n_scenes_A` or `n_scenes_B` is below `min_scenes` (default 5), and `TREND_SENSOR_DISAGREEMENT` is added if the caller supplies a measured location-level `trend_gap` of at least 0.5 m/yr (the median absolute differences in section 2 exceed this at all three US locations, though only `trend_gap` values passed by the caller are used).
- `applicability()` allows a forecast only for a qualified or probable marsh edge whose input grade is not `missing`, and sets `caution` when the habitat is probable or the grade is `uncertain`. It never changes a model state, scope tier or recommendation; an allowed forecast outside the validated scope remains an extrapolation.

The grade is a rule-based flag, not a calibrated error estimate, and does not use the Sentinel-2 or JRC comparison in section 6.

## 8. Limitations

- No tidal-stage control in any source; NAIP flights (Aug to Nov 2021 for the US points) and WorldCover composites differ in tide, season and phenology.
- US points were selected on the WorldCover land fraction 0.15-0.85, inducing regression to the mean in NAIP-minus-current differences; edge-status change is measured against a band all current values lie in.
- NAIP 2021 classes are a statistical classification (logistic regression on year-A interiors), not a validated map; no independent reference (NWI, OSM, CORINE, image-check labels) was used.
- Only three of six external locations (GB-1.0, Ram Island, Wild Harbor) have NAIP; GV-1.0, Ile Grande and Taean have no NAIP comparison. Section 6 covers all six but compares satellite products only.
- Louisiana and Texas Landsat-vs-NAIP comparisons are partly circular and, for Texas, gate-truncated.
