# Grand Bay GPS marsh-edge transfer benchmark: protocol GB-1.0

Version **GB-1.0**, frozen **25 November 2026**, before any coordinate, line geometry, displacement, distance or published
rate from the Grand Bay data release was read. Its SHA-256 (UTF-8, LF line endings, whole file) is recorded in
`results/grand_bay_gps/protocol_freeze.txt`, with a frozen copy beside it. Results go in a separate results file, never in
this one. Any change needs a new version number, the reason and the date.

Builds on, and does not change:
- P-RET-1 (`docs/PROJECTION_RETREAT_PROTOCOL.md`): rule forms B0 and B1.
- IV-2.0/IV-2.1 (`docs/EXTERNAL_RETREAT_PROTOCOL.md`): rules A-C, sign convention and the reversal-shift report.
- CWV-1.0 (`docs/CWV_FIELD_TRANSECT_PROTOCOL.md`) is unrelated and stays in force for its own archive.

## 1. Question, decision and claim boundary

- **Question:** over forecast intervals of 1 to 4 years at the Grand Bay National Estuarine Research Reserve (Mississippi),
  is the frozen Bay Jimmy retreat rate (rule B) closer to the GPS-mapped marsh-edge displacement than assuming no further
  displacement (rule A)? Where at least two dated positions precede the cutoff, how does a locally calibrated rate (rule C)
  compare on the identical pairs?
- **Decision it could inform:** whether a forecast of edge retreat could help prioritise resurveys of marsh edges.
- **Tolerance:** no owner-approved error or bias tolerance exists for this use. **Operational tolerance pending; scoring is
  descriptive only.** No threshold is set, none will be derived from the observed errors, and no rule can pass or fail.
- **Claim class:** a **regional mapped-edge test** (Mississippi Sound salt marsh). It is not:
  - a test of the registered `edge_loss_v1` 100 m cell model (different target, predictors and geography);
  - a spill-specific test (oiling at these reaches is not established by the source);
  - a treatment-effect test (no treated/untreated design; treatment is unknown).
- **Scope of rule B:** r_BJ was fitted to heavily oiled, untreated Bay Jimmy plots. Applying it here is an
  **out-of-population exploratory transfer**. No model status changes under GB-1.0.

## 2. Data

- **Observations:** `Shorelines_GPS_2013_2020.zip` (USGS data release doi:10.5066/P9W8TNQM, edition 1.0), SHA-256
  `e4ada4c30675e2ff51e4a3612e56cfad3cedfb472bae0127adc95a792fd5161d`, 228,058 bytes. 289 polylines, NAD83 UTM zone 16N (m).
- **Site labels:** `GPS_pts_with_near_dist_2013_2020.zip` (same release), SHA-256
  `74629384985feb3fbc43be5ac9b344af7a82b31d59c86a888ff6e036b81260ad`. Only the fields `Site_Code`, `Northing`, `Easting` and
  `Date` are used, and only for site assignment (section 4). `NEAR_DIST` and `Elevation` are never read.
- **Orientation and habitat:** USFWS National Wetlands Inventory (NWI) polygons whose `ATTRIBUTE` begins with `E2EM`
  (estuarine intertidal emergent), queried anonymously from the MapServer layer used under IV-2 Addendum A, saved with the
  query and retrieval date.
- **Not used:** the WorldView, aerial-imagery, net-change and linear-regression-rate files of the same release; the
  2021 site-description GPS points (`Site_descriptions_GPS_points.csv`); releases doi:10.5066/P1HZES2R and
  doi:10.5066/P13VT3ET. The latter two can republish the same reserve campaigns and would not be independent observations.

## 3. Target, feature, sign and units

- **Feature:** the RTK-GPS vegetation-water boundary, "typically the top of an erosional scarp"; where no scarp was visible,
  the dense-vegetation shoreline (publisher). Lines connect points 5-10 m apart; positions between points are interpolated.
- **Method per comparison:** only lines with `Source = GBNERR` (reserve staff programme) are scored. The 13 lines with
  `Source = USGS` (five 2017 dates) were collected by a different team and are excluded (`SOURCE_DIFFERENT`), so every
  comparison uses one programme, one method and one feature definition.
