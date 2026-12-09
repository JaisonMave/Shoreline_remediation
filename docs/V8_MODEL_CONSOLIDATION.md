# V8.0-2/3/4: consolidation of physical, chemical and biological models

Branch `model_v6.3`, 9 December 2026. Packages V80-2, V80-3 and V80-4 of `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work,
not independent human review. Every number below is read from a committed model card or result file, named in the
table. No model is replaced: the consolidation keeps the best validated model per endpoint and records why each
alternative was not adopted.

## V80-2 Physical: marsh-edge retreat

| Model | State | Evidence | Decision |
| --- | --- | --- | --- |
| `edge_loss_v1` (`models/p5_edge_loss_v1.json`) | **validated**, Louisiana training box only | OLS on 2010 open water (1 km, 250 m), log fetch and pre-spill rate; 12,696 cells; LOBO MAE 1.296 m/yr against 1.416 for no predictor; interval from LOBO residual percentiles | **Retained** as the physical retreat model. Scope: three Louisiana basins. A rate model, so it has no horizon; it is applied as a constant rate |
| `edge_loss_v2` (`models/p5_edge_loss_v2.json`) | experimental (gate failed) | Interval-coverage gate per basin × oiling group failed | Not adopted |
| `oil_excess_oos_v1` | experimental (gate failed) | Heavy-cell gate failed in held-out basins | Not adopted |
| `hier_transfer_v1` | experimental (card only) | Calibrated in Texas only; TXY-3.0 external test worse than no change | Not adopted outside its card |
| ML-T1 candidates (19 models) | not registered | Best `Spline_GAM_L1` LOBO MAE 1.242, but every model fails the interval gates (`docs/V6_ML_AND_PROCESS_FINDINGS.md`) | Not adopted |
| E-V64-2a hierarchical / oiling term | not registered | NO-GO: MAE +0.010 to +0.013 vs `edge_loss_v1` (`docs/V6_4_RETREAT_BENCHMARK.md`) | Not adopted |

Drivers in the validated model: surrounding open water and fetch (exposure) and the pre-spill trend. Not represented:
storms, wind/wave fields, tides, sediment supply and edge morphology (feature-audit gaps, V6.3-4). Uncertainty is
endpoint-specific: an empirical 90% interval inside Louisiana, and no calibrated interval outside it (Texas
conformal coverage 0.766).

## V80-3 Chemical: soil PAH

| Model | State | Evidence | Decision |
| --- | --- | --- | --- |
| `pah_decline_v1` (`models/pah_decline_v1.json`) | **validated**, DWH only | Tobit decline of ln(PAH sum) with TOC and campaign, per oiling class; whole-station hold-out ln-MAE 0.592 vs 0.631 (M0), difference −0.039 (90% interval −0.066 to −0.010); interval coverage 0.89 | **Retained.** Scope: DWH marsh, 0–2 cm, PAH sum, about 1–3.6 years after the spill |
| E-V64-4a two-pool (fast/slow) | not registered | NO-GO: +0.006 MAE worse than first-order (`docs/V6_4_PAH_REPORT.md`) | Not adopted: no evidence for a separate slow pool at this horizon |
| `pah_hgbr_l1_mono_v1` | experimental | ML-T2 best (0.6759 vs `B_emp_fold` 0.7635, CI below 0) but fails the heavy-bias gate | Not adopted |
| `process_model_v2` / `process_model_v3` | experimental | v3: beats its own prior and closes mass balance, but does not beat `B_emp_fold` (`gate_pass: false`) | Not adopted; kept for hypothetical scenarios |

Residuals and modifiers: TOC and campaign are the only modifiers in the validated model. Depth is fixed at 0–2 cm,
and the applicability interface abstains for other depths, analytes (TPH ≠ PAH) or bases. No treatment term exists:
the DWH stations carry no treatment variable.

**Mass:** no concentration-to-mass conversion is made anywhere. The station data have no sampled volume, bulk-density
support or area, so mass cannot be derived. The transport model (`shoreline_transport.py`) reports kilograms only
from an **assumed** initial oil thickness and density in hypothetical scenarios. It is never derived from measured
concentrations.

## V80-4 Biological: vegetation and mangroves

| Model | State | Evidence | Decision |
| --- | --- | --- | --- |
| `veg_recovery_v1` (`models/veg_recovery_v1.json`) | experimental ("suggestive") | lnRR = −A exp(−t/τ), A 1.15, τ 1.83 y; study-averaged MAE 0.417 vs 0.450 for M0, but the difference interval spans 0 (−0.144 to +0.082); valid t ≤ 7.5 y | Retained as experimental, DWH context only |
| E-V64-5a curve families | not registered | NO-GO: no curve beats a constant under LOSO; under heavy oiling every curve is worse | Not adopted. Asymptotes and thresholds are not estimable from these data |
| `mangrove_damage_v1` | experimental | One spill (Bahia Las Minas 1986); damage still rising at years 4–5 | Retained as experimental; always an extrapolation elsewhere (F1c) |
| `composer_natural_recovery_v1` | experimental | D32 heavy-cell bias gate failed (+0.330 cell, +0.389 horizon) | Retained as experimental |
| Planting | no model | Zengel 2021 planting data: one site (Bay Jimmy) | Descriptive only (V6.5 feasibility M3 = M4 = 0) |

Season, disturbance and treatment are not model terms: the 37 units cannot separate them. **Vegetation cover is not
ecosystem recovery.** Fauna, belowground biomass, soil function and food-web recovery are not modelled, and no
output may be described as "ecosystem recovered".

## Summary

Two validated models remain, each in its own scope: physical retreat (`edge_loss_v1`, Louisiana) and chemical
decline (`pah_decline_v1`, DWH). Every alternative tested from V5 to V6.4 failed a gate that was fixed beforehand.
Biological models stay experimental. Endpoints stay independent; see V80-5.

## V80-5 Coupling (NO-GO; independent models retained)

The plan allows coupling to be revisited only with matched spatial and temporal observations. The repository's matched
data were already used by the V6 Phase C check (`results/ml_benchmarks/coupling_summary.txt`, pre-specified in
`validation/coupling_check.py`):

- (a) Vegetation cover → held-out edge retreat: 28 Bay Jimmy plots, 56 cells, leave-one-plot-out. Adding cover made
  MAE worse (M1 − M0 = +0.011 m/yr, 90% CI −0.038 to +0.062). CRMS has 6,439 cover site-years but **0** pairs with an
  edge-retreat variable.
- (b) Retreat export → soil PAH: `P_v3b_erosion` 0.8039 against 0.7995 without it, on the 61 F5 v3 core stations.
- Coupling gate: **FAIL**.

No new matched data exist since then. Searches in V6.3 and V6.4 found none (`docs/autonomous/DATA_REGISTER.csv`).
Fitting further coupled candidates (sequential, multivariate hierarchical, state-space) to the same 28 plots and 61
stations after their outcomes were opened would be repeated testing on spent data. Any "pass" could not be told
apart from selection. Decision: **NO-GO; the three endpoint models stay independent**, and no cross-endpoint
leakage path exists because nothing is coupled. To reopen, co-located cover, edge-position and soil-PAH time series
are needed from sites not used before.

## V80-6 Joint uncertainty (endpoint-specific intervals only)

A joint Monte Carlo needs the dependence between endpoint errors. That cannot be estimated: no site has paired
held-out errors for retreat, PAH and vegetation (V80-5). Each endpoint therefore keeps its own interval and method:

| Endpoint | Interval | Method | Scope |
| --- | --- | --- | --- |
| Retreat | 90% | LOBO residual percentiles (`edge_loss_v1`) | Louisiana box; none calibrated outside (Texas 0.766) |
| Soil PAH | 90% | From the interval on k per oiling class (`pah_decline_v1`) | DWH stations, 0–2 cm |
| Vegetation | 90% | Bootstrap intervals on A and τ (`veg_recovery_v1`, experimental) | DWH studies, t ≤ 7.5 y |

Scenario Studio's sensitivity ranges remain one-at-a-time assumption ranges, not prediction intervals, and they are
never combined across endpoints. Parameter, input and structural uncertainty are recorded per model card. Structural
uncertainty is shown by the failed alternatives listed above, not by a pooled number.
