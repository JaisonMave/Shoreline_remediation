# V8 model validation report

Branch `model_v6.3`, 9 December 2026. Every number is read from a committed model card or result named here.
"Validated" means the CLAUDE.md §4 promotion conditions were met before this programme. No model changed status
between V6.2 and V8.

## Registry at V8 (unchanged from V6.2)

| Model | State | Validated scope | Held-out evidence | Baseline comparison |
| --- | --- | --- | --- | --- |
| `edge_loss_v1` | validated | 3 Louisiana basins (12,696 NAIP cells) | Leave-one-basin-out | MAE 1.296 m/yr vs 1.416 (no predictor) |
| `pah_decline_v1` | validated | DWH marsh soil, 0–2 cm, PAH sum, about 1–3.6 years | Whole stations (196 of 200 held out) | ln-MAE 0.592 vs 0.631 (no change); difference −0.039 [−0.066, −0.010]; 90% interval coverage 0.89 |
| `veg_recovery_v1` | experimental ("suggestive") | DWH studies, t ≤ 7.5 years | Leave-one-study-out | MAE 0.417 vs 0.450; difference interval −0.144 to +0.082 (crosses 0) |
| `composer_natural_recovery_v1` | experimental | Louisiana | D32 | Heavy-cell bias gate failed (+0.330 cell, +0.389 horizon) |
| `mangrove_damage_v1` | experimental | One spill (Bahia Las Minas 1986) | none (one spill) | — |
| `beach_sand_persistence_v1` | experimental | DWH SCAT beaches MS/AL/FL | Leave-one-state-out | Gates B-1 and B-2 failed |
| `hier_transfer_v1` (card only) | experimental | Fitted on Louisiana, calibrated in Texas | TXY-3.0 | Worse than no change in Texas |
| `edge_loss_v2`, `oil_excess_oos_v1`, `process_model_v2`, `pah_hgbr_l1_mono_v1` (card only) | experimental | — | see cards | Each failed its gate (`docs/V8_MODEL_CONSOLIDATION.md`) |

Total: 2 validated, 9 experimental (4 with runtime adapters, 5 card-only), as at V6.2.

## Experiments in this programme (all preregistered before results)

| Id | Question | Design | Result | Verdict |
| --- | --- | --- | --- | --- |
| E-V64-2a (`2723481`) | Do a hierarchical random-intercept or SCAT oiling term improve edge loss in unseen basins? | 3-basin LOBO, 12,696 cells | MIX_RI 1.305, OLS_OIL 1.309 vs OLS_M1 1.296 (CI excludes 0). The oiling term removes heavy-cell bias but raises heavy MAE from 1.05 to 1.14–1.18 | NO-GO |
| E-V64-5a (`38225ef`) | Does any curve family beat a constant for oiled/reference vegetation cover? | LOSO, 37 units / 9 studies; heavy subset 22 units | All units: M4 0.430, M5 0.426, M6 0.398 vs M0 0.450, all CIs cross 0. Heavy: every curve worse than constant (CIs exclude 0) | NO-GO |
| E-V64-4a (`28ba17d`) | Does a two-pool decline beat first-order PAH decline? | 5-fold whole-station CV, 61 stations / 130 cells | EXP1 0.766 vs RP2 0.772; difference +0.006 [−0.005, +0.018] | NO-GO |
| E-V75-3a (`f232865`) | Descriptive Landsat monitoring pilot | 6 blocks, 2014–2024 | See `docs/V7_5_MILESTONE_REPORT.md` | Descriptive (no gate) |

All three model experiments were run post-hoc on outcome data opened before V6.4, and are labelled so. None of their
gates was changed after results.

## Inherited V6 results (not re-run)

- ML-T1, 19 models for edge loss: best `Spline_GAM_L1` 1.242 m/yr; every model fails the interval gates.
- ML-T2 for PAH: best `HGBR_L1_Mono` 0.676 vs 0.764, but it fails the heavy-bias gate.
- F5 process v3: 0.7925 vs 0.7635, gate FAIL. Phase C coupling: gate FAIL.

## Uncertainty statements allowed at V8

| Endpoint | Interval | Method | Valid where |
| --- | --- | --- | --- |
| Edge loss | 90% | LOBO residual percentiles | Louisiana training box only |
| Soil PAH | 90% | Interval on k per oiling class | DWH stations |
| Vegetation | 90% | Bootstrap on A, τ | Experimental; DWH studies |

Outside these scopes, numbers are extrapolations with uncalibrated intervals. Scenario Studio ranges are assumption
ranges, not prediction intervals.

## Conclusion

The validated capability at V8 is the same as at V6.2. Every alternative or extended model tested under
pre-specified gates in V6 (ML-T1, ML-T2, F5 v3, Phase C) and V6.4 (E-V64-2a, 4a, 5a) failed. The programme strengthened how scope is labelled and
enforced; it did not add predictive skill.