- **Target:** Δ = R(t) − R(c) in metres: the additional landward displacement of the mapped edge along a fixed transect
  between a cutoff survey c and a later target survey t. R(s) is the signed position of survey s along the transect relative
  to the site's origin survey.
- **Sign:** positive = landward (marsh lost). Seaward movement is negative and is kept.
- **Units:** metres in the published projection. No conversion.

## 4. Sites and survey records

- **Site assignment (geometry at the 100 m scale):** the line file carries no site field. Each line is assigned to the site
  whose labelled GPS points (any date) lie nearest, using the median over the line's vertices of the distance to that site's
  nearest labelled point. A line is assigned only if that median is ≤ 100 m and the runner-up site's median is ≥ 200 m;
  otherwise `SITE_UNRESOLVED`. Sites are hundreds of metres apart, so this rule cannot select on metre-scale displacement.
  As a check, the share of vertices of lines on the 10 point-file dates lying within 0.5 m of a same-date, same-site point is
  reported.
- **Survey:** one site on one date. Several lines of one site on one date are merged into one survey. Exact duplicate lines
  (same date, identical vertices) are removed and counted (`DUPLICATE_RECORD`).
- **Dates:** exact day from `Date_`; the 3:00 PM time is a placeholder and is ignored. Elapsed time = days / 365.25.
- **Habitat:** all 11 sites are described by the publisher as salt marsh (*Spartina alterniflora*, *Juncus roemerianus*).
  Per transect, the anchor must lie inside or within 20 m of an NWI `E2EM` polygon; otherwise `HABITAT_INELIGIBLE`.
- **Feature-mix label (fixed now from the 2021 site descriptions):** GBE, BSI, PACM and PACS include plots described as "no
  scarp; gradual slope" and sandy sediment. Their results carry `FEATURE_MIXED_SCARP`. They are not excluded; a secondary
  site-balanced summary over the other seven sites is reported.
- **Disturbance:** a reach with documented construction, armouring, fill or restoration during an interval is excluded
  (`DISTURBED`). The sources document none. Storms are not exclusions.

## 5. Fixed transects (cast once per site, from the origin survey only)

- **Origin:** the site's earliest GBNERR survey. Transects use no later survey, so they are cutoff-safe for every cutoff.
- **Anchors:** every 10 m of arc length along each part of the origin survey, starting 5 m from the part's start and
  stopping at least 5 m before its end.
- **Direction:** normal to the chord between the points 5 m before and 5 m after the anchor along the same part.
- **Length:** 50 m on each side of the anchor.
- **Landward side:** probe points 30 m from the anchor on each side. Landward is the side whose probe lies inside an NWI
  `E2EM` polygon when the other probe does not. Otherwise `ORIENTATION_AMBIGUOUS` (transect dropped).
- **Origin self-crossing:** a transect that crosses the origin survey anywhere more than 1.0 m from its anchor is dropped
  (`AMBIGUOUS_CROSSING_ORIGIN`).

## 6. Positions, crossings and missing data

- **Position:** the signed along-transect offset (landward +) of the transect's crossing with the survey's merged lines.
- **No crossing within ±50 m:** no value at that survey (`MISSING_CROSSING`).
- **More than one crossing:** if all lie within 1.0 m of each other, their mean is used; otherwise no value
  (`AMBIGUOUS_CROSSING`).
- **No infill:** no value is interpolated, extrapolated or borrowed from another transect, survey or site.

## 7. Pairs and rules

- **Pairs:** at each site every GBNERR survey c is a cutoff and every later GBNERR survey t is a target, if the elapsed time
  satisfies **1.0 ≤ t − c ≤ 4.0 years**. All dates are exact days, so the whole possible interval lies in the window;
  otherwise `LEAD_OUTSIDE_1_4`.
- **Units for a pair:** transects with a value at both c and t (the origin value is 0 by construction). A pair needs at least
  3 such transects (`TOO_FEW_UNITS`).
