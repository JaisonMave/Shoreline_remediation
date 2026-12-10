# V8.2 Scientific findings

V8.2 was mainly a usability, workflow and governance release. Its science packages (WP11, WP12, WP14, WP15) report
the following. **No model status changed, no gate was relaxed, no protected outcome was opened, and no human
verification was claimed.**

## F1. Tide stage affects satellite water-fraction trends, but only partly and unevenly (WP11, E-V82-11a)
- Pre-registered in `83e14e7` before any comparison; results in `docs/V8_2_TIDE_CONTROLLED_MONITORING.md`.
- The original V7.5 indicator (C0) was reproduced exactly from the same 954 Landsat scenes (5,725 cell-years,
  difference 0), so every change is due to scene selection or model.
- A per-scene regression with year and acquisition-time tide (C4) found a positive, significant tide coefficient in a
  majority of cells in only **2 of 6 blocks**; adding tide lowered the year trend in 80 % of cells (median 0.0091 →
  0.0080 water-fraction per year) and most cells keep a positive year trend.
- By the frozen rule, the fixed tide band (C1, ±0.15 m of the block median) is now shown **next to** the original
  indicator; 532 of 534 cells keep a trend and the trend sign changes in a median 9.9 % of cells per block.
- Limits: gauges 19–49 km away, unvalidated MNDWI threshold, spatially dependent cells. Water fraction is not marsh
  loss; acquisition-time water levels are not a sea-level measure. No forecast or update uses either indicator.

## F2. Free public environmental features offer little new for the validated models (WP12)
- 14 candidates audited from metadata only (`docs/V8_2_ENVIRONMENTAL_FEATURES.md`): 11 rejected for leakage
  (time window overlapping the 2010–2015 outcome), duplication of existing predictors, or no within-basin variation.
- The only leakage-safe window for `edge_loss_v1` predictors is 1999–2009. Draft experiments E1 (channel proximity)
  and E2 (ERA5 exposure for PAH) were written but not run (decision AD82-002): the expected result is null and the cost
  was not justified.

## F3. No new treatment-effect evidence reached the gates (WP14)
- Targeted follow-up of the V8.1 leads (Tate 2012, Nova Scotia programme, Chalk Point, Zengel synthesis) plus two
  newly identified secondary-source studies (Gladstone, San Jacinto): primary data were paywalled or unavailable.
- Design facts were verified from a secondary source (Nova Scotia: 18 plots, 3 blocks × 6 arms, with an oiled
  no-nutrient arm), and two earlier wordings in V8.1 were corrected (`docs/V8_2_DATA_ACQUISITION_REPORT.md`).
- Gates M3/M4/M5 remain at **0/0/0**; the upper bound for the salt-marsh fertiliser × contaminant cell rose from 2 to
  3–4 studies, still below 5. The platform keeps showing no treatment-effect estimate or ranking.

## F4. Human verification is ready to start but has not happened (WP15)
- The frozen HQ-1.1 sample (335 cells, 92 evaluation chips) re-verified by checksum; blind, independently randomised
  packages for two reviewers and an adjudicator, and a 318-row treatment package (100 AI-extracted rows first), are in
  `results/v8_2_reviewer_packages/`. No labels exist; no HQ-1.1 evaluation was run.

## F5. Model performance, restated from committed artifacts (WP13)
- The new Model performance tab reads 80 metrics from committed files, each with its source path, and only compares
  metrics of the same quantity, unit and evaluation set. Headline examples (unchanged from earlier releases):
  `edge_loss_v1` leave-one-basin-out MAE 1.296 m/yr vs 1.416 for the no-predictor baseline; `pah_decline_v1`
  whole-station ln-MAE 0.592 vs 0.631. See `docs/V8_2_MODEL_VALIDATION_REPORT.md`.

## What V8.2 did not find or claim
No validated treatment effect, no composite recovery score, no coupled cross-endpoint prediction, no evidence that
satellite water fraction measures marsh-edge loss, and no geographic generalisation from proximity: a point outside
the mapped blocks gets no applicability status from its nearest block.
