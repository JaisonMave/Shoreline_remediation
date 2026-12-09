# V6.4 retreat benchmark: hierarchical and oiling-term candidates (E-V64-2a)

Date: 9 December 2026. Preregistered in `docs/autonomous/EXPERIMENT_REGISTER.csv` (commit `2723481`) before the script
ran. Script: `python validation/v6_4_retreat_hierarchical.py`. Outputs: `results/v6_4_retreat/leaderboard.csv`,
`summary.json`. **Post-hoc**: the 12,696 Louisiana outcomes were opened in P2 and V6 ML-T1.

## Scope relative to earlier work
V6 Session 5 (ML-T1) already compared 19 learners under leave-one-basin-out (regularised linear, L1/quantile, Huber,
spline GAMs, monotone boosting, RF/ExtraTrees, GP and GP-residual hybrids; `docs/V6_ML_AND_PROCESS_FINDINGS.md` §2).
Repeating them would add nothing. E-V64-2a tests the two families the plan names that V6 did not: a **hierarchical
(mixed-effects) model** and an **oiling term** aimed at V6's open heavy-cell bias.

## Design
Outer leave-one-basin-out (Barataria, Breton, Terrebonne); all fitting inside training basins. Intervals: OLS models use
90% split-conformal offsets from inner leave-one-training-basin-out residuals; mixed models use the fixed-effect
prediction ± 1.645·√(σ²ₑ + τ²_block). MAE differences: paired cell_2km block bootstrap, 2,000 resamples (2,123 blocks).

**Deviation DV-1 (software, before any mixed-model result was recorded):** the first run used L-BFGS on raw covariates;
in two folds it stopped at intercept 0 and block variance 0 while reporting convergence. Fits now centre covariates on
training-fold means and use BFGS (identical to Powell to 3 decimals) and fail loudly on zero block variance.

## Results (all 12,696 cells)
| Model | MAE | RMSE | Median AE | Bias | Heavy bias | Heavy MAE | Skill vs no change | 90% cov. | Winkler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0 no change | 1.489 | 2.357 | 0.892 | −0.571 | −1.109 | 1.394 | 0 | – | – |
| B1 local trend | 1.496 | 2.457 | 0.868 | +0.362 | −0.575 | 1.337 | −0.005 | – | – |
| **OLS_M1 (edge_loss_v1 spec)** | **1.296** | 2.189 | 0.732 | +0.009 | −0.446 | 1.047 | +0.130 | 0.902 | **11.12** |
| Quantile_L1 | 1.249 | 2.174 | 0.654 | +0.048 | −0.480 | 1.046 | +0.161 | – | – |
| MIX_RI | 1.305 | 2.190 | 0.747 | −0.077 | −0.547 | 1.073 | +0.123 | 0.930 | 11.35 |
| MIX_RI_OIL | 1.308 | 2.184 | 0.764 | −0.049 | +0.187 | 1.136 | +0.122 | 0.931 | 11.31 |
| OLS_OIL | 1.309 | 2.190 | 0.760 | +0.043 | +0.302 | 1.182 | +0.121 | 0.902 | 11.08 |

OLS_M1 reproduces the `edge_loss_v1` card MAE (1.29558) exactly. MAE difference vs OLS_M1 (95% block bootstrap):
Quantile_L1 −0.046 (−0.058 to −0.034); MIX_RI +0.010 (+0.004 to +0.016); MIX_RI_OIL +0.012 (+0.004 to +0.021);
OLS_OIL +0.013 (+0.005 to +0.022). Per-basin 90% coverage: OLS_M1 0.900 / 0.873 / 0.927; MIX_RI 0.919 / 0.926 / 0.949
(Barataria / Breton / Terrebonne).

## Verdicts (gates fixed in the preregistration)
| Candidate | G-pt (MAE better) | G-bias (|heavy bias| < 0.346) | G-int (coverage 0.85–0.95 every basin and Winkler ≤ OLS) | Verdict |
| --- | --- | --- | --- | --- |
| MIX_RI | fail | fail | fail (coverage passes; Winkler 11.35 > 11.12) | **H1 not supported** |
| MIX_RI_OIL | fail | pass | fail | **H2 not supported** |
| OLS_OIL | fail | pass | pass | **H2 not supported** (MAE worse) |
| Quantile_L1 | pass | fail | n/a | Reproduces V6: point gain, heavy bias worse |

## Interpretation
- The block random intercept widens intervals enough to fix Breton's under-coverage, but the extra width costs more
  Winkler score than it saves; it adds no point skill because a new basin has no block effects to borrow.
- A pooled oiling term removes the average heavy bias but **over-corrects** in held-out basins (heavy MAE 1.05 → 1.14–
  1.18): the heavy-oiling excess estimated in two basins does not transfer to the third. This agrees with the V5
  out-of-sample oil-excess failure (`oil_excess_oos_v1`, FINDINGS_V5 44).
- **No candidate replaces `edge_loss_v1`.** The simpler model is preserved. Nothing is promoted; the registry is unchanged.
