# External marsh-retreat protocol

**Protocol ID / version:** TXY-2.0  
**Date:** 2026-12-07

**FROZEN: TXY-2.0, 2026-12-07.** This protocol is separate from TXY-1.0 and does not amend it. No TXY outcome imagery, outcome labels, or metrics have been accessed for this V2 cohort. Outcome access is permitted only after this file's hash is recorded in `results/txy_edge_v2/protocol_freeze.txt`.

## Scope and estimand

- **Transfer population:** 100 m shoreline cells intersecting NOAA Texas Upper Coast ESIL shoreline lines whose `ESI` field contains literal `10A`, within the predeclared bounds in `data/external/txy_marsh_v2/cohort_summary.json`.
- **Sample:** the deterministic 350-cell rank-spaced subset in `cohort_cells.csv`; the predeclared complete-feature subset is the 279 rows marked eligible in `eligible_prefeatures.csv`. Do not replace cells or use outcome coverage to alter membership.
- **Unit:** one 100 m cell. The target is annualized marsh-edge land loss in m/yr, positive for land lost.
- **Primary target period:** 2012 baseline to 2015 endpoint. The exact annualization uses the per-cell acquisition dates, as in the existing NAIP edge-rate implementation. This is a physical retreat transfer comparison from the fixed 2012 baseline, not an oil-effect estimate. It is not identical to the frozen card's 2010-2015 target; results must be described as a target-period transfer test, not exact reproduction or confirmatory validation of the card estimand.
- **Scope limitation:** there is one region and one incident context. Incident proximity is exploratory only; it is not an exposure label, eligibility rule, predictor, adjustment, or causal test. No causal oil effect, cleanup effect, or spill-level generalization is claimed.

## Fixed model, features, and comparator

Use the unchanged `models/p5_edge_loss_v1.json` model and coefficients. Do not fit, tune, calibrate, or select a model on Texas data.

The M1 design columns, in order, are `const`, `water_1km_t0`, `water_250m_t0`, `log_fetch`, and `pre_rate`. The three water/fetch features are fixed from 2012 NAIP; `pre_rate` is the frozen pre-spill trend constructed from Landsat epochs A/B as documented in `data/external/txy_marsh_v2/SOURCE.md`. Use the 279 predeclared eligible rows only, and use the exact column values in `eligible_prefeatures.csv`; do not recompute or transform the predictors beyond `log_fetch` already supplied there.

M0 is the fixed DWH training-set no-predictor mean: `0.5712866414618777 m/yr`, calculated as the mean of `observed_rate` for all 12,696 `in_scope` rows in `data/demo/p5_sites.csv` (SHA-256 `d9abbcc4a7833dc983251de5ea4c193272d8b9a0249e58a3bc0cd068eb64ea9d`). This is the training mean, not the model card's `lobo_mae_no_predictor` validation metric. Do not recalculate it from Texas data or replace it with a Texas mean.

## Outcome extraction and primary metrics

After freeze, acquire only the NAIP 2015 imagery needed to evaluate the fixed cohort. Apply the same per-tile Otsu NDVI/NIR land rule used for the 2012 baseline. For each cell, compute 2015 land fraction from valid 16 m pixels using the existing NAIP edge-cell sampling convention, and record the acquisition date contributing to each cell. Require at least 0.90 valid coverage in both the 2012 baseline and 2015 endpoint. Do not add a land-fraction or block-agreement outcome gate; report outcome attrition and coverage separately. The observed target is:

`years = (flight_date_2015 - flight_date_2012).days / 365.25`

`rate = (land_fraction_2012 - land_fraction_2015) * 100 / years`

Exclude cells with missing or invalid outcome coverage from paired scoring, without replacing them. Do not inspect or request NAIP from 2016 onward, or any unrelated post-spill result source.

For M1 and M0 on the same complete-case cells, report n, MAE, RMSE, mean signed error (prediction minus observed), and R-squared when defined. Also report M1 skill versus M0 as `1 - MAE(M1)/MAE(M0)`. Report cell-level metrics and unweighted 2 km-block means; define block IDs from the existing 100 m grid indices by integer-dividing `ix` and `iy` by 20. Use a 90% percentile interval from resampling whole 2 km blocks; never resample individual cells as independent observations. If fewer than 10 blocks contribute, intervals are unstable and results remain descriptive. Do not report a metric for an empty or ineligible cohort.

The primary comparison is predictive only. Report complete-case counts, missingness, feature-range excursions relative to the model card, and all exclusions. A model prediction outside the training feature ranges is retained and flagged as extrapolation; it is not clipped.

## Exploratory incident-proximity check

After the primary analysis, an incident-proximity summary may be computed from the independently sourced incident location specified for this run. Report distance distributions only; do not classify cells as exposed/unexposed, change cohort membership, stratify the primary comparison, adjust predictions, or infer causality. If the event location cannot be verified from an attributable source before outcome access, omit the check and record why.

## Stops, exclusions, and claim boundary

Stop if the frozen model card, source terms, or 2015 image vintage cannot be verified; if the 2012/2015 target cannot be measured under the fixed rule; or if the predeclared cohort/features fail integrity checks. No alternative endpoint, year, model, threshold, or cohort may be chosen after viewing 2015 outcomes. Do not modify the production model, model card, or V1 artifacts. This single-region, single-incident-context comparison cannot establish causal oil effects, response efficacy, or general performance across spills.

## Pre-freeze access disclosure

The V2 pre-freeze run accessed only NOAA ESIL metadata/geometry, 2012 NAIP, and pre-spill Landsat A/B items listed in the TXY V2 inventory. No 2015-or-later NAIP or outcome labels were requested or read. The first attempted pipeline is retained only as a superseded audit record and is not the current protocol or cohort.
