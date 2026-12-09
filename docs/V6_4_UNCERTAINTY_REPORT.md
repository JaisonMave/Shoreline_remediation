# V6.4 uncertainty synthesis (WP 6.4-6)

Interval types are kept distinct: **prediction intervals** (for a new unit's outcome), **confidence intervals** (for a
mean or a metric difference), **measurement uncertainty** (of an observation) and **scenario ranges** (user assumptions;
never prediction intervals).

| Endpoint / model | Interval method | Held-out coverage (nominal 90%) | Assessment |
| --- | --- | --- | --- |
| Retreat, `edge_loss_v1` (OLS_M1) | Split-conformal, inner leave-one-training-basin-out | 0.902 pooled; 0.900 / 0.873 / 0.927 by basin (E-V64-2a) | Near nominal pooled; Breton under-covers; per-class gate failed in V5 (`edge_loss_v2`) |
| Retreat, MIX_RI (hierarchical) | Fixed effect ± 1.645·√(σ²+τ²) | 0.930; 0.919 / 0.926 / 0.949 | Conservative; worse Winkler (11.35 vs 11.12): not adopted |
| Retreat, Texas transfer | conformal from Louisiana | 0.766 (V6.2) | Under-covers under distribution shift: no calibrated interval outside Louisiana |
| PAH, `pah_hgbr_l1_mono_v1` | Whole-station cross-conformal | heavy 0.945, moderate 0.912 (V6.1) | Near nominal within DWH; not independently validated |
| PAH, native GP / quantile boosting / process draws | model-native | 0.76 / 0.72 / 0.14 (V6) | Not trustworthy |
| Vegetation, `veg_recovery_v1` | LOSO residual quantiles | per-study 0.67–1.00 (V5) | 9 studies; interval is descriptive |
| Treatment effects | none | – | No estimate supported (frozen M1–M5) |

**Grouped bootstrap** (blocks, stations, studies) is used for every metric difference in V6.4 (E-V64-2a/4a/5a).
**Conformal** intervals are used only where exchangeability within the held-out group structure is defensible (whole
basins or stations); they are not claimed to transfer across regions (Texas 0.766).
**Input and parameter uncertainty:** the V6.2 input-uncertainty report quantifies feature error at external points;
no joint input × parameter propagation is justified while the external point estimates are themselves extrapolations.
**Out-of-distribution detection:** the V6.3 applicability interface flags geography (training/validation boxes),
horizon, input quality and chemistry definitions; `site_evidence.site_flags` flags feature values outside the central
98% of training cells. These are support checks, not calibrated OOD probabilities.

**Verdict:** no new interval method is promoted. Calibrated statements remain limited to the validated scopes.
