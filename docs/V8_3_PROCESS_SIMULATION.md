# V8.3 coupled mechanistic marsh simulation (WP25: X-PM1, X-PM2, X-PM3; decisions D16, D17)

**Status:** research experiment. Nothing was fitted to outcomes and nothing is promoted. The simulator is not wired
into the dashboard or `run_decision()`, because cross-endpoint coupling stays gated (CLAUDE.md Phase C). Agent
checks are not independent human review.

## 1. What was built
Code: `src/shoreline_remediation/v8_3_marsh_simulator.py` (tests: `tests/test_v8_3_x_pm1.py`, 16 passed).

**State per marsh unit:** relative depth D = MHW − z, vegetation biomass B, sediment PAH C, land fraction f and a
drowning clock. Time steps are annual.

**Processes**
- **Accretion:** mineral accretion is Krone-type and depth-capped, from a sinusoidal tide. Organic accretion is
  proportional to B.
- **Elevation:** D changes by RSLR − accretion. RSLR comes from NOAA CO-OPS gauge trends, which include subsidence.
- **Vegetation:** B relaxes or regrows logistically toward the MEM equilibrium × salinity stress × oil toxicity
  1/(1 + (C/EC50)ⁿ).
- **Edge erosion:** retreat = (α/h) · onshore wave power · (1 + γ(1 − B/Bmax)). Lost roots mean faster erosion.
- **Drowning:** below the MEM window for ≥ N years, the interior converts to water.
- **PAH:** C decays by first-order biodegradation plus burial dilution (accretion over the mixing depth). Erosion and
  drowning export are mass accounting only.

**Couplings** (each can be switched off): oil → vegetation, vegetation → erosion, vegetation → accretion, burial,
export, biodegradation.

**Parameters**, frozen before any comparison: `data/external/v8_3_pm_params/` (sha256 f601400f…) and
`data/external/v8_3_pm2_params/` (sha256 ae8fc747…).

Verified and used:

| Source | DOI | Value used |
|---|---|---|
| Marani et al. 2011, GRL | 10.1029/2011GL048995 | α = 0.0364 m² yr⁻¹ per W m⁻¹ (Venice) |
| NOAA CO-OPS RSLR trends | — | Grand Isle 9.12, New Canal 5.99, Bay Waveland 4.60, Sabine Pass 6.17 mm/yr |
| Jankowski et al. 2017 | 10.1038/ncomms14792 | Present-day RSLR range |
| Alizad et al. 2016 | 10.1016/j.ecolmodel.2016.01.013 | MEM parabola (North Inlet SC, not Louisiana) |
| Nyman et al. 2006 | 10.1016/j.ecss.2006.05.041 | Organic accumulation |
| Silliman et al. 2012 | 10.1073/pnas.1204922109 | Oiled-edge erosion ratio 2.17; mortality threshold |
| Zengel et al. 2022 | 10.1002/eap.2489 | Vegetation recovery |
| Mahmoudi et al. 2013 | 10.1021/es4036072 | Early PAH loss |
| Turner et al. 2019 | 10.1016/j.envpol.2019.05.134 | Long-term PAH decline |

The following are labelled assumptions with ranges: scarp height, edge length, SSC, settling velocity, bulk density,
drowning persistence and rate, erodibility γ, salinity stress, PAH EC50 and mixing depth. No verified
Louisiana-specific MEM parameters were found.

**Use of observations:** only for initial conditions, forcing and comparison.
- Initial conditions: 2010 NAIP land, CoNED elevation, SCAT oiling class, first DIVER sample, first CRMS cover.
- Forcing: waves, tides, RSLR and salinity.

## 2. Erosion (X-PM1), literature-fixed, no fitting
Scores via sklearn, recomputed independently by the orchestrator.

| Dataset | n | R² | RMSE | Bias | Spearman | Best trained comparator (R²) |
|---|---|---|---|---|---|---|
| P-BENCH 2010–2015 | 12,696 | 0.039 | 2.24 | −0.32 | 0.47 | E2 OLS 0.118 |
| LT 2010–2023 | 9,914 | 0.003 | 1.36 | −0.41 | 0.47 | E8_nooil STACK 0.184 |
| T3-cell 2010–2025 | 9,821 | −0.094 | 1.25 | −0.51 | 0.44 | EPH HGBR 0.203 |
| T3-1 km | 696 | −0.254 | 0.97 | −0.54 | 0.51 | EPH HGBR 0.206 |
| Extra basins T3 | 11,595 | 0.069 | 1.44 | −0.06 | 0.29 | (training data for ML) |
| Landsat 1999–2008 | 12,696 | −0.116 | 1.47 | −0.65 | 0.35 | — |
| USGS 1985–2009 | 12,696 | −0.224 | 1.01 | −0.54 | 0.36 | — |

