# V8.3 consolidated model comparison

**How to read this table**
- Targets and protocols differ between blocks, so compare models only within a block.
- Within a block, models are ranked by held-out R² (= 1 − SSE/SST) and RMSE. On a fixed target and cohort these two
  metrics are linked, so they are not independent evidence. Ranking is also subject to the gates in
  [`autonomous_v8_3/ACCEPTANCE_GATES.md`](autonomous_v8_3/ACCEPTANCE_GATES.md).
- **Training R²** is in-sample, refitted on the whole cohort by `validation/v8_3_training_fit.py`; "—" means not
  computed. It is never validation.
- **Bias** is predicted − observed.
- **Skill** is 1 − RMSE / RMSE of the block's baseline (stated per block).
- **Coverage** is the empirical coverage of 90% out-of-fold cross-conformal intervals, where offered.
- **External validation:** no model in this table has an independent external validation. The Texas post-2018 hold-out
  is unspent, and the EVTHD, Refugio and CWV tracks are closed.

## Physical: 2010–2015 marsh-edge retreat (m/yr), Louisiana NAIP cells, leave-one-basin-out
**Block A: P-BENCH, 12,696 cells / 3 basins.** Skill baseline is OLS_M1.

| Model | Algorithm | Train R² | Held-out R² [90%] | RMSE | MAE | Bias | Skill | Coverage | Status / recommendation |
|---|---|---|---|---|---|---|---|---|---|
| OLS_M1 (`edge_loss_v1`) | OLS, 4 exposure terms | 0.118 | 0.084 [0.061, 0.107] | 2.189 | 1.296 | +0.009 | 0 | 0.901 | validated (DWH scope); retain |
| E2 OLS (post-selection gate run) | OLS + hydrodynamic + geomorphic | — | 0.132 [Δ +0.048: 0.029, 0.065] | 2.131 | 1.275 | +0.144 | 0.026 | 0.883 | research; fails GP3 (bias); not promoted |
| E1 OLS (gate run) | OLS + hydrodynamic | — | 0.125 [Δ +0.041: 0.025, 0.057] | 2.139 | 1.257 | +0.159 | — | 0.890 | research; fails GP3 |
| E2 HGBR_L1_Mono (gate run) | monotone L1 boosting | — | 0.104 [Δ +0.020: 0.008, 0.032] | 2.165 | 1.287 | −0.182 | — | 0.905 | research; fails GP3 |
| Spline_GAM_L1 | penalised spline, L1 | — | 0.104 [0.082, 0.125] | 2.165 | 1.242 | +0.075 | 0.011 | 0.895 | experimental (V6) |
| XGB_Quantile_Mono | monotone quantile XGBoost | — | 0.105 [0.083, 0.126] | 2.164 | 1.251 | +0.044 | 0.011 | 0.897 | experimental; frozen value does not reproduce |
| M0 | training mean | 0 | −0.012 | 2.301 | 1.416 | +0.021 | −0.051 | 0.896 | baseline |
| GP_Block_Exact | spatial GP | — | −0.075 | 2.371 | 1.490 | −0.035 | — | 0.897 | rejected for transfer |

**Block B: X-P0 common cohort, 11,048 cells.** Same folds. Skill is relative to E0 OLS.

| Model | Train R² | Held-out R² | RMSE | Δ vs E0 OLS [90%] |
|---|---|---|---|---|
| E0 OLS | — | 0.080 | 2.093 | ref |
| E0 Spline_GAM_L1 | — | 0.103 | 2.067 | +0.023 [0.011, 0.035] |
| E1 OLS | — | 0.117 | 2.051 | +0.037 [0.021, 0.053] |
| E2 OLS | 0.174 | 0.118 | 2.050 | +0.038 [0.019, 0.056] |
| E2 HGBR_L1_Mono | — | 0.103 | 2.067 | +0.023 [0.008, 0.038] |
| E3 OLS / HGBR (+ CRMS soil) | — | 0.057 / 0.097 | 2.119 / 2.074 | −0.023 / +0.017 |
| E4 OLS / HGBR (+ CRMS vegetation and hydrology) | — | −0.000 / 0.055 | 2.183 / 2.122 | −0.080 / −0.025 |
| E5 OLS / HGBR (+ oiling class) | — | 0.017 / 0.068 | 2.164 / 2.107 | −0.063 / −0.012 |
| E1–E5 Spline_GAM_L1 | — | −0.437 to 0.008 | 2.174–2.616 | all worse |
| E6 physics (a·P_onshore) + residual | — | 0.081 | 2.092 | +0.001 [−0.021, 0.023] |
| R1 OLS retrospective storms (not forecast-time) | — | −3.935 | 4.848 | not comparable; never gated |

