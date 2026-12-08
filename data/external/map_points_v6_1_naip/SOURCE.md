# V6.1 map points: second edge-retreat trend from 1 m NAIP (US external locations)

**Role:** derived input-uncertainty check. It is shown beside the Landsat trend at a map point, is never substituted for
it, and feeds no model fit, calibration or decision path. Built by `scripts/build_map_points_naip.py`. Read only by
`src/shoreline_remediation/atlas_naip.py`.

## Source

- **USDA FPAC-BC National Agriculture Imagery Program (NAIP):** 4-band (red, green, blue, near-infrared) aerial imagery,
  read through Microsoft Planetary Computer (STAC collection `naip`). NAIP is in the public domain; credit "USDA Farm
  Production and Conservation Business Center (FPAC-BC), National Agriculture Imagery Program".
- Point cells come from `data/external/map_points_v6_1/points_inputs.csv` (100 m cells on each location's UTM grid).

## Coverage and years

The years were fixed before any comparison: for each state, the NAIP year nearest each Landsat epoch midpoint (A 2014.0
within 2013-2015, B 2021.0 within 2020-2022), with a tie going to the earlier year.

| Location | State | Year A | Year B | Flight months |
|---|---|---|---|---|
| Grand Bay (GB-1.0) | Mississippi | 2014 | 2021 | October 2014, November 2021 |
| Grand Bay (GB-1.0) | Alabama | 2013 | 2021 | August 2013, November 2021 |
| Ram Island (Bouchard B-120) | Massachusetts | 2014 | 2021 | July 2014, September 2021 |
| Wild Harbor (barge Florida) | Massachusetts | 2014 | 2021 | July 2014, September 2021 |

No Texas imagery is requested or opened. Guadalete, Ile Grande and Taean have no NAIP.

In the run, every Grand Bay point got a valid Mississippi pair, so the Alabama tiles were calibrated but used at no
point. Two Ram Island points have no pair: their 2021 tile failed the drift check.

## Method

The land classification reuses `scripts/naip_edge_extract.py`:

- **Year A:** land means NDVI and near-infrared both at or above the tile's Otsu thresholds, taken from a 16 m overview.
- **Year B:** a logistic-regression classifier per tile, on red, green, blue, near-infrared and NDVI, trained on pixels
  deep inside year-A land or water of the same quarter-quad (8 m grid). A year-B tile whose land share moves by more than
  0.10 from year A is dropped.
- **Land fraction:** each point's 100 m cell is read on a 2 m grid and needs at least 90% valid pixels. At Grand Bay a
  point uses the Mississippi pair, and falls back to the Alabama pair only where Mississippi has no valid pair. The two
  years of a pair always come from the same state.
- **Trend:** `pre_rate_naip = (land_fraction_A_naip - land_fraction_B_naip) * 100 m / (year_B - year_A)`, in m/yr;
  positive means land loss (retreat). The sign convention and the cell are the same as `pre_rate` in
  `points_inputs.csv`.

## Files

- `naip_trend.csv`: one row per US external point, with the NAIP years, flight dates, land fractions, valid shares,
  `pre_rate_naip`, the Landsat `pre_rate_landsat`, `difference` (NAIP minus Landsat) and a note where there is no pair.
- `naip_tile_inventory.csv`: every NAIP tile opened, with its Otsu thresholds or classifier accuracy, its land shares and
  whether it was usable.
- `SHA256SUMS.txt`: digests of the two CSV files.

## Results (build of 2026-12-08)

126 of 128 points have both trends. Units are m/yr, and positive means retreat.

| | NAIP 1 m | Landsat 30 m |
|---|---|---|
| Median (IQR), all 126 | -0.53 (-1.35 to -0.06) | 0.13 (-0.39 to 0.47) |
| Median, 76 marsh-edge points | -0.57 | -0.01 |

- **Agreement:** Spearman 0.05 (Pearson 0.20). The median absolute difference is 0.99 m/yr; the median difference (NAIP
  minus Landsat) is -0.71 m/yr. The two trends agree on sign at 48% of points.
- **By location:** Spearman 0.16 at Grand Bay, 0.51 at Ram Island, and -0.21 at Wild Harbor. The median absolute
  difference is 0.73, 1.17 and 1.44 m/yr.
- **Tile-level bias:** 12 of the 14 usable 2021 tiles classify more land than their earlier pair (by up to 0.039 of the tile); the other two show slightly less (by up to 0.007).
  Seven years of tile-wide land gain is not plausible on these eroding marsh coasts. It most likely comes from the
  flight differences (tide stage, season) and the change of classifier between years, so the NAIP trend is biased
  towards land gain.

**Reading:** at these points the trend input is not determined by the imagery. Two independent sensors disagree on its
size and often on its sign. The `pre_rate` input to both point forecasts therefore carries an uncertainty of about
1 m/yr, which is not in the models' intervals. Neither trend is an observation of shoreline position.

## Known problems

- **Tide stage:** NAIP flights are not tide-controlled, so a marsh edge looks further landward at high water. A single
  flight per epoch cannot separate tide from erosion. The Landsat trend uses a median of up to 30 scenes per epoch.
- **Season:** the flights differ in month (Alabama: August against November; Massachusetts: July against September).
  Senescent marsh in late autumn has lower NDVI, which can be classified as water.
- **Resolution:** the later flights are 0.3-0.6 m resampled to 2 m, and the earlier ones 1 m. Both are much finer than
  Landsat's 30 m, but the classifiers differ between the two years.
- **Classifier transfer:** year B is trained on year-A interiors, so real change in interior pixels is treated as
  label noise.
- **One cell per point:** these are single 100 m cells, not transect rates, and they are not observations of shoreline
  position.
