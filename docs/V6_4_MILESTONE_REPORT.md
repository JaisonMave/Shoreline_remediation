# V6.4 milestone report: endpoint model benchmarks

Branch `model_v6.3`, 9 December 2026. Programme: `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work, not independent human
review. No model was promoted, retuned or replaced. Registry states are unchanged: `edge_loss_v1` and `pah_decline_v1`
validated within Deepwater Horizon scope only, everything else experimental.

## Packages

| Package | Status | Result | Report |
| --- | --- | --- | --- |
| V64-1 Common evaluation | VERIFIED | Existing `benchmark_compare` and `ml_benchmark` reused (identical-sample scoring, B0–B2m baselines, group bootstrap, MAE/RMSE/bias/coverage/Winkler); nothing duplicated | `docs/V6_4_UNCERTAINTY_REPORT.md` |
| V64-2 Retreat | NO_GO_SCIENTIFIC | E-V64-2a (preregistered `2723481`): hierarchical random-intercept and oiling-term candidates, three-basin LOBO. MIX_RI MAE 1.305 and OLS_OIL 1.309 against OLS_M1 1.296 (worse, bootstrap CI excludes 0). The oiling term over-corrects heavy cells in held-out basins. Software deviation DV-1 (centring, BFGS) recorded before results | `docs/V6_4_RETREAT_BENCHMARK.md`, `results/v6_4_retreat/` |
| V64-3 Regional transfer | BLOCKED_EXTERNAL | Shift audit completed: Texas outcome, feature-signal and sensor shifts; Grand Bay measurement and level shifts; Guadalete estimand shift. No eligible new independent data, so no transfer model was refitted (Texas post-2018 outcomes stay protected) | `docs/V6_4_TRANSFER_SHIFT_AUDIT.md` |
| V64-4 Contaminants | BLOCKED_EXTERNAL | E-V64-4a (preregistered `28ba17d`): two-pool decline +0.006 MAE worse than single first-order decline: NO-GO. No legitimate independent PAH evaluation data found; EVTHD and Refugio stay closed | `docs/V6_4_PAH_REPORT.md`, `results/v6_4_pah/` |
| V64-5 Vegetation | NO_GO_SCIENTIFIC | E-V64-5a (preregistered `38225ef`): no curve family beats a constant under leave-one-study-out; under heavy oiling every curve is worse than constant. No transferable recovery trajectory | `docs/V6_4_VEGETATION_REPORT.md`, `results/v6_4_veg/` |
| V64-6 Uncertainty | VERIFIED | Interval types kept separate. Conformal coverage is near nominal only inside validated scopes (Texas 0.766 at nominal 0.90). Mixed-model intervals are conservative but have worse Winkler scores. Out-of-distribution handling is done by the applicability interface | `docs/V6_4_UNCERTAINTY_REPORT.md` |
| V64-7 Reports | VERIFIED | This report | |

## What V6.4 changed in the software

Nothing numerical. The preregistered candidates live only in `validation/` and `results/v6_4_*`; no model card or
registry entry changed. The applicability interface (V6.3) is where the V6.4 findings act: extrapolations are
labelled, and missing inputs abstain.

## Gates

- **A. Data integrity:** all inputs read-only. Every outcome used was opened before V6.4, so the analyses are labelled
  post-hoc. Protected-asset guard PASS at every commit.
- **B. Software integrity:** `tests/test_v6_4_retreat.py` and `tests/test_v6_4_pah_veg.py` reproduce the committed
  leaderboards. The full per-file suite is accounted for in `docs/V6_3_FOUNDATION_AUDIT.md`.
- **C. Science:** three preregistered experiments, all NO-GO against gates fixed beforehand. The gates were not changed
  after results. Negative results are preserved as research outcomes, not capabilities.
- **D. Integration:** no new capability to integrate; status labels unchanged.
- **E. Release:** experiment, data and decision registers updated; pushed to `origin/model_v6.3`.

## Evaluation readiness (what would unblock the blocked packages)

- Retreat transfer: post-2018 Texas outcomes stay protected until a frozen, preregistered external test is
  authorised by the owner. A new independent region needs NAIP-class imagery plus a pre-event trend.
- Contaminants: independent soil-PAH stations from a different spill, sampled at 0–2 cm with the same analyte sum.
  None was found in public repositories.
- Vegetation: plot time series from more than one spill with reference plots.
