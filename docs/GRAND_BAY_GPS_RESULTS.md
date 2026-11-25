# Grand Bay GPS marsh-edge transfer benchmark: GB-1.0 results

Scored once on 25 November 2026 with `python -m validation.grand_bay_gps_benchmark` under the frozen protocol
`docs/GRAND_BAY_GPS_PROTOCOL.md` (SHA-256 `6aa0d1016d93e524b9049c96c32174e20d8580d4a57cc2389d7b6895b62f366f`, LF
normalised, matched at run time). Outputs are in `results/grand_bay_gps/`. The Bay Jimmy B1 rate was read live and passed
its freeze check: 2.193348 m/yr.

**Claim class:** a regional mapped-edge test at one Mississippi reserve. It is descriptive: operational tolerance is pending,
so no rule passes or fails and no model status changes. It is not a test of `edge_loss_v1`, not spill-specific (oiling is
not established by the source) and not a treatment-effect test.

## Implementation note recorded before scoring

The first eligibility-only run assigned no line to any site. The cause was a defect in the source: the point DBF fields
`Northing` and `Easting` are swapped. Positions are now taken from the point shapefile geometry, and the run stops unless
that geometry equals the swapped fields for every point. This was found from extents alone (shapefile bounding boxes and
field ranges), before any displacement was computed. The protocol text was not edited.

## Qualification and attrition

| Step | Count |
| --- | ---: |
| Line records | 289 |
| assigned and used (GBNERR) | 247 |
| `SITE_UNRESOLVED` (no labelled site within the 100 m / 200 m rule) | 33 |
| `SOURCE_DIFFERENT` (USGS-collected, 2017) | 9 |
| Assignment check: vertices within 0.5 m of a same-date, same-site point | 4,621 of 4,646 (99.5%) |
| Site surveys (site × date) | 241 |
| Transects cast from origin surveys | 194 |
| dropped `ORIENTATION_AMBIGUOUS` | 23 |
| dropped `AMBIGUOUS_CROSSING_ORIGIN` | 16 |
| dropped `HABITAT_INELIGIBLE` | 0 |
| Transects used | 155 |
| Transect × survey values lost: `MISSING_CROSSING` / `AMBIGUOUS_CROSSING` | 1,185 / 100 |
| Candidate survey pairs | 2,556 |
| dropped `LEAD_OUTSIDE_1_4` | 1,008 |
| dropped `TOO_FEW_UNITS` (< 3 shared transects) | 452 |
| Scored: identical A/B/C set | 996 |
| Scored: two-survey A/B set (cutoff at origin; no `C_UNFIT` occurred) | 100 |

Scored pairs span 11 sites, 26 survey dates (2013-09-19 to 2020-11-13), leads 1.00-3.97 years.

## Results (metres; signed error = forecast − observed)

Identical set, site level. A negative persistence bias means the edge moved landward.

| Site | Pairs | A MAE / bias | B MAE / bias | C MAE / bias | B − A MAE | uniform shift reversing B vs A |
| --- | ---: | --- | --- | --- | ---: | ---: |
| BHM | 59 | 2.07 / −2.07 | 2.64 / +2.64 | 1.23 / −0.67 | +0.57 | 0.29 |
| BSI\* | 9 | 2.91 / +0.02 | 3.32 / +3.12 | 8.60 / −8.60 | +0.41 | 0.47 |
| GBE\* | 153 | 9.45 / −9.42 | 5.28 / −4.45 | 15.97 / −15.95 | −4.17 | −7.17 |
| MBN | 155 | 1.63 / −1.63 | 3.30 / +3.30 | 1.10 / −1.08 | +1.67 | 0.84 |
| MBS | 76 | 5.15 / −5.15 | 0.84 / −0.45 | 1.29 / −0.56 | −4.31 | −2.76 |
| MBW | 105 | 2.35 / −2.35 | 2.40 / +2.40 | 0.90 / −0.89 | +0.05 | 0.03 |
| MET | 139 | 5.81 / −5.81 | 1.66 / −0.75 | 2.57 / −2.47 | −4.14 | −3.52 |
| PACM\* | 107 | 6.35 / −6.35 | 1.79 / −1.40 | 2.06 / −1.76 | −4.56 | −4.00 |
| PACN | 127 | 4.75 / −4.75 | 0.57 / +0.17 | 1.71 / −1.71 | −4.18 | −2.34 |
| PACS\* | 10 | 5.61 / −4.69 | 2.50 / +0.41 | 5.62 / +5.60 | −3.10 | −3.48 |
| SPAL | 56 | 2.83 / −2.83 | 2.32 / +2.32 | 1.84 / −1.79 | −0.51 | −0.26 |