- **Ranking and bias:** the simulator ranks cells moderately well (Spearman 0.29–0.51), but it under-predicts loss on
  every dataset (negative bias).
- **What drives it:** edge retreat from wave power. Turning off vegetation → erosion lowers P-BENCH R² from 0.039 to
  0.015.
- **What does not:** RSLR, accretion and drowning barely matter, because modelled accretion of about 10 mm/yr keeps
  pace with RSLR.
- **Sensitivity** (scenario ranges, not intervals): scarp height and α move R² by up to ±0.1. SSC, settling velocity,
  bulk density and RSLR ×0.5–1.5 move it by ≤ 0.02.

## 3. Vegetation (X-PM3 on the X-B2 CRMS pairs and B-BENCH scenarios)
**CRMS year-ahead cover change** (6,011 pairs)
- Simulator R² is −8.27 (RMSE 43 percentage points, bias −29.5). Mean reversion A1 scores 0.143, and trained F
  HGBR_L1 scores 0.185.
- Cause: the North Inlet MEM applied to CoNED site medians puts 37% of pairs above the zero-biomass depth and 10%
  below the drowning depth, so equilibrium cover is 0 and cover collapses.
- The parabola does not transfer to Louisiana microtidal marshes without local parameters.

**B-BENCH oiled-recovery scenarios** (study-level oiling class, no coordinates; assumptions explicit)

| Subset | Simulator RMSE | M0 RMSE | Simulator R² | M0 R² |
|---|---|---|---|---|
| All | 0.747 | 0.683 | −0.27 | −0.07 |
| Heavy | 0.949 | 0.775 | −0.59 | −0.06 |

The simulator fails GB1 on both subsets. Oil toxicity is nearly inert, because the initial PAH (about 3 mg/kg) sits far
below the assumed EC50 of 50.

## 4. PAH (X-PM3 and the frozen process_model_v3, X-PM2)
**C-BENCH later-interval change** (69 intervals)

| Model | R² |
|---|---|
| Simulator | −1.41 |
| C0 | −0.325 |
| C1 | 0.016 |
| X-C3 H0r | 0.040 |
| Frozen process_model_v3, calibrated per its frozen protocol | −0.033 |
| Frozen process_model_v3, prior | −0.676 |

On the change scale the simulator scores −4.01.

- **Cause:** the literature decay rates (Mahmoudi 2013, 3.5 yr⁻¹ early; Turner 2019, 0.66 yr⁻¹) are all-process rates
  that include flushing. Applied on top of burial, they predict far faster decline than DIVER observed. With
  biodegradation switched off the primary R² is −0.015.
- **Frozen v3:** reproduced exactly (MAE to 1e-15). It does not beat C1.

## 5. Reading
- A literature-parameterised, fully mechanistic simulator explains part of the spatial ranking of erosion (Spearman
  about 0.45). It does not reproduce magnitudes (R² −0.25 to 0.07), and it fails for vegetation and PAH.
- The failures point to specific gaps:
  1. Louisiana MEM parameters by marsh type, and a land-only elevation source.
  2. Local edge-erosion coefficients (α is from Venice) and scarp heights.
  3. Field PAH degradation rates separated from physical export.
  4. A dose metric that links SCAT oiling to plant toxicity.
- These are data and parameter gaps. Fitting them to the benchmark data would turn the simulator back into a trained
  model, which the owner excluded (D17).

**Deviations:** the full lists are in each results `summary.json`.
- Elevation proxies: CoNED p90 for erosion, the median for CRMS.
- The erosion run's MEM window differs from the vegetation run's Alizad MEM. The erosion run was frozen first.
- PAH units are assumed to be ng/g.
- The Mermentau RSLR uses the Sabine Pass tide gauge, which is Texas-side tide data. No TXY outcome data were read.
- The pre-scoring JSON of X-PM3 was rewritten on re-runs. The X-PM3 numbers were unchanged after re-pinning to the
  final parameter table.

