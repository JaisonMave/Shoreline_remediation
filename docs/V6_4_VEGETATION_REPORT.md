# V6.4 vegetation recovery curves (E-V64-5a)

Preregistered (commit `38225ef`) before running. Script: `python validation/v6_4_veg_curves.py`; outputs
`results/v6_4_veg/`. Data: the 37 oiled-vs-reference study-year-zone units from 9 Deepwater Horizon studies behind
`veg_recovery_v1` (`results/veg_recovery/units.csv`, opened in V5: **post-hoc**), and the 22-unit heavy-oiling subset
(4 studies). Outcome: lnRR of total cover. Validation: leave one whole study out; study-averaged MAE; 90% bootstrap
over studies (seed 20261112, as in V5). Deviation (naming only): the preregistration called the heavy subset "HO"; its
label in the file is `heavy`.

| Model | All: MAE | All: Δ vs M0 [90%] | All: studies worse than M0 | Heavy: MAE | Heavy: Δ vs M0 [90%] |
| --- | --- | --- | --- | --- | --- |
| M0 constant (no trend) | 0.450 | – | – | **0.500** | – |
| M1 log-linear | 0.410 | −0.039 [−0.163, +0.083] | 4/9 | 0.593 | +0.092 [+0.008, +0.175] |
| M2 asymptotic (`veg_recovery_v1`) | 0.417 | −0.032 [−0.144, +0.082] | 4/9 | 0.588 | +0.088 [+0.026, +0.158] |
| M4 quadratic in ln t (non-monotone) | 0.430 | −0.019 [−0.152, +0.107] | 5/9 | 0.614 | +0.114 [+0.059, +0.169] |
| M5 logistic with lag | 0.426 | −0.024 [−0.137, +0.091] | 5/9 | 0.601 | +0.101 [+0.039, +0.162] |
| M6 study-weighted M2 | 0.398 | −0.052 [−0.165, +0.062] | 4/9 | 0.584 | +0.083 [+0.015, +0.157] |

M1 and M2 reproduce the V5 values (0.410, 0.417), confirming the pipeline.

**Verdict: NO-GO.** No candidate meets the gate (90% upper bound below 0 and MAE ≤ M2). `veg_recovery_v1` stays
experimental and unchanged.

**Findings.**
- Across all oiled sites, every curve is within noise of a constant; with 9 studies, between-study differences dominate.
- **Heavily oiled marsh:** every time-trend curve predicts a held-out study **worse than a constant**, with 90%
  intervals excluding zero. There is no transferable recovery trajectory for heavy oiling in these data; a monotonic
  recovery must not be assumed. This strengthens the existing V5 heavy-oiling note (`VEG_CURVE_SCOPE_HEAVY`).
- Season, baseline, treatment and habitat covariates cannot be added: the units carry no consistent season or
  treatment record, and 9 studies cannot support more parameters (plan: "do not assume monotonic recovery").
- Vegetation cover ratio is one biological endpoint, not ecosystem recovery.