- **Rules** (each uses only information dated on or before c):

  | Rule | Forecast of Δ |
  | --- | --- |
  | A. Persistence | 0 |
  | B. Frozen transfer | r_BJ × (t − c), with r_BJ = `projections.evaluation.rates_at(untreated_plots(), "2016-10-05")["B1"]`, read at run time through `validation.external_retreat_benchmark.bay_jimmy_rate()`. Value at freeze 2.193348 m/yr; the run stops if it differs by more than 1e-6 m/yr |
  | C. Local calibration | r_loc × (t − c), r_loc from the same `rates_at(...)["B1"]` code applied to the pair's units, using their positions at surveys dated ≤ c only (`external_retreat_benchmark.local_rate`) |

- **Sets:**
  - **Identical set (A, B, C):** c is later than the origin, so rule C has at least two dated positions by the cutoff.
    A, B and C are scored on exactly the same units and pairs.
  - **Two-survey set (A, B):** c is the origin, so C cannot be fitted. Reported separately. A pair whose C fit fails to
    converge is reported in this set with reason `C_UNFIT`.
- **No other rule**, parameter, smoothing or transformation is added. The P-RET-1 Δ criterion (0.5 m) is not applied.

## 8. Aggregation and metrics

- **Per pair:** observed Δ = mean over the pair's units (P-RET-1 aggregation). Each rule's forecast, signed error
  (forecast − observed), absolute error, change in absolute error against persistence, and the reversal shift
  |observed − (forecast_A + forecast_R)/2|. Secondary: per-unit MAE of the group forecast.
- **Per site:** number of pairs, transects and survey dates; MAE and mean signed bias (m) for each rule, separately for the
  identical and two-survey sets.
- **Across sites:** site-balanced MAE and bias (mean of site values, equal site weight), over all sites and over the seven
  sites without `FEATURE_MIXED_SCARP`. Pairs are never pooled across sites as if independent.
- **Lead bins (secondary):** [1, 2), [2, 3), [3, 4] years.
- **Independence:** the independent unit is the site; even sites are spatially correlated within one reserve and one storm
  climate. Adjacent transects and overlapping windows share information. **No confidence interval is presented as forecast
  skill.** Counts of sites, transects, dates and pairs are reported separately.

## 9. Measurement uncertainty

- **Published per-survey value:** `Accuracy` = 5 m (a general aerial-imagery value applied by the publisher to the GPS
  lines). Instrument RMS is about 0.01 m; operator interpretation of the edge and interpolation between points are not
  quantified by the publisher.
- **Pair level:** combined change uncertainty √(5² + 5²) = 7.07 m assuming independent survey errors, reported beside each
  reversal shift. Following IV-2, an MAE difference smaller than 2 × 5 m is labelled "within measurement precision" as a
  reporting convention, not a detectability test.
- **Shared cutoff and site level:** survey errors are shared by every pair that uses the same survey. For each site and each
  rule R in {B, C}, report the smallest uniform shift δ applied to every observed Δ of that site that would make R's site MAE
  equal persistence's. A |δ| below 5 m means the site-level ranking could be produced by one common survey offset.
- No error is assumed independent by default; no measurement-error correction is applied to scores.

## 10. Outputs and stopping rules

- **Outputs** (`results/grand_bay_gps/`): survey inventory, site assignment, transect table with drop reasons, per-pair
  table, site summary, attrition counts, evaluation record with input and code hashes, and a plain-text summary.
- **Zero eligible pairs:** the reasons are recorded and no score is produced. The rules are not relaxed.
- **Not permitted after outcomes are seen:** changing any number in sections 4-9, adding a rule, choosing a subset of sites
  or pairs, or introducing a tolerance.

## 11. Disclosure before this freeze

Seen: the publisher metadata for the line, point and site-description files and the release landing page; counts of lines
per date and `Source`, `Notes`, `Accuracy` and AMBUR placeholder values; counts of GPS points per site and date; the
non-coordinate 2021 site-description columns (species, cover, scarp/slope, sediment, notes); the metadata ranges of
`SHAPE_Leng` (0.0139-463.96 m) and the bounding box.

Not seen: any coordinate, line geometry, distance, elevation, `NEAR_DIST`, net-change or rate product of this or related
releases, or the results of Smith and others (2021). General background knowledge that Mississippi Sound marsh shorelines
erode at the order of metres per year was not taken from this dataset and was not used to set any value above.