## 6. Consistent inputs and local parameters (X-PM4, pre-registered D18; no fitting)
Code: `validation/v8_3_x_pm4.py`, `scripts/v8_3_pm4_inputs.py` and `scripts/v8_3_pm4_download.py`. Simulator options
are added with defaults unchanged, so PM-L reproduces X-PM1 exactly (difference 0). Outputs:
`results/v8_3_experiments/x_pm4/`. Tests: `tests/test_v8_3_x_pm4.py` (14 passed).

**Local parameters:** `data/external/v8_3_pm4_params/` (sha256 ff883cb4…). 71 of 83 rows were verified against the
source text.
- **Erosion laws:** CPRA 2017 Attachment C3-2 (R = a + bP by marsh type), Valentine et al. 2021 (α₀ by basin and type)
  and Everett et al. 2019 (tide-gated).
- **Vegetation boundary:** CPRA ICM 2020 salinity-dependent depth limit.
- **Accretion inputs:** Louisiana bulk densities, Wang 1993 SSC, Jankowski 2017.
- **Oil dose:** Zengel 2022 heavy-oiling reductions.
- **Not found:**
  - No Louisiana MEM parabola.
  - No hopane-normalised DWH marsh PAH rate (Atlas 2015 was inaccessible). The value 1.0 yr⁻¹ is an assumption.

**Overlap flags**
- The ICM depth limit was derived from CRMS 2010–2017. Vegetation is therefore also reported for t+1 ≥ 2018.
- The CPRA and Valentine coefficients come from 2004–2012 Louisiana retreat. Breton and the extra basins are the
  least-overlapping checks.

**Erosion R²** (PM-L2 law fixed before comparison on definition grounds: CPRA, pooled over marsh types)

| Variant | P-BENCH | LT | T3-cell | T3-1 km | Extra basins | Landsat | USGS |
|---|---|---|---|---|---|---|---|
| PM-L (X-PM1) | 0.039 | 0.003 | −0.094 | −0.254 | 0.069 | −0.116 | −0.224 |
| + land-only elevation | 0.048 | 0.051 | −0.028 | −0.148 | 0.074 | −0.090 | −0.232 |
| + tide-gated waves | 0.001 | −0.115 | −0.256 | −0.529 | 0.030 | −0.269 | −0.520 |
| **PM-L2** (CPRA law) | −1.110 | −1.882 | −1.951 | −3.203 | −2.251 | −2.430 | −5.455 |
| PM-L2, Valentine law | 0.091 | 0.174 | 0.155 | 0.160 | −0.076 | 0.047 | −0.180 |
| PM-L2, Everett law | −0.440 | −0.819 | −0.818 | −1.434 | −1.234 | −0.839 | −2.373 |
| Trained comparator (context) | 0.118 | 0.184 | 0.203 | 0.206 | — | — | — |

- **PM-L2:** the CPRA law's intercept of about 2.3 m/yr (background retreat) applies to every cell. This gives a bias
  of +1.5 to +2.5 m/yr.
- **Valentine law:** the only local law that improves on PM-L, chosen after seeing scores. T3-cell 0.155 against PM-L
  −0.094, and LT 0.174. It is still below the trained models and negative on the extra basins (−0.076).
- **Land-only elevation:** helps on 6 of 7 datasets, by +0.01 to +0.11.
- **Tide gating:** hurts, because it lowers predicted retreat in a model already biased low.

**Vegetation** (CRMS pairs, R²)

| Variant | R² | t+1 ≥ 2018 (no overlap) |
|---|---|---|
| PM-L | −8.27 | −9.35 |
| Observed hydrology (wlm) | −9.67 | −11.38 |
| Flood duration | −7.50 | −8.77 |
| PM-L2 | −9.67 | −11.38 |

- The North Inlet parabola places Louisiana marshes, which flood about 60% of the growing season, beyond its
  zero-biomass depth, whichever elevation source is used.
- The failure is the non-local MEM shape, not the elevation input.

**B-BENCH:** PM-L2 study-weighted RMSE is 0.629 against M0 0.648 for all units, and 0.725 against 0.747 for heavy
units. The CIs include 0 and GB1 fails.

**C-BENCH:** later-interval R² is −2.33 for PM-L2 and −2.51 for the hopane-assumption PAH rate alone, against PM-L
−1.41. The change scale improves from −4.01 to −1.84. All GC gates fail.

**Reading:** with no fitting, local Louisiana parameters do not make the simulator competitive. The published local
erosion laws disagree with one another by 5–25×. Louisiana has no published biomass–elevation curve. The DWH
biodegradation rate separated from export is unavailable. X-PM5 calibrates a few parameters on independent periods
(D19).