- Heavy-oiling cells (P-BENCH, 552 cells): OLS_M1 R² 0.103, RMSE 1.752, MAE 1.047, bias −0.446.
- The E2 OLS heavy-cell MAE is 1.039. The heavy subset is under-predicted by every model.

## Chemical: soil PAH decline, ln change from the first campaign, whole-station 5-fold
**Block C: C-BENCH core, 61 stations / 130 observations, 0–2 cm.** Skill is relative to C0 (no change).

| Model | Algorithm | Train R² | Held-out change R² [90%] | Absolute R² | RMSE | MAE | Bias | Skill vs C0 | Later-interval R² | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| C0 | no change | 0 | −0.263 [−0.481, −0.116] | 0.319 | 1.209 | 0.894 | +0.551 | 0 | −0.325 | baseline |
| C1 B_emp_fold | first-order, k per class | — | 0.038 [−0.062, 0.119] | 0.481 | 1.055 | 0.769 | +0.026 | 0.127 | 0.016 | reference |
| C1r | first-order refit | 0.078 | 0.010 | 0.466 | 1.070 | 0.782 | +0.001 | 0.114 | 0.015 | diagnostic |
| C2 | two-pool kinetics | 0.085 | 0.069 | 0.498 | 1.038 | 0.762 | −0.017 | 0.141 | 0.026 | not identifiable (GC4) |
| C3 | first-order, k(ln C0, class, oil share) | 0.468 | 0.336 [0.184, 0.428] | 0.642 | 0.876 | 0.652 | +0.010 | 0.275 | 0.007 | research; skill attributed to regression to the mean |
| C5 | class shrinkage | 0.078 | 0.052 | 0.489 | 1.047 | 0.765 | +0.015 | 0.133 | 0.027 | fails GC1 |
| C6 | C3 + HGBR residual | 0.685 | 0.348 [0.158, 0.451] | 0.648 | 0.869 | 0.684 | −0.007 | 0.281 | −0.005 | research; as for C3 |
| C4 P_v3c | burial-dilution process | — | 0.028 | 0.476 | 1.060 | 0.798 | −0.052 | 0.123 | −0.033 | F5 v3 gate failed |
| HGBR_L1_Mono | monotone L1 boosting | — | 0.324 [0.205, 0.406] | 0.636 | 0.884 | 0.650 | +0.025 | 0.268 | 0.023 | experimental; as for C3 |

**Block D: `pah_decline_v1` own cohort** (196 stations / 482 observations, its own station-held-out CV)

| Model | Algorithm | Held-out change R² [90%] | Absolute R² | RMSE | MAE | Bias | Status |
|---|---|---|---|---|---|---|---|
| `pah_decline_v1` M1 | censored first-order | 0.078 [0.015, 0.136] | 0.676 | 0.817 | 0.575 | +0.047 | validated (DWH scope); retain |
| M0 no change | — | −0.081 | 0.621 | 0.884 | 0.611 | +0.242 | baseline |

## Biological: vegetation lnRR (oiled vs reference cover), leave-one-study-out
**Block E: B-BENCH, 37 units / 9 studies.** R² and RMSE are study-weighted; train R² is observation-weighted. Skill is
relative to M0.

| Model | Algorithm | Train R² | Held-out R² (study-weighted) | RMSE (study-weighted) | Observation-weighted R² | Studies worse than M0 | Heavy (22 units / 4 studies) R² | Status |
|---|---|---|---|---|---|---|---|---|
| M0 | training mean | 0 | −0.123 | 0.648 | −0.066 | — | −0.048 | baseline |
| M1 | linear in log t | 0.188 | 0.028 | 0.603 | −0.031 | 4 | −0.196 | experimental |
| M2 (`veg_recovery_v1`) | exponential, complete recovery | 0.177 | −0.017 | 0.616 | −0.074 | 4 | −0.278 | experimental; retain status |
| B2 | asymptotic, incomplete recovery | 0.185 | 0.015 | 0.607 | −0.051 | 3 | −0.265 | research |
| B3 | B2 with equal study weights | 0.175 | 0.076 | 0.587 | 0.008 | 4 | −0.265 | fails GB1 (Δ RMSE −0.060 [−0.186, +0.053]) |
| B5 | spline in log t (ridge) | — | 0.013 | 0.607 | −0.045 | 4 | −0.055 | fails GB2 |

## Deployment summary
- No model changes status in V8.3.
- The deployed `edge_loss_v1` and `pah_decline_v1` remain the operational references within Deepwater Horizon scope.
- `veg_recovery_v1` stays experimental.
- No integrated (coupled) or treatment-effect model exists to compare (see
  [`V8_3_INTEGRATED_FRAMEWORK.md`](V8_3_INTEGRATED_FRAMEWORK.md)).
