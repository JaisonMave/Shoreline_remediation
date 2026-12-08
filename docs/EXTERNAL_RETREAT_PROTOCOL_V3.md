# Texas marsh-edge transfer protocol

**Protocol:** TXY-3.0. **Date:** 2026-12-07.
This is a new protocol, not an amendment to TXY-2.0. Freeze its LF-normalized
SHA-256 before requesting 2016 or 2018 NAIP metadata or imagery.

## Cohort, model, and targets

Use exactly the 279 rows of `data/external/txy_marsh_v2/eligible_prefeatures.csv`
(SHA-256 `38b0667ad952df4fadbfc3a5987918a639a09c84aed927fc187591aa64eed3e1`).
Check the digest, uniqueness, eligibility and all predictor
values. Do not change, replace, refit, or select cells or predictors.
The unchanged `models/p5_edge_loss_v1.json` M1 uses its coefficients on
`[1, water_1km_t0, water_250m_t0, log_fetch, pre_rate]`. Comparators are
the fixed DWH training mean M0 = 0.5712866414618777 m/yr and Zero = 0 m/yr.
Do not clip predictions or extrapolated features; report card-range excursions.

The primary outcome is 2012 to 2018; the prespecified secondary sensitivity
is 2012 to 2016. For year `y`, the observed loss rate is
`(land_fraction_2012 - land_fraction_y) * 100 /
((flight_date_y - flight_date_2012).days / 365.25)` m/yr. Positive is land
loss. These are target-period transfer tests, not the card's exact 2010-2015
estimand and not oil-effect estimates.

## Imagery and date attribution

Use USDA NAIP via Planetary Computer under the previously documented USDA
public-domain ruling. The saved 2012 16 m raster was produced by first-valid
pixel fill in the recorded inventory order from two acquisition dates; it
does not itself contain dates. Reconstruct attribution by replaying the
recorded 2012 items in their recorded order using the existing grid, Otsu
thresholds and `naip_edge_extract.py` operations. Verify the replayed 2012
classification at all contributing cell sample positions against the saved
2012 raster. Failure to establish the original source or reproduce the
baseline blocks scoring for the affected cell. Do not substitute a nominal
date or a catalog-wide average.

For each endpoint use only its calendar-year NAIP, in item-ID lexical order,
and the same 16 m grid, per-tile Otsu NDVI/NIR thresholds and first-valid
pixel fill as V2. The 100 m cell is sampled at the 10 by 10 positions used
by `run_txy_edge_v2.py`; require at least 0.90 valid fraction at baseline and
endpoint. Attribute the flight date to the first-valid contributing source
at each position. A cell is scorable only when all valid contributing
positions in each year have one verified flight date, the endpoint date is
later than baseline, and its baseline replay agrees with the frozen
prefeature. Exclude and count mixed-date, unverifiable, missing, or invalid
coverage cells separately; do not replace them or add a land-change gate.
Record scene IDs, dates, classification thresholds and explicit errors.

## Prespecified analysis

For each endpoint use the same complete-case cells for M1, M0 and Zero.
Report n, MAE, RMSE, signed bias (prediction minus observation), Spearman rho,
R-squared and M1 skill `1 - MAE(M1)/MAE(comparator)` against each comparator.
Undefined metrics are missing with a reason; do not substitute a number.
Report M1 empirical coverage of the card's cell-level 90% interval
`[prediction - 3.1589064743499446, prediction + 2.8815380261563366]`.

Report both cell-level metrics and metrics on unweighted means within 2 km
blocks `(ix // 20, iy // 20)`. Block-level interval coverage uses the same
offsets on block means only as a descriptive diagnostic, not a calibrated
block prediction interval. For both levels, compute 90% percentile CIs from
1,000 whole-block bootstrap draws with seed 20261207; each sampled block
contributes all its cells, with multiplicity retained. Report the number of
blocks and flag fewer than 10 as unstable. The same draw is used across
models and skill comparisons. Report finite-draw counts for undefined CIs.

After primary scoring, tabulate exploratory distance to the user-provided
incident coordinate (latitude 29.3635, longitude -94.7975) and M1 residual;
use fixed distance bins [0, 10), [10, 25), [25, 50), and [50, infinity) km
and report n, mean distance and mean signed residual. This is not an exposure
label, eligibility rule, predictor, adjustment, or causal test.

## Integrity and limitations

Do not access either endpoint until both V3 protocol freezes and the
protected baseline audit are complete. Preserve all V1/V2 files and models.
Report complete-case attrition, source failures and extrapolation. This is a
single-region physical transfer study; no causal oil effect, cleanup effect,
model promotion, or across-spill generalization follows from it.