## 7. Calibration on independent periods (X-PM5, pre-registered D19 and D20)
Code: `validation/v8_3_x_pm5.py`. Outputs: `results/v8_3_experiments/x_pm5/`. Tests: `tests/test_v8_3_x_pm5.py`
(12 passed).

**Method**
- At most 4 parameters per endpoint, bounded by the literature ranges. Fitted with bounded least squares from 5 fixed
  starts, the frozen value first.
- Calibration rows never overlap validation rows.

**Bases**
- PM-L2 (primary, registered).
- PM-L and PM-L2 with the Valentine erosion law (secondary, post-selection, D20).

**Erosion** (protocol B: calibrate on USGS 1985–2009 in the other basins, predict post-2010 in the held-out basin; R²
uncalibrated → calibrated)

| Base | P-BENCH | LT | T3-cell | T3-1 km |
|---|---|---|---|---|
| PM-L2 | −1.11 → −0.56 | −1.88 → −1.02 | −1.95 → −1.04 | −3.20 → −1.77 |
| PM-L | 0.039 → 0.076 | 0.003 → 0.089 | −0.094 → 0.022 | −0.254 → −0.050 |
| PM-L2, Valentine law | 0.091 → 0.079 | 0.174 → 0.133 | 0.155 → 0.090 | 0.160 → 0.047 |
| Trained comparator | 0.118 (E2 OLS) | 0.184 | 0.203 | 0.206 |

- **PM-L2:** every calibrated parameter sits at the bound that reduces erosion. The unregistered CPRA intercept keeps
  the bias positive (+1.1 to +1.7).
- **Valentine law:** calibrating on 1985–2009 lowers its post-2010 skill on the original basins. It improves only the
  extra basins (−0.076 → +0.053, protocol A).
- **Landsat 1999–2008 calibration (protocol C):** Valentine reaches LT 0.182 and T3-1 km 0.190. These are the best
  simulator values, but they still do not exceed the trained models on identical rows.
- **Against trained models (protocol B, identical rows):** no simulator beats them. The Valentine base roughly equals E0
  OLS (LT +0.039 [0.013, 0.066]) and sits 0.05–0.16 below the stacked and boosted models.

**Vegetation** (CRMS cover change)

| Protocol | Base | R², uncalibrated → calibrated | Trained comparators |
|---|---|---|---|
| Temporal: calibrate t+1 ≤ 2017, validate ≥ 2018 | PM-L2 | −11.4 → −6.56 | A1 0.005, F HGBR 0.111 |
| Temporal | PM-L | −9.35 → −2.89 | A1 0.005, F HGBR 0.111 |
| LOBO | PM-L2 | −9.68 → −5.47 | A1 0.143 |
| LOBO | PM-L | −8.27 → −2.73 | A1 0.143 |

Parameters reach their bounds and the strong negative bias remains. The MEM structure cannot represent Louisiana cover
dynamics.

**B-BENCH** (leave-one-study-out, study-weighted RMSE)

| Base | Subset | RMSE uncalibrated → calibrated | M0 |
|---|---|---|---|
| PM-L2 | All | 0.629 → 0.601 | 0.648 |
| PM-L2 | Heavy | 0.725 → 0.764 | 0.747 |

GB1 fails in every case.

**C-BENCH** (later intervals, calibration on the training-fold stations)

| Model | R² |
|---|---|
| PM-L2, uncalibrated | −2.33 |
| PM-L2, calibrated | −0.003 |
| PM-L, calibrated | −0.039 |
| C1 | 0.016 |
| H0r | 0.040 |

Calibrated PM-L2 is indistinguishable from C1 (ΔR² −0.019 [−0.063, 0.020]), with every parameter at its bound: slow
decay (0.3 yr⁻¹) and the deepest mixing. GC1 fails.

**Checks.** The orchestrator recomputed the erosion and C-BENCH R² with sklearn, and they match.

**Reading**
- Calibration on independent periods repairs gross misfits, but it does not make the mechanistic simulator competitive.
  The best simulator configuration is roughly at the level of a simple linear baseline for erosion. It is at parity with
  a no-skill comparator for PAH, and far below baseline for vegetation.
- Calibrated parameters pile up at their bounds. This shows structural mismatch rather than parameter uncertainty.
- The data and process knowledge needed are those listed in §5.
- Nothing is promoted, and the simulator stays outside the dashboard and the decision pathway.