\* `FEATURE_MIXED_SCARP` (no-scarp or sandy plots in the 2021 descriptions).

| Site-balanced summary | Sites | A MAE / bias | B MAE / bias | C MAE / bias |
| --- | ---: | --- | --- | --- |
| Identical set, all sites | 11 | 4.45 / −4.09 | 2.42 / +0.67 | 3.90 / −2.72 |
| Identical set, scarp sites only | 7 | 3.51 / −3.51 | 1.96 / +1.38 | 1.52 / −1.31 |
| Two-survey set, all sites | 11 | 3.91 / −2.96 | 3.14 / +2.53 | — |
| Two-survey set, scarp sites only | 7 | 3.15 / −3.15 | 2.78 / +2.54 | — |
| Identical, lead 1-2 yr (464 pairs) | 11 | 3.04 / −2.56 | 1.92 / +0.67 | 2.82 / −1.81 |
| Identical, lead 2-3 yr (319 pairs) | 10 | 5.28 / −5.28 | 2.45 / +0.22 | 3.39 / −2.91 |
| Identical, lead 3-4 yr (213 pairs) | 10 | 6.80 / −6.80 | 3.29 / +0.73 | 5.68 / −3.27 |

Counts by site, identical set: B had a lower MAE than persistence at 7 of 11 sites, C at 8 of 11; B was lower than C at 7 of
11. In the two-survey set B was lower than persistence at 5 of 11 sites. Per-pair rows, unit-level MAE, reversal shifts and
rates are in `results/grand_bay_gps/pairs.csv`.

## Measurement uncertainty

- Every site-level difference between a rule and persistence is smaller than 2 × 5 m, so all carry the IV-2 label "within
  measurement precision". That label is a reporting convention, not a detectability test.
- For B against persistence, 10 of 11 site rankings (all except GBE) would reverse under one common offset of all observed
  changes at that site that is smaller than the publisher's 5 m per-survey value. Such an offset is the shared-survey or
  shared-cutoff error the protocol warns about. For C the count is also 10 of 11. All 11 two-survey rankings for B are
  within 5 m.
- At pair level, 1,001 of 1,096 B-versus-persistence rankings have a reversal shift below the combined 7.07 m, which assumes
  independent errors.
- The 5 m value is a borrowed aerial-imagery figure. The RTK instrument error is about 1 cm, but operator interpretation of
  the edge and interpolation between points 5-10 m apart are unquantified. The true survey uncertainty is therefore
  unknown, so these sensitivity results bound the conclusions rather than settle them.

## What this supports

**Site and endpoint:** Grand Bay NERR, Mississippi, 11 salt-marsh shoreline sites. RTK-GPS vegetation-water boundary
(mostly scarp top). Additional landward displacement over 1-4 years, 2013-2020.

- The mapped edge moved landward at most sites and most intervals. Median per-pair rates were about 0.8-3.7 m/yr at 10
  sites and near zero at BSI, so persistence was biased low everywhere except BSI.
- The frozen Bay Jimmy rate, 2.19 m/yr, is of the same order as these rates. Across sites it had a smaller site-balanced
  error than persistence (2.42 against 4.45 m) with a small positive bias (+0.67 m). The gap widened with lead time.
- This is descriptive agreement in magnitude at one reserve. It is not evidence that the oiled Bay Jimmy process transfers.
  Any positive rate near the regional retreat rate would beat persistence where retreat is systematic. At most sites a
  single survey offset within the published uncertainty could reverse the ranking.
- On scarp-only sites the local cutoff rate (C) had the lowest site-balanced MAE (1.52 m). C failed where its early history
  was short and erratic (GBE, BSI) or the feature was mixed. That argues for local monitoring history over a transferred
  constant when a reach has stable, scarped history. It is not a demonstrated rule, because no tolerance was set.

## What it does not support

- Any operational accuracy claim: the tolerance is pending, and the published survey uncertainty is comparable to the
  differences.
- Validation or promotion of any model, including the Bay Jimmy rule. The registry is unchanged.
- A cell-scale claim for `edge_loss_v1`, which uses different units, predictors and a Louisiana scope.
- Any spill-specific or oiling claim: DWH exposure at these reaches is not established by the source.
- Any treatment or cleanup-effect claim: there is no treated/untreated design.
- Independent geographic replication: the 11 sites lie within about 8 km in one reserve, under shared storms and water
  levels.
